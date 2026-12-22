#!/usr/bin/env bash
# Builds the README demo's stage in a new folder: made-up repos, and a home and config of their own.
set -euo pipefail

stage=${1:?usage: demo/setup.sh <new folder>}
mkdir "$stage"
stage=$(cd "$stage" && pwd -P)
mkdir -p "$stage"/{home,config/tmux,config/hotbar,config/lazygit,data,state/tmuxkit,cache,bin,code,origin}
touch "$stage/state/tmuxkit/first-run"

export GIT_CONFIG_GLOBAL="$stage/home/.gitconfig" GIT_CONFIG_NOSYSTEM=1
git config --global user.name "Sky Demo"
git config --global user.email "sky@example.com"
git config --global init.defaultBranch main

cat >"$stage/config/tmux/tmux.conf" <<'EOF'
set -g @tmuxkit-colours dark
set -g @tmuxkit-persist off
run-shell "tmuxkit init"
set -g default-terminal "tmux-256color"
set -as terminal-features ",xterm-256color:RGB"
set -g default-command "zsh -i"
set -g base-index 1
set -g automatic-rename off
set -g allow-rename off
EOF

cat >"$stage/config/hotbar/config.toml" <<'EOF'
theme = "dark"

[[tools]]
id = "lazygit"
key = "g"
title = "lazygit"
command = ["lazygit"]
icon = ""
color = "green"
width = "90%"
height = "90%"

[[tools]]
id = "nvim"
key = "n"
title = "nvim"
command = ["nvim", "."]
icon = ""
color = "teal"

[[tools]]
id = "top"
key = "b"
title = "top"
command = ["top"]
icon = ""
color = "peach"
EOF

cat >"$stage/config/lazygit/config.yml" <<'EOF'
disableStartupPopups: true
update:
  method: never
gui:
  nerdFontsVersion: "3"
EOF

cat >"$stage/home/.zshrc" <<'EOF'
autoload -Uz vcs_info
zstyle ':vcs_info:git:*' formats ' %F{magenta}%b%f'
precmd() { vcs_info }
setopt PROMPT_SUBST
PROMPT='%F{blue}%B${${PWD:h}:t}%b%f${vcs_info_msg_0_} %F{green}❯%f '
EOF

hook() { printf '[{"hooks":[{"type":"command","command":"switchboard hook %s"}]}]' "$1"; }
{
  printf '{"theme":"dark","editorMode":"normal","hooks":{'
  sep=""
  for event in SessionStart UserPromptSubmit PreToolUse PostToolUse PostToolUseFailure \
    PermissionRequest Notification Stop StopFailure SubagentStop TeammateIdle SessionEnd; do
    printf '%s"%s":%s' "$sep" "$event" "$(hook "$event")"
    sep=,
  done
  printf '}}\n'
} >"$stage/config/claude.json"

# The agents keep the real home and user name, which their saved logins need.
wrap() {
  local bin
  bin=$(command -v "$1")
  printf '#!/bin/sh\nexec env -u XDG_CONFIG_HOME -u XDG_DATA_HOME -u XDG_STATE_HOME -u XDG_CACHE_HOME -u ZDOTDIR CLAUDE_CODE_HIDE_ACCOUNT_INFO=1 CLAUDE_CODE_HIDE_CWD=1 HOME=%q USER=%q %q %s "$@"\n' \
    "$HOME" "$USER" "$bin" "$2" >"$stage/bin/$1"
  chmod +x "$stage/bin/$1"
}
toolkit="$HOME/.pi/agent/git/github.com/wmxscott/ai-toolkit/pi"
wrap claude "--setting-sources project --settings '$stage/config/claude.json' --strict-mcp-config --model sonnet --effort low"
wrap codex "--no-daemon -s read-only -c model_reasoning_effort=low"
wrap pi "--offline --no-extensions -e '$toolkit/extensions/switchboard.ts' --theme '$toolkit/themes/catppuccin-macchiato.json' --use-theme catppuccin-macchiato --no-skills --no-context-files --tools read,grep,find,ls --model gpt-5.6-luna --thinking low"

# Homebrew's fzf, not a wrapper of the user's that brings its own colours.
ln -s "$(brew --prefix)/bin/fzf" "$stage/bin/fzf"

repo() {
  git init -q "$stage/code/$1"
  cd "$stage/code/$1"
}
save() {
  git add -A
  git commit -qm "$1"
}
adopt() {
  git clone -q --bare . "$stage/origin/$1.git"
  git remote add origin "$stage/origin/$1.git"
  git fetch -q
  git branch -q --set-upstream-to=origin/main main
  git remote set-head origin main
  wkt adopt </dev/null
}

repo skylark
mkdir src tests
cat >README.md <<'EOF'
# skylark

A tiny weather app for the terminal.
EOF
cat >src/forecast.py <<'EOF'
"""Turns raw readings into a forecast."""


def celsius(kelvin):
    return round(kelvin - 273.15, 1)


def forecast(readings):
    warmest = max(readings, key=lambda r: r["temp"])
    return {
        "high": celsius(warmest["temp"]),
        "rain": any(r["rain"] > 0 for r in readings),
    }
EOF
save "Add the forecast"
cat >src/cache.py <<'EOF'
"""Keeps the last forecast for each city."""

import time

TTL = 600
_cache = {}


def get(city):
    entry = _cache.get(city)
    if entry and time.time() - entry[0] < TTL:
        return entry[1]


def put(city, value):
    _cache[city] = (time.time(), value)
EOF
save "Cache each city's forecast"
cat >tests/test_forecast.py <<'EOF'
from src.forecast import celsius


def test_celsius():
    assert celsius(273.15) == 0
EOF
save "Test the unit conversion"
adopt skylark

repo moonbase
mkdir src
cat >README.md <<'EOF'
# moonbase

A game about running a very small moon base.
EOF
cat >src/oxygen.js <<'EOF'
export function breathe(base, crew) {
  const used = crew.length * 0.84;
  base.oxygen -= used;
  if (base.oxygen < 0) base.oxygen = 0;
  return base.oxygen;
}
EOF
save "Let the crew breathe"
cat >src/rover.js <<'EOF'
export function drive(rover, metres) {
  const cost = metres / 100;
  if (rover.battery < cost) return false;
  rover.battery -= cost;
  rover.x += metres;
  return true;
}
EOF
save "Add the rover"
adopt moonbase

repo papertrail
cat >README.md <<'EOF'
# papertrail

Finds the receipt you were sure you kept.
EOF
cat >search.go <<'EOF'
package papertrail

import "strings"

func Search(receipts []string, query string) []string {
	var found []string
	for _, r := range receipts {
		if strings.Contains(r, query) {
			found = append(found, r)
		}
	}
	return found
}
EOF
save "Search receipts"
adopt papertrail

echo "stage ready in $stage"
