# Plan: tmuxkit 1.0.0

| | |
|---|---|
| **Status** | done |
| **Updated** | 2026-12-06 |
| **Tracker** | — |
| **Related** | [design, approved 2026-12-04](../superpowers/specs/2026-12-04-tmuxkit-design.md); the pieces: [switchboard](https://github.com/wmxscott/switchboard), [hotbar](https://github.com/wmxscott/hotbar), [wkt](https://github.com/wmxscott/wkt); the user's current config in `wmxscott/dotfiles` `stow/tmux/` |

## Goal

tmuxkit turns the user's hand-built tmux setup (the core config, plus switchboard, wkt and hotbar) into one package. They and anyone coming back from Herdr can install it with `brew install`, load it with one line, and change it with a few switches plus plain tmux, without an upgrade ever breaking their setup.

**Falsifiable:** after this plan, the user's `~/.config/tmux/tmux.conf` is a short starter file that loads tmuxkit. Their tmux behaves as it does today: keys, bar, sidebar, toolbar, worktree sessions, autosave, and Claude resumed after a restart. A `brew upgrade` of tmuxkit or any piece leaves running sidebars and every key working.

### Done when

- [x] tmuxkit 1.0.0 is released through `wmxscott/homebrew-tap`, with CI green on macOS and Linux, and installed here.
- [x] `wmxscott/tmuxkit` requires its CI checks (`gh-harden` re-run with the job names).
- [x] switchboard starts its sidebar and its fzf callbacks through a stable path, released through the tap (P1).
- [x] switchboard, hotbar and wkt each state the commands tmuxkit relies on as a contract in their README, and run `tmuxkit selftest` in their CI (Stack C).
- [x] The README, the "coming back from Herdr" page and `prefix ?` describe the same keys the code binds.
- [x] **In the user's real tmux, after the rollout:**
  - the dotfiles' `stow/tmux` is the starter file plus their overrides;
  - every key in the design's [Keys](../superpowers/specs/2026-12-04-tmuxkit-design.md#keys) section works;
  - `prefix t`, `prefix b` and `prefix w` work;
  - `tmuxkit doctor` reports no problems;
  - continuum's last-save time advances within 15 minutes;
  - after a `brew upgrade` (or a reinstall that removes the old Cellar folder), an open sidebar still redraws.

## Settled: do not re-derive

- **S1 The design is approved** (2026-12-04). The spec linked above records the user's decisions, the builder check and its answers. This plan carries the decisions the build needs.
- **S2 The principle and non-goals (user):**
  - tmuxkit never creates, rearranges or closes windows and panes by itself;
  - it never starts agents unless `@tmuxkit-resume-agents` is on;
  - several agents per worktree are normal;
  - muxum, a projects list, and anything from workmux beyond the design's two items are out.
- **S3 Overrides (user):**
  - `@tmuxkit-*` switches go above `run-shell "tmuxkit init"`;
  - plain tmux goes below it, and a later line wins.
  - **Rejected:** plain tmux only, swapping whole parts for your own files, and a TOML config.
- **S4 The upgrade contract (user):**
  - The user's file is never rewritten after `setup`.
  - Switch names and meanings are kept. A renamed switch keeps its old name until the next major version, with `doctor` naming the new one, and removing a switch needs a major version.
  - Moved paths are still read for a while.
  - Changed defaults are listed in the release notes.
  - Running sessions survive upgrades.
- **S5 The pieces' commands are a frozen contract (user).** Every command and option tmuxkit calls in switchboard, hotbar or wkt can only change in a major version of that piece, and each piece's CI runs `tmuxkit selftest`.
  - **Rejected:** minimum versions only, and detecting each piece's version to adapt.
- **S6 Resuming agents is the switch `@tmuxkit-resume-agents`, off by default (user).**
  - It covers Claude Code (`claude->claude --continue`).
  - Codex and Pi are added only after each is checked: not in 1.0.0.
- **S7 `doctor` only reports (my call, from the builder check).**
  - It prints one command per problem, and never edits an agent's config files.
  - "Duplicate" means switchboard's hooks reached twice: the plugin at both user and project scope, or hooks wired by hand in `~/.claude/settings.json` beside the plugin.
  - No older hook forms exist to detect.
- **S8 Nothing tmux keeps calling may hold a versioned path** (from S4). Fact, checked 2026-12-04:
  - switchboard's `picker.command()` returns `[sys.executable, "-m", "switchboard"]`, a `Cellar/` path. It's used for the sidebar's launch (`sidebar.py` `toggle()`) and for every fzf callback.
  - tmux-resurrect saved the sidebar as `…/Cellar/python@3.14/3.14.10/…/Python -m switchboard sidebar`.
  - hotbar already solved this: `toolbar.command()` returns `sys.argv[0]` when it is the installed `hotbar` script (`/opt/homebrew/bin/hotbar`, a link that upgrades keep), else `sys.executable -m hotbar`. switchboard copies that rule (P1).
  - tmuxkit calls everything by name on `PATH` (`tmuxkit`, `switchboard`, `hotbar`, `wkt`), never by file path.
  - The helper scripts become subcommands: `scrollback.sh` becomes `tmuxkit scrollback`, and `plugins.sh` becomes `tmuxkit plugins`.
- **S9 Two commands, not one (my call, the design allowed a split):**
  - `tmuxkit setup` writes the starter file;
  - `tmuxkit init` is the load line.
  - **Rejected:** one `init` that chooses by whether it runs inside tmux, because a `run-shell` job's environment isn't a reliable signal.
- **S10 The loader renders, then sources.**
  - `init` reads the switches, builds tmuxkit's whole config as tmux commands from Python data, and writes it to `$XDG_STATE_HOME/tmuxkit/tmuxkit.conf` (default `~/.local/state/tmuxkit/tmuxkit.conf`). It then runs `tmux source-file` on it.
  - The file is the user's answer to "what did tmuxkit set?".
  - **Rejected:**
    - passing everything as one `tmux` command line (hotbar hit tmux's "command too long" at about 19 tools);
    - static `.conf` files with conditionals (switches would need tmux `%if` blocks everywhere, and the cheatsheet couldn't share their key data).
- **S11 Switching something off restores tmux's own behaviour,** because `prefix R` re-runs `init`, and removing a binding from the rendered file wouldn't undo it.
  - With `@tmuxkit-herdr-keys off`, `init` binds each of those keys back to tmux 3.8's default, listed in [The keys](#the-keys).
  - With a piece off, `init` unbinds its keys and removes its hooks.
- **S12 The bar's formats go above the load line; everything else goes below (my call).**
  - tmuxkit sets `status-left` and `status-right` only when they are tmux's defaults or the values tmuxkit set last time. It records those values in `@tmuxkit-last-status-left` and `@tmuxkit-last-status-right`.
  - So a user's own `status-left`, `status-right` or `status-format`, set above the load line, survives.
  - Continuum's save hook and hotbar's wrap are then added to the final formats.
  - `doctor` warns when either is missing, which is what happens when the bar's formats are overridden below the load line.
  - **Rejected:** wiring continuum outside `status-right`. That takes a second mechanism beside continuum's own.
- **S13 Colours.**
  - The palettes are Catppuccin Macchiato (dark) and Latte (light), with tmux 3.8's `theme detect` and its ten theme colour names, as in the user's `theme.conf`.
  - The bar's background is Crust as hex (`#181926` dark, `#dce0e8` light), not `colour41`. The user's Ghostty themes put that same Crust at `colour41`, so their bar looks the same.
  - Fact (checked 2026-12-04 on a scratch server): tmux 3.8 has `client-light-theme` and `client-dark-theme` hooks, and accepts a format in `status-style`. K5 uses whichever a captured render proves switches with the terminal's mode.
- **S14 Plugins.**
  - tmux-resurrect `v4.0.0` and tmux-continuum `v3.1.0` are pinned. They're installed by `tmuxkit plugins` into `$XDG_DATA_HOME/tmux/plugins`, the user's current folder, so nothing is cloned again.
  - The options: `@resurrect-dir` `~/.local/share/tmux/resurrect`, continuum restore on, and a save interval of 15.
  - The resurrect process rules are the sidebar's `~switchboard sidebar->switchboard sidebar` always, plus Claude's when S6's switch is on.
- **S15 Facts about the user's current config** (`stow/tmux/.config/tmux/`, checked 2026-12-04):
  - `tmux.conf` is about 115 lines and `theme.conf` 50.
  - `scripts/` holds `plugins.sh` (pinned clone and load) and `scrollback.sh` (`prefix e`).
  - The tmux hooks: `client-session-changed` runs `switchboard seen`; `session-created`, `session-closed` and load run `switchboard refresh`. hotbar loads with `hotbar init`.
  - Keys are as in the design. `d`, `i` and `L` are tmux's defaults again (dotfiles#54).
  - tmuxkit ships all of this except personal items: the `t` zsh helper stays in dotfiles.
- **S16 The repo:**
  - **`wmxscott/tmuxkit`:** public, created 2026-12-04, bootstrapped with `gh-harden`. CODEOWNERS is the first commit (`5442426`), and the rulesets require PRs and code-owner approval, with admin bypass.
  - **Layout:** a `.bare` worktree layout under `~/Developer/wmxscott/tmuxkit`.
  - **Commits:** plain signed git, as in hotbar.
  - MIT licence, and no personal data.
  - `gh-harden` is re-run with the CI job names after K1.
- **S17 Tests never touch the user's tmux server.**
  - They use `tmux -L <unique name> -f /dev/null`, and kill every server they start, even on failure. A leaked test server stopped the user's autosave for two days.
  - Keys are checked by attaching a pty client and sending them with `send-keys -K`, as hotbar's tests do.
- **S18 Stacks:**
  - one stack for tmuxkit itself (K);
  - P (switchboard's stable path) is a peer;
  - C (the pieces' contracts) and R (the rollout) come after K.
  - **Rejected:** splitting K into "config" and "commands" stacks. `doctor`, `selftest` and the cheatsheet all read the same switch and key data as the loader, so a split would be a dependency, not a peer.
  - wkt's file copying is not in this plan (see [Not doing](#not-doing)).

## The loader

### Switches

| Switch | Values | Default | Off means |
|---|---|---|---|
| `@tmuxkit-prefix` | a tmux key | `C-a` | (always on) `C-b` is unbound, and the prefix key sends itself on a second press |
| `@tmuxkit-herdr-keys` | `on` / `off` | `on` | tmux 3.8's defaults on those keys (S11) |
| `@tmuxkit-colours` | `auto` / `dark` / `light` / `off` | `auto` | no theme, bar or styles: the user's own |
| `@tmuxkit-sidebar` | `on` / `off` | `on` | no `w`/`b` switchboard keys or hooks; `w` is tmux's window tree again |
| `@tmuxkit-hotbar` | `on` / `off` | `on` | no `hotbar init`; `t` is tmux's clock again |
| `@tmuxkit-wkt` | `on` / `off` | `on` | no `W` |
| `@tmuxkit-persist` | `on` / `off` | `on` | no plugins, and no resurrect or continuum options |
| `@tmuxkit-resume-agents` | `on` / `off` | `off` | no agent process rules |

- An unknown `@tmuxkit-*` option, or a bad value, shows one tmux message naming it. That switch takes its default, and loading goes on.
- The table is data in one module (`switches.py`), read by `init`, `doctor`, `selftest` and the README check.

### `init`

1. Read every `@tmuxkit-*` option in one `tmux show-options -g` call.
2. Build the commands, in order:
   - core options;
   - keys;
   - colours and the bar (S12);
   - the pieces;
   - persistence: plugins last, so continuum sees the final `status-right`;
   - then `hotbar init` (with `@tmuxkit-hotbar` on). It runs after continuum, so hotbar wraps the final `status-format[0]`.
3. Write the commands to the state file (S10), then `tmux source-file` it.
4. **Failure:**
   - Any exception becomes one tmux message, `tmuxkit: <problem>; run tmuxkit doctor`, and `init` exits 0, so the user's tmux.conf goes on loading.
   - A half-written state file is never sourced: write to a temporary file, then rename it.
5. Re-running leaves exactly one copy of everything: no duplicate hooks (`set-hook` with fixed indexes), and no stale bindings.

### Core options

These are the user's `tmux.conf` options, unchanged:
- `default-terminal`, and `terminal-features[90]` and `[91]`;
- `extended-keys` and its format;
- `allow-passthrough`, `focus-events`, `escape-time`, `set-clipboard`;
- `history-limit`, `mouse`, `detach-on-destroy off`;
- base indexes, `renumber-windows`, `mode-keys vi`;
- `status-position top`, `display-time`.

## The keys

- **The data:** one table of `(key, command, description, group, switch)` in `keys.py`. `init` binds from it, and `tmuxkit keys` prints the cheatsheet from it.
- **vim-style, always on:** as the design's Keys section lists them.
- **Herdr habits** (`@tmuxkit-herdr-keys`): `q`, `x`, `r` (and the `resize` key table), `T`, `X`, `D`, `Tab`, `BTab` and `M-k` (no prefix).
- **tmux 3.8's defaults restored when the habits are off,** read from a scratch `tmux -f /dev/null list-keys` in K3 and recorded in `keys.py`:

  | Key | Default |
  |---|---|
  | `q` | `display-panes` |
  | `x` | `confirm-before -p "kill-pane #P? (y/n)" kill-pane` |
  | `r` | `refresh-client` |
  | `T` | `command-prompt -I "#T" { select-pane -T "%%" }` |
  | `D` | `choose-client -Z` |
  | `Tab` | `new-pane -E -X 0 -Y 0 -x "75%" -y "30%" \; move-pane -P bottom-centre \; switch-mode -kw` |
  | `BTab` | the same, ending `switch-mode -ks` |
  | `X`, `M-k`, the `resize` table | unbound |

- **`prefix R`** sources each file in tmux's comma-separated `#{config_files}`, so it reloads whatever tmux started with and `init` runs again (K3).
- **The prefix** is recorded in `@tmuxkit-last-prefix`, so a changed prefix unbinds the old one; `C-b` is unbound unless it is the prefix (K3).

- **`prefix ?`:**
  - a popup running `tmuxkit keys`: the table grouped by section, coloured, scrollable, closed with `q` or Esc;
  - its last line says `prefix :list-keys` shows every tmux key.
  - On the first load that finds no `first-run` marker in tmuxkit's state folder, `init` opens the same popup once on the first attached client, then writes the marker.

## The pieces

- **switchboard** (`@tmuxkit-sidebar`):
  - `w` and `b` as in the user's `tmux.conf`, the `w` popup titled " Workspaces " and opened from the sidebar in the session's folder;
  - the five hooks, `client-light-theme` and `client-dark-theme` among them;
  - a refresh at load.
- **wkt** (`@tmuxkit-wkt`): `W` as in the user's `tmux.conf`, titled " Worktrees " and opened from the sidebar in the session's folder.
- **hotbar** (`@tmuxkit-hotbar`): `hotbar init` runs last. tmuxkit ships `examples/hotbar.toml` and doesn't write the user's hotbar config.
- **`e`:** `tmuxkit scrollback <pane> <client>`, which is `scrollback.sh`'s behaviour.
- Each piece's lines are wrapped so a missing piece is skipped silently (`command -v`), and `doctor` reports it.
- **The contract list** (S5) is the set of piece commands these lines call. It lives in `contract.py`, and `selftest` checks it:
  - `switchboard` (the picker), `switchboard sidebar --toggle <pane>`, `switchboard sidebar` (resurrect relaunches a saved sidebar with it), `switchboard seen <session>`, `switchboard refresh`, `switchboard --version`;
  - `hotbar init`, `hotbar --version`;
  - `wkt --tmux`, `wkt --version`.

## doctor and selftest

### `tmuxkit doctor`

- **It checks, each line `ok` or a problem with one command:**
  - tmux 3.8 or later; fzf 0.59 or later;
  - switchboard, hotbar and wkt on `PATH`, at or above the versions tmuxkit was tested with (`contract.py`);
  - the starter file has the load line;
  - every `@tmuxkit-*` option is known, with a valid value (S4's renamed switches named here);
  - with tmux running:
    - hotbar's wrap is present when `@tmuxkit-hotbar` is on;
    - continuum's save is in `status-right` when `@tmuxkit-persist` is on;
  - other tmux servers that would block continuum, by socket name;
  - each agent's switchboard hooks: the Claude Code plugin from ai-toolkit, Codex's, and Pi's extension, each present once (S7).
- It exits 1 if anything is a problem, and changes nothing.

### `tmuxkit selftest`

- On a scratch server (S17), it loads a sample starter file:
  - every switch at a non-default value, then every switch at its default;
  - plus overrides below the load line.
- It then checks the bindings and options against the data.
- It also runs each contract command in a harmless form against the scratch server: `--version`, `refresh`, and `init` with a sample hotbar config.
- It exits non-zero on any mismatch, printing what differed.
- It runs in tmuxkit's CI and, through Stack C, in each piece's CI. A piece's CI installs tmuxkit from its main branch and puts the piece's own checkout first on `PATH`.

## Stacks and phases

### Stack P: switchboard starts itself through a stable path

- **Base:** `main`
- **Owns:** `src/switchboard/**`, `contrib/switchboard.rb`
- **Independent of:** K, C (C1 changes only switchboard's README and CI)
- **Depends on:** —

This stack is in `wmxscott/switchboard`, and `Owns` is relative to that repo. It also changes switchboard's `tests/`, left out of `Owns` because the overlap check reads every glob against this repo, where `tests/**` is Stack K's.

| Phase | Lands | Depends on |
|---|---|---|
| P1 | `picker.command()` uses the installed script, a release, and the tap | — |

- [x] P1: a stable path

**P1: a stable path.**
- `picker.command()` follows hotbar's rule (S8): `sys.argv[0]` when it is the installed `switchboard` script, else `sys.executable -m switchboard`.
- It covers the sidebar's launch and every fzf callback.
- Tests for both branches.
- A minor release through the tap.

*Shippable when:*
- switchboard's tests and lint pass;
- after `brew upgrade`, a sidebar's `pane_start_command` and its fzf bindings name `/opt/homebrew/bin/switchboard`;
- on a scratch server, a sidebar keeps redrawing after the formula's old `Cellar/` folder is moved away.

*Split seam:* none needed.

### Stack K: tmuxkit

- **Base:** `main`
- **Owns:** `src/tmuxkit/**`, `tests/**`, `examples/**`, `docs/**`, `pyproject.toml`, `uv.lock`, `README.md`, `LICENSE`,
  `.github/workflows/**`, `.agents/**`, `contrib/tmuxkit.rb`
- **Independent of:** P (tmuxkit calls `switchboard` by name either way; only the release waits for P1)
- **Depends on:** —

| Phase | Lands | Depends on |
|---|---|---|
| K1 | the package, CLI skeleton, CI, licence, size-gate config, formula draft | — |
| K2 | the switches and the loader, with the core options | K1 |
| K3 | the keys, the Herdr habits and the prefix | K2 |
| K4 | `tmuxkit keys`, `prefix ?`, and the first-run popup | K3 |
| K5 | colours and the bar | K4 |
| K6 | the pieces, and `tmuxkit scrollback` | K5 |
| K7 | persistence: `tmuxkit plugins`, resurrect, continuum, resume-agents | K6 |
| K8 | `tmuxkit setup` | K7 |
| K9 | `tmuxkit doctor` | K8 |
| K10 | `tmuxkit selftest` | K9 |
| K11 | README, "coming back from Herdr", and 1.0.0 | K10, P1 |

- [x] K1: package, CLI, CI
- [x] K2: the loader
- [x] K3: the keys
- [x] K4: the cheatsheet
- [x] K5: colours and the bar
- [x] K6: the pieces
- [x] K7: persistence
- [x] K8: setup
- [x] K9: doctor
- [x] K10: selftest
- [x] K11: docs and 1.0.0

**K1: package, CLI, CI.**
- A uv project with the `src/tmuxkit` package, for Python 3.11 or later, and `tmuxkit --version` and `--help`.
- Ruff config matching hotbar's.
- **CI:** as hotbar's `ci.yml`:
  - a test matrix on `macos-15` and `ubuntu-latest` × Python 3.11 and 3.14 (lint, tests, a smoke test);
  - tmux and fzf from `brew install`;
  - a gitleaks `secrets` job.
- An MIT `LICENSE` and a README stub.
- The skill's size-gate config copied to `.agents/plugins/stacked-planning/config.toml`.
- `contrib/tmuxkit.rb`: a virtualenv formula like `contrib/hotbar.rb`, `depends_on` tmux, fzf, and `wmxscott/tap/` switchboard, hotbar and wkt, with a zeroed sha256.
- After it merges, the orchestrator re-runs `gh-harden wmxscott/tmuxkit` with the job names (S16).

*Shippable when:* CI is green; `uv run tmuxkit --version` prints the version.
*Split seam:* CI after the package.

**K2: the loader.**
- [Switches](#switches), [`init`](#init) and [Core options](#core-options).
- A test helper for scratch servers (S17) that every later phase uses.
- Cites S3, S10, S11 and S17.

*Shippable when:*
- tests and lint pass;
- on a scratch server, `run-shell "<checkout>/tmuxkit init"` in a sample starter file sets the core options and writes the state file;
- a bad switch value shows one message, and the rest loads;
- running `init` twice leaves the same state.

*Split seam:* the switch table and validation, then rendering and sourcing.

**K3: the keys.**
- [The keys](#the-keys): the data table, the binding, the Herdr habits and the restore-to-default when off, and the prefix switch.
- Cites S11 and S15.

*Shippable when:*
- tests and lint pass;
- on a scratch server, `list-keys` after loading with the habits on, then off, then on again matches the table each time;
- `send-keys -K` of `C-a` then `v` splits in the pane's folder.

*Split seam:* the vim-style base and the prefix, then the habits and their restore.

**K4: the cheatsheet.**
- `tmuxkit keys`, `prefix ?`, and the first-run popup, as in [The keys](#the-keys).

*Shippable when:*
- tests and lint pass;
- `tmuxkit keys` lists every bound key in `keys.py` and nothing else;
- on a scratch server, the first load opens the popup and the second doesn't.

*Split seam:* none needed.

**K5: colours and the bar.**
- The `theme.conf` port:
  - the palettes, the ten theme colours, and `theme detect`;
  - `status-left` (the prefix dot, `RESIZE` and `ZOOM`, and the two-colour `<repo>/<branch>`) and `status-right` `#{E:@attention}`;
  - the window formats, the styles, and the popup and message styles.
- With S12's guard on `status-left` and `status-right`, S13's hex Crust, and `@tmuxkit-colours`.
- Cites S12 and S13.

*Shippable when:*
- tests and lint pass;
- on a scratch server with a pty client, captured and rendered with pyte as in the dotfiles' tmux checks:
  - the bar matches the user's current bar in dark and light;
  - with `@tmuxkit-colours off`, the bar is tmux's default;
  - a `status-right` set above the load line survives `init`.

*Split seam:* the palettes and styles, then the bar formats and the S12 guard.

**K6: the pieces.**
- [The pieces](#the-pieces), with their switches and `contract.py`.
- `tmuxkit scrollback`.
- Cites S8 and S11.

*Shippable when:*
- tests and lint pass;
- on a scratch server with the three pieces installed, `prefix b` opens a sidebar, `prefix w` opens the picker popup, and `prefix t` shows the toolbar;
- with a piece's switch off, its keys are tmux's again;
- a missing piece loads without errors.

*Split seam:* switchboard and wkt, then hotbar and `scrollback`.

**K7: persistence.**
- `tmuxkit plugins`: the pinned clone and load, as `plugins.sh`.
- The options and rules in S14.
- `@tmuxkit-persist` and `@tmuxkit-resume-agents`.
- On the default socket, `tmuxkit plugins` puts continuum's save in front of `status-right` itself when continuum skipped it.
- Cites S6 and S14.

*Shippable when:*
- tests and lint pass;
- on a scratch server with an empty plugin folder, the plugins are cloned at their tags and loaded;
- `status-right` carries continuum's save once, after a second `init`;
- the resurrect process rules match each setting of S6's switch.

*Split seam:* `tmuxkit plugins`, then the options and switches.

**K8: setup.**
- `tmuxkit setup` writes `~/.config/tmux/tmux.conf`, following `$XDG_CONFIG_HOME`.
- The file holds the switches, commented out at their defaults with one line each saying what they do, then the load line, then a comment for plain tmux overrides below.
- An existing file is moved to `tmux.conf.<YYYYMMDD-HHMMSS>.bak` first, and `setup` says so.
- A file that already loads tmuxkit is left alone, with a message.
- It never runs again on its own (S4).

*Shippable when:* tests and lint pass; on a temporary `$HOME`, `setup` writes the file, a second run changes nothing, and an existing file is backed up byte for byte.
*Split seam:* none needed.

**K9: doctor.**
- [`tmuxkit doctor`](#tmuxkit-doctor).
- Cites S7 and S12.

*Shippable when:*
- tests and lint pass;
- each check has a passing and a failing test, including a status-right override below the load line, a leaked scratch server, and the Claude plugin enabled twice;
- here (read-only), `doctor` runs and reports truthfully.

*Split seam:* the tmux and piece checks, then the agent-hook checks.

**K10: selftest.**
- [`tmuxkit selftest`](#tmuxkit-selftest), run in tmuxkit's own CI.
- Cites S5 and S17.

*Shippable when:* CI runs `tmuxkit selftest` green on macOS and Linux, and a deliberately broken binding in a test copy fails it with a readable diff.
*Split seam:* none needed.

**K11: docs and 1.0.0.**
- **The README:**
  - what tmuxkit is, and the principle in the user's words;
  - install, `setup`, and the starter file;
  - the switches table, the "bar formats above, everything else below" rule (S12), and the keys;
  - the upgrade promise (S4, S5);
  - the pieces, with links;
  - the requirements: tmux 3.8, fzf 0.59, Python 3.11 and a Nerd Font.
- `docs/coming-back-from-herdr.md` (the user's title): Herdr's keys and features beside tmuxkit's, including what has no counterpart.
- A test that the README's switches and keys match `switches.py` and `keys.py`.
- `__version__` 1.0.0, and the formula url.
- After it merges: tag `v1.0.0`, then the tap formula and `brew install`, once P1 is released.

*Shippable when:* tests and lint pass; the README check passes; `brew install wmxscott/tap/tmuxkit` works here.
*Split seam:* the Herdr page after the README.

### Stack C: the pieces' contracts

- **Base:** `main`
- **Owns:** —
- **Independent of:** P (it touches only switchboard's README and CI)
- **Depends on:** K

Each phase is in its piece's own repo and changes only that repo's `README.md` and `.github/workflows/`. `Owns` is `—` because the overlap check reads every glob against this repo, where those paths are Stack K's; nothing here can collide with K. wkt's ruleset requires a review; the user's standing merge permission covers admin-merging these.

| Phase | Lands | Depends on |
|---|---|---|
| C1 | switchboard: the contract section, and `tmuxkit selftest` in CI | K10 |
| C2 | hotbar: the same | C1 |
| C3 | wkt: the same | C2 |

- [x] C1: switchboard
- [x] C2: hotbar
- [x] C3: wkt

**C1, C2, C3: one piece's contract.**
- A README section, "Used by tmuxkit", listing the commands from `contract.py` and stating that they change only in a major version.
- A CI job that installs tmuxkit from `git+https://github.com/wmxscott/tmuxkit@main`, puts the piece's checkout first on `PATH`, and runs `tmuxkit selftest`.
- `gh-harden` is re-run on that repo with the new job name.

*Shippable when:* the new job is green and required; a deliberately renamed command in a test branch fails it.
*Split seam:* none needed.

### Stack R: rollout

- **Base:** `main`
- **Owns:** `stow/tmux/**`, `stow/brew/**`
- **Independent of:** C
- **Depends on:** K, P

The stack is in `wmxscott/dotfiles`, which commits through `git app` and `gh app-auth exec`.

| Phase | Lands | Depends on |
|---|---|---|
| R1 | dotfiles: tmuxkit in the Brewfile, and `stow/tmux` as the starter file plus overrides | K11, P1 |

- [x] R1: dotfiles

**R1: dotfiles.**
- `tmuxkit` in `stow/brew/.Brewfile`.
- `stow/tmux/.config/tmux/tmux.conf` becomes the starter file:
  - `@tmuxkit-resume-agents on`;
  - the load line;
  - whatever the user's current config does that tmuxkit doesn't, kept as plain tmux below it.
- `theme.conf` and `scripts/` leave the dotfiles.
- **Before the PR:** load the new file on a scratch server and diff its `list-keys` and `show -g` against the current config's. Every difference is either expected and listed in the PR, or fixed.
- Restow with `dotf`.

*Shippable when:* the diff is clean or explained, and after `prefix R` in the user's tmux, `tmuxkit doctor` reports no problems. The user does the reload.
*Split seam:* none needed.

## Forest from the trees

### Challenge

There's no advisor tool in this session, so here is the strongest case against the sequence, argued myself.

- **The case:**
  - Stack K lands ten PRs before anything the user runs changes.
  - The riskiest calls (S12's bar guard, S13's colour switch, hotbar's wrap order) sit in K5 to K7. A wrong call there would surface only at R1, when the user's real config is replaced.
  - Meanwhile the one change that fixes something the user already suffers from, sidebars dying after upgrades, could wait behind all of it.
- **What it surfaced:**
  1. P1 is a peer stack with no dependency, so it can land first and ship on its own. The upgrade fix reaches the user before tmuxkit exists.
  2. K5, K6 and K7 each test against a scratch server loaded the way the user's tmux is (pty client, pyte render). R1's scratch-server diff of `list-keys` and `show -g` against the current config catches any drift before the user's file changes.
  3. `selftest` (K10) comes before the README and release, so 1.0.0 ships with its own regression net already in CI.
- **Considered and rejected:** merging K3 and K4. The keys are the core and the cheatsheet is a reader of them, so keeping them apart keeps a cheatsheet slip from holding the keys.

### Drift test

1. **If every phase after this one were cancelled, would the user's tmux still be exactly as it is today?** Until R1, tmuxkit must change nothing in their running setup. P1 must only make it more robust.
2. **Does this PR serve "the user's setup as one package, changed by switches plus plain tmux, that upgrades can't break", or is it adding something the design ruled out?** Examples of the latter: taking over windows, starting agents by default, a TOML config, or a feature from workmux beyond the two named.

## Not doing

- **wkt copying ignored files and a setup hook:** deferred to its own small design and plan in wkt. The design says it lands on its own schedule and isn't a blocker, and the config shape is wkt's call.
- **Codex and Pi resume rules:** deferred until each agent's `--continue` equivalent is checked (S6).
- **A restored session that holds only a sidebar taking a worktree's name:** deferred to a fix in switchboard or wkt (the design's "Open, for later").
- **muxum, a projects list, Herdr support, the mouse beyond tmux's own, terminals other than tmux, tmux before 3.8:** out of scope (S2).
- **The `t <host>` helper:** stays in the user's dotfiles (S15).
- **`doctor` editing agents' config files:** rejected (S7).

## Log

- 2026-12-04: repo created and bootstrapped with `gh-harden` (CODEOWNERS `5442426`); plan written from the approved design.
- 2026-12-04: K1 landed as #2; gh-harden re-run to require the five CI checks.
- 2026-12-04: P1 landed as switchboard#40, released as switchboard 1.7.0 (tap#30).
- 2026-12-04: K2 landed as #3.
- 2026-12-04: K3 landed as #4.
- 2026-12-04: K4 landed as #5.
- 2026-12-04: K5 landed as #6.
- 2026-12-05: K6 landed as #7.
- 2026-12-05: K7 landed as #8; `switchboard sidebar` added to the contract (resurrect relaunches it).
- 2026-12-05: K8 landed as #9. Fact: tmux 3.8 loads both `~/.tmux.conf` and the XDG file (that one first), not one instead of the other; `setup` warns accordingly.
- 2026-12-05: K9 landed as #10.
- 2026-12-06: K6 amended: popup titles, the w/W popup folder from the sidebar, the light/dark theme hooks; switchboard tested with 1.8.0.
- 2026-12-06: K10 landed as #12; the Linux CI job installs Homebrew's tmux so selftest really runs there.
- 2026-12-06: K11 landed as #13; released as tmuxkit 1.0.0.
- 2026-12-06: K7 amended: tmuxkit keeps continuum's autosave in status-right on the default socket when continuum skips it (user).
- 2026-12-06: C1 landed as switchboard#42, C2 as hotbar#13, C3 as wkt#23; `tmuxkit selftest` is a required check in all three (`gh-harden` re-run).
- 2026-12-06: R1 landed as dotfiles#59: `tmux.conf` is the starter file (`@tmuxkit-resume-agents on` and the load line), `theme.conf` and `scripts/` removed. After the user's reload and a one-off cleanup of the old config's hooks and options, `tmuxkit doctor` reports no problems.
- 2026-12-06: the prefix ? popup turns off fzf's own border and is titled " Keys " (user); tmuxkit 1.0.2.
- 2026-12-06: the user confirmed every key in their own tmux; doctor reports no problems and autosave advances. Plan done.
