"""The key table, the prefix, and the Herdr habits with tmux's defaults restored when off."""

from __future__ import annotations

import os

import pytest
from scratch import Client, needs_tmux, starter, wait_for
from test_switches import DEFAULTS

from tmuxkit import keys, loader, switches
from tmuxkit.tmux import Raw

HERDR = "@tmuxkit-herdr-keys"
OFF = {**DEFAULTS, HERDR: "off"}


def test_the_keys_come_right_after_the_core_options():
    assert loader.SECTIONS[1] == ("keys", keys.commands)


def test_every_entry_has_a_description_a_group_and_a_known_switch():
    for binding in keys.KEYS:
        assert binding.description and binding.group
        assert binding.switch is None or binding.switch in switches.BY_NAME


def test_each_key_is_bound_once():
    bound = [(binding.table, binding.key) for binding in keys.KEYS]
    assert len(bound) == len(set(bound))


def test_the_vim_style_base_is_the_designs():
    assert {(b.table, b.key) for b in keys.KEYS if b.group == keys.VIM} == {
        *(("prefix", key) for key in ("c", "v", "s", "h", "j", "k", "l", "g", "R", "?")),
        *(("root", key) for key in ("C-h", "C-j", "C-k", "C-l")),
        *(("copy-mode-vi", key) for key in ("C-h", "C-j", "C-k", "C-l", "v", "C-v", "y")),
    }


def test_the_herdr_habits_are_the_plans():
    assert {(b.table, b.key) for b in keys.KEYS if b.switch == HERDR} == {
        *(("prefix", key) for key in ("q", "x", "r", "T", "X", "D", "Tab", "BTab")),
        ("root", "M-k"),
        *(("resize", key) for key in ("h", "j", "k", "l", "Escape")),
    }


def test_the_recorded_defaults_are_the_plans():
    floating = 'new-pane -E -X 0 -Y 0 -x "75%" -y "30%" \\; move-pane -P bottom-centre \\; '
    plan = {
        ("prefix", "q"): "display-panes",
        ("prefix", "x"): 'confirm-before -p "kill-pane #P? (y/n)" kill-pane',
        ("prefix", "r"): "refresh-client",
        ("prefix", "T"): 'command-prompt -I "#T" { select-pane -T "%%" }',
        ("prefix", "D"): "choose-client -Z",
        ("prefix", "Tab"): floating + "switch-mode -kw",
        ("prefix", "BTab"): floating + "switch-mode -ks",
        ("prefix", "w"): "choose-tree -Zw",
        ("prefix", "t"): "clock-mode",
        ("prefix", "Space"): "next-layout",
    }
    assert plan == keys.TMUX_DEFAULTS


def prefix_commands(settings):
    return [command for command in keys.commands(settings) if "-T" not in command]


def test_the_default_prefix_replaces_c_b():
    assert prefix_commands(DEFAULTS) == [
        ("unbind-key", "C-b"),
        ("set", "-g", "prefix", "C-a"),
        ("bind-key", "C-a", "send-prefix"),
        ("set", "-g", "@tmuxkit-last-prefix", "C-a"),
    ]


def test_c_b_as_the_prefix_is_not_unbound():
    assert ("unbind-key", "C-b") not in prefix_commands({**DEFAULTS, "@tmuxkit-prefix": "C-b"})


def test_a_changed_prefix_unbinds_the_last_one():
    settings = {**DEFAULTS, "@tmuxkit-prefix": "C-s", "@tmuxkit-last-prefix": "C-a"}
    assert prefix_commands(settings)[:3] == [
        ("unbind-key", "C-b"),
        ("unbind-key", "C-a"),
        ("set", "-g", "prefix", "C-s"),
    ]


def test_the_same_prefix_again_is_not_unbound():
    settings = {**DEFAULTS, "@tmuxkit-last-prefix": "C-a"}
    assert prefix_commands(settings) == prefix_commands(DEFAULTS)


def test_each_binding_is_written_as_list_keys_shows_it():
    binding = next(b for b in keys.KEYS if b.key == "R")
    command = next(c for c in keys.commands(DEFAULTS) if c[3:4] == ("R",))
    assert command == ("bind-key", "-T", "prefix", "R", binding.command)
    assert isinstance(command[-1], Raw)


def test_a_habit_off_without_a_tmux_default_is_unbound():
    assert ("unbind-key", "-q", "-T", "prefix", "X") in list(keys.commands(OFF))
    assert ("unbind-key", "-q", "-T", "resize", "Escape") in list(keys.commands(OFF))


def expected(settings) -> dict[tuple[str, str], str | None]:
    """The table as bound on a scratch server, where no piece is installed to take its key."""
    return {
        (b.table, b.key): b.command
        if (b.switch is None or settings[b.switch] == "on")
        and (b.table, b.key) not in keys.BOUND_BY_PIECE
        else keys.TMUX_DEFAULTS.get((b.table, b.key))
        for b in keys.KEYS
    }


def bound(server) -> dict[tuple[str, str], str | None]:
    tables = {table: server.keys(table) for table in {b.table for b in keys.KEYS}}
    return {(b.table, b.key): tables[b.table].get(b.key) for b in keys.KEYS}


@needs_tmux
def test_the_recorded_defaults_are_tmuxs(server):
    switched = {(b.table, b.key) for b in keys.KEYS if b.switch}
    fresh = {key: command for key, command in bound(server).items() if key in switched}
    assert fresh == {key: keys.TMUX_DEFAULTS.get(key) for key in switched}


@needs_tmux
def test_list_keys_matches_the_table_with_the_habits_on_off_and_on_again(server):
    for settings, switch in [(DEFAULTS, "on"), (OFF, "off"), (DEFAULTS, "on")]:
        server.load(starter(f"set -g {HERDR} {switch}"))
        assert bound(server) == expected(settings)


@needs_tmux
def test_the_prefix_is_c_a_and_c_b_is_free(server):
    server.load(starter())
    assert server.option("-g", "prefix") == "C-a"
    assert server.keys("prefix")["C-a"] == "send-prefix"
    assert "C-b" not in server.keys("prefix")


@needs_tmux
@pytest.mark.parametrize("new", ["C-s", "C-b"])
def test_a_changed_prefix_leaves_the_old_one_unbound(server, new):
    server.load(starter())
    server.load(starter(f"set -g @tmuxkit-prefix {new}"))
    assert server.option("-g", "prefix") == new
    prefix = server.keys("prefix")
    assert prefix[new] == "send-prefix"
    assert [key for key, command in prefix.items() if command == "send-prefix"] == [new]


@needs_tmux
def test_prefix_v_splits_in_the_panes_folder(server, client, tmp_path):
    folder = os.path.realpath(tmp_path / "work")
    os.mkdir(folder)
    server("set", "-g", "default-shell", "/bin/sh")
    server.load(starter())
    server("new-window", "-c", folder, "cat")
    client.press("C-a", "v")
    wait_for(lambda: server("display-message", "-p", "#{window_panes}").strip() == "2")
    assert server("display-message", "-p", "#{pane_at_right}").strip() == "1"
    wait_for(lambda: server("display-message", "-p", "#{pane_current_path}").strip() == folder)


@needs_tmux
def test_prefix_r_enters_resize_mode_and_escape_leaves(server, client):
    server.load(starter())
    client.press("C-a", "r")
    assert client.table() == "resize"
    client.press("Escape")
    assert client.table() == "root"


@needs_tmux
def test_prefix_capital_r_reloads_every_config_tmux_started_with(scratch, request, tmp_path):
    first = tmp_path / "with space" / "first.conf"
    first.parent.mkdir()
    first.write_text("set -ga @loaded x\n", encoding="utf-8")
    scratch.starter.write_text(starter(), encoding="utf-8")
    scratch("-f", str(first), "-f", str(scratch.starter), "new-session", "-d", "-s", "main", "cat")
    client = Client(scratch)
    request.addfinalizer(client.close)
    scratch.starter.write_text(starter("set -g @tmuxkit-prefix C-s"), encoding="utf-8")
    client.press("C-a", "R")
    assert client.shows("Config reloaded")
    assert scratch.option("-g", "@loaded") == "xx"
    assert scratch.option("-g", "prefix") == "C-s"
