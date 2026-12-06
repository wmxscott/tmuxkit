"""`tmuxkit keys`, `prefix ?`, and the cheatsheet popup on the first load."""

from __future__ import annotations

import os
import pty
import subprocess
import time

import pytest
from scratch import SCRIPT, Client, needs_tmux, starter, wait_for
from test_switches import DEFAULTS

from tmuxkit import cheatsheet, keys

HERDR = "@tmuxkit-herdr-keys"
SHOWN = "prefix; press twice to send it"
TABLES = {
    "root": "without the prefix",
    "copy-mode-vi": "in copy mode",
    "resize": "in resize mode",
}


def rows(text: str) -> tuple[str, list[tuple[str, str, str, str]], str]:
    """The first line, every key as (group, table heading, key, description), and the last
    line."""
    first, *body, last = text.splitlines()
    listed = []
    group = table = ""
    for line in body:
        if line.startswith("    "):
            key, description = line.split(maxsplit=1)
            listed.append((group, table, key, description))
        elif line.startswith("  "):
            table = line.strip()
        elif line:
            group = line
    return first, listed, last


def expected(settings, prefix="C-a"):
    return sorted(
        (b.group, {"prefix": f"after {prefix}", **TABLES}[b.table], b.key, b.description)
        for b in keys.KEYS
        if b.switch is None or settings[b.switch] == "on"
    )


def test_it_lists_every_key_in_the_table_and_nothing_else():
    first, listed, last = rows(cheatsheet.render(DEFAULTS))
    assert first.split(maxsplit=1) == ["C-a", SHOWN]
    assert sorted(listed) == expected(DEFAULTS)
    assert last == "C-a :list-keys shows every tmux key"


def test_groups_and_tables_come_in_the_tables_order():
    _, listed, _ = rows(cheatsheet.render(DEFAULTS))
    groups = list(dict.fromkeys(b.group for b in keys.KEYS))
    assert list(dict.fromkeys(group for group, *_ in listed)) == groups
    for group in groups:
        tables = [b.table for b in keys.KEYS if b.group == group]
        headings = [{"prefix": "after C-a", **TABLES}[table] for table in dict.fromkeys(tables)]
        assert list(dict.fromkeys(t for g, t, *_ in listed if g == group)) == headings


def test_with_the_habits_off_they_are_not_listed():
    off = {**DEFAULTS, HERDR: "off", "@tmuxkit-prefix": "C-s"}
    first, listed, last = rows(cheatsheet.render(off))
    assert sorted(listed) == expected(off, "C-s")
    assert keys.HABITS not in {group for group, *_ in listed}
    assert first.startswith("C-s ")
    assert last.startswith("C-s :list-keys")


def test_colour_is_only_added():
    coloured = cheatsheet.render(DEFAULTS, colour=True)
    assert "\x1b[" in coloured
    assert "\x1b[" not in cheatsheet.render(DEFAULTS)


def test_prefix_question_mark_opens_the_cheatsheet_always():
    binding = next(b for b in keys.KEYS if b.key == "?")
    assert (binding.table, binding.switch) == ("prefix", None)
    assert binding.command == f"display-popup {keys.POPUP}"
    assert keys.POPUP == (
        '-E -T " Keys " -h "80%" -w "80%" "tmuxkit keys --colour | fzf --ansi --no-input'
        ' --layout=reverse --border=none --bind q:abort,j:down,k:up"'
    )


def outside_tmux() -> dict[str, str]:
    return {name: value for name, value in os.environ.items() if name != "TMUX"}


def test_tmuxkit_keys_prints_plain_text_to_a_pipe():
    result = subprocess.run([SCRIPT, "keys"], capture_output=True, text=True, env=outside_tmux())
    assert (result.returncode, result.stdout, result.stderr) == (
        0,
        cheatsheet.render(DEFAULTS),
        "",
    )


@pytest.mark.parametrize("flag", ["--colour", "--color"])
def test_tmuxkit_keys_colour_is_coloured_anywhere(flag):
    result = subprocess.run(
        [SCRIPT, "keys", flag], capture_output=True, text=True, env=outside_tmux()
    )
    assert result.stdout == cheatsheet.render(DEFAULTS, colour=True)


def test_tmuxkit_keys_is_coloured_in_a_terminal():
    main, tty = pty.openpty()
    process = subprocess.Popen([SCRIPT, "keys"], stdout=tty, env=outside_tmux())
    os.close(tty)
    output = bytearray()
    while chunk := _read(main):
        output += chunk
    process.wait(timeout=30)
    os.close(main)
    assert b"\x1b[" in output


def _read(fd: int) -> bytes:
    try:
        return os.read(fd, 65536)
    except OSError:
        return b""


@needs_tmux
def test_tmuxkit_keys_inside_tmux_reflects_the_switches(server):
    server.load(starter(f"set -g {HERDR} off", "set -g @tmuxkit-prefix C-s"))
    pid = server("display-message", "-p", "#{pid}").strip()
    env = {**server.env, "TMUX": f"{server.socket},{pid},0"}
    result = subprocess.run([SCRIPT, "keys"], capture_output=True, text=True, env=env)
    off = {**DEFAULTS, HERDR: "off", "@tmuxkit-prefix": "C-s"}
    assert result.stdout == cheatsheet.render(off)


def showing(client: Client) -> bool:
    return SHOWN in "\n".join(client.screen())


def closes(client: Client) -> None:
    wait_for(lambda: not showing(client), timeout=10)


def stays_closed(client: Client) -> None:
    """Watches for as long as a popup takes to open, since a background job opens it."""
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        assert not showing(client)


@pytest.fixture
def sh(server):
    server("set", "-g", "default-shell", "/bin/sh")
    return server


@needs_tmux
@pytest.mark.parametrize("close", ["q", "\x1b"])
def test_prefix_question_mark_opens_a_popup_that_q_and_escape_close(sh, client, close):
    sh.load(starter())
    client.type("\x01?")
    wait_for(lambda: showing(client), timeout=10)
    client.type(close)
    closes(client)


@needs_tmux
def test_the_popup_is_titled_and_draws_one_border_whatever_fzfs_options(sh, client):
    sh("set-environment", "-g", "FZF_DEFAULT_OPTS", "--border=rounded")
    sh.load(starter())
    client.type("\x01?")
    wait_for(lambda: showing(client), timeout=10)
    screen = "\n".join(client.screen())
    assert screen.count("╭") == 1
    assert " Keys " in next(line for line in screen.splitlines() if "╭" in line)
    client.type("q")
    closes(client)


@needs_tmux
def test_the_first_load_opens_the_cheatsheet_on_the_first_client_once(scratch, request):
    scratch.first_run.unlink()
    scratch.start(starter())
    scratch("set", "-g", "default-shell", "/bin/sh")
    client = Client(scratch)
    request.addfinalizer(client.close)
    wait_for(lambda: showing(client), timeout=10)
    assert scratch.first_run.exists()
    client.type("q")
    closes(client)
    assert "tmuxkit" not in scratch("show-hooks", "-g", "client-session-changed")
    scratch.load(starter())
    stays_closed(client)


@needs_tmux
def test_the_first_load_opens_it_on_a_client_already_attached(sh, client):
    sh.first_run.unlink()
    sh.load(starter())
    wait_for(lambda: showing(client), timeout=10)
    client.type("q")
    closes(client)
    sh.load(starter())
    stays_closed(client)
