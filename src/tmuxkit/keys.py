"""The keys tmuxkit binds: one table that `init` binds from and the cheatsheet prints."""

from __future__ import annotations

from collections.abc import Iterable
from typing import NamedTuple

from tmuxkit.switches import Settings
from tmuxkit.tmux import Command, Raw

HERDR = "@tmuxkit-herdr-keys"
LAST_PREFIX = "@tmuxkit-last-prefix"


class Binding(NamedTuple):
    key: str
    # As `list-keys` shows it, which tmux reads back as the same binding.
    command: str
    description: str
    group: str
    switch: str | None = None
    table: str = "prefix"


VIM = "vim-style"
HABITS = "Herdr habits"
IS_VIM = '"#{m/ri:^g?(view|n?vim?)(diff)?$|^fzf$,#{pane_current_command}}"'
HERE = '-c "#{pane_current_path}"'
RELOAD = (
    'run-shell "files=#{q:config_files}; IFS=,; set -f;'
    ' for file in \\$files; do tmux source-file \\"\\$file\\"; done"'
    ' \\; display-message "Config reloaded"'
)
CLEAR = (
    'if-shell -F "#{m/r:^-?(zsh|bash|sh|fish)$,#{pane_current_command}}"'
    " { send-keys -R C-l ; run-shell -C -d 0.2 \"clear-history -t '#{pane_id}'\" }"
    " { send-keys M-k }"
)
CLOSE_PANE = (
    'if-shell -F "#{&&:#{==:#{window_panes},1},#{==:#{session_windows},1}}"'
    ' { confirm-before -p "Close the session\'s last pane? (y/n)" kill-pane } { kill-pane }'
)
# Valid as tmux words and as sh words, so the first-run popup can pass it through a shell.
POPUP = (
    '-E -h "80%" -w "80%"'
    ' "tmuxkit keys --colour | fzf --ansi --no-input --layout=reverse --bind q:abort,j:down,k:up"'
)
DIRECTIONS = (("h", "L", "left", "5"), ("j", "D", "down", "3"), ("k", "U", "up", "3"))
DIRECTIONS += (("l", "R", "right", "5"),)

KEYS: tuple[Binding, ...] = (
    Binding("c", f"new-window {HERE}", "new window in this folder", VIM),
    Binding("v", f"split-window -h {HERE}", "split side by side", VIM),
    Binding("s", f"split-window -v {HERE}", "split stacked", VIM),
    *(Binding(k, f"select-pane -{d}", f"pane {name}", VIM) for k, d, name, _ in DIRECTIONS),
    *(
        Binding(
            f"C-{k}",
            f"if-shell -F {IS_VIM} {{ send-keys C-{k} }} {{ select-pane -{d} }}",
            f"pane or Neovim split {name}",
            VIM,
            table="root",
        )
        for k, d, name, _ in DIRECTIONS
    ),
    *(
        Binding(f"C-{k}", f"select-pane -{d}", f"pane {name}", VIM, table="copy-mode-vi")
        for k, d, name, _ in DIRECTIONS
    ),
    Binding("v", "send-keys -X begin-selection", "start selecting", VIM, table="copy-mode-vi"),
    Binding(
        "C-v", "send-keys -X rectangle-toggle", "rectangle selection", VIM, table="copy-mode-vi"
    ),
    Binding("y", "send-keys -X copy-selection-and-cancel", "copy", VIM, table="copy-mode-vi"),
    Binding("g", "choose-tree -Z", "every session's windows and panes", VIM),
    Binding("R", RELOAD, "reload the config", VIM),
    Binding("?", f"display-popup {POPUP}", "these keys", VIM),
    Binding("q", "detach-client", "detach", HABITS, HERDR),
    Binding("x", CLOSE_PANE, "close the pane, asking only for the session's last", HABITS, HERDR),
    Binding("r", "switch-client -T resize", "resize mode", HABITS, HERDR),
    *(
        Binding(
            k,
            f"resize-pane -{d} {cells} \\; switch-client -T resize",
            f"resize {name}",
            HABITS,
            HERDR,
            table="resize",
        )
        for k, d, name, cells in DIRECTIONS
    ),
    Binding("Escape", "switch-client -T root", "leave resize mode", HABITS, HERDR, table="resize"),
    Binding("T", 'command-prompt -I "#W" { rename-window "%%" }', "rename window", HABITS, HERDR),
    Binding(
        "X", 'confirm-before -p "Close window #W? (y/n)" kill-window', "close window", HABITS, HERDR
    ),
    Binding(
        "D",
        'confirm-before -p "Close session #S? (y/n)" kill-session',
        "close session",
        HABITS,
        HERDR,
    ),
    Binding("Tab", "select-pane -t :.+", "next pane", HABITS, HERDR),
    Binding("BTab", "select-pane -t :.-", "previous pane", HABITS, HERDR),
    Binding("M-k", CLEAR, "clear the screen and scrollback", HABITS, HERDR, table="root"),
)

# tmux 3.8's own bindings for the habits, from `tmux -f /dev/null list-keys`. A habit not
# here has none, and is unbound when off.
FLOATING = 'new-pane -E -X 0 -Y 0 -x "75%" -y "30%" \\; move-pane -P bottom-centre \\; '
TMUX_DEFAULTS = {
    ("prefix", "q"): "display-panes",
    ("prefix", "x"): 'confirm-before -p "kill-pane #P? (y/n)" kill-pane',
    ("prefix", "r"): "refresh-client",
    ("prefix", "T"): 'command-prompt -I "#T" { select-pane -T "%%" }',
    ("prefix", "D"): "choose-client -Z",
    ("prefix", "Tab"): FLOATING + "switch-mode -kw",
    ("prefix", "BTab"): FLOATING + "switch-mode -ks",
}


def prefix(settings: Settings) -> Iterable[Command]:
    key = settings["@tmuxkit-prefix"]
    for old in dict.fromkeys(("C-b", settings.get(LAST_PREFIX, key))):
        if old != key:
            yield ("unbind-key", old)
    yield ("set", "-g", "prefix", key)
    yield ("bind-key", key, "send-prefix")
    yield ("set", "-g", LAST_PREFIX, key)


def commands(settings: Settings) -> Iterable[Command]:
    yield from prefix(settings)
    for binding in KEYS:
        command = binding.command
        if binding.switch and settings[binding.switch] != "on":
            command = TMUX_DEFAULTS.get((binding.table, binding.key))
        if command is None:
            yield ("unbind-key", "-q", "-T", binding.table, binding.key)
        else:
            yield ("bind-key", "-T", binding.table, binding.key, Raw(command))
