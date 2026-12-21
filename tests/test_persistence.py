"""Persistence: resurrect and continuum at their pinned tags, their options, and resuming agents.

Every test here keeps HOME, XDG_DATA_HOME and TMUX_PLUGIN_DIR under its tmp_path, and clones
from local repositories, never GitHub: the stand-ins in conftest's `stubs`, or `released`, the
real plugins cloned from GitHub once a session.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
from scratch import SCRIPT, Client, Plugins, git, needs_tmux, starter, wait_for
from test_switches import DEFAULTS

from tmuxkit import colours, loader, persistence, pieces, plugins

PERSIST, RESUME = "@tmuxkit-persist", "@tmuxkit-resume-agents"
NAMES = ("tmux-resurrect", "tmux-continuum")
SIDEBAR = '"~switchboard sidebar->switchboard sidebar" "~switchboard __listen->switchboard sidebar"'
OPTIONS = {
    "@resurrect-dir": "~/.local/share/tmux/resurrect",
    "@resurrect-processes": SIDEBAR,
    "@continuum-restore": "on",
    "@continuum-save-interval": "15",
}
WITH_AGENTS = f'"claude->claude --continue" {SIDEBAR}'
SAVE = "#(/x/tmux-continuum/scripts/continuum_save.sh)"
MAIN = "/tmp/tmux-501/default"
NAMED = "/tmp/tmux-501/tmuxkit-test-x"
CONTINUUM = Path("/p/tmux-continuum")
KEPT = "#(/p/tmux-continuum/scripts/continuum_save.sh)"


def test_persistence_loads_after_the_pieces_and_before_hotbar():
    titles = [title for title, _ in loader.SECTIONS]
    assert titles[-3:] == ["the pieces", "persistence", "hotbar"]
    assert loader.SECTIONS[-2] == ("persistence", persistence.commands)
    assert loader.SECTIONS[-1] == ("hotbar", pieces.hotbar)


def test_the_plugins_are_pinned_and_continuum_loads_after_resurrect():
    assert persistence.PLUGINS == (
        ("tmux-plugins/tmux-resurrect", "v4.0.0"),
        ("tmux-plugins/tmux-continuum", "v3.1.0"),
    )


HOOKS = {
    "@resurrect-hook-pre-restore-all": "tmux set -g @switchboard-pinned off",
    "@resurrect-hook-post-restore-all": "tmux set -g @switchboard-pinned on \\;"
    ' run-shell -b -d 2 "switchboard sidebar --pin"',
}
PIN, SIDEBAR = "@tmuxkit-pin-sidebar", "@tmuxkit-sidebar"


def test_with_persist_on_the_options_are_set_before_the_plugins_load():
    assert list(persistence.commands(DEFAULTS)) == [
        *(("set", "-g", name, value) for name, value in OPTIONS.items()),
        *(("set", "-gu", name) for name in HOOKS),
        ("run-shell", "tmuxkit plugins"),
    ]


def test_pinned_a_restore_holds_pinning_off_and_pins_again_once_it_is_done():
    assert list(persistence.commands({**DEFAULTS, PIN: "on"})) == [
        *(("set", "-g", name, value) for name, value in {**OPTIONS, **HOOKS}.items()),
        ("run-shell", "tmuxkit plugins"),
    ]
    unpinned = list(persistence.commands({**DEFAULTS, PIN: "on", SIDEBAR: "off"}))
    assert [("set", "-gu", name) for name in HOOKS] == unpinned[-3:-1]


def test_resuming_agents_adds_claudes_rule_to_the_sidebars():
    commands = list(persistence.commands({**DEFAULTS, RESUME: "on"}))
    assert ("set", "-g", "@resurrect-processes", WITH_AGENTS) in commands


def test_with_persist_off_no_plugins_load_the_options_are_unset_and_resurrects_keys_go():
    for resume in ("on", "off"):
        settings = {**DEFAULTS, PERSIST: "off", RESUME: resume}
        assert list(persistence.commands(settings)) == [
            *(("set", "-gu", name) for name in {**OPTIONS, **HOOKS}),
            *(
                (
                    "run-shell",
                    f"tmux list-keys -T prefix {key} 2>/dev/null | grep -q resurrect"
                    f" && tmux unbind-key -T prefix {key}; exit 0",
                )
                for key in ("C-s", "C-r")
            ),
        ]


@pytest.mark.parametrize(
    ("status_right", "count"),
    [("#{E:@attention} ", 0), (f"{SAVE}#{{E:@attention}} ", 1), (f"{SAVE}{SAVE}x", 2)],
)
def test_saves_counts_continuums_save_in_status_right(status_right, count):
    assert persistence.saves(status_right) == count


@pytest.mark.parametrize(
    ("socket", "main"),
    [
        (MAIN, True),
        (Path("/private/tmp/tmux-501/default"), True),
        (NAMED, False),
        (f"{MAIN}-x", False),
    ],
)
def test_only_a_socket_named_default_is_the_main_server(socket, main):
    assert persistence.main_server(socket) is main


def test_on_the_default_socket_a_missing_save_goes_in_front_as_continuum_puts_it():
    guarded = persistence.guard(DEFAULTS, "#{E:@attention} ", CONTINUUM, MAIN)
    assert guarded == f"{KEPT}#{{E:@attention}} "


@pytest.mark.parametrize(
    ("settings", "status_right", "socket"),
    [
        (DEFAULTS, "x", NAMED),
        ({**DEFAULTS, PERSIST: "off"}, "x", MAIN),
        (DEFAULTS, f"{KEPT}x", MAIN),
        (DEFAULTS, f"x{SAVE}", MAIN),
    ],
    ids=["named socket", "persist off", "already there", "a save from elsewhere"],
)
def test_the_guard_leaves_status_right_alone(settings, status_right, socket):
    assert persistence.guard(settings, status_right, CONTINUUM, socket) is None


def test_the_guard_never_adds_the_save_twice():
    once = persistence.guard(DEFAULTS, "x", CONTINUUM, MAIN)
    assert persistence.saves(once) == 1
    assert persistence.guard(DEFAULTS, once, CONTINUUM, MAIN) is None


def test_the_plugin_folder_is_tmux_plugin_dir_else_under_xdg_data_home(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    monkeypatch.delenv("TMUX_PLUGIN_DIR", raising=False)
    assert plugins.folder() == tmp_path / ".local" / "share" / "tmux" / "plugins"
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    assert plugins.folder() == tmp_path / "data" / "tmux" / "plugins"
    monkeypatch.setenv("TMUX_PLUGIN_DIR", str(tmp_path / "mine"))
    assert plugins.folder() == tmp_path / "mine"


def test_plugins_outside_tmux_says_so_and_clones_nothing(tmp_path):
    env = {k: v for k, v in os.environ.items() if k != "TMUX"}
    env |= {"HOME": str(tmp_path), "TMUX_PLUGIN_DIR": str(tmp_path / "plugins")}
    result = subprocess.run(
        [SCRIPT, "plugins"], capture_output=True, text=True, timeout=30, env=env
    )
    assert result.returncode == 1
    assert "inside tmux" in result.stderr
    assert not (tmp_path / "plugins").exists()


def tag(checkout: Path) -> str:
    return git("-C", str(checkout), "describe", "--tags", "--exact-match").stdout.strip()


@pytest.fixture
def empty(scratch, stubs, tmp_path):
    """A started server whose plugin folder is empty, cloning from the stand-ins."""
    folder = tmp_path / "plugins"
    scratch.use(Plugins(stubs.sources, folder))
    scratch.start()
    return scratch


def loaded(server) -> str:
    """The stand-ins that have loaded, in order."""
    found = Path(server.env["HOME"]) / "loaded"
    return " ".join(found.read_text(encoding="utf-8").split()) if found.exists() else ""


@needs_tmux
def test_an_empty_plugin_folder_gets_the_plugins_at_their_tags_loaded_in_order(empty):
    empty.load(starter())
    folder = Path(empty.env["TMUX_PLUGIN_DIR"])
    assert {name: tag(folder / name) for name in NAMES} == {
        "tmux-resurrect": "v4.0.0",
        "tmux-continuum": "v3.1.0",
    }
    assert loaded(empty) == "tmux-resurrect tmux-continuum"


@needs_tmux
def test_a_plugin_at_its_tag_is_not_cloned_again(empty):
    empty.load(starter())
    kept = Path(empty.env["TMUX_PLUGIN_DIR"]) / "tmux-resurrect" / "kept"
    kept.touch()
    empty.load(starter())
    assert kept.exists()
    assert loaded(empty) == "tmux-resurrect tmux-continuum tmux-resurrect tmux-continuum"


@needs_tmux
def test_a_plugin_not_at_its_tag_is_cloned_again(scratch, stubs, tmp_path):
    folder = tmp_path / "plugins"
    stale = folder / "tmux-continuum"
    stale.mkdir(parents=True)
    (stale / "stale").touch()
    scratch.use(Plugins(stubs.sources, folder))
    scratch.start()
    scratch.load(starter())
    assert not (stale / "stale").exists()
    assert tag(stale) == "v3.1.0"


@needs_tmux
def test_a_failed_clone_shows_one_message_and_the_rest_loads(scratch, tmp_path, request):
    scratch.use(Plugins(tmp_path / "nowhere", tmp_path / "plugins"))
    scratch.start()
    client = Client(scratch)
    request.addfinalizer(client.close)
    scratch.load(starter(after="set -g @after yes\n"))
    assert client.shows(
        "tmuxkit: couldn't install tmux-resurrect v4.0.0, tmux-continuum v3.1.0; run tmuxkit doctor"
    )
    assert scratch.option("-g", "@after") == "yes"
    assert scratch.option("-g", "@resurrect-dir") == OPTIONS["@resurrect-dir"]


def options(server) -> dict[str, str]:
    return {name: server("show-options", "-gqv", name).strip() for name in OPTIONS}


@needs_tmux
@pytest.mark.parametrize(
    ("resume", "rules"), [("off", OPTIONS["@resurrect-processes"]), ("on", WITH_AGENTS)]
)
def test_the_process_rules_follow_resume_agents(server, resume, rules):
    server.load(starter(f"set -g {RESUME} {resume}"))
    assert options(server) == {**OPTIONS, "@resurrect-processes": rules}


@needs_tmux
def test_with_persist_off_nothing_is_cloned_or_loaded(empty):
    empty.load(starter(f"set -g {PERSIST} off"))
    assert not Path(empty.env["TMUX_PLUGIN_DIR"]).exists()
    assert loaded(empty) == ""
    assert options(empty) == dict.fromkeys(OPTIONS, "")


RESURRECTS = {
    "C-s": "/p/tmux-resurrect/scripts/save.sh",
    "C-r": "/p/tmux-resurrect/scripts/restore.sh",
}


@needs_tmux
def test_persist_off_unbinds_resurrects_keys(server):
    for key, script in RESURRECTS.items():
        server("bind-key", key, "run-shell", script)
    server.load(starter(f"set -g {PERSIST} off"))
    assert not set(RESURRECTS) & set(server.keys("prefix"))


@needs_tmux
def test_persist_off_keeps_the_users_own_c_s_and_c_r(server):
    for key in RESURRECTS:
        server("bind-key", key, "display-message", f"mine {key}")
    server.load(starter(f"set -g {PERSIST} off"))
    prefix = server.keys("prefix")
    assert {key: prefix.get(key) for key in RESURRECTS} == {
        key: f'display-message "mine {key}"' for key in RESURRECTS
    }


@needs_tmux
def test_persist_off_after_on_unsets_the_options_and_loads_nothing_more(empty):
    empty.load(starter())
    empty.load(starter(f"set -g {PERSIST} off"))
    assert options(empty) == dict.fromkeys(OPTIONS, "")
    assert loaded(empty) == "tmux-resurrect tmux-continuum"


@needs_tmux
def test_tmux_starts_with_the_plugins_and_continuum_restores_from_home(alone):
    saved = Path(alone.env["HOME"]) / ".local/share/tmux/resurrect"
    saved.mkdir(parents=True)
    (saved / "last").symlink_to(saved / "tmux_resurrect_x.txt")
    (saved / "tmux_resurrect_x.txt").write_text(
        "pane\trestored\t1\t:one\t1\t:*\t1\t:/\t1\tcat\t:\n"
        "window\trestored\t1\t:one\t1\t:*\tc1a5,250x9,0,0,0\t:\n"
        "state\trestored\t\n",
        encoding="utf-8",
    )
    alone.start(starter())
    assert persistence.saves(status_right(alone)) == 1
    wait_for(lambda: "restored" in alone("list-sessions", "-F", "#{session_name}"), timeout=15)


def status_right(server) -> str:
    return server.option("-g", "status-right")


def record(server) -> str:
    return server("show-options", "-gqv", colours.record("status-right")).removesuffix("\n")


@needs_tmux
@pytest.mark.parametrize("mode", ["auto", "off"])
def test_after_a_second_init_status_right_carries_continuums_save_once(persisting, mode):
    persisting.load(starter(f"set -g @tmuxkit-colours {mode}"))
    first = status_right(persisting)
    assert persistence.saves(first) == 1
    assert record(persisting) == first
    persisting.load(starter(f"set -g @tmuxkit-colours {mode}"))
    assert status_right(persisting) == first
    assert record(persisting) == first
    bar = colours.STATUS_RIGHT if mode == "auto" else colours.TMUX_DEFAULTS["status-right"]
    assert first.endswith(bar)
    saver = persisting.option("-g", "@resurrect-save-script-path")
    assert saver == str(Path(persisting.env["TMUX_PLUGIN_DIR"]) / "tmux-resurrect/scripts/save.sh")


@needs_tmux
def test_a_users_status_right_gets_continuums_save_and_stays_theirs(persisting):
    persisting.load(starter("set -g status-right mine"))
    persisting.load(starter("set -g status-right mine"))
    assert persistence.saves(status_right(persisting)) == 1
    assert status_right(persisting).endswith(")mine")
    assert record(persisting) == ""


@needs_tmux
def test_persist_off_takes_continuums_save_out_of_tmuxkits_status_right(persisting):
    persisting.load(starter())
    assert "resurrect" in persisting.keys("prefix")["C-s"]
    persisting.load(starter(f"set -g {PERSIST} off"))
    assert status_right(persisting) == colours.STATUS_RIGHT
    assert record(persisting) == colours.STATUS_RIGHT
    assert not set(RESURRECTS) & set(persisting.keys("prefix"))


@needs_tmux
def test_the_guard_writes_what_continuum_writes(persisting):
    persisting.load(starter())
    continuum = Path(persisting.env["TMUX_PLUGIN_DIR"]) / "tmux-continuum"
    assert status_right(persisting) == persistence.guard(
        DEFAULTS, colours.STATUS_RIGHT, continuum, MAIN
    )


def within(server, monkeypatch) -> None:
    """Gives this process the environment `tmuxkit plugins` has when the server runs it, so tmux
    reaches the scratch server through $TMUX."""
    for name in [name for name in os.environ if name not in server.env]:
        monkeypatch.delenv(name)
    for name, value in server.env.items():
        monkeypatch.setenv(name, value)
    pid = server("display-message", "-p", "#{pid}").strip()
    monkeypatch.setenv("TMUX", f"{server.socket},{pid},0")


def last_save(server) -> str:
    return server("show-options", "-gqv", persistence.LAST_SAVE).strip()


@needs_tmux
def test_on_the_default_socket_plugins_puts_back_the_save_continuum_skipped(server, monkeypatch):
    # continuum's stand-in never adds its save, as continuum does when it sees another tmux.
    server.load(starter())
    assert status_right(server) == colours.STATUS_RIGHT
    assert last_save(server) == ""
    within(server, monkeypatch)
    monkeypatch.setattr(persistence, "main_server", lambda socket: True)
    assert plugins.load() == 0
    continuum = Path(server.env["TMUX_PLUGIN_DIR"]) / "tmux-continuum"
    kept = f"#({continuum}/scripts/continuum_save.sh){colours.STATUS_RIGHT}"
    assert status_right(server) == kept
    assert record(server) == kept
    assert last_save(server).isdigit()
    assert plugins.load() == 0
    assert status_right(server) == kept
    assert record(server) == kept


@needs_tmux
def test_the_guard_keeps_a_users_status_right_theirs(server, monkeypatch):
    server.load(starter("set -g status-right mine"))
    within(server, monkeypatch)
    monkeypatch.setattr(persistence, "main_server", lambda socket: True)
    plugins.load()
    assert status_right(server).endswith("/scripts/continuum_save.sh)mine")
    assert persistence.saves(status_right(server)) == 1
    assert record(server) == ""


@needs_tmux
def test_with_persist_off_plugins_run_by_hand_adds_no_save(server, monkeypatch):
    server.load(starter(f"set -g {PERSIST} off"))
    within(server, monkeypatch)
    monkeypatch.setattr(persistence, "main_server", lambda socket: True)
    plugins.load()
    assert status_right(server) == colours.STATUS_RIGHT
    assert last_save(server) == ""
