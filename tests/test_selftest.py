from __future__ import annotations

import os
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import ClassVar

import pytest
from scratch import needs_tmux

from tmuxkit import keys, selftest
from tmuxkit.contract import PIECES
from tmuxkit.selftest import ANY, FAIL, OK, SKIP, Check, State
from tmuxkit.tmux import Raw


def test_expected_reads_each_kind_of_command():
    baseline = State({}, {"theme": "detect"}, {})
    commands = [
        ("bind-key", "-T", "root", "M-k", Raw('send-keys "x"')),
        ("bind-key", "C-a", "send-prefix"),
        ("unbind-key", "C-b"),
        ("unbind-key", "-q", "-T", "resize", "h"),
        ("set", "-g", "mouse", "on"),
        ("set", "-s", "escape-time", "10"),
        ("set", "-gu", "theme"),
        ("set", "-gu", "@resurrect-dir"),
        ("set", "-goq", "@attention", ""),
        ("set-hook", "-g", "session-created[90]", 'run-shell -b "x"'),
        ("set-hook", "-gu", "session-closed[90]"),
        ("run-shell", "tmuxkit plugins"),
    ]
    assert selftest.expected(commands, baseline) == State(
        {
            ("root", "M-k"): 'send-keys "x"',
            ("prefix", "C-a"): "send-prefix",
            ("prefix", "C-b"): None,
            ("resize", "h"): None,
        },
        {
            "mouse": "on",
            "escape-time": "10",
            "theme": "detect",
            "@resurrect-dir": None,
            "@attention": ANY,
        },
        {"session-created[90]": 'run-shell -b "x"', "session-closed[90]": None},
    )


def test_a_later_command_wins():
    commands = [("bind-key", "-T", "prefix", "c", "new-window -a"), *selftest.OVERRIDES]
    want = selftest.expected(commands, State({}, {}, {}))
    assert want.keys[("prefix", "c")] == "new-window"


def test_expected_refuses_a_command_it_cant_check():
    with pytest.raises(ValueError, match="new-session"):
        selftest.expected([("new-session", "-d")], State({}, {}, {}))


def test_a_matching_state_has_no_differences():
    want = State({("prefix", "c"): "new-window"}, {"mouse": "on", "@a": ANY}, {"h[1]": None})
    got = State({("prefix", "c"): "new-window"}, {"mouse": "on", "@a": "x"}, {})
    assert all(not detail for _, _, detail in selftest.differences(want, got))


def test_a_difference_shows_expected_and_actual():
    want = State({("prefix", "g"): "choose-tree -Z", ("prefix", "b"): None}, {"@a": ANY}, {})
    got = State({("prefix", "g"): "choose-tree -Zs"}, {"@a": None}, {})
    found = {label: detail for label, _, detail in selftest.differences(want, got)}
    assert found["key bindings"] == [
        "prefix g",
        "  expected: choose-tree -Z",
        "  actual:   choose-tree -Zs",
    ]
    assert found["options"] == ["@a", "  expected: set", "  actual:   unset"]


def test_render_indents_the_detail():
    check = Check(FAIL, "keys differ", ("prefix g", "  expected: a"))
    assert selftest.render(check) == "FAIL keys differ\n     prefix g\n       expected: a"
    assert selftest.render(Check(OK, "fine")) == "ok   fine"


def test_every_switch_has_a_non_default_value_in_the_first_load():
    (_, off), (_, at) = selftest.LOADS
    from tmuxkit.switches import SWITCHES

    for switch in SWITCHES:
        assert off[switch.name] != switch.default
        assert switch.allows(off[switch.name])
        assert at[switch.name] == switch.default


def test_every_contract_command_has_a_harmless_form():
    for piece in PIECES:
        for command in piece.commands:
            assert command in selftest.HARMLESS, command


def fake(folder: Path, name: str, script: str) -> None:
    folder.mkdir(exist_ok=True)
    (folder / name).write_text(f"#!/bin/sh\n{script}\n", encoding="utf-8")
    (folder / name).chmod(0o755)


def test_an_old_tmux_is_skipped(monkeypatch, capsys, tmp_path):
    fake(tmp_path, "tmux", "echo 'tmux 3.4'")
    monkeypatch.setenv("PATH", str(tmp_path))
    assert selftest.run() == 0
    out = capsys.readouterr().out
    assert out.startswith(SKIP)
    assert "tmux 3.4 is older than 3.8" in out


def test_no_tmux_is_skipped(monkeypatch, capsys, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))
    assert selftest.run() == 0
    assert "tmux isn't on PATH" in capsys.readouterr().out


class Recorded(selftest.Scratch):
    made: ClassVar[list[selftest.Scratch]] = []

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        Recorded.made.append(self)


def gone(server: selftest.Scratch) -> bool:
    result = subprocess.run(
        ["tmux", "-L", server.name, "list-sessions"], capture_output=True, env=server.env
    )
    return result.returncode != 0 and not server.socket.exists()


@needs_tmux
@pytest.mark.parametrize("raised", [KeyboardInterrupt, RuntimeError])
def test_the_server_and_its_folder_go_even_when_interrupted(monkeypatch, capsys, raised):
    Recorded.made = []
    monkeypatch.setattr(selftest, "Scratch", Recorded)

    def stop(*args, **kwargs):
        raise raised("stopped")

    monkeypatch.setattr(selftest, "load", stop)
    assert selftest.run() == (130 if raised is KeyboardInterrupt else 1)
    (server,) = Recorded.made
    assert server.socket.name == server.name
    assert gone(server)
    assert not server.base.exists()
    if raised is RuntimeError:
        assert "FAIL selftest stopped: stopped" in capsys.readouterr().out


@needs_tmux
def test_selftest_passes(monkeypatch, capsys):
    Recorded.made = []
    monkeypatch.setattr(selftest, "Scratch", Recorded)
    status = selftest.run()
    out = capsys.readouterr().out
    assert status == 0, out
    assert FAIL not in out
    assert "every switch off its default: tmuxkit init loaded without a problem" in out
    assert "every switch at its default: the overrides below the load line win" in out
    assert gone(Recorded.made[0])
    assert not Recorded.made[0].base.exists()


@needs_tmux
def test_a_broken_binding_fails_with_a_diff(monkeypatch, capsys):
    broken = tuple(
        binding._replace(command="choose-tree -Zs") if binding.key == "g" else binding
        for binding in keys.KEYS
    )
    monkeypatch.setattr(keys, "KEYS", broken)
    status = selftest.run()
    out = capsys.readouterr().out
    assert status == 1
    assert "FAIL every switch at its default: key bindings against tmuxkit's data, 1 of" in out
    assert (
        "     prefix g\n       expected: choose-tree -Zs\n       actual:   choose-tree -Z\n" in out
    )


@needs_tmux
def test_a_piece_not_on_path_is_skipped_and_one_on_it_runs(tmp_path):
    folder = tmp_path / "bin"
    fake(
        folder,
        "wkt",
        'case "$1" in --version) echo "wkt 9.0.0";; --help) echo "wkt [--tmux]";; esac',
    )
    (folder / "tmux").symlink_to(shutil.which("tmux"))
    server = selftest.Scratch(f"tmuxkit-test-{uuid.uuid4().hex[:12]}", tmp_path / "base")
    server.env["PATH"] = os.pathsep.join((str(folder), "/usr/bin", "/bin"))
    try:
        server.start()
        found = {check.text: check.status for check in selftest.contract(server)}
    finally:
        server.kill()
    assert found.pop("wkt --version: wkt 9.0.0") == OK
    assert found.pop("wkt --tmux: needs a terminal, so only wkt --help ran") == OK
    for piece in PIECES[:2]:
        for command in piece.commands:
            assert found.pop(f"{command}: {piece.name} isn't on PATH") == SKIP
    assert not found
