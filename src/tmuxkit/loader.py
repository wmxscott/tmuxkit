"""`tmuxkit init`: render tmuxkit's config from the switches into a state file, then source it."""

from __future__ import annotations

import contextlib
import os
import re
import shlex
import sys
import tempfile
from collections.abc import Callable, Iterable
from pathlib import Path

from tmuxkit import __version__, colours, keys, persistence, pieces, switches, tmux
from tmuxkit.switches import Settings
from tmuxkit.tmux import Command

Section = tuple[str, Callable[[Settings], Iterable[Command]]]

HEADER = f"# Written by tmuxkit {__version__} each time it loads. Change tmux.conf, not this.\n"


def core_options(settings: Settings) -> Iterable[Command]:
    return (
        ("set", "-g", "default-terminal", "tmux-256color"),
        (
            *("set", "-g", "terminal-features[90]"),
            "xterm-ghostty:RGB:extkeys:usstyle:clipboard:focus:sync:hyperlinks",
        ),
        ("set", "-g", "terminal-features[91]", "xterm-256color:RGB:usstyle:clipboard:focus"),
        ("set", "-g", "extended-keys", "always"),
        ("set", "-g", "extended-keys-format", "csi-u"),
        ("set", "-g", "allow-passthrough", "on"),
        ("set", "-g", "focus-events", "on"),
        ("set", "-s", "escape-time", "10"),
        ("set", "-g", "set-clipboard", "on"),
        ("set", "-g", "history-limit", "50000"),
        ("set", "-g", "mouse", "on"),
        ("set", "-g", "detach-on-destroy", "off"),
        ("set", "-g", "base-index", "1"),
        ("set", "-g", "pane-base-index", "1"),
        ("set", "-g", "renumber-windows", "on"),
        ("set", "-g", "mode-keys", "vi"),
        ("set", "-g", "status-position", "top"),
        ("set", "-g", "display-time", "2000"),
    )


# In load order: core options, keys, colours and the bar, the pieces, persistence, hotbar last.
SECTIONS: list[Section] = [
    ("core options", core_options),
    ("keys", keys.commands),
    ("colours and the bar", colours.commands),
    ("the pieces", pieces.commands),
    ("persistence", persistence.commands),
    ("hotbar", pieces.hotbar),
]


class LoadError(Exception):
    pass


def render(settings: Settings) -> str:
    parts = [HEADER]
    for title, build in SECTIONS:
        parts.append(f"\n# {title}\n")
        parts.extend(f"{tmux.line(command)}\n" for command in build(settings))
    return "".join(parts)


def state_file() -> Path:
    state = os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state"
    return Path(state) / "tmuxkit" / "tmuxkit.conf"


def write(text: str) -> Path:
    """Writes `text` to the state file whole or not at all, so tmux never sources half of it."""
    path = state_file()
    temp = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp = tempfile.mkstemp(dir=path.parent, prefix=".tmuxkit.")
        with open(fd, "w", encoding="utf-8") as file:
            file.write(text)
        os.replace(temp, path)
    except OSError as err:
        if temp:
            Path(temp).unlink(missing_ok=True)
        raise LoadError(f"can't write {path}: {err.strerror or err}") from err
    return path


def init() -> int:
    if not os.environ.get("TMUX"):
        print(
            'tmuxkit init runs inside tmux, from tmux.conf: run-shell "tmuxkit init"',
            file=sys.stderr,
        )
        return 1
    problems: list[str] = []
    try:
        settings, problems = switches.read()
        path = write(render(settings))
        # No timeout: on a first install, `tmuxkit plugins` clones inside it.
        tmux.run("source-file", re.sub(r"([\\*?\[])", r"\\\1", str(path)), timeout=None)
        first_run(path.parent / "first-run")
    except Exception as err:
        problems.append(f"{err}; run tmuxkit doctor")
    if problems:
        with contextlib.suppress(Exception):
            say("tmuxkit: " + "; ".join(problems))
    return 0


FIRST_RUN_HOOK = "client-session-changed[98]"


def first_run(marker: Path) -> None:
    """Opens the cheatsheet once, on the first load: on an attached client, else on the first
    to attach. A background job opens it, so the popup holds up nothing while it is open."""
    if marker.exists():
        return
    if attached := clients():
        tmux.run("run-shell", "-b", popup(shlex.quote(attached[0])))
    else:
        show = f"set-hook -gu {FIRST_RUN_HOOK} ; run-shell -b {tmux.quote(popup('#{client_name}'))}"
        tmux.run("set-hook", "-g", FIRST_RUN_HOOK, show)
    marker.touch()


def popup(client: str) -> str:
    return f"tmux display-popup -c {client} {keys.POPUP}"


MESSAGE_HOOK = "client-session-changed[99]"


def say(text: str) -> None:
    """Shows `text` as a tmux message. While tmux starts, no client is attached yet and a
    run-shell job's output is dropped, so the first client to arrive shows it instead."""
    if clients():
        tmux.run("display-message", "-l", text)
        return
    show = f"display-message -l {tmux.quote(text)} ; set-hook -gu {MESSAGE_HOOK}"
    tmux.run("set-hook", "-g", MESSAGE_HOOK, show)


def clients() -> list[str]:
    """The attached clients' names. While tmux starts, it has no session, and none."""
    try:
        return tmux.run("list-clients", "-F", "#{client_name}").splitlines()
    except tmux.TmuxError:
        return []
