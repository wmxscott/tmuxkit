#!/usr/bin/env bash
# Runs tmux on the demo's own server: demo/tmux.sh <stage> <tmux arguments>
set -euo pipefail
stage=$(cd "$1" && pwd -P)
shift
exec env -i \
  HOME="$stage/home" ZDOTDIR="$stage/home" USER=sky SHELL=/bin/zsh LANG=en_US.UTF-8 \
  TERM=xterm-256color COLORTERM=truecolor \
  PATH="$stage/bin:$PATH" EDITOR=nvim \
  XDG_CONFIG_HOME="$stage/config" XDG_DATA_HOME="$stage/data" \
  XDG_STATE_HOME="$stage/state" XDG_CACHE_HOME="$stage/cache" \
  SWITCHBOARD_THEME=dark SWITCHBOARD_SOUND= WKT_THEME=dark \
  tmux -L tmuxkit-demo -f "$stage/config/tmux/tmux.conf" "$@"
