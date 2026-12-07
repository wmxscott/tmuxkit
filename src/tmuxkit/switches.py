"""The switches: tmux user options, set above the load line, that choose what tmuxkit loads."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass

from tmuxkit import tmux

ANY_KEY = None
PREFIX = "@tmuxkit-"
OWN_RECORDS = "@tmuxkit-last-"
# Read with the switches, so the bar's guard can tell tmuxkit's formats from the user's.
CURRENT = ("status-left", "status-right")

# Every switch's value, tmuxkit's own @tmuxkit-last-* records of what it set last time, and the
# CURRENT options' values.
Settings = dict[str, str]


@dataclass(frozen=True)
class Switch:
    name: str
    values: tuple[str, ...] | None
    default: str
    # What it does, on its line of the starter file.
    description: str

    def allows(self, value: str) -> bool:
        return is_key(value) if self.values is ANY_KEY else value in self.values

    def expected(self) -> str:
        if self.values is ANY_KEY:
            return "a tmux key"
        *rest, last = self.values
        return f"{', '.join(rest)} or {last}"


ON_OFF = ("on", "off")
SWITCHES = (
    Switch(
        "@tmuxkit-prefix",
        ANY_KEY,
        "C-a",
        "The prefix key; C-b is unbound, and a second press of the prefix sends it",
    ),
    Switch(
        "@tmuxkit-herdr-keys",
        ON_OFF,
        "on",
        "Herdr's keys: q x r T X D Tab BTab, and M-k with no prefix",
    ),
    Switch(
        "@tmuxkit-colours",
        ("auto", "dark", "light", "off"),
        "auto",
        "Colours and bar: auto follows the terminal, off keeps yours",
    ),
    Switch(
        "@tmuxkit-sidebar",
        ON_OFF,
        "on",
        "switchboard's sidebar on prefix b, its picker on prefix w, and its hooks",
    ),
    Switch(
        "@tmuxkit-pin-sidebar",
        ON_OFF,
        "off",
        "A switchboard sidebar in every window; prefix b hides it in one",
    ),
    Switch("@tmuxkit-hotbar", ON_OFF, "on", "hotbar's toolbar, on prefix t"),
    Switch("@tmuxkit-wkt", ON_OFF, "on", "wkt's worktree sessions, on prefix W"),
    Switch(
        "@tmuxkit-persist",
        ON_OFF,
        "on",
        "Save and restore sessions with tmux-resurrect and tmux-continuum",
    ),
    Switch(
        "@tmuxkit-resume-agents",
        ON_OFF,
        "off",
        "Restart Claude Code with --continue when sessions are restored",
    ),
)
BY_NAME = {switch.name: switch for switch in SWITCHES}
# Old name to new. An old name works until the next major version, and doctor names the new one.
RENAMED: dict[str, str] = {}


def read() -> tuple[Settings, list[str]]:
    """Every switch's value and the CURRENT options, from one `show-options -g`, and the
    problems found."""
    return resolve(parse(tmux.run("show-options", "-g")))


def resolve(options: Mapping[str, str]) -> tuple[Settings, list[str]]:
    settings = {switch.name: switch.default for switch in SWITCHES}
    problems = []
    for name, value in options.items():
        switch = BY_NAME.get(RENAMED.get(name, name))
        if switch is None:
            if name.startswith(OWN_RECORDS) or name in CURRENT:
                settings[name] = value
            else:
                problems.append(f"{name} is not a switch")
        elif switch.allows(value):
            settings[switch.name] = value
        else:
            problems.append(f'{name} "{value}" is not {switch.expected()}; using {switch.default}')
    return settings, problems


def parse(shown: str) -> dict[str, str]:
    """The @tmuxkit-* and CURRENT options in `show-options` output, with tmux's quoting
    undone."""
    options = {}
    for entry in shown.splitlines():
        name, _, word = entry.partition(" ")
        if name.startswith(PREFIX) or name in CURRENT:
            options[name] = decode(word)
    return options


_ESCAPE = re.compile(r"\\([0-7]{3}|.)", re.DOTALL)
_CONTROLS = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "a": "\a", "v": "\v", "f": "\f", "s": " "}


def decode(word: str) -> str:
    """A value as `show-options` printed it: bare, or in single or double quotes, with C-style
    backslash escapes and octal bytes."""
    if len(word) >= 2 and word[0] == word[-1] and word[0] in "'\"":
        word = word[1:-1]
    raw = bytearray()
    end = 0
    for found in _ESCAPE.finditer(word):
        raw += word[end : found.start()].encode()
        escaped = found[1]
        if len(escaped) == 3:
            raw.append(int(escaped, 8))
        else:
            raw += _CONTROLS.get(escaped, escaped).encode()
        end = found.end()
    raw += word[end:].encode()
    return raw.decode(errors="replace")


_NAMES = """
F1 F2 F3 F4 F5 F6 F7 F8 F9 F10 F11 F12 IC Insert DC Delete Home End NPage PageDown PgDn
PPage PageUp PgUp BTab Space BSpace Tab Enter Escape Up Down Left Right
KP/ KP* KP- KP7 KP8 KP9 KP+ KP4 KP5 KP6 KP1 KP2 KP3 KPEnter KP0 KP.
[NUL] [SOH] [STX] [ETX] [EOT] [ENQ] [ASC] [BEL] [BS] [LF] [VT] [FF] [SO] [SI] [DLE] [DC1]
[DC2] [DC3] [DC4] [NAK] [SYN] [ETB] [CAN] [EM] [SUB] [FS] [GS] [RS] [US]
"""
KEY_NAMES = frozenset(name.lower() for name in _NAMES.split())
_BUTTON = r"(1|2|3|6|7|8|9|10|11)"
_MOUSE = re.compile(
    rf"(mouse(down|up|drag|dragend){_BUTTON}|wheel(up|down)|(second|double|triple)click{_BUTTON})"
    r"(pane|status|statusleft|statusright|statusdefault|scrollbar(up|slider|down)|empty|border"
    r"|control[0-9])",
    re.IGNORECASE,
)
_MODIFIERS = re.compile(r"([CcMmSs]-)*")


def is_key(text: str) -> bool:
    """Whether tmux takes `text` as a key, as key_string_lookup_string in tmux 3.8 does."""
    if text.lower() in ("none", "any"):
        return True
    if text.startswith("0x"):
        if not re.fullmatch(r"0x[0-9a-fA-F]+", text):
            return False
        code = int(text, 16)
        return code < 0x110000 and not 0xD800 <= code < 0xE000
    if len(text) == 2 and text[0] == "^":
        return True
    if len(text) > 2 and text[0] == "^":
        text = text[1:]
    if len(text) > 1:
        text = text[_MODIFIERS.match(text[:-1]).end() :]
    if len(text) == 1:
        return ord(text) >= 32
    return (
        text.lower() in KEY_NAMES
        or bool(_MOUSE.fullmatch(text))
        or bool((user := re.fullmatch(r"User(\d+)", text)) and int(user[1]) <= 1000)
    )
