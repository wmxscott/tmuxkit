# tmuxkit

[![CI](https://github.com/wmxscott/tmuxkit/actions/workflows/ci.yml/badge.svg)](https://github.com/wmxscott/tmuxkit/actions/workflows/ci.yml)

[![A demo: Claude Code, Codex and Pi run in tmux sessions, and the sidebar and status bar show which one needs you](docs/demo.gif)](docs/demo.mp4)

An opinionated tmux setup for git worktrees and coding agents. It's almost like LazyVim for tmux: strong defaults, everything overridable from one small file, and updates through the package manager.

One install brings tmux, fzf and three small tools: [switchboard](https://github.com/wmxscott/switchboard) (a session picker and sidebar that show each agent's state), [wkt](https://github.com/wmxscott/wkt) (one git worktree per tmux session) and [hotbar](https://github.com/wmxscott/hotbar) (a toolbar in the status bar). tmuxkit wires them into tmux with vim-style keys, a few Herdr habits, a Catppuccin bar, and sessions that come back after a restart.

The principle, in its author's words:

> My distro respects tmux and what it does, it's not about the hype, it's about how we bring a worktree and multi-agent workflow natively into tmux and tmux-ways-of-working.

So tmuxkit never creates, rearranges or closes your windows and panes, unless you turn on `@tmuxkit-pin-sidebar`. It never starts an agent unless you turn on `@tmuxkit-resume-agents`. Several agents in one worktree are normal. Your config stays plain tmux.

Used Herdr before? See [Coming back from Herdr](docs/coming-back-from-herdr.md).

## Requirements

- **tmux 3.8** or later.
- **fzf 0.59** or later.
- **Python 3.11** or later.
- **A [Nerd Font](https://www.nerdfonts.com)** in your terminal, for the icons in the bar, the sidebar and the toolbar.
- macOS or Linux. CI tests both.

Homebrew installs all but the font.

## Install

```sh
brew install wmxscott/tap/tmuxkit
tmuxkit setup
```

`brew install` brings tmux, fzf, switchboard, wkt and hotbar with it.

`tmuxkit setup` writes your starter file, `~/.config/tmux/tmux.conf` (it follows `$XDG_CONFIG_HOME`):

- A `tmux.conf` already there is moved to `tmux.conf.<date>-<time>.bak` first, and `setup` says so. Copy what you want to keep from it below the load line.
- A `tmux.conf` that already loads tmuxkit is left alone.
- tmux 3.8 loads `~/.tmux.conf` too, before the XDG file. `setup` warns when you have one.

Then start tmux. In a tmux that's already running, load the file once with `tmux source-file ~/.config/tmux/tmux.conf`. After that, `prefix R` reloads it. The first load shows the keys in a popup, once.

Run `tmuxkit doctor` to check it all.

## The starter file

The file is yours. `setup` writes it once, and nothing rewrites it after that. It looks like this, with a comment above each switch:

```tmux
# tmuxkit's switches, each at its default. Uncomment a line to change it.
# set -g @tmuxkit-prefix C-a
# set -g @tmuxkit-herdr-keys on
# set -g @tmuxkit-colours auto
# set -g @tmuxkit-sidebar on
# set -g @tmuxkit-pin-sidebar off
# set -g @tmuxkit-hotbar on
# set -g @tmuxkit-wkt on
# set -g @tmuxkit-persist on
# set -g @tmuxkit-resume-agents off

# Your own status-left, status-right or status-format go here, above the load line,
# and tmuxkit keeps them. Below it, they'd drop continuum's autosave and the toolbar.

run-shell "tmuxkit init"

# Plain tmux overrides go below: a later line wins.
```

`run-shell "tmuxkit init"` is the load line. Each time it runs, `init` reads the switches, writes tmuxkit's whole config to `~/.local/state/tmuxkit/tmuxkit.conf` (it follows `$XDG_STATE_HOME`), and sources it. Read that file to see exactly what tmuxkit set.

## Switches

Switches are tmux options named `@tmuxkit-*`. Set them above the load line.

| Switch | Values | Default | Off means |
|---|---|---|---|
| `@tmuxkit-prefix` | a tmux key | `C-a` | Always on. `C-b` is unbound, and pressing the prefix twice sends it. |
| `@tmuxkit-herdr-keys` | `on` / `off` | `on` | Those keys do what tmux 3.8 does (see [Herdr habits](#herdr-habits)). |
| `@tmuxkit-colours` | `auto` / `dark` / `light` / `off` | `auto` | No theme, bar formats or styles: yours, or tmux's. |
| `@tmuxkit-sidebar` | `on` / `off` | `on` | No switchboard keys or hooks. `w` is tmux's window tree again, and `b` is unbound. |
| `@tmuxkit-pin-sidebar` | `on` / `off` | `off` | A sidebar only where `prefix b` opens one. On, every window has a switchboard sidebar, new ones included, and `prefix b` hides it in one window. Needs `@tmuxkit-sidebar on`. |
| `@tmuxkit-hotbar` | `on` / `off` | `on` | No toolbar. `t` is tmux's clock again. |
| `@tmuxkit-wkt` | `on` / `off` | `on` | `W` is unbound. |
| `@tmuxkit-persist` | `on` / `off` | `on` | No tmux-resurrect or tmux-continuum, and no autosave. |
| `@tmuxkit-resume-agents` | `on` / `off` | `off` | Nothing is restarted. On, a restored Claude Code pane runs `claude --continue`. |

- `@tmuxkit-colours auto` follows the terminal's light or dark mode: Catppuccin Latte when light, Macchiato when dark.
- An unknown `@tmuxkit-*` option, or a bad value, shows one tmux message naming it. That switch takes its default, and the rest loads.
- Switching something off gives tmux's own behaviour back, after `prefix R`.

## Overrides

There's one rule: **the bar's formats go above the load line; everything else goes below it.**

- **Below the load line,** any plain tmux line wins over tmuxkit, because a later line wins. Change an option, or bind or unbind a key:

  ```tmux
  run-shell "tmuxkit init"

  set -g window-status-current-style default
  unbind-key X
  ```

- **Above the load line** go the switches, and your own `status-left`, `status-right` or `status-format`. tmuxkit sets `status-left` and `status-right` only when they are tmux's defaults or what tmuxkit set last time, so yours survive. Then tmux-continuum adds its autosave to `status-right`, and hotbar wraps `status-format[0]` for its toolbar.
- Set those formats below the load line instead, and they replace what continuum and hotbar added: autosave stops, and `prefix t` shows no toolbar. `tmuxkit doctor` warns about both.

## Keys

The prefix is `C-a` (Ctrl+a). Pressing it twice sends it to the program in the pane. `prefix ?` shows these keys in a popup, and `prefix :list-keys` shows every tmux key.

Keys are written as tmux names them: `C-h` is Ctrl+h, `M-k` is Alt+k, and `BTab` is Shift+Tab. "prefix" means press the prefix first; "no prefix" means press the key on its own.

### Vim-style

Always on.

| Key | Where | Does |
|---|---|---|
| `c` | prefix | new window in the pane's folder |
| `v` | prefix | split side by side, in the pane's folder |
| `s` | prefix | split stacked, in the pane's folder |
| `h` `j` `k` `l` | prefix | move to the pane left, down, up or right |
| `C-h` `C-j` `C-k` `C-l` | no prefix | move to the pane, or the Neovim split, left, down, up or right |
| `C-h` `C-j` `C-k` `C-l` | copy mode | move to the pane left, down, up or right |
| `v` | copy mode | start selecting |
| `C-v` | copy mode | rectangle selection |
| `y` | copy mode | copy |
| `g` | prefix | every session's windows and panes |
| `R` | prefix | reload the config |
| `?` | prefix | these keys |

Copy mode uses vi keys, and the mouse is on. `s`, `l`, `g` and `?` replace tmux's own keys: tmux's session list is on `w` and `g`, and its key list is `prefix :list-keys`.

### Herdr habits

On with `@tmuxkit-herdr-keys` (the default). Off, each key does what tmux 3.8 does, in the last column.

| Key | Where | Does | tmux's own |
|---|---|---|---|
| `q` | prefix | detach (`d` detaches too) | show pane numbers |
| `x` | prefix | close the pane, asking only for the session's last pane | close the pane, always asking |
| `r` | prefix | resize mode | redraw |
| `h` `j` `k` `l` | resize mode | resize left, down, up or right; press again to repeat | — |
| `Escape` | resize mode | leave resize mode | — |
| `T` | prefix | rename the window | name the pane |
| `X` | prefix | close the window, asking first | nothing |
| `D` | prefix | close the session, asking first | choose a client |
| `Tab` | prefix | next pane | new floating pane |
| `BTab` | prefix | previous pane | new floating pane |
| `M-k` | no prefix | clear the screen and the scrollback | nothing |

With the habits off, tmux's own keys still do these jobs: `,` renames a window, `&` closes it, and `o` goes to the next pane.

### The pieces

Each piece's keys are on its switch.

| Key | Where | Does | Switch |
|---|---|---|---|
| `w` | prefix | switchboard's picker: sessions by repo, with each agent's state | `@tmuxkit-sidebar` |
| `b` | prefix | switchboard's sidebar; again to close it | `@tmuxkit-sidebar` |
| `Space` | prefix | the next layout, the sidebar kept on the left | `@tmuxkit-sidebar` |
| `W` | prefix | wkt's picker: this repo's worktrees | `@tmuxkit-wkt` |
| `t` | prefix | hotbar's toolbar; then a letter opens a tool | `@tmuxkit-hotbar` |
| `e` | prefix | this pane's scrollback in `$EDITOR`, in a popup | — |

tmux-resurrect adds two keys of its own while `@tmuxkit-persist` is on: `prefix C-s` saves now, and `prefix C-r` restores the last save.

## The pieces

tmuxkit calls each piece by name on `PATH`, never by a file path, so `brew upgrade` can't strand a running sidebar.

- **[switchboard](https://github.com/wmxscott/switchboard)** groups sessions by git repo, and shows which agents (Claude Code, Codex, Pi) are working, are done, or need you. `prefix w` opens its picker, and `prefix b` a sidebar that stays open. tmuxkit adds its hooks for session and window changes, and for the terminal's light and dark mode. Each agent needs switchboard's hook: see switchboard's README. `tmuxkit doctor` checks that each agent has it once.
- **[wkt](https://github.com/wmxscott/wkt)** gives each branch its own git worktree, opened as its own tmux session. `prefix W` opens its picker. In a shell, `wkt new -b <branch> --tmux` makes one, and `wkt rm` removes it.
- **[hotbar](https://github.com/wmxscott/hotbar)** turns the status bar into a toolbar on `prefix t`, and a letter opens that tool in a popup. tmuxkit never writes hotbar's config. Copy [`examples/hotbar.toml`](examples/hotbar.toml) to `~/.config/hotbar/config.toml` and change it to your tools.

A piece that isn't installed is skipped without an error, and `tmuxkit doctor` reports it.

## Sessions that survive a restart

With `@tmuxkit-persist on`, tmuxkit installs and loads two tmux plugins, pinned to tags: tmux-resurrect `v4.0.0` and tmux-continuum `v3.1.0`.

- continuum saves every 15 minutes, to `~/.local/share/tmux/resurrect`, and restores the last save when tmux starts.
- `tmuxkit plugins` clones them into `$TMUX_PLUGIN_DIR`, else `~/.local/share/tmux/plugins` (it follows `$XDG_DATA_HOME`). `init` runs it for you.
- A restored switchboard sidebar starts again.
- With `@tmuxkit-pin-sidebar on`, a restore holds pinning off while it brings the saved sidebars back, then pins again, so no restored window gets a second sidebar.
- With `@tmuxkit-resume-agents on`, a restored Claude Code pane runs `claude --continue`. Codex and Pi aren't covered yet.
- continuum leaves its autosave off when it sees another tmux process as it loads. On your main tmux server, the one on the default socket, tmuxkit puts it back, so a second server or a passing `tmux` command doesn't turn it off. A server started with `tmux -L <name>` keeps continuum's own rule, and `tmuxkit doctor` names any other server it finds.

## Commands

| Command | Does |
|---|---|
| `tmuxkit setup` | Writes the starter file, once. See [Install](#install). |
| `tmuxkit init` | Loads tmuxkit. Only the load line runs it, inside tmux. |
| `tmuxkit keys` | Prints tmuxkit's keys, as `prefix ?` shows them. Inside tmux it follows your switches; outside, it shows the defaults. `--colour` colours it even when the output isn't a terminal. |
| `tmuxkit doctor` | Checks the setup, and prints one command to fix each problem. It changes nothing, and exits 1 if anything is wrong. |
| `tmuxkit selftest` | Loads tmuxkit on a throwaway tmux server, checks it against tmuxkit's own data, then runs the pieces' commands there. It exits 1 on any failure, and skips on tmux older than 3.8. |
| `tmuxkit plugins` | Clones tmux-resurrect and tmux-continuum at their pinned tags where they're missing, then loads them. `init` runs it. |
| `tmuxkit scrollback <pane> <client>` | Shows a pane's scrollback in `$EDITOR`. `prefix e` runs it. |

`tmuxkit doctor` checks:

- tmux 3.8 or later, and fzf 0.59 or later;
- switchboard, hotbar and wkt on `PATH`, at least at the versions tmuxkit was tested with (a piece switched off is skipped);
- that the starter file exists and loads tmuxkit, and whether a `~/.tmux.conf` loads too;
- with tmux running: that every `@tmuxkit-*` option is a switch with a good value, that hotbar's toolbar is in `status-format[0]`, and that continuum's save is in `status-right` once;
- other tmux servers, which stop continuum's autosave on a server started with `tmux -L`;
- switchboard's hooks for Claude Code, Codex and Pi, each present once.

`tmuxkit selftest` never touches your own tmux server. It starts one of its own with `tmux -L` and an empty config, with its own home folder, and kills it when done. Each piece's CI runs it too.

## Upgrades

`brew upgrade` must never break your setup. tmuxkit promises:

- **Your file is yours.** Nothing rewrites your `tmux.conf` after `setup`.
- **Switch names and meanings stay.** A renamed switch keeps its old name working until the next major version, and `tmuxkit doctor` names the new one. Removing a switch needs a major version.
- **Moved paths are still read** for a while.
- **A changed default,** such as a key or the bar's look, is listed in the release notes.
- **Running sessions survive upgrades.** Everything tmux keeps calling is called by name on `PATH`, so an open sidebar keeps redrawing after an upgrade.
- **The pieces' commands are a contract.** Each command tmuxkit calls in switchboard, hotbar or wkt can only change in a major version of that piece, and each piece's CI runs `tmuxkit selftest`. They are:
  - switchboard: `switchboard`, `switchboard sidebar --toggle <pane>`, `switchboard sidebar`, `switchboard seen <session>`, `switchboard refresh`, `switchboard --version`;
  - hotbar: `hotbar init`, `hotbar --version`;
  - wkt: `wkt --tmux`, `wkt --version`.

## Known limits

These are known, and by design:

- **Turning hotbar off** leaves hotbar's key table and its wrap of the status bar in place until tmux restarts. The bar draws as before, and `prefix t` is the clock again.
- **Turning persistence off** leaves five options that the plugins set themselves until tmux restarts. Nothing uses them once autosave and resurrect's keys are gone.
- **`prefix g` replaces tmux 3.8's own `g`,** which moves floating panes. To get it back, add `bind-key g switch-client -T move` below the load line.
- **fzf's own colours don't follow light and dark mode.** switchboard's and wkt's pickers draw their own palette, but fzf's highlighted line and gutter come from your fzf settings. If those look wrong, set colours in `FZF_DEFAULT_OPTS`, such as `--color=light` in a light terminal.
- **The `w` and `W` popups, opened from switchboard's sidebar,** open in the session's folder, since the sidebar's own pane runs in your home folder. From any other pane, they open in that pane's folder.

## License

[MIT](LICENSE)
