"""`tmuxkit selftest`: load tmuxkit on a scratch tmux server, check what tmux then holds against
tmuxkit's own data, and run each piece's contract commands there."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from typing import NamedTuple

from tmuxkit import doctor, loader, persistence, plugins, starter, switches, tmux
from tmuxkit.contract import PIECES
from tmuxkit.switches import SWITCHES
from tmuxkit.tmux import Command

OK, FAIL, SKIP = "ok", "FAIL", "skip"
NEEDED = "3.8"
SESSION = "main"
# Plain tmux below the load line, each over something tmuxkit sets, and each must win.
OVERRIDES: tuple[Command, ...] = (
    ("bind-key", "-T", "prefix", "c", "new-window"),
    ("set", "-g", "history-limit", "2000"),
)
# Inline, not examples/hotbar.toml: an installed tmuxkit has only its package.
HOTBAR_CONFIG = '[[tools]]\nid = "top"\nkey = "o"\ntitle = "top"\ncommand = ["top"]\n'
# An option `set -o` sets only where it's unset, so any value will do.
ANY = object()


def non_default(switch: switches.Switch) -> str:
    if switch.values is switches.ANY_KEY:
        return "C-Space"
    return [value for value in switch.values if value != switch.default][-1]


# The persistence checks after them need @tmuxkit-persist on, its default, in the last.
LOADS = (
    ("every switch off its default", {s.name: non_default(s) for s in SWITCHES}),
    ("every switch at its default", {s.name: s.default for s in SWITCHES}),
)


class Check(NamedTuple):
    status: str
    text: str
    detail: tuple[str, ...] = ()


def verdict(passed: bool, text: str, detail: Iterable[str] = ()) -> Check:
    return Check(OK, text) if passed else Check(FAIL, text, tuple(detail))


class State(NamedTuple):
    """Key bindings by (table, key), options and hooks; None where unbound or unset."""

    keys: dict[tuple[str, str], str | None]
    options: dict[str, object]
    hooks: dict[str, str | None]


class Scratch:
    """A tmux server on its own socket, with HOME, XDG_* and TMUX_PLUGIN_DIR in `base`, so it
    never reaches the user's server or files. `kill` is safe however far `start` got."""

    def __init__(self, name: str, base: Path) -> None:
        self.name, self.base = name, base
        self.socket = doctor.socket_dir() / name
        self.env = {
            key: value
            for key, value in os.environ.items()
            if key not in ("TMUX", "TMUX_PANE", "TMUX_PLUGIN_DIR")
            and not key.startswith(("XDG_", "GIT_", "FZF_"))
        }
        for name, folder in [("HOME", "home"), ("TMUX_PLUGIN_DIR", "plugins")] + [
            (f"XDG_{kind.upper()}_HOME", kind) for kind in ("config", "data", "state", "cache")
        ]:
            self.env[name] = str(base / folder)
            (base / folder).mkdir(parents=True, exist_ok=True)
        # The tmuxkit running this, ahead of any other on PATH.
        if (here := Path(sys.executable).parent / "tmuxkit").exists():
            self.env["PATH"] = os.pathsep.join((str(here.parent), self.env.get("PATH", "")))
        self.pid = ""

    def run(self, *args: str, timeout: float = 30) -> subprocess.CompletedProcess[str]:
        return self.job("tmux", "-L", self.name, *args, timeout=timeout)

    def __call__(self, *args: str) -> str:
        result = self.run(*args)
        if result.returncode:
            raise tmux.TmuxError(f"tmux {' '.join(args)}: {result.stderr.strip()}")
        return result.stdout

    def start(self) -> None:
        self("-f", os.devnull, "new-session", "-d", "-s", SESSION, "-x", "200", "-y", "50")
        self.pid = self("display-message", "-p", "#{pid}").strip()

    def job(self, *argv: str, timeout: float = 60) -> subprocess.CompletedProcess[str]:
        """Runs `argv` as a run-shell job of the server would: with $TMUX, not -L, so continuum
        doesn't take it for another tmux server."""
        return subprocess.run(
            argv,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=timeout,
            env={**self.env, "TMUX": f"{self.socket},{self.pid},0"},
        )

    def kill(self) -> None:
        self.run("kill-server")
        self.socket.unlink(missing_ok=True)


def parse(command: Command) -> tuple[str, str, str, list[str]]:
    """A command's name, its flags run together, its -T table, and the rest."""
    verb, *rest = command
    flags, table = "", "prefix"
    while rest and rest[0].startswith("-"):
        flag = rest.pop(0)
        if flag == "-T":
            table = rest.pop(0)
        else:
            flags += flag[1:]
    return verb, flags, table, rest


def expected(commands: Iterable[Command], baseline: State) -> State:
    """What tmux holds after `commands`, for what they bind or set. An unset option takes its
    value in `baseline`, tmux's own. run-shell's effects are checked elsewhere."""
    want = State({}, {}, {})
    for command in commands:
        verb, flags, table, args = parse(command)
        if verb == "bind-key":
            want.keys[(table, args[0])] = " ".join(args[1:])
        elif verb == "unbind-key":
            want.keys[(table, args[0])] = None
        elif verb == "set":
            value = baseline.options.get(args[0]) if "u" in flags else args[1]
            want.options[args[0]] = ANY if "o" in flags else value
        elif verb == "set-hook":
            want.hooks[args[0]] = None if "u" in flags else args[1]
        elif verb != "run-shell":
            raise ValueError(f"selftest can't check {tmux.line(command)}")
    return want


def actual(server: Scratch, tables: Iterable[str]) -> State:
    got = State({}, {}, {})
    for table in tables:
        listed = server.run("list-keys", "-T", table, "-F", "#{key_string}\t#{key_command}")
        for line in listed.stdout.splitlines():
            key, _, command = line.partition("\t")
            got.keys[(table, key)] = command
    for scope in ("-g", "-gw", "-s"):
        for line in server("show-options", scope).splitlines():
            name, _, word = line.partition(" ")
            # continuum's save, checked on its own.
            got.options[name] = persistence.SAVE.sub("", switches.decode(word))
    for line in server("show-hooks", "-g").splitlines():
        name, _, command = line.partition(" ")
        if command:
            got.hooks[name] = command
    return got


KINDS = (("key bindings", "unbound"), ("options", "unset"), ("hooks", "unset"))


def differences(want: State, got: State) -> Iterator[tuple[str, int, list[str]]]:
    """For each kind: its name, how many `want` has, and each difference as expected and
    actual."""
    for (label, missing), wanted, found in zip(KINDS, want, got, strict=True):
        detail = []
        for name, value in wanted.items():
            have = found.get(name)
            if have == value or (value is ANY and have is not None):
                continue
            shown = "set" if value is ANY else missing if value is None else value
            detail += [
                " ".join(name) if isinstance(name, tuple) else name,
                f"  expected: {shown}",
                f"  actual:   {missing if have is None else have}",
            ]
        yield label, len(wanted), detail


def load(server: Scratch, what: str, values: dict[str, str], baseline: State) -> Iterator[Check]:
    """Sources a starter file with the switches at `values`, as prefix R would, then compares."""
    conf = Path(server.env["XDG_CONFIG_HOME"]) / "tmux" / "tmux.conf"
    conf.parent.mkdir(parents=True, exist_ok=True)
    lines = [tmux.line(("set", "-g", *switch)) for switch in values.items()]
    conf.write_text("\n".join([*lines, starter.LOAD_LINE, *map(tmux.line, OVERRIDES)]) + "\n")
    settings, _ = switches.resolve({**switches.parse(server("show-options", "-g")), **values})
    commands = [command for _, build in loader.SECTIONS for command in build(settings)]
    want = expected([*commands, *OVERRIDES], baseline)
    # No real timeout: the first load with persistence on clones the plugins.
    result = server.job("tmux", "source-file", str(conf), timeout=600)
    if result.returncode:
        yield Check(FAIL, f"{what}: tmux source-file failed", (result.stderr.strip(),))
        return
    said = server.run("show-hooks", "-g", loader.MESSAGE_HOOK).stdout.strip().partition(" ")[2]
    server.run("set-hook", "-gu", loader.MESSAGE_HOOK)
    yield verdict(not said, f"{what}: tmuxkit init loaded without a problem", [said])
    got = actual(server, sorted({table for table, _ in want.keys}))
    for label, count, detail in differences(want, got):
        found = f"{len(detail) // 3} of {count} differ" if detail else f"all {count} match"
        yield verdict(not detail, f"{what}: {label} against tmuxkit's data, {found}", detail)
    detail = [line for *_, d in differences(expected(OVERRIDES, baseline), got) for line in d]
    yield verdict(not detail, f"{what}: the overrides below the load line win", detail)


def unreachable(server: Scratch) -> str | None:
    """Why GitHub, where the plugins come from, can't be reached; None when it can."""
    repo, tag = persistence.PLUGINS[0]
    url = f"https://github.com/{repo}"
    try:
        result = server.job("git", "ls-remote", "--exit-code", url, f"refs/tags/{tag}", timeout=30)
    except (OSError, subprocess.TimeoutExpired) as err:
        return str(err)
    if result.returncode:
        return result.stderr.strip() or f"git ls-remote {url} failed"
    return None


def persisted(server: Scratch, offline: str | None) -> Iterator[Check]:
    if offline:
        yield Check(SKIP, f"resurrect and continuum: GitHub isn't reachable ({offline})")
        return
    for repo, tag in persistence.PLUGINS:
        checkout = Path(server.env["TMUX_PLUGIN_DIR"], repo.partition("/")[2])
        found = plugins.git("-C", str(checkout), "describe", "--tags", "--exact-match") or ""
        yield verdict(found.strip() == tag, f"{checkout.name} {tag} is in TMUX_PLUGIN_DIR")
    for key in persistence.KEYS:
        bound = server.run("list-keys", "-T", "prefix", "-F", "#{key_command}", key).stdout
        yield verdict("resurrect" in bound, f"prefix {key} runs resurrect", [bound.strip()])
    count = persistence.saves(server("show-options", "-gv", "status-right"))
    others = doctor.other_servers(server.socket)
    if count == 1:
        yield Check(OK, "continuum's save is in status-right, once")
    elif count == 0 and others:
        text = "continuum's save isn't in status-right: continuum adds it only while no other tmux "
        yield Check(SKIP, text + f"server runs, and {', '.join(others)} does")
    else:
        yield Check(FAIL, f"continuum's save is in status-right {count} times, not once")


Form = Callable[[Scratch, str, str], Check]


def attempt(server: Scratch, command: str, *argv: str) -> tuple[Check | None, str]:
    """Runs `argv` against the server: a failing Check naming `command`, or its output."""
    try:
        result = server.job(*argv)
    except (OSError, subprocess.TimeoutExpired) as err:
        return Check(FAIL, f"{command}: {' '.join(argv)} didn't run", (str(err),)), ""
    if result.returncode:
        stderr = tuple(result.stderr.strip().splitlines()) or ("(nothing on stderr)",)
        return Check(FAIL, f"{command}: {' '.join(argv)} exited {result.returncode}", stderr), ""
    return None, result.stdout


def as_is(server: Scratch, command: str, pane: str) -> Check:
    argv = command.replace("<pane>", pane).replace("<session>", SESSION).split()
    failed, output = attempt(server, command, *argv)
    shown = output.strip().splitlines()
    return failed or Check(OK, command + (f": {shown[0]}" if shown else ""))


def helped(server: Scratch, command: str, pane: str) -> Check:
    """For a command that needs a terminal: its piece's --help runs and names its options."""
    name, *options = command.split()
    failed, output = attempt(server, command, name, "--help")
    if failed:
        return failed
    if missing := [option for option in options if option not in output]:
        return Check(FAIL, f"{command}: {name} --help doesn't name {', '.join(missing)}")
    return Check(OK, f"{command}: needs a terminal, so only {name} --help ran")


def sidebar(server: Scratch, command: str, pane: str) -> Check:
    """Opens the sidebar, sees `switchboard sidebar` keep running in it, and closes it."""
    toggle = ("switchboard", "sidebar", "--toggle", pane)

    def panes() -> int:
        return len(server("list-panes", "-t", pane).splitlines())

    before = panes()
    failed, _ = attempt(server, command, *toggle)
    time.sleep(1)
    running = panes() == before + 1
    failed = failed or attempt(server, command, *toggle)[0]
    if failed:
        return failed
    closed = panes() == before
    detail = [f"a sidebar pane still running a second later: {running}", f"closed: {closed}"]
    text = f"{command}: opened the sidebar, which kept running, and closed it"
    return verdict(running and closed, text, detail)


def pinned(server: Scratch, command: str, pane: str) -> Check:
    """Pins the sidebar, sees one start in the pane's window, then unpins it, which closes it."""

    def sidebars() -> int:
        tags = server("list-panes", "-t", pane, "-F", "#{@switchboard-sidebar}").splitlines()
        return sum(1 for tag in tags if tag)

    failed, _ = attempt(server, command, "switchboard", "sidebar", "--pin")
    time.sleep(1)
    opened = sidebars() == 1
    failed = failed or attempt(server, command, "switchboard", "sidebar", "--unpin")[0]
    if failed:
        return failed
    closed = sidebars() == 0
    detail = [f"a sidebar in the window a second later: {opened}", f"closed: {closed}"]
    text = f"{command}: pinned a sidebar in the window, then unpinned and closed it"
    return verdict(opened and closed, text, detail)


def hotbar_init(server: Scratch, command: str, pane: str) -> Check:
    failed, _ = attempt(server, command, "hotbar", "init")
    if failed:
        return failed
    wrapped = doctor.HOTBAR_WRAP in server("show-options", "-gv", "status-format[0]")
    bound = server.run("list-keys", "-T", "prefix", "-F", "#{key_command}", "t").stdout.strip()
    detail = (f"prefix t: {bound or 'unbound'}", f"in status-format[0]: {wrapped}")
    text = f"{command}: the toolbar is on prefix t and in status-format[0]"
    return verdict(wrapped and "hotbar" in bound, text, detail)


# Each contract command in a form that touches only the scratch server, never a real repo.
HARMLESS: dict[str, Form] = {
    "switchboard": helped,
    "switchboard sidebar --toggle <pane>": sidebar,
    "switchboard sidebar": sidebar,
    "switchboard seen <session>": as_is,
    "switchboard refresh": as_is,
    "switchboard --version": as_is,
    "switchboard sidebar --pin": pinned,
    "switchboard sidebar --unpin": pinned,
    "hotbar init": hotbar_init,
    "hotbar --version": as_is,
    "wkt --tmux": helped,
    "wkt --version": as_is,
}


def contract(server: Scratch) -> Iterator[Check]:
    pane = server("display-message", "-p", "-t", SESSION, "#{pane_id}").strip()
    for piece in PIECES:
        on_path = shutil.which(piece.name, path=server.env.get("PATH"))
        for command in piece.commands:
            form = HARMLESS.get(command)
            if not on_path:
                yield Check(SKIP, f"{command}: {piece.name} isn't on PATH")
            elif form is None:
                yield Check(FAIL, f"{command}: selftest has no harmless way to run it")
            else:
                yield form(server, command, pane)


def checks(server: Scratch) -> Iterator[Check]:
    if not shutil.which("tmuxkit", path=server.env.get("PATH")):
        yield Check(FAIL, "tmuxkit isn't on PATH, so tmux can't run tmuxkit init")
        return
    server.start()
    yield Check(OK, f"a scratch tmux server, {server.name}, with HOME in {server.base}")
    baseline = actual(server, ())
    hotbar = Path(server.env["XDG_CONFIG_HOME"]) / "hotbar" / "config.toml"
    hotbar.parent.mkdir(parents=True)
    hotbar.write_text(HOTBAR_CONFIG, encoding="utf-8")
    offline = unreachable(server)
    for what, values in LOADS:
        yield from load(server, what, values, baseline)
    yield from persisted(server, offline)
    yield from contract(server)


def render(check: Check) -> str:
    return "\n".join((f"{check.status:<4} {check.text}", *(f"     {d}" for d in check.detail)))


def run() -> int:
    found = doctor.requirement("tmux", NEEDED, "-V", "tmux")
    if found.status != doctor.OK:
        print(render(Check(SKIP, f"{found.text}, so selftest has nothing to test")))
        return 0
    base = Path(tempfile.mkdtemp(prefix="tmuxkit-selftest-"))
    server = Scratch(f"tmuxkit-selftest-{uuid.uuid4().hex[:12]}", base)
    failed = False
    try:
        for check in checks(server):
            print(render(check), flush=True)
            failed |= check.status == FAIL
    except KeyboardInterrupt:
        print("selftest interrupted", file=sys.stderr)
        return 130
    except Exception as err:
        print(render(Check(FAIL, f"selftest stopped: {err}")), flush=True)
        return 1
    finally:
        server.kill()
        shutil.rmtree(base, ignore_errors=True)
    return 1 if failed else 0
