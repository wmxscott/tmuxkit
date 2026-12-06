"""Command-line interface."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from tmuxkit import __version__, cheatsheet, doctor, loader, plugins, scrollback, selftest, starter


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="tmuxkit",
        description="An opinionated tmux setup for git worktrees and coding agents.",
    )
    parser.add_argument("-V", "--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", metavar="<command>")
    commands.add_parser(
        "setup",
        help="write the starter tmux.conf that loads tmuxkit, once",
        description="Write $XDG_CONFIG_HOME/tmux/tmux.conf (~/.config/tmux/tmux.conf): the "
        "switches, commented out at their defaults, then the load line. A file there already "
        "is moved aside first, unless it loads tmuxkit, when it is left alone.",
    )
    commands.add_parser(
        "init",
        help='load tmuxkit; tmux.conf runs it: run-shell "tmuxkit init"',
        description="Load tmuxkit into the tmux server it runs inside, as the @tmuxkit-* "
        "switches set above it in tmux.conf say.",
    )
    keys = commands.add_parser(
        "keys",
        help="print tmuxkit's keys, as prefix ? shows them",
        description="Print the keys tmuxkit binds, as the switches leave them.",
    )
    keys.add_argument(
        "--colour", "--color", action="store_true", help="colour it even when not a terminal"
    )
    shown = commands.add_parser(
        "scrollback",
        help="show a pane's scrollback in $EDITOR; prefix e runs it",
        description="Show a pane's whole scrollback in $EDITOR, in a popup on a client, at its "
        "last line of output.",
    )
    shown.add_argument("pane", help="the pane, as tmux names it, such as %%3")
    shown.add_argument("client", help="the client to show the popup on")
    commands.add_parser(
        "plugins",
        help="install and load tmux-resurrect and tmux-continuum; tmuxkit init runs it",
        description="Clone tmux-resurrect and tmux-continuum at their pinned tags where they "
        "are missing, into $TMUX_PLUGIN_DIR or $XDG_DATA_HOME/tmux/plugins, then load them.",
    )
    commands.add_parser(
        "doctor",
        help="check tmuxkit's setup, and print a command to fix each problem",
        description="Check tmux, fzf, the pieces, the starter file, the switches, the bar, other "
        "tmux servers, and each agent's switchboard hooks. It only reads, and exits 1 if anything "
        "is a problem.",
    )
    commands.add_parser(
        "selftest",
        help="check tmuxkit and the pieces' commands on a scratch tmux server",
        description="Load tmuxkit on a throwaway tmux server, check it against tmuxkit's data, "
        "and run the pieces' commands there. It exits 1 on any failure, and skips on tmux < 3.8.",
    )
    args = parser.parse_args(argv)
    if args.command == "setup":
        return starter.setup()
    if args.command == "init":
        return loader.init()
    if args.command == "keys":
        colour = args.colour or sys.stdout.isatty()
        sys.stdout.write(cheatsheet.render(cheatsheet.settings(), colour))
        return 0
    if args.command == "selftest":
        return selftest.run()
    if args.command == "doctor":
        return doctor.run()
    if args.command == "plugins":
        return plugins.load()
    if args.command == "scrollback":
        return scrollback.show(args.pane, args.client)
    parser.print_help()
    return 0
