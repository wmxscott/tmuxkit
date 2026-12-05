# tmuxkit: design

**Status:** approved by the user on 2026-12-04. The builder check is done (2026-12-04), and its questions are answered here.

## Why

The user moved their daily driver from Herdr (an agent-oriented terminal workspace) back to tmux, and built the pieces that made that work:
- **a core tmux config** in their dotfiles (`stow/tmux/.config/tmux/`: `tmux.conf`, `theme.conf`, `scripts/`);
- **wkt** (`wmxscott/wkt`): git worktrees in a `.bare` layout, each opened as a tmux session named `<repo>/<branch>`;
- **switchboard** (`wmxscott/switchboard`): a session picker and a left sidebar that show each coding agent's state (working, needs you, done) from Claude Code, Codex and Pi hooks, with cards and a sound alert;
- **hotbar** (`wmxscott/hotbar`): `prefix t` turns the status bar into a toolbar, and a letter opens a tool in a popup.

tmuxkit packages these as one opinionated, ready-made tmux setup, "almost like LazyVim": strong defaults, everything overridable from one small file, updates through the package manager.

**The principle (user's words):** "My distro respects tmux and what it does, it's not about the hype, it's about how we bring a worktree and multi-agent workflow natively into tmux and tmux-ways-of-working."

**Who it's for (user):** mostly the user themself, plus a link to hand to people coming back to tmux from Herdr. It is not a project strangers depend on, so it promises no support beyond what the user runs.

## Goals (the user's decisions)

- **Name:** `tmuxkit`: the repository `wmxscott/tmuxkit`, the command `tmuxkit`, and `brew install wmxscott/tap/tmuxkit`.
- **One install brings everything:** tmux, fzf, switchboard, wkt and hotbar (my proposal, which the user liked).
- **A starter config with overrides:**
  - a few switches, set before the line that loads tmuxkit;
  - then ordinary tmux lines after it, where a later line wins.
  - The user picked this from four options. The other three were plain tmux lines only, swapping whole parts for your own files, and a TOML config.

  ```tmux
  # ~/.config/tmux/tmux.conf
  set -g @tmuxkit-prefix      C-a
  set -g @tmuxkit-herdr-keys  on

  run-shell "tmuxkit init"

  # Anything else: plain tmux, a later line wins
  set -g window-status-current-style default
  ```

- **`tmuxkit init`** writes that starter file once, backing up any existing `tmux.conf`. It's also the line that loads tmuxkit (see [Commands](#commands)).
- **`tmuxkit doctor`** checks the setup and the agent hooks, and prints the one command each fix needs. It also finds old or duplicate hooks and offers to replace them. That last part comes from the prior-art review of workmux.
- **The keys are described as "vim-style tmux keys, with a few Herdr habits"** (my wording, which the user accepted). The Herdr habits are a switch (see [Keys](#keys)).
- **A page called "coming back from Herdr"** (the user's title, not "coming from Herdr"). It maps Herdr's keys and features to tmuxkit's.
- **A `prefix ?` cheatsheet,** and a key popup on first run (my proposal, which the user liked).
- **The user's own dotfiles run on tmuxkit:** their tmux package shrinks to the starter file plus their overrides.

## Non-goals

- **Taking over windows or layouts (user).** tmuxkit adds keys, a sidebar and a toolbar. It never creates, renames, rearranges or closes the user's windows and panes on its own. (switchboard's sidebar is a pane the user opens with `prefix b`.)
- **Starting agents (user).** A worktree is a session; the user starts agents in it, or doesn't. Not every worktree needs one. Resuming agents that were running before a restart is a switch, off by default (user): see `@tmuxkit-resume-agents`. It covers Claude Code first; Codex and Pi join once each is checked.
- **One agent per worktree (user).** Several agents in one session are normal. switchboard already tracks every agent pane in a session.
- **muxum (user).** `wmxscott/muxum` (mirroring remote tmux sessions) stays standalone, on purpose, and needs only tmux and SSH. Mirrored sessions already show in switchboard. Any awareness of remote sessions comes later, in switchboard and wkt.
- **A projects list (user).** The herdr-projects port was dropped. Opening a repo that has no session is `cd` plus `wkt --tmux`.
- **Other terminals' multiplexers, or tmux older than 3.8.**
- **Anything from workmux beyond the two items in [Changes to the pieces](#changes-to-the-pieces)** (user).

## Anti-goals: failures even if it works

- **An upgrade that breaks the user's setup (user: the worst failure).** In detail:
  - A switch, or a plain-tmux override, that stops working after an upgrade.
  - Running sessions that die or can't redraw after `brew upgrade`. This has already happened: switchboard sidebars started from a versioned Homebrew Cellar path couldn't redraw once Homebrew deleted that folder.
  - **A changed default is fine (user),** as long as overrides still work and the release notes say so. For example, a key moving.
- **Feeling like a tool that took over tmux (user).** The user's critique of workmux: it "takes control over windows and layout, forces you to open an agent", and disrupts how tmux users use tmux.
- **Hype over substance.** The user prefers stable, boring, pinned, self-owned tooling.

## What tmuxkit contains

| Piece | Where it comes from | In tmuxkit |
|---|---|---|
| Core config | the user's dotfiles `tmux.conf` and `theme.conf`, minus anything personal | shipped as tmuxkit's own files |
| `scrollback.sh` (`prefix e`) and `plugins.sh` | the user's dotfiles | shipped |
| switchboard, wkt, hotbar | the tap | Homebrew dependencies; tmuxkit wires their keys and hooks |
| tmux-resurrect and tmux-continuum | pinned tags (`v4.0.0`, `v3.1.0`), installed by `plugins.sh` | included, so sessions come back after a restart (my call) |
| hotbar's tool list | the user's private config | not shipped; tmuxkit ships an example config |
| switchboard's project labels | the user's private config | not shipped; the README links switchboard's docs |

**Personal parts stay out:** the user's hotbar tools, project list, and SSH helper (the `t <host>` zsh function).

## Keys

The current keys are tmux's defaults plus the user's changes in `tmux.conf`.

**vim-style tmux (always on, my grouping):**
- prefix `Ctrl+a` (the `@tmuxkit-prefix` switch);
- `c` opens a new window in the current folder;
- `v` and `s` split side by side and stacked, in the current folder;
- `h/j/k/l` move between panes, and `Ctrl+h/j/k/l` move between panes and Neovim splits;
- vi copy mode, with `v` to select, `Ctrl+v` for a rectangle and `y` to copy;
- the mouse is on;
- `R` reloads the config, `e` opens the scrollback in `$EDITOR`, and `g` opens the full session tree.

**The pieces:** `w` switchboard's picker, `b` the sidebar, `W` wkt's picker, `t` hotbar.

**Herdr habits (`@tmuxkit-herdr-keys`, on by default, my call):**

| Key | With the habits | tmux 3.8's default |
|---|---|---|
| `q` | detach (`d` detaches too) | show pane numbers |
| `x` | close the pane, asking only for the session's last pane | close the pane, always asking |
| `r` | resize mode: `h/j/k/l` repeat, Esc leaves | redraw |
| `T` | rename window | name the pane |
| `X` / `D` | close window / close session, asking first | unbound / list clients |
| `Tab` / `Shift+Tab` | next / previous pane | new floating pane |
| `Alt+k` | clear the screen and the scrollback, no prefix | nothing |

- With the switch off, those keys keep tmux's defaults. `x` asks first, and the other actions stay on tmux's own keys (`,` rename window, `&` close window, `o` next pane).
- `d`, `i` and `L` keep tmux's defaults either way (the user's decision, dotfiles#54).

## Overrides and switches

- **Switches** are tmux user options named `@tmuxkit-*`. They're set before `run-shell "tmuxkit init"`, which reads them.
- **My starting list.** The builder may refine it before the first release; once released, the names are a promise.

| Switch | Values | Default |
|---|---|---|
| `@tmuxkit-prefix` | any tmux key | `C-a` |
| `@tmuxkit-herdr-keys` | `on` / `off` | `on` |
| `@tmuxkit-colours` | `auto` (follow light and dark) / `dark` / `light` / `off` (leave the bar and colours alone) | `auto` |
| `@tmuxkit-sidebar`, `@tmuxkit-hotbar`, `@tmuxkit-wkt` | `on` / `off` (the piece's keys and hooks) | `on` |
| `@tmuxkit-persist` | `on` / `off` (resurrect and continuum) | `on` |
| `@tmuxkit-resume-agents` | `on` / `off`: after a restart, tmux-resurrect restarts Claude Code with `claude --continue` | `off` (user) |

- **Plain tmux after the load line wins.** Anything tmuxkit sets can be changed or unbound there. For example, the underline the user removed from the current window's tab is one line: `set -g window-status-current-style default`.
- **A known ordering trap.** hotbar wraps `status-format[0]` when it loads. An override of `status-format` placed after the load line would drop the toolbar. The builder decides how to handle this (document it, or re-wrap). The user's test case is that `prefix t` must still work after their overrides.

## Upgrades

This section is the contract that serves the main anti-goal.
- **The user's file is theirs.** `init` writes the starter file once. No upgrade touches it again.
- **Switch names and meanings are kept.**
  - If one must change, the old name keeps working until the next major version, and `doctor` says what to rename (my call).
  - Removing a switch needs a major version.
- **Paths that move keep working:** an old config or state path is still read for a while. This comes from the workmux review, and the user called it "a given".
- **A changed default** (a key, the bar's look) lands only with a line in the release notes, under its own heading.
- **Running sessions survive `brew upgrade`.**
  - Anything long-lived (the sidebar, tmux hooks, `run-shell` lines) must start the pieces through stable paths: `/opt/homebrew/bin/<tool>`, or Homebrew's `opt/` symlink.
  - It must never start them through a versioned `Cellar/` path. That includes Python's own executable: tmux-resurrect saved the sidebar as `…/Cellar/python@3.14/3.14.10/…/Python -m switchboard sidebar`.
  - **Confirmed by the builder check:** switchboard's `picker.command()` (`src/switchboard/picker.py`) returns `[sys.executable, "-m", "switchboard"]`, a versioned `Cellar/` path. The sidebar starts with it (`sidebar.py`), and so do the fzf commands that call back into switchboard. Fixing this in switchboard comes first in the plan.
- **The pieces' commands are a frozen contract (user).** `brew upgrade` can update switchboard, hotbar or wkt without a new tmuxkit, so every command and option tmuxkit calls in them is a promise in that piece. Changing one needs a major version of the piece. Today that's `switchboard sidebar --toggle`, `switchboard seen`, `switchboard refresh`, `hotbar init` (and its `status-format[0]` wrap), and `wkt --tmux`; the builder lists the final set. Each piece's CI also runs tmuxkit's scratch-server test, so a piece can't release a change that breaks tmuxkit. tmuxkit's formula requires the minimum versions it was tested with.
- **Each release is tested on a scratch tmux server** (`tmux -L <name> -f /dev/null`). The test loads a sample starter file with every switch and some overrides, then checks the keys and options that result. A broken override fails the release rather than the user's setup.

## Commands

The `tmuxkit` command:
- **`tmuxkit init`**
  - Run from `tmux.conf` (inside tmux), it loads tmuxkit according to the switches.
  - Run in a plain shell (outside tmux) with no starter file, it writes `~/.config/tmux/tmux.conf`. An existing file is moved aside to a dated backup first, and `init` says so.
  - The builder may split this into two commands if one does too much, as long as the starter file's load line stays one line.
- **`tmuxkit doctor`** checks:
  - tmux 3.8 or later, fzf, and the three pieces on `PATH`;
  - that the starter file loads tmuxkit;
  - each agent's hooks for switchboard (Claude Code, Codex, Pi), installed once and not duplicated. Today the hooks come from the `switchboard` plugin in the ai-toolkit marketplace and Pi's `switchboard.ts` extension;
  - stale tmux servers that would stop continuum from autosaving. continuum skips its save hook whenever another tmux server is running, and the user lost two days of autosaves this way.

  **It only reports (my call, from the builder check):** it prints the one command each problem needs and never edits an agent's config files. "Duplicate" means switchboard's hooks reached twice: the plugin installed at both user and project scope, or hooks wired by hand in `~/.claude/settings.json` alongside the plugin. No older hook forms exist on the user's machine, so there is no legacy list to detect.

## Colours

- Catppuccin: Latte when light, Macchiato when dark, following the terminal through tmux 3.8's `theme detect`, as the user's `theme.conf` does now.
- **The status bar's background must fall back.** It is `colour41` (Crust), which only exists in the user's own Ghostty themes ("Catppuccin Macchiato Full" and "Latte Full" put the full palette in slots 16–41). On other terminals tmuxkit uses Crust's hex values (Macchiato `#181926`, Latte `#dce0e8`) for the current mode. How it switches between them is the builder's call.

## Docs

- **README:**
  - what it is, and the principle;
  - install, the first five minutes, the switches, the keys, and upgrades.
- **"Coming back from Herdr"** (the user's title): Herdr's keys and features mapped to tmuxkit's, including what has no counterpart.
- **`prefix ?`:** a cheatsheet popup of tmuxkit's keys. tmux's own key list stays reachable.

## Changes to the pieces

These land in their own repositories, on their own schedule. They aren't blockers for tmuxkit's first release unless stated.
- **wkt (user, from workmux):**
  - When a worktree is created, copy or symlink listed ignored files (such as `.env`), then run an optional setup hook.
  - The config shape is wkt's call. wkt 2.3.0 doesn't have it yet.
- **wkt teardown:** nothing to do (user). `wkt rm` and `wkt rm --merged` already remove the session, the worktree, and the branch once its pull request is merged.
- **switchboard, hotbar and wkt:** state the commands tmuxkit relies on as a contract in each README, and run tmuxkit's scratch-server test in each CI (user). These land after tmuxkit's test exists.
- **switchboard:** start long-lived processes, and the commands fzf calls back, through stable paths (see [Upgrades](#upgrades)). Confirmed; it blocks the first release.

## Constraints

- tmux 3.8 or later, fzf 0.59 or later (switchboard's floor), and Python 3.11 or later. It's built on macOS with Ghostty first. Linux is untested but expected to work, since switchboard and hotbar already test on it (my call).
- **The `tmuxkit` command is Python,** like switchboard and hotbar (my call). The tmux files are plain tmux.
- **A new public repository, `wmxscott/tmuxkit`,** bootstrapped with the user's `gh-harden` (dotfiles `stow/gh/.local/bin/gh-harden`). The CODEOWNERS file and rulesets come first, then all work lands through pull requests. `gh-harden` is re-run once CI exists.
- **MIT licence,** and no personal data in the repository.
- **Shipped through `wmxscott/homebrew-tap`,** with a draft formula in `contrib/tmuxkit.rb` like the others. The formula depends on tmux, fzf, switchboard, wkt and hotbar.
- **Tests never touch the user's tmux server.** They use `tmux -L <name> -f /dev/null`, and kill every server they start. A leaked test server once stopped continuum from saving for two days.
- Built as a stacked plan, with pull requests of at most 400 production lines.

## Rollout

1. Release tmuxkit 1.0.0 through the tap.
2. The user's dotfiles:
   - `stow/tmux` becomes the starter file plus their overrides, including `@tmuxkit-resume-agents on`;
   - the Brewfile installs `tmuxkit`;
   - the parts that moved into tmuxkit leave the dotfiles.
   This is a dotfiles pull request, checked by loading the new config on a scratch server first.
3. The user runs on it daily before the link is shared anywhere.

## Left to the builder

- How `init` loads the pieces from the switches: generated commands, or `source-file` of shipped files.
- How the colour fallback chooses between `colour41` and hex.
- How hotbar's status-format wrap survives overrides.
- The exact form of the first-run key popup, and the cheatsheet.
- The final list of switches, within the shape above.

## Open, for later

- **A restored session that holds only a sidebar** keeps the worktree's name but sits in the home folder.
  - That's because switchboard 1.6.0 starts the sidebar in `~`. tmux-resurrect restores such a session as `<repo>/<branch>`, at `~`.
  - wkt then sees the name as taken by another session, and opens the real worktree as `<org>/<repo>/<branch>`. The user hit this on 2026-12-04.
  - Fixing it belongs in switchboard or wkt, not tmuxkit, but the restart experience is part of tmuxkit's promise.
