"""The commands tmuxkit calls in each piece. Each piece changes them only in a major version, and
runs `tmuxkit selftest` in its CI to hold to that."""

from __future__ import annotations

from typing import NamedTuple

from tmuxkit.keys import HOTBAR, SIDEBAR, WKT


class Piece(NamedTuple):
    name: str
    switch: str
    # As tmuxkit calls them; <pane> and <session> stand for what tmux fills in.
    commands: tuple[str, ...]
    # The lowest version tmuxkit is tested with.
    tested_with: str


PIECES = (
    Piece(
        "switchboard",
        SIDEBAR,
        (
            "switchboard",
            "switchboard sidebar --toggle <pane>",
            # resurrect relaunches a saved sidebar with it.
            "switchboard sidebar",
            "switchboard seen <session>",
            "switchboard refresh",
            "switchboard --version",
            "switchboard sidebar --pin",
            "switchboard sidebar --unpin",
        ),
        # The first whose pinned sidebars keep their width as a new session's window grows.
        "1.17.2",
    ),
    Piece("hotbar", HOTBAR, ("hotbar init", "hotbar --version"), "1.0.1"),
    # The first whose picker renames a worktree with Ctrl-R.
    Piece("wkt", WKT, ("wkt --tmux", "wkt --version"), "2.5.0"),
)
