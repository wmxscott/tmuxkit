#!/usr/bin/env bash
# Records the README demo on a stage from demo/setup.sh: demo/record.sh <stage> <output.mp4>
# The agents are real, so takes differ. Trust the stage's folders in Claude Code and Codex first.
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd -P)
stage=$(cd "$1" && pwd -P)
output=$2
tm() { "$here/tmux.sh" "$stage" "$@"; }
say() {
  tm send-keys -t "$1" -l "$2"
  sleep 0.6
  tm send-keys -t "$1" Enter
}
sidebar() { tm list-panes -t "=skylark/storm-alerts:" -F '#{@switchboard-sidebar}' 2>/dev/null | grep -q .; }

tm kill-server 2>/dev/null || true
sleep 1
rm -f "$stage/state/switchboard/state.json"
git -C "$stage/code/moonbase/main" restore .
if [[ -d "$stage/code/skylark/storm-alerts" ]]; then
  git -C "$stage/code/skylark/main" worktree remove "$stage/code/skylark/storm-alerts"
  git -C "$stage/code/skylark/main" branch -qD storm-alerts
fi

open() { tm new-session -d -x 116 -y 34 -s "$1" -n "$2" -c "$stage/code/$3"; }
open skylark/main zsh skylark/main
open moonbase/main claude moonbase/main
open papertrail/main agents papertrail/main
pi=$(tm split-window -d -h -P -F '#{pane_id}' -t "=papertrail/main:" -c "$stage/code/papertrail/main")
sleep 2
tm send-keys -t "=moonbase/main:" "clear; claude" Enter
tm send-keys -t "=papertrail/main:" "clear; codex" Enter
tm send-keys -t "$pi" "clear; pi" Enter
sleep 9
tm send-keys -t "=papertrail/main:" Escape

direct() {
  until sidebar; do sleep 0.2; done
  sleep 1
  say "=moonbase/main:" "Read src/oxygen.js. Once you have read it, ask me one question with your question tool: how often should solar storms hit? Give 3 options. Then add storms that drain extra oxygen, in under 12 lines."
  say "=papertrail/main:" "Read search.go and README.md, then suggest how to make the search ignore case and typos. Reply in 4 short bullets. Do not edit files."
  while sidebar; do sleep 0.2; done
  say "$pi" "Read README.md and search.go, then list 3 edge cases the search misses, one short line each."
}
direct &
director=$!
trap 'kill "$director" 2>/dev/null || true' EXIT

tape=$(mktemp -d)/demo.tape
sed -e "s|@TMUX@|$here/tmux.sh $stage|" -e "s|@OUTPUT@|$output|" "$here/demo.tape" >"$tape"
vhs "$tape"
