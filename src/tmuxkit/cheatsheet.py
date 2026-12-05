"""`tmuxkit keys`: the cheatsheet, printed from the key table as the switches leave it."""

from __future__ import annotations

import os

from tmuxkit import keys, switches, tmux
from tmuxkit.switches import Settings

TABLES = {
    "root": "without the prefix",
    "copy-mode-vi": "in copy mode",
    "resize": "in resize mode",
}
GROUP, TABLE, KEY, RESET = "\x1b[1;35m", "\x1b[2m", "\x1b[1;36m", "\x1b[0m"


def settings() -> Settings:
    """The switches as `init` reads them inside tmux, or their defaults outside it."""
    if os.environ.get("TMUX"):
        try:
            return switches.read()[0]
        except (tmux.TmuxError, OSError):
            pass
    return switches.resolve({})[0]


def render(settings: Settings, colour: bool = False) -> str:
    def paint(style: str, text: str) -> str:
        return f"{style}{text}{RESET}" if colour else text

    prefix = settings["@tmuxkit-prefix"]
    shown = [b for b in keys.KEYS if b.switch is None or settings[b.switch] == "on"]
    width = max(len(key) for key in (prefix, *(b.key for b in shown)))

    def row(key: str, description: str) -> str:
        return f"{paint(KEY, key.ljust(width))}  {description}"

    groups: dict[str, dict[str, list[keys.Binding]]] = {}
    for binding in shown:
        groups.setdefault(binding.group, {}).setdefault(binding.table, []).append(binding)
    lines = [row(prefix, "prefix; press twice to send it")]
    for group, tables in groups.items():
        lines += ["", paint(GROUP, group)]
        for table, bindings in tables.items():
            heading = f"after {prefix}" if table == "prefix" else TABLES.get(table, table)
            lines.append("  " + paint(TABLE, heading))
            lines += ["    " + row(b.key, b.description) for b in bindings]
    lines += ["", f"{prefix} :list-keys shows every tmux key"]
    return "\n".join(lines) + "\n"
