"""Colours and the bar: the user's theme.conf, the hex Crust, and the guard on the bar's formats."""

from __future__ import annotations

import shlex

import pytest
from pyte.graphics import FG_BG_256
from scratch import Client, Server, needs_tmux, starter
from test_loader import USERS_CORE_OPTIONS
from test_switches import DEFAULTS

from tmuxkit import colours, loader, switches

# The user's theme.conf, as tmuxkit ports it.
THEME_CONF = """\
# Catppuccin: Macchiato when the terminal reports a dark background, Latte when light.
set -g theme detect

set -g dark-theme-black "#363a4f"
set -g dark-theme-dark-grey "#6e738d"
set -g dark-theme-light-grey "#a5adcb"
set -g dark-theme-white "#cad3f5"
set -g dark-theme-red "#ed8796"
set -g dark-theme-green "#a6da95"
set -g dark-theme-yellow "#eed49f"
set -g dark-theme-blue "#8aadf4"
set -g dark-theme-cyan "#8bd5ca"
set -g dark-theme-magenta "#c6a0f6"

set -g light-theme-black "#ccd0da"
set -g light-theme-dark-grey "#9ca0b0"
set -g light-theme-light-grey "#6c6f85"
set -g light-theme-white "#4c4f69"
set -g light-theme-red "#d20f39"
set -g light-theme-green "#40a02b"
set -g light-theme-yellow "#df8e1d"
set -g light-theme-blue "#1e66f5"
set -g light-theme-cyan "#179299"
set -g light-theme-magenta "#8839ef"

# Crust, from the full Catppuccin palette the Ghostty themes put in slots 16-41.
set -g status-style "bg=colour41,fg=themewhite"
set -g status-left-length 80
set -g status-right-length 120
# wkt names sessions <repo>/<branch>; the repo and the branch get their own colours.
%hidden SESSION="#{?#{m:*/*,#{session_name}},#[fg=thememagenta]#[bold]#{s|/.*||:session_name}#[fg=themedarkgrey]#[nobold]/#[fg=themecyan]#{s|^[^/]*/||:session_name},#[fg=thememagenta]#[bold]#S}"
set -g status-left " #{?client_prefix,#[fg=themeyellow],#[fg=themedarkgrey]}● #{?#{==:#{client_key_table},resize},#[fg=themeyellow]RESIZE ,}#{?window_zoomed_flag,#[fg=themeyellow]ZOOM ,}$SESSION#[default]  "
set -g status-right "#{E:@attention} "
set -g window-status-format "#[fg=themelightgrey] #I #W "
set -g window-status-current-format "#[fg=themeblue,reverse,bold] #I #W "
# tmux 3.8 underlines the current window by default.
set -g window-status-current-style default
set -g window-status-separator ""
set -g window-status-bell-style "fg=themeyellow,bold"

set -g pane-border-style "fg=themeblack"
set -g pane-active-border-style "fg=themeblue"
set -g message-style "bg=themeblack,fg=themewhite,fill=themeblack,width=40%,align=right"
set -g message-command-style "bg=themeblack,fg=themewhite"
set -g mode-style "bg=themeblack,fg=themewhite"
# tmux 3.8 fills a popup with themedarkgrey until its program draws, which flashes.
set -g popup-style "bg=default,fg=default"
set -g popup-border-style "fg=themeblue"
set -g popup-border-lines rounded
set -g clock-mode-colour themeblue
"""  # noqa: E501
CURRENT_BAR = USERS_CORE_OPTIONS + 'set -g @attention ""\n' + THEME_CONF
CRUST = {"dark": "181926", "light": "dce0e8"}
COLOUR41 = FG_BG_256[41]
RECORDS = {"@tmuxkit-last-status-left", "@tmuxkit-last-status-right"}


def theme_conf() -> dict[str, str]:
    options = {}
    hidden = {}
    for text in THEME_CONF.splitlines():
        if not text or text.startswith("#"):
            continue
        words = shlex.split(text)
        if words[0] == "%hidden":
            name, _, value = words[1].partition("=")
            hidden[name] = value
            continue
        assert words[:2] == ["set", "-g"]
        value = words[3]
        for name, hidden_value in hidden.items():
            value = value.replace(f"${name}", hidden_value)
        options[words[2]] = value
    return options


def set_by(settings) -> dict[str, str]:
    commands = list(colours.commands(settings))
    assert all(command[:2] in (("set", "-g"), ("set", "-goq")) for command in commands)
    return {command[2]: command[3] for command in commands}


def unset_by(settings) -> list[str]:
    commands = list(colours.commands(settings))
    assert all(command[:2] == ("set", "-gu") for command in commands)
    return [command[2] for command in commands]


AUTO_STYLE = "bg=#{?#{==:#{client_theme},light},#dce0e8,#181926},fg=themewhite"


def test_colours_and_the_bar_come_right_after_the_keys():
    assert loader.SECTIONS[2] == ("colours and the bar", colours.commands)


def test_it_sets_theme_conf_with_the_hex_crust_and_records_the_bar():
    expected = {**theme_conf(), "status-style": AUTO_STYLE, "@attention": ""}
    expected["@tmuxkit-last-status-left"] = expected["status-left"]
    expected["@tmuxkit-last-status-right"] = expected["status-right"]
    assert set_by(DEFAULTS) == expected


def test_attention_is_only_set_when_switchboard_has_not_set_it():
    assert ("set", "-goq", "@attention", "") in list(colours.commands(DEFAULTS))


@pytest.mark.parametrize("mode", ["dark", "light"])
def test_a_fixed_mode_forces_the_theme_and_its_crust(mode):
    options = set_by({**DEFAULTS, colours.SWITCH: mode})
    assert options["theme"] == mode
    assert options["status-style"] == f"bg=#{CRUST[mode]},fg=themewhite"
    assert {**options, "theme": "detect", "status-style": AUTO_STYLE} == set_by(DEFAULTS)


def test_off_unsets_everything_on_sets_but_attention():
    on = set_by(DEFAULTS)
    off = unset_by({**DEFAULTS, colours.SWITCH: "off"})
    assert len(off) == len(set(off))
    assert set(off) == set(on) - {"@attention"}


def test_tmuxkit_sets_the_bar_over_tmuxs_defaults():
    settings = {**DEFAULTS, **colours.TMUX_DEFAULTS}
    assert set_by(settings) == set_by(DEFAULTS)


@pytest.mark.parametrize("name", ["status-left", "status-right"])
def test_tmuxkit_sets_the_bar_over_what_it_set_last_time(name):
    settings = {**DEFAULTS, name: "old", f"@tmuxkit-last-{name}": "old"}
    assert set_by(settings)[name] == colours.BAR[name]


@pytest.mark.parametrize("mode", ["auto", "off"])
@pytest.mark.parametrize("name", ["status-left", "status-right"])
def test_a_users_own_bar_format_is_left_alone(name, mode):
    settings = {**DEFAULTS, colours.SWITCH: mode, name: "mine", f"@tmuxkit-last-{name}": "old"}
    named = {command[2] for command in colours.commands(settings)}
    assert name not in named
    assert f"@tmuxkit-last-{name}" not in named


def test_the_switch_read_carries_the_bar_formats():
    shown = 'status-left "[#{session_name}] "\nstatus-right "x \\"y\\""\nstatus-style default\n'
    settings, problems = switches.resolve(switches.parse(shown))
    assert problems == []
    assert settings == {**DEFAULTS, "status-left": "[#{session_name}] ", "status-right": 'x "y"'}


@needs_tmux
def test_the_recorded_defaults_are_tmuxs(server):
    assert {name: server.option("-g", name) for name in colours.BAR} == colours.TMUX_DEFAULTS


@needs_tmux
def test_tmuxkits_bar_formats_read_back_unchanged(server):
    server.load(starter())
    settings, _ = switches.resolve(switches.parse(server("show-options", "-g")))
    for name, value in colours.BAR.items():
        assert settings[name] == value


@pytest.fixture
def reference(request, tmp_path):
    """A second scratch server, for what tmuxkit's should look like."""
    other = Server(tmp_path / "reference")
    request.addfinalizer(other.kill)
    return other


def attach(request, server, theme) -> Client:
    # Named, since automatic-rename shows whatever process tmux catches starting.
    server("rename-window", "-t", "main:", "one")
    server("new-window", "-d", "-t", "main:", "-n", "two", "cat")
    server("rename-session", "-t", "main", "tmuxkit/colours")
    client = Client(server, theme)
    request.addfinalizer(client.close)
    return client


def cells(client, crust: str | None = None) -> list[tuple]:
    """The bar's cells. With `crust`, colour41 is that hex, as tmuxkit draws it."""
    return [
        cell._replace(bg=crust) if crust and cell.bg == COLOUR41 else cell for cell in client.row(0)
    ]


@needs_tmux
@pytest.mark.parametrize("theme", ["dark", "light"])
def test_the_bar_is_the_users_current_bar(scratch, reference, request, theme):
    scratch.start(starter())
    reference.start(CURRENT_BAR)
    for name in theme_conf():
        if name != "status-style":
            assert scratch.option("-g", name) == reference.option("-g", name), name
    ours = attach(request, scratch, theme)
    theirs = attach(request, reference, theme)
    drawn = cells(ours)
    assert "tmuxkit/colours   1 one  2 two " in "".join(cell.data for cell in drawn)
    assert drawn[0][2] == CRUST[theme]
    assert drawn == cells(theirs, CRUST[theme])


@needs_tmux
def test_the_bar_follows_the_terminal_when_it_changes(scratch, request):
    scratch.start(starter())
    client = attach(request, scratch, "dark")
    assert client.row(0)[0].bg == CRUST["dark"]
    client.report("light")
    assert client.row(0)[0].bg == CRUST["light"]
    client.report("dark")
    assert client.row(0)[0].bg == CRUST["dark"]


@needs_tmux
def test_a_fixed_mode_ignores_the_terminal(scratch, request):
    scratch.start(starter("set -g @tmuxkit-colours dark"))
    client = attach(request, scratch, "light")
    first = client.row(0)[0]
    assert (first.bg, first.fg) == (CRUST["dark"], "cad3f5")


@needs_tmux
def test_off_then_on_then_off_leaves_tmuxs_defaults(scratch, reference, request):
    reference.start(USERS_CORE_OPTIONS)
    scratch.start(starter("set -g @tmuxkit-colours off"))
    assert {n: scratch.option("-g", n) for n in theme_conf()} == {
        n: reference.option("-g", n) for n in theme_conf()
    }
    scratch.load(starter())
    scratch.load(starter("set -g @tmuxkit-colours off"))
    for name in [*theme_conf(), *RECORDS]:
        assert scratch.option("-gq", name) == reference.option("-gq", name), name
    ours = attach(request, scratch, "dark")
    theirs = attach(request, reference, "dark")
    assert cells(ours)[:60] == cells(theirs)[:60]


@needs_tmux
@pytest.mark.parametrize("name", ["status-left", "status-right"])
@pytest.mark.parametrize("mode", ["auto", "off"])
def test_a_bar_format_set_above_the_load_line_survives_init_twice(server, name, mode):
    mine = f"set -g {name} 'mine #{{session_name}}'"
    for _ in range(2):
        server.load(starter(mine, f"set -g @tmuxkit-colours {mode}"))
        assert server.option("-g", name) == "mine #{session_name}"
    other = "status-right" if name == "status-left" else "status-left"
    if mode == "auto":
        assert server.option("-g", other) == colours.BAR[other]


@needs_tmux
def test_a_bar_format_taken_out_of_the_starter_stays_until_tmux_restarts(scratch):
    scratch.start(starter("set -g status-right mine"))
    assert scratch.option("-g", "status-right") == "mine"
    scratch.load(starter())
    assert scratch.option("-g", "status-right") == "mine"


@needs_tmux
def test_a_reload_keeps_switchboards_attention(server):
    server.load(starter())
    assert server.option("-g", "@attention") == ""
    server("set", "-g", "@attention", "#[fg=red]2 waiting")
    server.load(starter())
    assert server.option("-g", "@attention") == "#[fg=red]2 waiting"
