"""Throwaway tmux servers for tests, and terminals attached to them through a pty.

A server runs on its own `-L` socket with `-f /dev/null` (or a given starter file), so tests
never reach the user's tmux. The fixtures in conftest.py kill every server they start, even
when a test fails: a leaked server stops continuum saving in the user's own tmux.
"""

from __future__ import annotations

import fcntl
import os
import pty
import re
import shlex
import shutil
import struct
import subprocess
import sys
import termios
import threading
import time
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

import pyte
import pytest

from tmuxkit import persistence

SCRIPT = os.path.join(os.path.dirname(sys.executable), "tmuxkit")
# What every server's PATH holds besides the checkout's tmuxkit and these system folders: none
# of the pieces, so loading never runs the ones installed here unless a test adds them.
TOOLS = ("tmux", "fzf")
SYSTEM_PATH = ("/usr/bin", "/bin", "/usr/sbin", "/sbin")
INIT = f"{shlex.quote(SCRIPT)} init"
THEME_REPORTS = {"dark": b"\x1b[?997;1n", "light": b"\x1b[?997;2n"}


def tmux_version() -> tuple[int, int]:
    try:
        result = subprocess.run(["tmux", "-V"], capture_output=True, text=True, timeout=10)
    except OSError:
        return (0, 0)
    found = re.search(r"(\d+)\.(\d+)", result.stdout)
    return (int(found[1]), int(found[2])) if found else (0, 0)


needs_tmux = pytest.mark.skipif(tmux_version() < (3, 8), reason="needs tmux 3.8 or later")


def wait_for(found: Callable[[], object], timeout: float = 5) -> object:
    deadline = time.monotonic() + timeout
    while not (value := found()):
        assert time.monotonic() < deadline, "timed out"
        time.sleep(0.02)
    return value


class Plugins(NamedTuple):
    # Repositories that git clones in place of GitHub's, by the same names.
    sources: Path
    # The plugin folder, as TMUX_PLUGIN_DIR.
    folder: Path


def git(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    """Runs git without the user's config, so neither their URL rewrites nor their signing apply."""
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=120,
        env={
            **{k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "XDG_"))},
            "HOME": "/nonexistent",
            "GIT_CONFIG_NOSYSTEM": "1",
        },
    )


def stub_plugins(base: Path) -> Plugins:
    """Stand-ins for resurrect and continuum, already cloned at their pinned tags, whose *.tmux
    only adds its name to ~/loaded."""
    sources, folder = base / "sources", base / "plugins"
    for repo, tag in persistence.PLUGINS:
        name = repo.partition("/")[2]
        source = sources / name
        source.mkdir(parents=True)
        script = source / f"{name}.tmux"
        script.write_text(f'#!/bin/sh\necho {name} >>"$HOME/loaded"\n', encoding="utf-8")
        script.chmod(0o755)
        identity = ("-c", "user.name=tmuxkit", "-c", "user.email=tmuxkit@example.invalid")
        for args in (
            ("init", "-q"),
            ("add", "."),
            (*identity, "-c", "commit.gpgsign=false", "commit", "-qm", tag),
            ("tag", tag),
        ):
            assert git(*args, cwd=source).returncode == 0
        clone = git(
            "clone", "-q", "--depth", "1", "--branch", tag, source.as_uri(), str(folder / name)
        )
        assert clone.returncode == 0, clone.stderr
    return Plugins(sources, folder)


class Server:
    """A tmux server on its own socket. `start` runs it; `kill` stops it and is safe to call
    whether or not `start` got that far."""

    def __init__(self, tmp_path: Path) -> None:
        self.name = f"tmuxkit-test-{uuid.uuid4().hex[:12]}"
        self.home = tmp_path
        self.state = tmp_path / "state" / "tmuxkit" / "tmuxkit.conf"
        self.starter = tmp_path / "tmux.conf"
        # Tests start as a returning user; the first-run tests remove it.
        self.first_run = self.state.parent / "first-run"
        self.first_run.parent.mkdir(parents=True)
        self.first_run.touch()
        self.env = {
            name: value
            for name, value in os.environ.items()
            if name != "TMUX" and not name.startswith(("FZF_", "XDG_", "GIT_"))
        }
        for name in ("CONFIG", "DATA", "STATE"):
            self.env[f"XDG_{name}_HOME"] = str(tmp_path / name.lower())
        # resurrect and continuum read and write under HOME, never the user's.
        self.env["HOME"] = str(tmp_path / "home")
        (tmp_path / "home").mkdir()
        self.use(Plugins(tmp_path / "no-plugins", tmp_path / "plugins"))
        self.bin = tmp_path / "bin"
        self.bin.mkdir()
        self.install(*TOOLS)
        self.env["PATH"] = os.pathsep.join((os.path.dirname(SCRIPT), str(self.bin), *SYSTEM_PATH))
        self.socket: Path | None = None

    def install(self, *names: str) -> None:
        """Puts the commands on the server's PATH, as found on this machine's, where they are."""
        for name in names:
            if found := shutil.which(name):
                (self.bin / name).symlink_to(found)

    def use(self, plugins: Plugins) -> None:
        """Loads the plugins from `plugins.folder`, and clones any missing from
        `plugins.sources`, never GitHub. Set before `start`: tmux's jobs keep the env it started
        with."""
        self.env["TMUX_PLUGIN_DIR"] = str(plugins.folder)
        self.env["GIT_CONFIG_COUNT"] = "1"
        self.env["GIT_CONFIG_KEY_0"] = f"url.{plugins.sources.as_uri()}/.insteadOf"
        self.env["GIT_CONFIG_VALUE_0"] = "https://github.com/tmux-plugins/"

    def start(self, config: str | None = None) -> None:
        """Starts the server with one detached session, loading `config` as its tmux.conf."""
        path = os.devnull
        if config is not None:
            self.starter.write_text(config, encoding="utf-8")
            path = str(self.starter)
        self("-f", path, "new-session", "-d", "-s", "main", "-x", "250", "-y", "10", "cat")
        self.socket = Path(self("display-message", "-p", "#{socket_path}").strip())
        self("set-option", "-as", "terminal-features", ",xterm-256color:RGB")

    def kill(self) -> None:
        if self.socket is None:
            found = self.run("display-message", "-p", "#{socket_path}").stdout.strip()
            self.socket = Path(found) if found else None
        self.run("kill-server")
        if self.socket:
            self.socket.unlink(missing_ok=True)

    def run(self, *args: str) -> subprocess.CompletedProcess[str]:
        """Runs one tmux command. An argument ending in ; is taken literally, not as the end of
        the command."""
        argv = [arg[:-1] + "\\;" if arg.endswith(";") else arg for arg in args]
        return subprocess.run(
            ["tmux", "-L", self.name, *argv],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=30,
            env=self.env,
        )

    def __call__(self, *args: str) -> str:
        result = self.run(*args)
        assert result.returncode == 0, result.stderr
        return result.stdout

    def option(self, *args: str) -> str:
        return self("show-options", "-v", *args).removesuffix("\n")

    def snapshot(self) -> str:
        """Every global session, server and global window option, as `show-options` lists
        them."""
        return "".join(self("show-options", scope) for scope in ("-g", "-s", "-gw"))

    def keys(self, table: str) -> dict[str, str]:
        result = self.run("list-keys", "-T", table, "-F", "#{key_string}\t#{key_command}")
        return dict(line.split("\t") for line in result.stdout.splitlines())

    def load(self, config: str) -> str:
        """Writes `config` as the starter file and sources it, as `prefix R` would."""
        self.starter.write_text(config, encoding="utf-8")
        return self("source-file", str(self.starter))

    def init(self) -> subprocess.CompletedProcess[str]:
        """Runs `tmuxkit init` from a shell inside the server, as run-shell would."""
        pid = self("display-message", "-p", "#{pid}").strip()
        return subprocess.run(
            [SCRIPT, "init"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=30,
            env={**self.env, "TMUX": f"{self.socket},{pid},0"},
        )


def starter(*switches: str, after: str = "") -> str:
    """A starter file: `switches` above the load line, `after` below it."""
    return "".join(f"{line}\n" for line in switches) + f'run-shell "{INIT}"\n' + after


class Screen(pyte.Screen):
    """pyte's screen, which would fail on tmux's question about the terminal's theme."""

    def report_device_status(self, *args: object, **kwargs: object) -> None:
        pass


class Client:
    """A terminal attached to the server, which answers tmux's question about its theme."""

    def __init__(
        self,
        server: Server,
        theme: str = "dark",
        size: tuple[int, int] = (250, 10),
        command: str = "attach-session",
    ) -> None:
        """Attaches to the server's session, or with `command` new-session, to a new one."""
        self.server = server
        self.theme = theme
        self.size = size
        self.output = bytearray()
        self.fd, tty = pty.openpty()
        fcntl.ioctl(tty, termios.TIOCSWINSZ, struct.pack("HHHH", size[1], size[0], 0, 0))
        self.process = subprocess.Popen(
            ["tmux", "-L", server.name, command, *(("cat",) if command == "new-session" else ())],
            stdin=tty,
            stdout=tty,
            stderr=tty,
            env={**server.env, "TERM": "xterm-256color"},
            start_new_session=True,
        )
        os.close(tty)
        threading.Thread(target=self._read, daemon=True).start()
        self.name = wait_for(lambda: server("list-clients", "-F", "#{client_name}").strip())

    def _read(self) -> None:
        while True:
            try:
                data = os.read(self.fd, 65536)
            except OSError:
                return
            if not data:
                return
            self.output += data
            if b"\x1b[?996n" in data:
                os.write(self.fd, THEME_REPORTS[self.theme])

    def report(self, theme: str) -> None:
        self.theme = theme
        os.write(self.fd, THEME_REPORTS[theme])
        wait_for(lambda: self.format("#{client_theme}") == theme)

    def format(self, text: str) -> str:
        return self.server("display-message", "-p", "-c", self.name, text).removesuffix("\n")

    def press(self, *keys: str) -> None:
        self.server("send-keys", "-K", "-c", self.name, *keys)

    def type(self, text: str) -> None:
        """Types into the terminal. send-keys -K waits for what the key runs, and a popup runs
        until it closes."""
        os.write(self.fd, text.encode())

    def table(self) -> str:
        return self.format("#{client_key_table}")

    def settle(self) -> None:
        """Waits until the terminal has drawn nothing new for a moment."""

        def still() -> bool:
            drawn = len(self.output)
            time.sleep(0.3)
            return len(self.output) == drawn

        wait_for(still, timeout=10)

    def render(self) -> Screen:
        """The terminal as drawn so far, once it has settled."""
        self.settle()
        screen = Screen(*self.size)
        pyte.ByteStream(screen).feed(bytes(self.output))
        return screen

    def screen(self) -> list[str]:
        return [line.rstrip() for line in self.render().display]

    def row(self, number: int = 0) -> list[pyte.screens.Char]:
        """One row's cells: each character with its colours and attributes."""
        line = self.render().buffer[number]
        return [line[column] for column in range(self.size[0])]

    def shows(self, text: str) -> bool:
        return bool(wait_for(lambda: text.encode() in self.output))

    def close(self) -> None:
        self.process.kill()
        self.process.wait()
        os.close(self.fd)
