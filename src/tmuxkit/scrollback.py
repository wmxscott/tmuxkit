"""`tmuxkit scrollback`: a pane's whole scrollback in $EDITOR, in a popup, at its last line."""

from __future__ import annotations

import shlex
import sys
import tempfile
from pathlib import Path

from tmuxkit import tmux


def trim(captured: str) -> str:
    """`captured` without the blank rows below its last output, or the editor opens on an empty
    screen. Rows of only spaces and tabs count as blank, and are kept empty."""
    lines = [line if line.strip(" \t") else "" for line in captured.splitlines()]
    while lines and not lines[-1]:
        lines.pop()
    return "".join(f"{line}\n" for line in lines)


def show(pane: str, client: str) -> int:
    fd, name = tempfile.mkstemp(prefix="tmux-scrollback.")
    try:
        with open(fd, "w", encoding="utf-8") as file:
            file.write(trim(tmux.run("capture-pane", "-p", "-J", "-S", "-", "-t", pane)))
        editor = f'"${{EDITOR:-nvim}}" + {shlex.quote(name)}'
        tmux.run(
            "display-popup", "-c", client, "-E", "-w", "90%", "-h", "90%", editor, timeout=None
        )
    except tmux.TmuxError as err:
        print(f"tmuxkit scrollback: {err}", file=sys.stderr)
        return 1
    finally:
        Path(name).unlink(missing_ok=True)
    return 0
