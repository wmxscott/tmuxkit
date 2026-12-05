"""Calling tmux, and writing tmux commands as lines of a config file."""

from __future__ import annotations

import re
import subprocess

Command = tuple[str, ...]

_BARE = re.compile(r"[\w@+=:,./\[\]-]+", re.ASCII)


class TmuxError(Exception):
    pass


def run(*args: str, timeout: float | None = 30) -> str:
    """Runs one tmux command against the server in $TMUX, and gives its output."""
    argv = [arg[:-1] + "\\;" if arg.endswith(";") else arg for arg in args]
    result = subprocess.run(
        ["tmux", *argv],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if result.returncode:
        raise TmuxError(result.stderr.strip() or f"tmux {args[0]} failed")
    return result.stdout


class Raw(str):
    """Text already in tmux's syntax, such as a command as `list-keys` shows it, which `line`
    writes as it is."""


def quote(arg: str) -> str:
    """`arg` as one word of a tmux config file, taken literally."""
    if isinstance(arg, Raw) or _BARE.fullmatch(arg):
        return arg
    return "'" + arg.replace("'", "'\"'\"'") + "'"


def line(command: Command) -> str:
    return " ".join(quote(arg) for arg in command)
