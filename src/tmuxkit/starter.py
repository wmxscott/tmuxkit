"""`tmuxkit setup`: write the starter file, the user's tmux.conf that loads tmuxkit."""

from __future__ import annotations

import itertools
import os
import re
import sys
from datetime import datetime
from pathlib import Path

from tmuxkit import tmux
from tmuxkit.switches import SWITCHES

LOAD_LINE = 'run-shell "tmuxkit init"'
# A run-shell of tmuxkit init, by name or by path, quoted or not, outside a comment.
_LOADS = re.compile(r"""^[ \t]*run(-shell)?[ \t].*\btmuxkit['"]?[ \t]+init(?![\w-])""", re.M)


def path() -> Path:
    config = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(config) / "tmux" / "tmux.conf"


def home_conf() -> Path:
    """tmux loads this as well as the starter file, and before it."""
    return Path.home() / ".tmux.conf"


def loads_tmuxkit(text: str) -> bool:
    return bool(_LOADS.search(text))


def render() -> str:
    lines = [
        "# tmux.conf: tmux reads it when it starts. tmuxkit setup wrote it, and it's yours now:",
        "# tmuxkit never rewrites it. prefix R reloads it, and tmuxkit doctor checks it.",
        "",
        "# tmuxkit's switches, each at its default. Uncomment a line to change it.",
    ]
    for switch in SWITCHES:
        lines += [
            "",
            f"# {switch.description} ({switch.expected()})",
            "# " + tmux.line(("set", "-g", switch.name, switch.default)),
        ]
    lines += [
        "",
        "# Your own status-left, status-right or status-format go here, above the load line,",
        "# and tmuxkit keeps them. Below it, they'd drop continuum's autosave and the toolbar.",
        "",
        LOAD_LINE,
        "",
        "# Plain tmux overrides go below: a later line wins.",
    ]
    return "\n".join(lines) + "\n"


def backup(conf: Path, now: datetime) -> Path:
    stamp = now.strftime("%Y%m%d-%H%M%S")
    for n in itertools.count(1):
        name = f"{conf.name}.{stamp}{'' if n == 1 else f'-{n}'}.bak"
        candidate = conf.with_name(name)
        if not candidate.is_symlink() and not candidate.exists():
            return candidate


def setup(now: datetime | None = None) -> int:
    conf = path()
    try:
        status = write(conf, now or datetime.now())
    except OSError as err:
        print(f"tmuxkit setup: {err}", file=sys.stderr)
        return 1
    if warning := home_warning(conf):
        print("\n".join(warning), file=sys.stderr)
    return status


def home_warning(conf: Path) -> tuple[str, str] | None:
    """What's wrong with a ~/.tmux.conf beside `conf`, and what to do, when there is one."""
    home = home_conf()
    if not (home.is_symlink() or home.exists()):
        return None
    return (
        f"{home} exists, and tmux loads it too, before {conf}: tmuxkit overrides what they share.",
        f"Move what you want to keep from it below the load line in {conf}, then move {home} "
        "aside.",
    )


def write(conf: Path, now: datetime) -> int:
    if conf.exists() and loads_tmuxkit(conf.read_bytes().decode(errors="replace")):
        print(f"{conf} already loads tmuxkit; left as it is.")
        return 0
    conf.parent.mkdir(parents=True, exist_ok=True)
    if conf.is_symlink() or conf.exists():
        moved = backup(conf, now)
        conf.rename(moved)
        print(f"Moved your tmux.conf to {moved}.")
        print("Copy what you want to keep from it below the load line.")
    with conf.open("x", encoding="utf-8") as file:
        file.write(render())
    print(f"Wrote {conf}.")
    print(f"Start tmux to use it. Inside a running tmux, load it with: tmux source-file {conf}")
    print("After that, prefix R reloads it.")
    return 0
