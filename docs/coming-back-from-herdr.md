# Coming back from Herdr

[Herdr](https://herdr.dev) is a terminal workspace app for coding agents. tmuxkit gives tmux most of what Herdr does, through three small tools: [switchboard](https://github.com/wmxscott/switchboard), [wkt](https://github.com/wmxscott/wkt) and [hotbar](https://github.com/wmxscott/hotbar). This page puts Herdr's keys and features beside tmuxkit's, and lists what has no counterpart.

It follows Herdr 0.9.5's defaults (`herdr --default-config`). If you changed Herdr's keys, look for the action's name in the tables.

## The words

| Herdr | tmux and tmuxkit |
|---|---|
| the Herdr server | the tmux server |
| session (`herdr --session <name>`) | another tmux server (`tmux -L <name>`), though only your main server autosaves while it runs |
| workspace | session. With wkt, each worktree is its own session, named `<repo>/<branch>` |
| tab | window |
| pane | pane |
| sidebar | switchboard's sidebar, `prefix b` |
| prefix mode | the prefix |

## Before you start

- **The prefix.** Herdr's default is `ctrl+b`, and tmuxkit's is `C-a` (Ctrl+a). Set `@tmuxkit-prefix C-b` above the load line to keep Herdr's.
- **The Herdr habits.** tmuxkit's `q`, `x`, `r`, `T`, `X`, `D`, `Tab`, `BTab` and `M-k` work as in Herdr. They are on by default, under `@tmuxkit-herdr-keys`. Turn them off for tmux's own keys.
- **The keys popup.** `prefix ?` shows tmuxkit's keys, as Herdr's `prefix+?` shows Herdr's.

## Keys

"prefix" means press the prefix first. Keys are written as tmux names them: `C-h` is Ctrl+h, `M-k` is Alt+k, and `BTab` is Shift+Tab.

### Panes

| Herdr action | Herdr | tmuxkit |
|---|---|---|
| `split_vertical` | `prefix+v` | `prefix v`, side by side, in the pane's folder |
| `split_horizontal` | `prefix+minus` | `prefix s`, stacked, in the pane's folder |
| `focus_pane_left` / `down` / `up` / `right` | `prefix+h` / `j` / `k` / `l` | `prefix h` / `j` / `k` / `l`, and `C-h` / `C-j` / `C-k` / `C-l` with no prefix, which also move between Neovim splits |
| `cycle_pane_next` / `previous` | `prefix+tab` / `prefix+shift+tab` | `prefix Tab` / `prefix BTab` (Herdr habit) |
| `last_pane` | unset | `prefix ;` (tmux's own) |
| `close_pane` | `prefix+x` | `prefix x` (Herdr habit): asks only for the session's last pane |
| `zoom` | `prefix+z` | `prefix z` (tmux's own) |
| `resize_mode` | `prefix+r` | `prefix r` (Herdr habit), then `h` `j` `k` `l`, and Escape to leave |
| `resize_pane_*` | unset | `prefix C-Left` and the other arrows, or `M-` for bigger steps (tmux's own) |
| `rename_pane` | `prefix+shift+p` | none with the habits on. Off, `prefix T` names the pane |
| `edit_scrollback` | `prefix+e` | `prefix e` |
| `clear_pane` | unset | `M-k`, no prefix (Herdr habit) |

### Tabs and windows

| Herdr action | Herdr | tmuxkit |
|---|---|---|
| `new_tab` | `prefix+c` | `prefix c`, in the pane's folder |
| `rename_tab` | `prefix+shift+t` | `prefix T` (Herdr habit), or `prefix ,` |
| `previous_tab` / `next_tab` | `prefix+p` / `prefix+n` | `prefix p` / `prefix n` (tmux's own) |
| `switch_tab` | `prefix+1..9` | `prefix 1`..`9` (tmux's own; windows count from 1) |
| `close_tab` | `prefix+shift+x` | `prefix X` (Herdr habit), or `prefix &` |
| `move_tab_previous` / `next` | unset | none. Use `prefix <`, tmux's window menu, which can swap left and right |

### Workspaces and sessions

| Herdr action | Herdr | tmuxkit |
|---|---|---|
| `workspace_picker` | `prefix+w` | `prefix w`, switchboard's picker: sessions by repo, with each agent's state |
| `goto` | `prefix+g` | `prefix g`, tmux's tree of every session, window and pane |
| `toggle_sidebar` | `prefix+b` | `prefix b`, switchboard's sidebar |
| `new_workspace` | `prefix+shift+n` | none. Use `prefix :new-session`, or `prefix W` for a worktree |
| `new_worktree` | `prefix+shift+g` | `prefix W`, wkt's picker, or `wkt new -b <branch> --tmux` in a shell |
| `open_worktree` | unset | `prefix W` |
| `remove_worktree` | unset | `wkt rm` in a shell; `wkt rm --merged` removes every merged one |
| `rename_workspace` | `prefix+shift+w` | `prefix $` renames the session. `wkt rename` renames a worktree, its branch and its session together |
| `close_workspace` | `prefix+shift+d` | `prefix D` (Herdr habit) |
| `previous_workspace` / `next_workspace` | unset | `prefix (` / `prefix )` (tmux's own) |
| `switch_workspace` | unset | none. Use `prefix w` |
| `detach` | `prefix+q` | `prefix q` (Herdr habit), or `prefix d` |

### Agents and the rest

| Herdr action | Herdr | tmuxkit |
|---|---|---|
| `help` | `prefix+?` | `prefix ?` |
| `reload_config` | `prefix+shift+r` | `prefix R` |
| `settings` | `prefix+s` | none. Edit `tmux.conf`, then `prefix R`. `prefix s` splits in tmuxkit |
| `open_notification_target` | `prefix+o` | none. switchboard's sidebar shows a card for each agent that needs you or is done, and Enter on it goes to that agent's pane |
| `previous_agent` / `next_agent` / `focus_agent` | unset | none. Pick an agent's row in `prefix w` or the sidebar |
| navigate mode | arrows, `h` `j` `k` `l` | none. switchboard's picker and sidebar move with `j` and `k` |
| custom commands (`[[keys.command]]`) | your keys | hotbar: `prefix t`, then a letter opens a tool in a popup. Or plain tmux below the load line: `bind-key <key> display-popup -E <command>` |
| `remote_image_paste` | `ctrl+v`, remote only | none |

## Features

| Herdr | tmuxkit |
|---|---|
| A server that keeps running when you close the terminal | tmux does this itself. `tmux attach` comes back |
| Workspaces restored after a server restart | tmux-resurrect and tmux-continuum (`@tmuxkit-persist`, on by default). continuum saves every 15 minutes and restores when tmux starts |
| Agents resumed after a restart (on by default) | `@tmuxkit-resume-agents`, off by default. Claude Code only, with `claude --continue` |
| Agents found on their own, for many agents | switchboard, through each agent's hooks: Claude Code, Codex and Pi. switchboard's README shows how to add another |
| Agent states in the sidebar, sorted by what needs you | switchboard's sidebar and picker, plus a status-bar segment naming other sessions that need you |
| Toasts and sounds when an agent changes state | switchboard's alert: a tmux message and a short sound (macOS only). `SWITCHBOARD_SOUND` sets or turns off the sound |
| Built-in git worktrees | wkt: `wkt new`, `wkt rename`, `wkt rm`, and a `.bare` layout. `prefix W` opens its picker |
| Branch and git status in the sidebar | switchboard's picker and sidebar show each worktree's branch and git status |
| Themes, following light and dark mode | `@tmuxkit-colours auto`: Catppuccin Latte when light, Macchiato when dark |
| Popups for commands | hotbar's tools, and tmux's `display-popup` |
| Floating panes | tmux 3.8's own (`prefix *`), though tmuxkit takes `Tab`, `BTab` and `g` from them. See the README's [known limits](../README.md#known-limits) |
| Entries at the right of the tab bar | your own `status-right`, set above the load line |
| The terminal's title | tmux's `set-titles` and `set-titles-string`, below the load line |
| Mouse: clicks, scrolling, selection | tmux's own mouse, which tmuxkit turns on |
| Pane scrollbars | tmux's `pane-scrollbars` option, below the load line |
| A socket API and CLI (`herdr pane`, `herdr workspace`, ...) | tmux's own commands, such as `tmux send-keys` and `tmux list-panes -F` |
| `herdr update` | `brew upgrade` |
| Onboarding on first start | `tmuxkit setup`, and the keys popup on the first load |

## No counterpart

These have nothing like them in tmuxkit:

- **Remote attach and saved machines** (`herdr --remote`, `herdr machine`). Run tmux on the other machine over SSH instead.
- **The settings screen.** tmuxkit's settings are the switches in `tmux.conf`.
- **Navigate mode.**
- **Keys for the next, previous or numbered agent,** and a key for the latest notification. switchboard's picker and sidebar cover the same ground with `j`, `k` and Enter.
- **Desktop and system notifications,** and where toasts appear. switchboard's alert is a tmux message and a sound.
- **Sound per agent.** switchboard has one sound for all agents.
- **Agents found without hooks.** switchboard learns an agent's state only from the agent's hook.
- **Resuming agents other than Claude Code.** Codex and Pi come once each is checked.
- **Themes other than Catppuccin.** Use `@tmuxkit-colours off` and style tmux yourself.
- **Herdr plugins.** tmux has its own plugins, loaded below the load line. tmuxkit itself loads only tmux-resurrect and tmux-continuum.
- **The agent skill file** (`herdr --skill`).
- **Agent names on pane borders.**
- **The mobile layout** for narrow terminals.
- **Pane screen history across restarts** (Herdr's `pane_history`). tmux-resurrect has an option for it, `@resurrect-capture-pane-contents`, which tmuxkit doesn't set.
- **Kitty graphics in panes,** and Herdr's input-method options.
- **A key to rename a pane** while the Herdr habits are on.
