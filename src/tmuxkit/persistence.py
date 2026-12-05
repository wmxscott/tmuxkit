"""Persistence: tmux-resurrect saves and restores the sessions, and tmux-continuum saves them every
15 minutes and restores them when tmux starts."""

from __future__ import annotations

import re
from collections.abc import Iterable

from tmuxkit.switches import Settings
from tmuxkit.tmux import Command

PERSIST = "@tmuxkit-persist"
RESUME_AGENTS = "@tmuxkit-resume-agents"
# In load order: continuum needs resurrect's scripts.
PLUGINS = (("tmux-plugins/tmux-resurrect", "v4.0.0"), ("tmux-plugins/tmux-continuum", "v3.1.0"))
SIDEBAR_RULE = "~switchboard sidebar->switchboard sidebar"
AGENT_RULES = ("claude->claude --continue",)
# continuum saves each time tmux draws this, which it puts in front of status-right.
SAVE = re.compile(r"#\([^)]*/continuum_save\.sh\)")


def saves(status_right: str) -> int:
    """How many times continuum's save is in `status_right`: once while it autosaves."""
    return len(SAVE.findall(status_right))


def options(settings: Settings) -> list[tuple[str, str]]:
    rules = (*AGENT_RULES, SIDEBAR_RULE) if settings[RESUME_AGENTS] == "on" else (SIDEBAR_RULE,)
    return [
        ("@resurrect-dir", "~/.local/share/tmux/resurrect"),
        ("@resurrect-processes", " ".join(f'"{rule}"' for rule in rules)),
        ("@continuum-restore", "on"),
        ("@continuum-save-interval", "15"),
    ]


OWNED = [name for name, _ in options({RESUME_AGENTS: "off"})]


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
    yield from (("set", "-g", name, value) for name, value in options(settings))
    yield ("run-shell", "tmuxkit plugins")
