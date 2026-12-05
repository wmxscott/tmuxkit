"""Command-line interface."""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from tmuxkit import __version__


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="tmuxkit",
        description="An opinionated tmux setup for git worktrees and coding agents.",
    )
    parser.add_argument("-V", "--version", action="version", version=f"%(prog)s {__version__}")
    parser.parse_args(argv)
    parser.print_help()
    return 0
