"""tmuxkit doctor: each check, passing and failing, and that it changes nothing.

Every test runs with its own HOME, XDG_CONFIG_HOME, tmux socket folder ($TMUX_TMPDIR) and
$TMUX, and a PATH of its own, so doctor never reads this machine's agents or reaches its tmux.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
from scratch import SYSTEM_PATH, Server, needs_tmux, starter

from tmuxkit import doctor, persistence, switches
from tmuxkit import starter as starter_file
from tmuxkit.doctor import OK, PROBLEM, SKIP, WARN, Line

PLUGIN = "switchboard@ai-toolkit"


@pytest.fixture(autouse=True)
def home(request, monkeypatch, tmp_path):
    home = tmp_path / "user"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    for name in ("CLAUDE_CONFIG_DIR", "CODEX_HOME", "PI_CODING_AGENT_DIR"):
        monkeypatch.delenv(name, raising=False)
    # Short, under /tmp: a socket's path must fit in about 100 bytes.
    sockets = Path(tempfile.mkdtemp(prefix="tk", dir="/tmp"))
    request.addfinalizer(lambda: shutil.rmtree(sockets, ignore_errors=True))
    monkeypatch.setenv("TMUX_TMPDIR", str(sockets))
    monkeypatch.setenv("TMUX", f"{sockets}/none,1,0")
    bin = tmp_path / "path"
    bin.mkdir()
    for name in ("tmux",):
        if found := shutil.which(name):
            (bin / name).symlink_to(found)
    monkeypatch.setenv("PATH", os.pathsep.join((str(bin), *SYSTEM_PATH)))
    return home


@pytest.fixture
def bin(tmp_path) -> Path:
    return tmp_path / "path"


def fake(bin: Path, name: str, output: str = "") -> None:
    """A command on PATH that prints `output`, whatever it's asked."""
    script = bin / name
    script.unlink(missing_ok=True)
    script.write_text(f"#!/bin/sh\necho '{output}'\n", encoding="utf-8")
    script.chmod(0o755)


def inside(server: Server, monkeypatch) -> None:
    pid = server("display-message", "-p", "#{pid}").strip()
    monkeypatch.setenv("TMUX", f"{server.socket},{pid},0")


def write_json(path: Path, data: object) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


@pytest.mark.parametrize(
    ("output", "found"),
    [
        ("tmux 3.8", (3, 8)),
        ("tmux 3.8a", (3, 8)),
        ("tmux next-3.9", (3, 9)),
        ("0.75.0 (Homebrew)", (0, 75, 0)),
        ("switchboard 1.7.0", (1, 7, 0)),
        ("no version here", None),
    ],
)
def test_version_reads_the_first_dotted_number(output, found):
    assert doctor.version(output) == found


def test_a_tool_at_or_above_its_version_is_ok(bin):
    fake(bin, "fzf", "0.59.0 (Homebrew)")
    assert doctor.requirement("fzf", "0.59", "--version", "fzf") == Line(OK, "fzf 0.59.0")


def test_an_old_tool_is_a_problem_with_its_upgrade(bin):
    fake(bin, "fzf", "0.58.9 (Homebrew)")
    assert doctor.requirement("fzf", "0.59", "--version", "fzf") == Line(
        PROBLEM, "fzf 0.58.9 is older than 0.59", "brew upgrade fzf"
    )


def test_a_missing_tool_is_a_problem_with_its_install():
    assert doctor.requirement("fzf", "0.59", "--version", "fzf") == Line(
        PROBLEM, "fzf isn't on PATH", "brew install fzf"
    )


def test_an_unreadable_version_is_a_problem(bin):
    fake(bin, "fzf", "garbage")
    line = doctor.requirement("fzf", "0.59", "--version", "fzf")
    assert line.status == PROBLEM
    assert line.fix == "brew reinstall fzf"


def test_each_piece_is_checked_against_the_version_tmuxkit_is_tested_with(bin):
    fake(bin, "switchboard", "switchboard 1.16.0")
    fake(bin, "hotbar", "hotbar 1.0.0")
    settings, _ = switches.resolve({})
    assert list(doctor.pieces(settings)) == [
        Line(OK, "switchboard 1.16.0"),
        Line(PROBLEM, "hotbar 1.0.0 is older than 1.0.1", "brew upgrade wmxscott/tap/hotbar"),
        Line(PROBLEM, "wkt isn't on PATH", "brew install wmxscott/tap/wkt"),
    ]


def test_a_piece_switched_off_is_skipped():
    settings, _ = switches.resolve(
        {"@tmuxkit-sidebar": "off", "@tmuxkit-hotbar": "off", "@tmuxkit-wkt": "off"}
    )
    lines = list(doctor.pieces(settings))
    assert [line.status for line in lines] == [SKIP, SKIP, SKIP]
    assert lines[1].text == "hotbar: @tmuxkit-hotbar is off"


def test_no_starter_file_is_a_problem_setup_fixes():
    conf = starter_file.path()
    assert list(doctor.starter_lines()) == [Line(PROBLEM, f"{conf} doesn't exist", "tmuxkit setup")]


def test_a_starter_file_without_the_load_line_is_a_problem():
    conf = starter_file.path()
    conf.parent.mkdir(parents=True)
    conf.write_text("set -g mouse on\n", encoding="utf-8")
    [line] = doctor.starter_lines()
    assert line.status == PROBLEM
    assert line.text.startswith(f"{conf} doesn't load tmuxkit")
    assert line.fix == "tmuxkit setup"


def test_a_starter_file_with_the_load_line_is_ok():
    conf = starter_file.path()
    conf.parent.mkdir(parents=True)
    conf.write_text(starter_file.render(), encoding="utf-8")
    assert list(doctor.starter_lines()) == [Line(OK, f"{conf} loads tmuxkit")]


def test_a_home_tmux_conf_is_a_warning_in_setups_words(home):
    conf = starter_file.path()
    conf.parent.mkdir(parents=True)
    conf.write_text(starter_file.render(), encoding="utf-8")
    (home / ".tmux.conf").write_text("set -g mouse on\n", encoding="utf-8")
    what, fix = starter_file.home_warning(conf)
    assert list(doctor.starter_lines())[1] == Line(WARN, what, fix)
    assert ".tmux.conf exists, and tmux loads it too" in what


def test_known_switches_with_valid_values_are_ok():
    assert list(doctor.switch_lines({"@tmuxkit-hotbar": "off", "@tmuxkit-last-prefix": "C-a"})) == [
        Line(OK, "every @tmuxkit-* option is a switch with a valid value")
    ]


def test_an_unknown_switch_and_a_bad_value_are_problems():
    conf = starter_file.path()
    lines = list(doctor.switch_lines({"@tmuxkit-colour": "dark", "@tmuxkit-wkt": "no"}))
    fix = f"correct it in {conf}, then run: tmux source-file {conf}"
    assert lines == [
        Line(PROBLEM, "@tmuxkit-colour is not a switch", fix),
        Line(PROBLEM, '@tmuxkit-wkt "no" is not on or off; using on', fix),
    ]


def test_a_renamed_switch_still_works_and_doctor_names_the_new_one(monkeypatch):
    monkeypatch.setitem(switches.RENAMED, "@tmuxkit-toolbar", "@tmuxkit-hotbar")
    settings, problems = switches.resolve({"@tmuxkit-toolbar": "off"})
    assert (settings["@tmuxkit-hotbar"], problems) == ("off", [])
    conf = starter_file.path()
    assert list(doctor.switch_lines({"@tmuxkit-toolbar": "off"})) == [
        Line(WARN, "@tmuxkit-toolbar is now @tmuxkit-hotbar", f"rename it in {conf}"),
        Line(OK, "every @tmuxkit-* option is a switch with a valid value"),
    ]


def test_with_no_tmux_server_the_server_checks_are_skipped(bin):
    assert doctor.server_options() is None
    lines = list(doctor.checks())
    assert Line(SKIP, doctor.NO_SERVER) in lines
    assert not any("status-right" in line.text for line in lines)


SAVE = "#(/x/tmux-continuum/scripts/continuum_save.sh)"


@needs_tmux
def test_hotbars_wrap_in_status_format_is_ok(server, monkeypatch):
    server("set", "-g", "status-format[0]", doctor.HOTBAR_WRAP + "x")
    server("set", "-g", "status-right", SAVE)
    inside(server, monkeypatch)
    lines = list(doctor.bar(doctor.server_options()))
    assert Line(OK, "hotbar's toolbar is in status-format[0]") in lines


@needs_tmux
def test_a_status_format_without_hotbars_wrap_is_a_problem(server, monkeypatch):
    server("set", "-g", "status-format[0]", "mine")
    inside(server, monkeypatch)
    [hotbar, _] = doctor.bar(doctor.server_options())
    assert hotbar.status == PROBLEM
    assert "status-format" in hotbar.text
    assert hotbar.fix.endswith(f"tmux source-file {starter_file.path()}")


@needs_tmux
def test_with_hotbar_off_its_wrap_is_not_checked(server, monkeypatch):
    server("set", "-g", "@tmuxkit-hotbar", "off")
    inside(server, monkeypatch)
    assert not any("hotbar" in line.text for line in doctor.bar(doctor.server_options()))


@needs_tmux
def test_continuums_save_once_in_status_right_is_ok(persisting, monkeypatch):
    persisting.load(starter("set -g @tmuxkit-hotbar off"))
    inside(persisting, monkeypatch)
    assert list(doctor.bar(doctor.server_options())) == [
        Line(OK, "continuum's save is in status-right, once")
    ]


@needs_tmux
def test_a_status_right_below_the_load_line_drops_continuums_save(persisting, monkeypatch):
    persisting.load(starter("set -g @tmuxkit-hotbar off", after="set -g status-right mine\n"))
    inside(persisting, monkeypatch)
    [line] = doctor.bar(doctor.server_options())
    assert line.status == PROBLEM
    assert line.text.startswith("continuum's save isn't in status-right")
    assert line.fix.endswith(f"tmux source-file {starter_file.path()}")
    assert "another tmux server" in line.text
    assert "stop that server" in line.fix


@needs_tmux
def test_on_the_default_socket_only_a_status_right_below_the_load_line_drops_the_save(
    persisting, monkeypatch
):
    persisting.load(starter("set -g @tmuxkit-hotbar off", after="set -g status-right mine\n"))
    inside(persisting, monkeypatch)
    monkeypatch.setattr(persistence, "main_server", lambda socket: True)
    [line] = doctor.bar(doctor.server_options())
    assert line.status == PROBLEM
    assert line.text.startswith("continuum's save isn't in status-right")
    assert "server" not in line.text + line.fix
    assert line.fix.endswith(f"tmux source-file {starter_file.path()}")


@needs_tmux
def test_with_persist_off_continuum_is_not_checked(server, monkeypatch):
    server("set", "-g", "@tmuxkit-persist", "off")
    server("set", "-g", "@tmuxkit-hotbar", "off")
    inside(server, monkeypatch)
    assert list(doctor.bar(doctor.server_options())) == []


def stale_socket(folder: Path, name: str) -> None:
    """A socket file no server listens on, as a killed server leaves."""
    folder.mkdir(parents=True, exist_ok=True)
    with socket.socket(socket.AF_UNIX) as listener:
        listener.bind(str(folder / name))


@needs_tmux
def test_only_this_server_is_ok(server, monkeypatch):
    inside(server, monkeypatch)
    stale_socket(server.socket.parent, "gone")
    assert list(doctor.servers()) == [Line(OK, "no other tmux server is running")]


@needs_tmux
def test_a_leaked_scratch_server_is_a_problem_by_its_socket_name(
    request, server, tmp_path, monkeypatch
):
    leaked = Server(tmp_path / "leaked")
    request.addfinalizer(leaked.kill)
    leaked.start()
    assert leaked.socket.parent == server.socket.parent
    inside(server, monkeypatch)
    assert list(doctor.servers()) == [
        Line(
            PROBLEM,
            f"another tmux server, {leaked.name}, is running, so continuum won't autosave",
            f"tmux -L {leaked.name} kill-server",
        )
    ]


@needs_tmux
def test_on_the_default_socket_other_servers_dont_stop_autosave(
    request, server, tmp_path, monkeypatch
):
    other = Server(tmp_path / "other")
    request.addfinalizer(other.kill)
    other.start()
    inside(server, monkeypatch)
    monkeypatch.setattr(persistence, "main_server", lambda socket: True)
    assert list(doctor.servers()) == [
        Line(
            OK,
            f"another tmux server is running ({other.name}), but tmuxkit keeps continuum's"
            " autosave on the default socket",
        )
    ]


@needs_tmux
def test_outside_tmux_the_default_server_is_ours(request, tmp_path, monkeypatch):
    monkeypatch.delenv("TMUX")
    default = Server(tmp_path / "default")
    default.name = "default"
    request.addfinalizer(default.kill)
    default.start()
    assert list(doctor.servers()) == [Line(OK, "no other tmux server is running")]


def test_the_socket_folder_follows_tmux_tmpdir_and_resolves_links(monkeypatch, tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    (tmp_path / "link").symlink_to(real)
    monkeypatch.setenv("TMUX_TMPDIR", str(tmp_path / "link"))
    assert doctor.socket_dir() == real.resolve() / f"tmux-{os.getuid()}"


# Claude Code: the switchboard plugin from ai-toolkit, once.


@pytest.fixture
def claude(home, bin) -> Path:
    fake(bin, "claude")
    return home / ".claude"


def installs(claude: Path, *entries: dict) -> None:
    write_json(
        claude / "plugins" / "installed_plugins.json",
        {"version": 2, "plugins": {PLUGIN: list(entries)}},
    )


def enabled(path: Path, value: bool = True, **more: object) -> Path:
    return write_json(path, {"enabledPlugins": {PLUGIN: value}, **more})


HAND_WIRED = {
    "Stop": [{"hooks": [{"type": "command", "command": "switchboard hook Stop"}]}],
}


def test_claude_code_not_installed_is_skipped():
    assert doctor.claude() == Line(SKIP, "Claude Code isn't installed")


def test_claude_codes_plugin_at_user_scope_is_ok(claude):
    enabled(claude / "settings.json")
    installs(claude, {"scope": "user"})
    assert doctor.claude() == Line(
        OK, "Claude Code reaches switchboard's hooks through the plugin at user scope"
    )


def test_claude_code_without_the_plugin_is_a_problem(claude):
    write_json(claude / "settings.json", {})
    assert doctor.claude() == Line(
        PROBLEM, "Claude Code doesn't reach switchboard's hooks", f"claude plugin install {PLUGIN}"
    )


def test_claude_codes_plugin_installed_but_disabled_is_a_problem(claude):
    enabled(claude / "settings.json", False)
    installs(claude, {"scope": "user"})
    assert doctor.claude().fix == f"claude plugin enable {PLUGIN}"


def test_claude_codes_plugin_enabled_twice_is_a_problem(claude, tmp_path):
    enabled(claude / "settings.json")
    project = tmp_path / "project"
    enabled(project / ".claude" / "settings.json")
    installs(claude, {"scope": "user"}, {"scope": "project", "projectPath": str(project)})
    line = doctor.claude()
    assert line.status == PROBLEM
    assert line.text == (
        "Claude Code reaches switchboard's hooks 2 times: the plugin at user scope; "
        f"the plugin at project scope in {project}"
    )
    assert line.fix == f"cd {project} && claude plugin uninstall {PLUGIN} --scope project"


def test_a_project_whose_settings_are_the_users_is_not_a_second_scope(claude, tmp_path):
    enabled(claude / "settings.json")
    project = tmp_path / "project"
    (project / ".claude").mkdir(parents=True)
    (project / ".claude" / "settings.json").symlink_to(claude / "settings.json")
    installs(claude, {"scope": "user"}, {"scope": "project", "projectPath": str(project)})
    assert doctor.claude().status == OK


def test_claude_hooks_wired_by_hand_beside_the_plugin_are_a_problem(claude):
    enabled(claude / "settings.json", hooks=HAND_WIRED)
    installs(claude, {"scope": "user"})
    line = doctor.claude()
    assert line.status == PROBLEM
    assert line.text.endswith(f"hooks wired by hand in {claude / 'settings.json'}")
    assert line.fix == f"claude plugin uninstall {PLUGIN} --scope user"


def test_claude_hooks_wired_by_hand_alone_are_ok(claude):
    write_json(claude / "settings.json", {"hooks": HAND_WIRED})
    assert doctor.claude().status == OK


def test_claude_config_dir_is_followed(claude, tmp_path, monkeypatch):
    elsewhere = tmp_path / "elsewhere"
    enabled(elsewhere / "settings.json")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(elsewhere))
    assert doctor.claude().status == OK


# Codex: the same plugin, trusted, once.


@pytest.fixture
def codex(home, bin) -> Path:
    fake(bin, "codex")
    folder = home / ".codex"
    folder.mkdir()
    return folder


TRUSTED = f'[hooks.state."{PLUGIN}:hooks/codex.json:stop:0:0"]\ntrusted_hash = "sha256:0"\n'
ON = f'[plugins."{PLUGIN}"]\nenabled = true\n'


def test_codex_not_installed_is_skipped():
    assert doctor.codex() == Line(SKIP, "Codex isn't installed")


def test_codexs_plugin_enabled_and_trusted_is_ok(codex):
    (codex / "config.toml").write_text(ON + TRUSTED, encoding="utf-8")
    assert doctor.codex() == Line(OK, "Codex reaches switchboard's hooks through the plugin")


def test_codexs_plugin_untrusted_is_a_problem(codex):
    (codex / "config.toml").write_text(ON, encoding="utf-8")
    line = doctor.codex()
    assert line.status == PROBLEM
    assert "trust" in line.text
    assert "/hooks" in line.fix


def test_codex_without_the_plugin_is_a_problem(codex):
    assert doctor.codex() == Line(
        PROBLEM, "Codex doesn't reach switchboard's hooks", f"codex plugin add {PLUGIN}"
    )


def test_codex_hooks_wired_by_hand_beside_the_plugin_are_a_problem(codex):
    (codex / "config.toml").write_text(ON + TRUSTED, encoding="utf-8")
    write_json(codex / "hooks.json", {"hooks": HAND_WIRED})
    line = doctor.codex()
    assert line.status == PROBLEM
    assert "2 times" in line.text
    assert line.fix == f"codex plugin remove {PLUGIN}"


def test_codex_home_is_followed(codex, tmp_path, monkeypatch):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "config.toml").write_text(ON + TRUSTED, encoding="utf-8")
    monkeypatch.setenv("CODEX_HOME", str(elsewhere))
    assert doctor.codex().status == OK


# Pi: ai-toolkit's package, with its switchboard extension loaded, once.

SOURCE = "git:github.com/wmxscott/ai-toolkit"


@pytest.fixture
def pi(home, bin) -> Path:
    fake(bin, "pi")
    return home / ".pi" / "agent"


def test_pi_not_installed_is_skipped():
    assert doctor.pi() == Line(SKIP, "Pi isn't installed")


@pytest.mark.parametrize(
    "package",
    [
        SOURCE,
        {"source": SOURCE, "skills": []},
        {"source": SOURCE, "extensions": ["pi/extensions/switchboard.ts"]},
        {"source": SOURCE, "extensions": ["!pi/extensions/display.ts"]},
        {"source": SOURCE, "extensions": ["pi/extensions/*"]},
    ],
)
def test_pis_package_loading_the_extension_is_ok(pi, package):
    write_json(pi / "settings.json", {"packages": ["npm:other", package]})
    assert doctor.pi() == Line(OK, "Pi reaches switchboard's hooks through ai-toolkit's package")


@pytest.mark.parametrize(
    "package",
    [
        {"source": SOURCE, "extensions": []},
        {"source": SOURCE, "extensions": ["!pi/extensions/switchboard.ts"]},
        {"source": SOURCE, "extensions": ["pi/extensions/display.ts"]},
    ],
)
def test_pis_package_leaving_the_extension_out_is_a_problem(pi, package):
    write_json(pi / "settings.json", {"packages": [package]})
    assert doctor.pi() == Line(
        PROBLEM, "Pi doesn't reach switchboard's hooks", f"pi install {SOURCE}"
    )


def test_pis_extension_copied_beside_the_package_is_a_problem(pi):
    write_json(pi / "settings.json", {"packages": [SOURCE]})
    copy = pi / "extensions" / "switchboard.ts"
    copy.parent.mkdir(parents=True)
    copy.write_text("// a copy\n", encoding="utf-8")
    line = doctor.pi()
    assert line.status == PROBLEM
    assert line.text.endswith(f"a copy in {copy}")
    assert line.fix == f"rm {copy}"


def test_pi_coding_agent_dir_is_followed(pi, tmp_path, monkeypatch):
    elsewhere = tmp_path / "elsewhere"
    write_json(elsewhere / "settings.json", {"packages": [SOURCE]})
    monkeypatch.setenv("PI_CODING_AGENT_DIR", str(elsewhere))
    assert doctor.pi().status == OK


# The report.


def test_each_line_is_its_status_then_its_text_then_its_fix():
    assert doctor.render(Line(OK, "tmux 3.8")) == "ok       tmux 3.8"
    assert doctor.render(Line(PROBLEM, "wkt isn't on PATH", "brew install wkt")) == (
        "problem  wkt isn't on PATH; fix: brew install wkt"
    )


def test_the_report_fails_only_on_a_problem(capsys):
    assert doctor.report([Line(OK, "a"), Line(WARN, "b", "c"), Line(SKIP, "d")]) == 0
    assert doctor.report([Line(OK, "a"), Line(PROBLEM, "b", "c")]) == 1
    assert capsys.readouterr().out.splitlines()[-1] == "problem  b; fix: c"


@needs_tmux
def test_doctor_changes_nothing_in_the_server(persisting, request, tmp_path, monkeypatch):
    persisting.load(starter())
    leaked = Server(tmp_path / "leaked")
    request.addfinalizer(leaked.kill)
    leaked.start()
    inside(persisting, monkeypatch)
    before = (persisting.snapshot(), leaked.snapshot(), persisting.keys("prefix"))
    lines = list(doctor.checks())
    assert any(leaked.name in line.text for line in lines)
    assert (persisting.snapshot(), leaked.snapshot(), persisting.keys("prefix")) == before


def test_the_cli_runs_doctor(monkeypatch):
    from tmuxkit import cli

    monkeypatch.setattr(doctor, "checks", lambda: iter([Line(PROBLEM, "x", "y")]))
    assert cli.main(["doctor"]) == 1


def test_tmuxkit_doctor_runs_as_a_command(bin):
    script = os.path.join(os.path.dirname(sys.executable), "tmuxkit")
    result = subprocess.run([script, "doctor"], capture_output=True, text=True, timeout=60)
    assert result.returncode == 1
    assert f"problem  {starter_file.path()} doesn't exist; fix: tmuxkit setup" in result.stdout
