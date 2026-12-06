"""`tmuxkit plugins`: resurrect and continuum, cloned at exactly their pinned tags, then loaded."""

from __future__ import annotations

import contextlib
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from tmuxkit import colours, loader, persistence, switches, tmux


def folder() -> Path:
    if found := os.environ.get("TMUX_PLUGIN_DIR"):
        return Path(found)
    data = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share"
    return Path(data) / "tmux" / "plugins"


def git(*args: str) -> str | None:
    """git's output, or None when it fails."""
    try:
        result = subprocess.run(
            ["git", *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return None if result.returncode else result.stdout


def install(repo: str, tag: str, checkout: Path) -> bool:
    if (git("-C", str(checkout), "describe", "--tags", "--exact-match") or "").strip() == tag:
        return True
    shutil.rmtree(checkout, ignore_errors=True)
    url = f"https://github.com/{repo}"
    return git("clone", "-q", "--depth", "1", "--branch", tag, url, str(checkout)) is not None


def keep_autosave(settings: switches.Settings, status_right: str, continuum: Path) -> str:
    socket = os.environ["TMUX"].partition(",")[0]
    guarded = persistence.guard(settings, status_right, Path(os.path.abspath(continuum)), socket)
    if guarded is None:
        return status_right
    if not tmux.run("show-options", "-gqv", persistence.LAST_SAVE).strip():
        tmux.run("set", "-g", persistence.LAST_SAVE, str(int(time.time())))
    tmux.run("set", "-g", "status-right", guarded)
    return guarded


def load() -> int:
    if not os.environ.get("TMUX"):
        print("tmuxkit plugins runs inside tmux; tmuxkit init runs it", file=sys.stderr)
        return 1
    problems = []
    try:
        settings, _ = switches.read()
        failed = []
        installed = {}
        for repo, tag in persistence.PLUGINS:
            name = repo.partition("/")[2]
            checkout = folder() / name
            if not install(repo, tag, checkout):
                failed.append(f"{name} {tag}")
                continue
            installed[name] = checkout
            for script in sorted(checkout.glob("*.tmux")):
                # Not captured: continuum leaves its restore running in the background.
                silent = subprocess.DEVNULL
                subprocess.run([script], stdin=silent, stdout=silent, stderr=silent)
        if failed:
            problems.append(f"couldn't install {', '.join(failed)}")
        current = tmux.run("show-options", "-gv", "status-right").removesuffix("\n")
        if continuum := installed.get("tmux-continuum"):
            current = keep_autosave(settings, current, continuum)
        if current != settings.get("status-right") and colours.ours(settings, "status-right"):
            # The save is now in front; record that as tmuxkit's, or the next init
            # would take status-right for the user's.
            tmux.run("set", "-g", colours.record("status-right"), current)
    except Exception as err:
        problems.append(str(err))
    if problems:
        with contextlib.suppress(Exception):
            loader.say(f"tmuxkit: {'; '.join(problems)}; run tmuxkit doctor")
    return 0
