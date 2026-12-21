"""Persistence: tmux-resurrect saves and restores the sessions, and tmux-continuum saves them every
15 minutes and restores them when tmux starts."""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path

from tmuxkit.keys import SIDEBAR
from tmuxkit.pieces import PIN
from tmuxkit.switches import Settings
from tmuxkit.tmux import Command

PERSIST = "@tmuxkit-persist"
RESUME_AGENTS = "@tmuxkit-resume-agents"
# In load order: continuum needs resurrect's scripts.
PLUGINS = (("tmux-plugins/tmux-resurrect", "v4.0.0"), ("tmux-plugins/tmux-continuum", "v3.1.0"))
# A sidebar runs as `switchboard sidebar` until it has drawn, then as the fzf it becomes, whose
# start binding runs `switchboard __listen`.
SIDEBAR_RULES = (
    "~switchboard sidebar->switchboard sidebar",
    "~switchboard __listen->switchboard sidebar",
)
AGENT_RULES = ("claude->claude --continue",)
# continuum saves each time tmux draws this, which it puts in front of status-right.
SAVE = re.compile(r"#\([^)]*/continuum_save\.sh\)")
# continuum sets it on its first load, so its first autosave waits a full interval.
LAST_SAVE = "@continuum-save-last-timestamp"


def saves(status_right: str) -> int:
    """How many times continuum's save is in `status_right`: once while it autosaves."""
    return len(SAVE.findall(status_right))


def main_server(socket: str | Path) -> bool:
    """Whether `socket` is tmux's default one, where the user's own server runs; scratch and test
    servers run on `tmux -L <name>`."""
    return Path(socket).name == "default"


def guard(settings: Settings, status_right: str, continuum: Path, socket: str) -> str | None:
    """`status_right` with continuum's save in front, as continuum puts it, when continuum skipped
    it on the main server; None when it stays as it is.

    continuum skips it whenever another `tmux` process runs as it loads, which a passing tmux
    command is enough for. On the main server that would stop autosave until the next reload."""
    if settings[PERSIST] != "on" or not main_server(socket) or saves(status_right):
        return None
    return f"#({continuum}/scripts/continuum_save.sh){status_right}"


# A restore brings back the saved sidebars, so pinning waits until it's done, and until they've
# started; `--pin` leaves an `off` it finds alone.
PINNED_RESTORE = (
    ("@resurrect-hook-pre-restore-all", "tmux set -g @switchboard-pinned off"),
    (
        "@resurrect-hook-post-restore-all",
        'tmux set -g @switchboard-pinned on \\; run-shell -b -d 2 "switchboard sidebar --pin"',
    ),
)


def options(settings: Settings) -> list[tuple[str, str]]:
    rules = (*AGENT_RULES, *SIDEBAR_RULES) if settings[RESUME_AGENTS] == "on" else SIDEBAR_RULES
    pinned = settings.get(SIDEBAR) == "on" and settings.get(PIN) == "on"
    return [
        ("@resurrect-dir", "~/.local/share/tmux/resurrect"),
        ("@resurrect-processes", " ".join(f'"{rule}"' for rule in rules)),
        ("@continuum-restore", "on"),
        ("@continuum-save-interval", "15"),
        *(PINNED_RESTORE if pinned else ()),
    ]


OWNED = [name for name, _ in options({RESUME_AGENTS: "off", SIDEBAR: "on", PIN: "on"})]


# resurrect's save and restore; tmux binds neither.
KEYS = ("C-s", "C-r")


def unbind_if_resurrects(key: str) -> Command:
    """Unbinds `key` only while it runs one of resurrect's scripts, so a user's own stays."""
    unbind = f"tmux unbind-key -T prefix {key}"
    return (
        "run-shell",
        f"tmux list-keys -T prefix {key} 2>/dev/null | grep -q resurrect && {unbind}; exit 0",
    )


def commands(settings: Settings) -> Iterable[Command]:
    if settings[PERSIST] != "on":
        yield from (("set", "-gu", name) for name in OWNED)
        yield from (unbind_if_resurrects(key) for key in KEYS)
        return
    chosen = options(settings)
    yield from (("set", "-g", name, value) for name, value in chosen)
    yield from (("set", "-gu", name) for name in OWNED if name not in dict(chosen))
    yield ("run-shell", "tmuxkit plugins")
