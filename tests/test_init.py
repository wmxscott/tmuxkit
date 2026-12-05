"""tmuxkit init against a scratch tmux server: switches above the load line, plain tmux below."""

from __future__ import annotations

import subprocess

import pytest
from scratch import INIT, Client, needs_tmux, starter
from test_switches import DEFAULTS

from tmuxkit import loader

pytestmark = needs_tmux

CORE = {
    "default-terminal": "tmux-256color",
    "terminal-features[90]": "xterm-ghostty:RGB:extkeys:usstyle:clipboard:focus:sync:hyperlinks",
    "terminal-features[91]": "xterm-256color:RGB:usstyle:clipboard:focus",
    "extended-keys": "always",
    "extended-keys-format": "csi-u",
    "allow-passthrough": "on",
    "focus-events": "on",
    "escape-time": "10",
    "set-clipboard": "on",
    "history-limit": "50000",
    "mouse": "on",
    "detach-on-destroy": "off",
    "base-index": "1",
    "pane-base-index": "1",
    "renumber-windows": "on",
    "mode-keys": "vi",
    "status-position": "top",
    "display-time": "2000",
}


def core(server) -> dict[str, str]:
    return {name: server.option("-g", name) for name in CORE}


def ok(result: subprocess.CompletedProcess[str]) -> None:
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")


def test_a_fresh_server_has_not_got_the_core_options(server):
    assert core(server) != CORE


def test_a_starter_file_loads_the_core_options_and_writes_the_state_file(scratch):
    scratch.start(starter())
    assert core(scratch) == CORE
    assert scratch.state.read_text(encoding="utf-8") == loader.render(DEFAULTS)


def test_reloading_the_starter_file_loads_them(server):
    assert server.load(starter()) == ""
    assert core(server) == CORE
    assert server.state.exists()


def test_init_from_run_shell_says_nothing(server):
    assert server("run-shell", INIT) == ""
    assert core(server) == CORE


def test_init_run_directly_says_nothing(server):
    ok(server.init())
    assert core(server) == CORE


def test_init_twice_leaves_the_same_state(server):
    server.load(starter())
    first = (server.state.read_bytes(), server.snapshot())
    server.load(starter())
    assert (server.state.read_bytes(), server.snapshot()) == first


def test_plain_tmux_below_the_load_line_wins(server):
    server.load(starter(after="set -g history-limit 10\n"))
    assert server.option("-g", "history-limit") == "10"


def test_a_bad_switch_shows_one_message_and_the_rest_loads(server, client):
    server.load(starter("set -g @tmuxkit-colours blue", after="set -g @after yes\n"))
    assert client.shows('tmuxkit: @tmuxkit-colours "blue" is not auto, dark, light or off')
    assert core(server) == CORE
    assert server.option("-g", "@after") == "yes"


def test_every_problem_is_in_the_one_message(server, client):
    server.load(starter("set -g @tmuxkit-wkt maybe", "set -g @tmuxkit-colour dark"))
    assert client.shows(
        'tmuxkit: @tmuxkit-colour is not a switch; @tmuxkit-wkt "maybe" is not on or off; using on'
    )


@pytest.mark.parametrize("attach", ["attach-session", "new-session"])
def test_a_problem_at_startup_shows_once_a_client_arrives(scratch, request, attach):
    scratch.start(starter("set -g @tmuxkit-colours blue"))
    assert "tmuxkit" in scratch("show-hooks", "-g", "client-session-changed")
    client = Client(scratch, command=attach)
    request.addfinalizer(client.close)
    assert client.shows('tmuxkit: @tmuxkit-colours "blue" is not auto, dark, light or off')
    assert "tmuxkit" not in scratch("show-hooks", "-g", "client-session-changed")


def test_a_failure_shows_one_message_and_exits_0(server, client, tmp_path):
    blocked = tmp_path / "blocked"
    blocked.write_text("", encoding="utf-8")
    server.env["XDG_STATE_HOME"] = str(blocked)
    ok(server.init())
    assert client.shows(f"tmuxkit: can't write {blocked}/tmuxkit/tmuxkit.conf: ")
    assert client.shows("; run tmuxkit doctor")


def test_a_state_folder_with_glob_characters_loads(server, tmp_path):
    folder = tmp_path / "a [b] *?"
    server.env["XDG_STATE_HOME"] = str(folder)
    ok(server.init())
    assert core(server) == CORE
    assert (folder / "tmuxkit" / "tmuxkit.conf").exists()


def test_the_state_folder_defaults_to_local_state(server, tmp_path):
    del server.env["XDG_STATE_HOME"]
    server.env["HOME"] = str(tmp_path / "home")
    ok(server.init())
    assert (tmp_path / "home" / ".local" / "state" / "tmuxkit" / "tmuxkit.conf").exists()


def test_a_command_tmux_rejects_is_shown_and_the_rest_loads(server, client, monkeypatch, tmp_path):
    rejected = ("set", "-g", "no-such-option", "1")
    later = ("set", "-g", "@later", "yes")
    monkeypatch.setattr(loader, "SECTIONS", [("test", lambda _: [rejected, later])])
    pid = server("display-message", "-p", "#{pid}").strip()
    monkeypatch.setenv("TMUX", f"{server.socket},{pid},0")
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("PATH", server.env["PATH"])
    assert loader.init() == 0
    assert client.shows("tmuxkit: ")
    assert client.shows("no-such-option")
    assert server.option("-g", "@later") == "yes"


@pytest.mark.parametrize("switch", ["@tmuxkit-colours off", "@tmuxkit-prefix C-Space"])
def test_a_good_switch_shows_no_message(server, client, switch):
    server.load(starter(f"set -g {switch}"))
    assert core(server) == CORE
    client.settle()
    assert b"tmuxkit:" not in client.output


def test_init_waits_for_source_file_however_long_a_first_clone_takes(monkeypatch, tmp_path):
    calls = []

    def run(*args, timeout=30):
        calls.append((args[0], timeout))
        return ""

    monkeypatch.setattr(loader.tmux, "run", run)
    monkeypatch.setattr(loader.switches, "read", lambda: (dict(DEFAULTS), []))
    monkeypatch.setenv("TMUX", "/nonexistent,1,0")
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    assert loader.init() == 0
    assert ("source-file", None) in calls
