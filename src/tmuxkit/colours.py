"""Colours and the bar: Catppuccin Macchiato when the terminal is dark, Latte when light."""

from __future__ import annotations

from collections.abc import Iterable

from tmuxkit.switches import OWN_RECORDS, Settings
from tmuxkit.tmux import Command

SWITCH = "@tmuxkit-colours"
THEMES = {"auto": "detect", "dark": "dark", "light": "light"}

# Macchiato and Latte, as tmux's ten theme colours.
PALETTES = {
    "dark": {
        "black": "#363a4f",
        "dark-grey": "#6e738d",
        "light-grey": "#a5adcb",
        "white": "#cad3f5",
        "red": "#ed8796",
        "green": "#a6da95",
        "yellow": "#eed49f",
        "blue": "#8aadf4",
        "cyan": "#8bd5ca",
        "magenta": "#c6a0f6",
    },
    "light": {
        "black": "#ccd0da",
        "dark-grey": "#9ca0b0",
        "light-grey": "#6c6f85",
        "white": "#4c4f69",
        "red": "#d20f39",
        "green": "#40a02b",
        "yellow": "#df8e1d",
        "blue": "#1e66f5",
        "cyan": "#179299",
        "magenta": "#8839ef",
    },
}
# Catppuccin's Crust, the bar's background.
CRUST = {"dark": "#181926", "light": "#dce0e8"}

# wkt names sessions <repo>/<branch>; the repo and the branch get their own colours.
SESSION = (
    "#{?#{m:*/*,#{session_name}},"
    "#[fg=thememagenta]#[bold]#{s|/.*||:session_name}#[fg=themedarkgrey]#[nobold]/"
    "#[fg=themecyan]#{s|^[^/]*/||:session_name},"
    "#[fg=thememagenta]#[bold]#S}"
)
STATUS_LEFT = (
    " #{?client_prefix,#[fg=themeyellow],#[fg=themedarkgrey]}● "
    "#{?#{==:#{client_key_table},resize},#[fg=themeyellow]RESIZE ,}"
    f"#{{?window_zoomed_flag,#[fg=themeyellow]ZOOM ,}}{SESSION}#[default]  "
)
STATUS_RIGHT = "#{E:@attention} "
BAR = {"status-left": STATUS_LEFT, "status-right": STATUS_RIGHT}
# tmux 3.8's, from `tmux -f /dev/null show-options -g`.
TMUX_DEFAULTS = {
    "status-left": "[#{session_name}] ",
    "status-right": (
        '#{?window_bigger,[#{window_offset_x}#,#{window_offset_y}] ,}"#{=21:pane_title}"'
        " %H:%M %d-%b-%y"
    ),
}

STYLES = (
    ("status-left-length", "80"),
    ("status-right-length", "120"),
    ("window-status-format", "#[fg=themelightgrey] #I #W "),
    ("window-status-current-format", "#[fg=themeblue,reverse,bold] #I #W "),
    # tmux 3.8 underlines the current window by default.
    ("window-status-current-style", "default"),
    ("window-status-separator", ""),
    ("window-status-bell-style", "fg=themeyellow,bold"),
    ("pane-border-style", "fg=themeblack"),
    ("pane-active-border-style", "fg=themeblue"),
    ("message-style", "bg=themeblack,fg=themewhite,fill=themeblack,width=40%,align=right"),
    ("message-command-style", "bg=themeblack,fg=themewhite"),
    ("mode-style", "bg=themeblack,fg=themewhite"),
    # tmux 3.8 fills a popup with themedarkgrey until its program draws, which flashes.
    ("popup-style", "bg=default,fg=default"),
    ("popup-border-style", "fg=themeblue"),
    ("popup-border-lines", "rounded"),
    ("clock-mode-colour", "themeblue"),
)


def background(mode: str) -> str:
    if mode == "auto":
        return f"#{{?#{{==:#{{client_theme}},light}},{CRUST['light']},{CRUST['dark']}}}"
    return CRUST[mode]


def options(mode: str) -> list[tuple[str, str]]:
    return [
        ("theme", THEMES[mode]),
        *(
            (f"{palette}-theme-{name}", colour)
            for palette, values in PALETTES.items()
            for name, colour in values.items()
        ),
        ("status-style", f"bg={background(mode)},fg=themewhite"),
        *STYLES,
    ]


OWNED = [name for name, _ in options("auto")]


def record(name: str) -> str:
    return f"{OWN_RECORDS}{name}"


def ours(settings: Settings, name: str) -> bool:
    """Whether the bar format `name` is tmux's default or what tmuxkit set last time, so not
    the user's own."""
    current = settings.get(name, TMUX_DEFAULTS[name])
    return current in (TMUX_DEFAULTS[name], settings.get(record(name)))


def commands(settings: Settings) -> Iterable[Command]:
    mode = settings[SWITCH]
    if mode == "off":
        yield from (("set", "-gu", name) for name in OWNED)
    else:
        yield from (("set", "-g", name, value) for name, value in options(mode))
        yield ("set", "-goq", "@attention", "")
    for name, value in BAR.items():
        if not ours(settings, name):
            continue
        if mode == "off":
            yield ("set", "-gu", name)
            yield ("set", "-gu", record(name))
        else:
            yield ("set", "-g", name, value)
            yield ("set", "-g", record(name), value)
