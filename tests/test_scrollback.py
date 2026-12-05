"""`tmuxkit scrollback`: a pane's whole scrollback in $EDITOR, in a popup, at its last line."""

from __future__ import annotations

import pytest
from scratch import needs_tmux, starter, wait_for

from tmuxkit import scrollback


@pytest.mark.parametrize(
    ("captured", "kept"),
    [
        ("a\nb\n", "a\nb\n"),
        ("a\n\n\n", "a\n"),
        ("a\n\nb\n\n", "a\n\nb\n"),
        ("a\n \t\nb\n  \n\t\n", "a\n\nb\n"),
        ("\n\na\n", "\n\na\n"),
        ("", ""),
        ("\n \n", ""),
    ],
)
def test_blank_rows_below_the_last_output_are_dropped(captured, kept):
    assert scrollback.trim(captured) == kept


@needs_tmux
def test_prefix_e_opens_the_scrollback_in_the_editor_and_removes_its_file(server, client, tmp_path):
    shown = tmp_path / "shown"
    editor = tmp_path / "editor"
    editor.write_text(f'#!/bin/sh\necho "$1" >"{shown}.args"\ncp "$2" "{shown}"\n')
    editor.chmod(0o755)
    temp = tmp_path / "tmp"
    temp.mkdir()
    server.env["TMPDIR"] = str(temp)
    server("set-environment", "-g", "EDITOR", str(editor))
    server("set-environment", "-g", "TMPDIR", str(temp))
    server("set", "-g", "default-shell", "/bin/sh")
    server.load(starter())
    server("new-window", "printf 'one\\n\\ntwo\\n'; exec cat")
    wait_for(lambda: "two" in server("capture-pane", "-p"))
    client.press("C-a", "e")
    wait_for(lambda: shown.exists() and shown.read_text())
    assert shown.read_text() == "one\n\ntwo\n"
    assert (tmp_path / "shown.args").read_text() == "+\n"
    wait_for(lambda: not any(temp.iterdir()))
