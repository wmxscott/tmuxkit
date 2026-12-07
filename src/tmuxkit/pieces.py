"""The pieces' hooks and loading, each on its switch. Their keys are in the key table."""

from __future__ import annotations

from collections.abc import Iterable

from tmuxkit.keys import HOTBAR, SIDEBAR
from tmuxkit.switches import Settings
from tmuxkit.tmux import Command

REFRESH = "switchboard refresh"
PIN = "@tmuxkit-pin-sidebar"
# Set while tmuxkit has pinned the sidebars, so that turning the switch off unpins only its own.
PINNED = "@tmuxkit-last-pin-sidebar"
PIN_COMMAND = "switchboard sidebar --pin"
UNPIN_COMMAND = "switchboard sidebar --unpin"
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
        yield from unpinned()
        return
    for hook, command in SWITCHBOARD_HOOKS.items():
        yield ("set-hook", "-g", hook, f'run-shell -b "{if_installed(command)}"')
    yield ("run-shell", "-b", if_installed(REFRESH))
    if settings[PIN] == "on":
        yield ("set", "-g", PINNED, "on")
        yield ("run-shell", "-b", if_installed(PIN_COMMAND))
    else:
        yield from unpinned()


def unpinned() -> Iterable[Command]:
    """Unpins the sidebars, closing them all, only where tmuxkit pinned them."""
    ours = f'[ "$(tmux show-options -gqv {PINNED})" = on ] && tmux set-option -gu {PINNED}'
    yield ("run-shell", "-b", f"{ours} && {if_installed(UNPIN_COMMAND)}")


def hotbar(settings: Settings) -> Iterable[Command]:
    """hotbar wraps the status line as it finds it, so this goes after everything that sets it."""
    if settings[HOTBAR] == "on":
        yield ("run-shell", if_installed("hotbar init"))
