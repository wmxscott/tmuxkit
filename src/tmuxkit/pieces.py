"""The pieces' hooks and loading, each on its switch. Their keys are in the key table."""

from __future__ import annotations

from collections.abc import Iterable

from tmuxkit.keys import HOTBAR, SIDEBAR
from tmuxkit.switches import Settings
from tmuxkit.tmux import Command

REFRESH = "switchboard refresh"
# Fixed indexes, so loading again replaces them rather than adding a copy.
SWITCHBOARD_HOOKS = {
    "client-session-changed[90]": "switchboard seen #{q:session_name}",
    "session-created[90]": REFRESH,
    "session-closed[90]": REFRESH,
    "session-window-changed[90]": REFRESH,
    "client-light-theme[90]": REFRESH,
    "client-dark-theme[90]": REFRESH,
}


def if_installed(command: str) -> str:
    """A shell command that runs `command` where its piece is on PATH, and is silent where not."""
    return f"command -v {command.split()[0]} >/dev/null && {command}; exit 0"


def commands(settings: Settings) -> Iterable[Command]:
    if settings[SIDEBAR] != "on":
        for hook in SWITCHBOARD_HOOKS:
            yield ("set-hook", "-gu", hook)
        return
    for hook, command in SWITCHBOARD_HOOKS.items():
        yield ("set-hook", "-g", hook, f'run-shell -b "{if_installed(command)}"')
    yield ("run-shell", "-b", if_installed(REFRESH))


def hotbar(settings: Settings) -> Iterable[Command]:
    """hotbar wraps the status line as it finds it, so this goes after everything that sets it."""
    if settings[HOTBAR] == "on":
        yield ("run-shell", if_installed("hotbar init"))
