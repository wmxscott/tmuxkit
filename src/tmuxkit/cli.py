"""Command-line interface."""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from tmuxkit import __version__, loader


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="tmuxkit",
        description="An opinionated tmux setup for git worktrees and coding agents.",
    )
    parser.add_argument("-V", "--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", metavar="<command>")
    commands.add_parser(
        "init",
        help='load tmuxkit; tmux.conf runs it: run-shell "tmuxkit init"',
        description="Load tmuxkit into the tmux server it runs inside, as the @tmuxkit-* "
        "switches set above it in tmux.conf say.",
    )
    args = parser.parse_args(argv)
    if args.command == "init":
        return loader.init()
    parser.print_help()
    return 0
