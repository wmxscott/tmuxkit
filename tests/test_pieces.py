"""The pieces: switchboard, wkt and hotbar, each on its switch, and skipped where not installed."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest
from scratch import Client, needs_tmux, starter, wait_for
from test_switches import DEFAULTS

from tmuxkit import keys, loader, pieces

SIDEBAR, HOTBAR, WKT = "@tmuxkit-sidebar", "@tmuxkit-hotbar", "@tmuxkit-wkt"
EXAMPLE = Path(__file__).parent.parent / "examples" / "hotbar.toml"
HOOKS = {
    "client-session-changed[90]": "run-shell -b "
    '"command -v switchboard >/dev/null && switchboard seen #{q:session_name}; exit 0"',
    "session-created[90]": 'run-shell -b "command -v switchboard >/dev/null'
    ' && switchboard refresh; exit 0"',
    "session-closed[90]": 'run-shell -b "command -v switchboard >/dev/null'
    ' && switchboard refresh; exit 0"',
    "session-window-changed[90]": 'run-shell -b "command -v switchboard >/dev/null'
    ' && switchboard refresh; exit 0"',
    "client-light-theme[90]": 'run-shell -b "command -v switchboard >/dev/null'
    ' && switchboard refresh; exit 0"',
    "client-dark-theme[90]": 'run-shell -b "command -v switchboard >/dev/null'
    ' && switchboard refresh; exit 0"',
}
FOLDER = "#{?#{m:*switchboard sidebar*,#{pane_start_command}},#{session_path},#{pane_current_path}}"
PIECE_KEYS = {
    "w": 'if-shell "command -v switchboard" { display-popup -E -T " Workspaces "'
    f' -d "{FOLDER}" -h "80%" -w "90%" switchboard }} {{ choose-tree -Zs }}',
    "b": 'if-shell "command -v switchboard"'
    ' { run-shell "switchboard sidebar --toggle #{pane_id}" }',
    "Space": "select-layout -n",
    "W": 'if-shell "command -v wkt" { display-popup -E -T " Worktrees "'
    f' -d "{FOLDER}" -h "75%" -w "80%" "wkt --tmux" }}',
    "t": "switch-client -T hotbar",
    "e": 'run-shell -b "tmuxkit scrollback #{pane_id} #{client_name}"',
}
OFF = {
    "w": "choose-tree -Zw",
    "b": None,
    "Space": "next-layout",
    "W": None,
    "t": "clock-mode",
    "e": PIECE_KEYS["e"],
}


def piece_bindings() -> list[keys.Binding]:
    return [b for b in keys.KEYS if b.group == keys.PIECES]


def test_the_pieces_follow_the_bar_and_hotbar_loads_last():
    titles = [title for title, _ in loader.SECTIONS]
    assert titles[titles.index("colours and the bar") + 1] == "the pieces"
    assert loader.SECTIONS[-1] == ("hotbar", pieces.hotbar)


def test_the_piece_keys_are_the_users():
    assert {b.key: b.command for b in piece_bindings()} == PIECE_KEYS
    assert {b.key: b.switch for b in piece_bindings()} == {
        "w": SIDEBAR,
        "b": SIDEBAR,
        "Space": PIN,
        "W": WKT,
        "t": HOTBAR,
        "e": None,
    }
    assert {b.table for b in piece_bindings()} == {"prefix"}


def bound(settings) -> dict[str, str | None]:
    """Each piece key that tmuxkit's commands touch: its command, or None when unbound."""
    found = {}
    for command in keys.commands(settings):
        if command[0] == "bind-key" and command[2] == "prefix" and command[3] in PIECE_KEYS:
            found[command[3]] = command[4]
        elif command[0] == "unbind-key" and command[3:5] in (("prefix", k) for k in PIECE_KEYS):
            found[command[4]] = None
    return found


def test_with_the_pieces_on_tmuxkit_binds_all_but_hotbars_key():
    on = {key: command for key, command in PIECE_KEYS.items() if key != "t"}
    assert bound(DEFAULTS) == {**on, "Space": "next-layout"}
    assert bound({**DEFAULTS, PIN: "on"}) == on


def test_with_the_pieces_off_their_keys_are_tmuxs():
    settings = {**DEFAULTS, SIDEBAR: "off", HOTBAR: "off", WKT: "off"}
    assert bound(settings) == OFF


PIN = "@tmuxkit-pin-sidebar"
REFRESHED = ("run-shell", "-b", "command -v switchboard >/dev/null && switchboard refresh; exit 0")
# Unpins only when tmuxkit's own record says it pinned.
UNPINNED = (
    "run-shell",
    "-b",
    '[ "$(tmux show-options -gqv @tmuxkit-last-pin-sidebar)" = on ]'
    " && tmux set-option -gu @tmuxkit-last-pin-sidebar"
    " && command -v switchboard >/dev/null && switchboard sidebar --unpin; exit 0",
)


def test_with_the_sidebar_on_the_hooks_are_set_and_switchboard_refreshes():
    assert list(pieces.commands(DEFAULTS)) == [
        *(("set-hook", "-g", hook, command) for hook, command in HOOKS.items()),
        REFRESHED,
        UNPINNED,
    ]


def test_with_the_sidebar_off_the_hooks_are_removed():
    assert list(pieces.commands({**DEFAULTS, SIDEBAR: "off"})) == [
        *(("set-hook", "-gu", hook) for hook in HOOKS),
        UNPINNED,
    ]
    assert list(pieces.commands({**DEFAULTS, SIDEBAR: "off", PIN: "on"}))[-1] == UNPINNED


def test_pinned_it_records_that_and_pins_every_window():
    assert list(pieces.commands({**DEFAULTS, PIN: "on"}))[-2:] == [
        ("set", "-g", "@tmuxkit-last-pin-sidebar", "on"),
        (
            "run-shell",
            "-b",
            "command -v switchboard >/dev/null && switchboard sidebar --pin; exit 0",
        ),
    ]


def test_with_hotbar_on_it_is_initialised_and_off_it_is_not():
    assert list(pieces.hotbar(DEFAULTS)) == [
        ("run-shell", "command -v hotbar >/dev/null && hotbar init; exit 0")
    ]
    assert list(pieces.hotbar({**DEFAULTS, HOTBAR: "off"})) == []


def test_the_hook_indexes_are_not_tmuxkits_others():
    assert not {hook for hook in HOOKS} & {loader.MESSAGE_HOOK, loader.FIRST_RUN_HOOK}


@needs_tmux
def test_each_piece_key_reads_back_from_list_keys_as_written(server):
    for binding in piece_bindings():
        server("bind-key", binding.key, "display-message", "x")
        server.load(f"bind-key -T {binding.table} {binding.key} {binding.command}\n")
        assert server.keys(binding.table)[binding.key] == binding.command
    for key, command in OFF.items():
        if command:
            server.load(f"bind-key {key} {command}\n")
            assert server.keys("prefix")[key] == command


def quiet(client: Client) -> None:
    """Asserts tmux has shown nothing from a piece or a failed command: tmux shows a background
    job's failure on the clients, and doesn't log it."""
    client.settle()
    for word in (b"returned", b"not found", b"switchboard", b"hotbar"):
        assert word not in client.output


def hooks(server) -> str:
    return server("show-hooks", "-g")


def piece_keys(server) -> dict[str, str | None]:
    prefix = server.keys("prefix")
    return {key: prefix.get(key) for key in PIECE_KEYS}


@needs_tmux
def test_with_each_switch_off_its_keys_are_tmuxs_and_its_hooks_gone(server):
    server.load(starter())
    assert piece_keys(server) == {**PIECE_KEYS, "t": "clock-mode", "Space": "next-layout"}
    assert all(f"{hook} {command}\n" in hooks(server) for hook, command in HOOKS.items())
    server.load(starter(*(f"set -g {s} off" for s in (SIDEBAR, HOTBAR, WKT))))
    assert piece_keys(server) == OFF
    assert "[90]" not in hooks(server)
    server.load(starter(*(f"set -g {s} on" for s in (SIDEBAR, HOTBAR, WKT))))
    assert piece_keys(server) == {**PIECE_KEYS, "t": "clock-mode", "Space": "next-layout"}
    assert sorted(line for line in hooks(server).splitlines() if "switchboard" in line) == sorted(
        f"{hook} {command}" for hook, command in HOOKS.items()
    )


@pytest.fixture
def sh(server):
    server("set", "-g", "default-shell", "/bin/sh")
    return server


@needs_tmux
def test_missing_pieces_load_and_run_their_hooks_without_a_message(sh, client):
    assert not any(shutil.which(name, path=sh.env["PATH"]) for name in ("switchboard", "hotbar"))
    sh.load(starter())
    sh("new-session", "-d", "-s", "other", "cat")
    sh("switch-client", "-c", client.name, "-t", "other")
    sh("kill-session", "-t", "main")
    client.press("C-a", "b")
    quiet(client)
    assert sh("display-message", "-p", "#{window_panes}").strip() == "1"


@needs_tmux
def test_the_popups_open_in_the_sessions_folder_from_the_sidebar_and_the_panes_elsewhere(
    sh, tmp_path
):
    session, work = (os.path.realpath(tmp_path / name) for name in ("session", "work"))
    for folder in (session, work):
        os.mkdir(folder)
    sh("new-session", "-d", "-s", "repo", "-c", session, "cat")

    def opened_in(command: str) -> str:
        pane = sh("new-window", "-P", "-F", "#{pane_id}", "-t", "repo", "-c", work, command)
        return wait_for(lambda: sh("display-message", "-p", "-t", pane.strip(), FOLDER).strip())

    assert opened_in("cat # switchboard sidebar") == session
    assert opened_in("cat") == work


@needs_tmux
def test_prefix_w_without_switchboard_opens_tmuxs_tree(sh, client):
    sh.load(starter())
    client.press("C-a", "w")
    assert wait_for(lambda: sh("display-message", "-p", "#{pane_mode}").strip() == "tree-mode")


needs_pieces = pytest.mark.skipif(
    not all(shutil.which(name) for name in ("switchboard", "hotbar", "wkt", "fzf")),
    reason="needs switchboard, hotbar, wkt and fzf installed",
)


@pytest.fixture
def installed(scratch, tmp_path):
    """A started server with the pieces on its PATH, and a home of its own for them to read."""
    scratch.env["CLAUDE_CONFIG_DIR"] = str(Path(scratch.env["HOME"]) / ".claude")
    scratch.install("switchboard", "hotbar", "wkt")
    config = tmp_path / "config" / "hotbar" / "config.toml"
    config.parent.mkdir(parents=True)
    shutil.copyfile(EXAMPLE, config)
    scratch.start()
    scratch("set", "-g", "default-shell", "/bin/sh")
    return scratch


@pytest.fixture
def attached(request, installed):
    client = Client(installed)
    request.addfinalizer(client.close)
    installed.load(starter())
    return client


@needs_tmux
@needs_pieces
def test_prefix_b_opens_a_sidebar_and_again_closes_it(installed, attached):
    def panes() -> list[str]:
        return installed("list-panes", "-F", "#{pane_start_command}").splitlines()

    attached.press("C-a", "b")
    wait_for(lambda: len(panes()) == 2)
    assert any("switchboard sidebar" in command for command in panes())
    attached.press("C-a", "b")
    wait_for(lambda: len(panes()) == 1)


@needs_tmux
@needs_pieces
def test_prefix_w_opens_the_picker_popup(installed, attached):
    attached.type("\x01w")
    assert attached.shows("j/k move")


@needs_tmux
@needs_pieces
def test_prefix_t_shows_the_toolbar(installed, attached):
    assert installed.keys("prefix")["t"] == PIECE_KEYS["t"]
    attached.press("C-a", "t")
    assert attached.table() == "hotbar"
    assert attached.shows("lazygit")
    attached.press("Escape")
    assert attached.table() == "root"


@needs_tmux
@needs_pieces
def test_with_hotbar_off_prefix_t_is_tmuxs_clock_again(installed, attached):
    installed.load(starter(f"set -g {HOTBAR} off"))
    assert installed.keys("prefix")["t"] == "clock-mode"
    attached.press("C-a", "t")
    assert wait_for(
        lambda: installed("display-message", "-p", "#{pane_mode}").strip() == "clock-mode"
    )


@needs_tmux
@needs_pieces
def test_the_installed_pieces_load_without_a_message(installed, attached):
    quiet(attached)
    assert installed.option("-g", "status-format[0]").startswith(
        "#{?#{==:#{client_key_table},hotbar}"
    )


@pytest.mark.skipif(not shutil.which("hotbar"), reason="needs hotbar installed")
def test_the_example_hotbar_config_is_one_hotbar_takes(tmp_path):
    result = subprocess.run(
        ["hotbar", "check", "--config", str(EXAMPLE)],
        capture_output=True,
        text=True,
        timeout=30,
        env={**os.environ, "HOME": str(tmp_path), "XDG_CONFIG_HOME": str(tmp_path)},
    )
    assert (result.returncode, result.stderr) == (0, "")
