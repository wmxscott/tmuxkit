"""tmuxkit setup: the starter file it writes, and what it does with one already there."""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime

import pytest
from scratch import needs_tmux

from tmuxkit import loader, starter
from tmuxkit.switches import SWITCHES

SCRIPT = os.path.join(os.path.dirname(sys.executable), "tmuxkit")
NOW = datetime(2026, 12, 5, 13, 14, 15)
STAMP = "20261205-131415"


@pytest.fixture
def home(monkeypatch, tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    return home


@pytest.fixture
def conf(home, tmp_path):
    return tmp_path / "config" / "tmux" / "tmux.conf"


def switch_lines(text: str) -> dict[str, str]:
    return {
        line.split()[3]: line for line in text.splitlines() if line.startswith("# set -g @tmuxkit-")
    }


def uncomment(text: str, line: str) -> str:
    assert text.count(f"\n{line}\n") == 1
    return text.replace(f"\n{line}\n", f"\n{line.removeprefix('# ')}\n")


def test_the_starter_file_follows_xdg_config_home(conf):
    assert starter.path() == conf


def test_the_starter_file_defaults_to_dot_config(home, monkeypatch):
    monkeypatch.delenv("XDG_CONFIG_HOME")
    assert starter.path() == home / ".config" / "tmux" / "tmux.conf"


def test_every_switch_is_commented_out_at_its_default():
    lines = switch_lines(starter.render())
    assert list(lines) == [switch.name for switch in SWITCHES]
    for switch in SWITCHES:
        assert lines[switch.name] == f"# set -g {switch.name} {switch.default}"


def test_each_switch_line_follows_what_it_does_and_its_values():
    text = starter.render().splitlines()
    for switch in SWITCHES:
        above = text[text.index(f"# set -g {switch.name} {switch.default}") - 1]
        assert above == f"# {switch.description} ({switch.expected()})"


def test_the_file_is_in_order_and_loads_tmuxkit_once():
    text = starter.render()
    lines = text.splitlines()
    assert lines[0].startswith("# ")
    assert "tmuxkit never rewrites it" in text
    assert "prefix R" in text
    assert "tmuxkit doctor" in text
    load = lines.index('run-shell "tmuxkit init"')
    bar = next(n for n, line in enumerate(lines) if "status-format" in line)
    last_switch = max(lines.index(line) for line in switch_lines(text).values())
    assert last_switch < bar < load
    assert lines[load + 1 :] == ["", "# Plain tmux overrides go below: a later line wins."]
    assert [line for line in lines if not line.startswith("#") and line] == [lines[load]]
    assert all(len(line) <= 90 for line in lines)


@pytest.mark.parametrize(
    "text",
    [
        'run-shell "tmuxkit init"\n',
        "set -g @tmuxkit-wkt off\nrun 'tmuxkit init'\nset -g mouse off\n",
        '  run-shell -b "/opt/homebrew/bin/tmuxkit init"\n',
        "run-shell \"'/a b/tmuxkit' init\"",
    ],
)
def test_a_load_line_is_found(text):
    assert starter.loads_tmuxkit(text)


@pytest.mark.parametrize(
    "text",
    [
        "",
        '# run-shell "tmuxkit init"\n',
        '   #run-shell "tmuxkit init"\n',
        'run-shell "tmuxkit keys"\n',
        'run-shell "tmuxkit initialise"\n',
        'set -g @note "tmuxkit init"\n',
    ],
)
def test_no_load_line_is_found(text):
    assert not starter.loads_tmuxkit(text)


def test_the_starter_file_loads_tmuxkit():
    assert starter.loads_tmuxkit(starter.render())


def test_setup_writes_the_file_and_says_what_next(conf, capsys):
    assert starter.setup(NOW) == 0
    assert conf.read_text(encoding="utf-8") == starter.render()
    out, err = capsys.readouterr()
    assert f"Wrote {conf}" in out
    assert "Start tmux" in out
    assert f"tmux source-file {conf}" in out
    assert err == ""


def test_a_second_run_changes_nothing(conf, capsys):
    starter.setup(NOW)
    written = (conf.read_bytes(), conf.stat().st_mtime_ns)
    capsys.readouterr()
    assert starter.setup(NOW) == 0
    assert (conf.read_bytes(), conf.stat().st_mtime_ns) == written
    assert sorted(path.name for path in conf.parent.iterdir()) == ["tmux.conf"]
    assert capsys.readouterr().out == f"{conf} already loads tmuxkit; left as it is.\n"


def test_an_existing_file_is_backed_up_byte_for_byte(conf, capsys):
    conf.parent.mkdir(parents=True)
    old = b"set -g mouse on\n\xff\xfe not utf-8\r\nno newline at the end"
    conf.write_bytes(old)
    assert starter.setup(NOW) == 0
    backup = conf.with_name(f"tmux.conf.{STAMP}.bak")
    assert backup.read_bytes() == old
    assert conf.read_text(encoding="utf-8") == starter.render()
    assert f"Moved your tmux.conf to {backup}" in capsys.readouterr().out


def test_a_commented_out_load_line_is_backed_up(conf):
    conf.parent.mkdir(parents=True)
    conf.write_text('# run-shell "tmuxkit init"\n', encoding="utf-8")
    starter.setup(NOW)
    assert conf.read_text(encoding="utf-8") == starter.render()


def test_an_existing_backup_is_never_overwritten(conf):
    conf.parent.mkdir(parents=True)
    taken = conf.with_name(f"tmux.conf.{STAMP}.bak")
    taken.write_bytes(b"older backup")
    conf.write_bytes(b"old")
    starter.setup(NOW)
    assert taken.read_bytes() == b"older backup"
    assert conf.with_name(f"tmux.conf.{STAMP}-2.bak").read_bytes() == b"old"


def test_a_linked_tmux_conf_is_moved_and_its_target_left_alone(conf, tmp_path):
    target = tmp_path / "dotfiles" / "tmux.conf"
    target.parent.mkdir()
    target.write_bytes(b"mine")
    conf.parent.mkdir(parents=True)
    conf.symlink_to(target)
    starter.setup(NOW)
    assert target.read_bytes() == b"mine"
    assert conf.with_name(f"tmux.conf.{STAMP}.bak").readlink() == target
    assert not conf.is_symlink()


def test_a_dot_tmux_conf_gets_a_warning_and_is_left_alone(home, conf, capsys):
    (home / ".tmux.conf").write_bytes(b"set -g mouse off\n")
    assert starter.setup(NOW) == 0
    assert (home / ".tmux.conf").read_bytes() == b"set -g mouse off\n"
    err = capsys.readouterr().err
    assert f"{home / '.tmux.conf'} exists" in err
    assert "loads it too, before" in err


def test_a_dot_tmux_conf_is_warned_about_when_already_set_up(home, capsys):
    starter.setup(NOW)
    (home / ".tmux.conf").touch()
    capsys.readouterr()
    starter.setup(NOW)
    assert ".tmux.conf exists" in capsys.readouterr().err


def test_setup_from_the_command_line(tmp_path):
    env = {k: v for k, v in os.environ.items() if k not in ("TMUX", "XDG_CONFIG_HOME")}
    env["HOME"] = str(tmp_path)
    run = [SCRIPT, "setup"]
    first = subprocess.run(run, capture_output=True, text=True, env=env, timeout=30)
    assert (first.returncode, first.stderr) == (0, "")
    conf = tmp_path / ".config" / "tmux" / "tmux.conf"
    assert conf.read_text(encoding="utf-8") == starter.render()
    second = subprocess.run(run, capture_output=True, text=True, env=env, timeout=30)
    assert (second.returncode, second.stdout) == (
        0,
        f"{conf} already loads tmuxkit; left as it is.\n",
    )


def test_an_unwritable_folder_is_an_error(home, tmp_path, capsys):
    (tmp_path / "config").write_text("", encoding="utf-8")
    assert starter.setup(NOW) == 1
    assert capsys.readouterr().err.startswith("tmuxkit setup: ")


def no_problem_shown(server) -> bool:
    return loader.MESSAGE_HOOK not in server("show-hooks", "-g", "client-session-changed")


@needs_tmux
def test_the_starter_file_loads_on_tmux_without_errors(scratch):
    scratch.start(starter.render())
    assert scratch.state.exists()
    assert no_problem_shown(scratch)
    assert scratch.load(starter.render()) == ""
    assert no_problem_shown(scratch)


@needs_tmux
@pytest.mark.parametrize("switch", SWITCHES, ids=lambda switch: switch.name)
def test_uncommenting_a_switch_sets_a_valid_value(server, switch):
    line = switch_lines(starter.render())[switch.name]
    assert server.load(uncomment(starter.render(), line)) == ""
    value = server.option("-g", switch.name)
    assert (value, switch.allows(value)) == (switch.default, True)
    assert no_problem_shown(server)
