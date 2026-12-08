"""The keys tmuxkit binds: one table that `init` binds from and the cheatsheet prints."""

from __future__ import annotations

from collections.abc import Iterable
from typing import NamedTuple

from tmuxkit.switches import Settings
from tmuxkit.tmux import Command, Raw

HERDR = "@tmuxkit-herdr-keys"
SIDEBAR = "@tmuxkit-sidebar"
HOTBAR = "@tmuxkit-hotbar"
WKT = "@tmuxkit-wkt"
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
PIECES = "the pieces"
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
    '-E -T " Keys " -h "80%" -w "80%" "tmuxkit keys --colour | fzf --ansi --no-input'
    ' --layout=reverse --border=none --bind q:abort,j:down,k:up"'
)
DIRECTIONS = (("h", "L", "left", "5"), ("j", "D", "down", "3"), ("k", "U", "up", "3"))
DIRECTIONS += (("l", "R", "right", "5"),)
# The sidebar's pane runs in ~, so from it the popups open in the session's folder.
FOLDER = "#{?#{m:*switchboard sidebar*,#{pane_start_command}},#{session_path},#{pane_current_path}}"


def popup(title: str) -> str:
    return f'display-popup -E -T " {title} " -d "{FOLDER}"'


PICKER = (
    'if-shell "command -v switchboard"'
    f' {{ {popup("Workspaces")} -h "80%" -w "90%" switchboard }} {{ choose-tree -Zs }}'
)
SIDEBAR_TOGGLE = (
    'if-shell "command -v switchboard" { run-shell "switchboard sidebar --toggle #{pane_id}" }'
)
WORKTREES = f'if-shell "command -v wkt" {{ {popup("Worktrees")} -h "75%" -w "80%" "wkt --tmux" }}'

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
    Binding("w", PICKER, "sessions by repo, with each agent's state", PIECES, SIDEBAR),
    Binding("b", SIDEBAR_TOGGLE, "the sessions in a sidebar; again to close it", PIECES, SIDEBAR),
    # tmux has no hook after `next-layout`, and switchboard's keeps the sidebars through this.
    Binding(
        "Space",
        "select-layout -n",
        "the next layout, the sidebar kept on the left",
        PIECES,
        SIDEBAR,
    ),
    Binding("W", WORKTREES, "this repo's worktrees", PIECES, WKT),
    Binding("t", "switch-client -T hotbar", "the toolbar", PIECES, HOTBAR),
    Binding(
        "e",
        'run-shell -b "tmuxkit scrollback #{pane_id} #{client_name}"',
        "this pane's scrollback in $EDITOR",
        PIECES,
    ),
)
# hotbar binds its key itself, from its own config, so a bad config there leaves the last good
# toolbar on it. tmuxkit only gives the key back to tmux when the piece is off.
BOUND_BY_PIECE = {("prefix", "t")}

# tmux 3.8's own bindings for the switched keys, from `tmux -f /dev/null list-keys`. A key not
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
    ("prefix", "w"): "choose-tree -Zw",
    ("prefix", "t"): "clock-mode",
    ("prefix", "Space"): "next-layout",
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
        elif (binding.table, binding.key) in BOUND_BY_PIECE:
            continue
        if command is None:
            yield ("unbind-key", "-q", "-T", binding.table, binding.key)
        else:
            yield ("bind-key", "-T", binding.table, binding.key, Raw(command))
