"""Building tmuxkit's config from the switches, and writing tmux commands as config lines."""

from __future__ import annotations

import shlex

import pytest
from scratch import needs_tmux
from test_switches import AWKWARD, DEFAULTS

from tmuxkit import __version__, loader
from tmuxkit.tmux import Raw, line, quote

USERS_CORE_OPTIONS = """\
set -g default-terminal "tmux-256color"
set -g terminal-features[90] "xterm-ghostty:RGB:extkeys:usstyle:clipboard:focus:sync:hyperlinks"
set -g terminal-features[91] "xterm-256color:RGB:usstyle:clipboard:focus"
set -g extended-keys always
set -g extended-keys-format csi-u
set -g allow-passthrough on
set -g focus-events on
set -s escape-time 10
set -g set-clipboard on
set -g history-limit 50000
set -g mouse on
set -g detach-on-destroy off
set -g base-index 1
set -g pane-base-index 1
set -g renumber-windows on
set -g mode-keys vi
set -g status-position top
set -g display-time 2000
"""


def test_the_core_options_are_the_users_tmux_conf_unchanged():
    expected = [tuple(shlex.split(text)) for text in USERS_CORE_OPTIONS.splitlines()]
    assert list(loader.core_options(DEFAULTS)) == expected


def test_the_core_options_come_first():
    assert loader.SECTIONS[0] == ("core options", loader.core_options)


def test_render_heads_the_file_then_writes_each_section_under_its_title(monkeypatch):
    sections = [("one", lambda _: [("set", "-g", "@a", "x y")]), ("two", lambda _: [])]
    monkeypatch.setattr(loader, "SECTIONS", sections)
    assert loader.render(DEFAULTS) == (
        f"# Written by tmuxkit {__version__} each time it loads. Change tmux.conf, not this.\n"
        "\n# one\nset -g @a 'x y'\n\n# two\n"
    )


def test_render_writes_the_core_options_as_the_user_does():
    rendered = loader.render(DEFAULTS)
    body = rendered.split("# core options\n", 1)[1].split("\n# keys\n", 1)[0]
    assert body == USERS_CORE_OPTIONS.replace('"', "")


def test_render_is_the_same_each_time():
    assert loader.render(DEFAULTS) == loader.render(dict(DEFAULTS))


@pytest.mark.parametrize(
    ("arg", "word"),
    [
        ("on", "on"),
        ("terminal-features[90]", "terminal-features[90]"),
        ("xterm:RGB,a.b/c@d+f=g", "xterm:RGB,a.b/c@d+f=g"),
        ("%H", "'%H'"),
        ("a b", "'a b'"),
        ("it's", "'it'\"'\"'s'"),
        ("", "''"),
        ("~", "'~'"),
        ("#{pane_id}", "'#{pane_id}'"),
    ],
)
def test_quote(arg, word):
    assert quote(arg) == word


def test_line_quotes_each_word():
    assert line(("set", "-g", "@x", "a;b")) == "set -g @x 'a;b'"


def test_line_writes_tmux_syntax_as_it_is():
    assert line(("bind-key", "x", Raw('a "b" \\; c'))) == 'bind-key x a "b" \\; c'


@needs_tmux
def test_tmux_reads_a_quoted_word_back_as_it_was(server, tmp_path):
    path = tmp_path / "quoted.conf"
    lines = [line(("set", "-g", f"@v{n}", value)) for n, value in enumerate(AWKWARD)]
    path.write_text("".join(f"{text}\n" for text in lines), encoding="utf-8")
    server("source-file", str(path))
    for number, value in enumerate(AWKWARD):
        assert server.option("-g", f"@v{number}") == value


def test_write_replaces_the_state_file(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    loader.write("old\n")
    path = loader.write("new\n")
    assert path == tmp_path / "tmuxkit" / "tmuxkit.conf"
    assert path.read_text(encoding="utf-8") == "new\n"
    assert sorted(p.name for p in path.parent.iterdir()) == ["tmuxkit.conf"]


def test_a_failed_write_leaves_no_temporary_file(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    (tmp_path / "tmuxkit" / "tmuxkit.conf" / "in-the-way").mkdir(parents=True)
    with pytest.raises(loader.LoadError, match=r"^can't write .*/tmuxkit/tmuxkit\.conf: "):
        loader.write("new\n")
    assert sorted(p.name for p in (tmp_path / "tmuxkit").iterdir()) == ["tmuxkit.conf"]


def test_the_state_file_follows_xdg_state_home(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    assert loader.state_file() == tmp_path / "tmuxkit" / "tmuxkit.conf"
    monkeypatch.setenv("XDG_STATE_HOME", "")
    monkeypatch.setenv("HOME", str(tmp_path))
    assert loader.state_file() == tmp_path / ".local" / "state" / "tmuxkit" / "tmuxkit.conf"
