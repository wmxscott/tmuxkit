"""The contract: the piece commands tmuxkit calls, which change only in a piece's major version."""

from __future__ import annotations

import re

from test_switches import DEFAULTS

from tmuxkit import contract, loader, switches

PLACEHOLDERS = {"<pane>": "#{pane_id}", "<session>": "#{q:session_name}"}
CALL = re.compile(r"(?<!command -v )\b(switchboard|hotbar|wkt)\b((?: [-\w#:][-\w#{}:]*)*)")


def rendered_calls() -> set[str]:
    """With every switch at its default, and with the sidebar pinned, which only that calls."""
    pinned = {**DEFAULTS, "@tmuxkit-pin-sidebar": "on"}
    lines = [*loader.render(DEFAULTS).splitlines(), *loader.render(pinned).splitlines()]
    text = "\n".join(line for line in lines if not line.startswith("#"))
    # A resurrect process rule is "<what to match>-><command>"; only the command is a call.
    text = re.sub(r'"~?[^"]*->', '"', text)
    return {found[0] for found in CALL.finditer(text)}


def written(command: str) -> str:
    for placeholder, value in PLACEHOLDERS.items():
        command = command.replace(placeholder, value)
    return command


def test_the_contract_is_the_plans():
    assert {piece.name: piece.commands for piece in contract.PIECES} == {
        "switchboard": (
            "switchboard",
            "switchboard sidebar --toggle <pane>",
            "switchboard sidebar",
            "switchboard seen <session>",
            "switchboard refresh",
            "switchboard --version",
            "switchboard sidebar --pin",
            "switchboard sidebar --unpin",
        ),
        "hotbar": ("hotbar init", "hotbar --version"),
        "wkt": ("wkt --tmux", "wkt --version"),
    }


def test_each_piece_has_its_switch_and_a_tested_version():
    assert [piece.switch for piece in contract.PIECES] == [
        "@tmuxkit-sidebar",
        "@tmuxkit-hotbar",
        "@tmuxkit-wkt",
    ]
    assert all(piece.switch in switches.BY_NAME for piece in contract.PIECES)
    assert {piece.name: piece.tested_with for piece in contract.PIECES} == {
        "switchboard": "1.17.2",
        "hotbar": "1.0.1",
        "wkt": "2.5.0",
    }


def test_every_piece_command_tmuxkit_calls_is_in_the_contract_and_the_other_way_round():
    called = {
        written(command)
        for piece in contract.PIECES
        for command in piece.commands
        if not command.endswith(" --version")
    }
    assert rendered_calls() == called
