"""The switch table, reading @tmuxkit-* options from `show-options -g`, and validating them."""

from __future__ import annotations

import pytest
from scratch import needs_tmux

from tmuxkit import switches
from tmuxkit.switches import ANY_KEY, CURRENT, decode, is_key, parse, resolve

DEFAULTS = {
    "@tmuxkit-prefix": "C-a",
    "@tmuxkit-herdr-keys": "on",
    "@tmuxkit-colours": "auto",
    "@tmuxkit-sidebar": "on",
    "@tmuxkit-pin-sidebar": "off",
    "@tmuxkit-hotbar": "on",
    "@tmuxkit-wkt": "on",
    "@tmuxkit-persist": "on",
    "@tmuxkit-resume-agents": "off",
}
AWKWARD = [
    *("a b", "it's", 'say "hi"', "#{pane_id}", "a;", ";", "$HOME", "~/x", "back\\slash"),
    *("one\ntwo", "%H", "#[fg=red]", "##", "#S", "{a}", "é ✓", "\t", "\x1b[x", "C-\\"),
    *("\\", "~", "#", "$", '"', "'", " ", 'a"b', "a'b", "{", "}", "%", "\\'", "\\;", "x;"),
]
KEYS = ["C-a", "C-b", "M-a", "C-M-x", "c-m-S-x", "^a", "^B", "`", "-", "C--", "^", "~", "é"]
KEYS += ["F1", "f12", "Space", "C-Space", "BSpace", "Enter", "M-Enter", "Escape", "Tab", "BTab"]
KEYS += ["Up", "S-Left", "PgUp", "PageDown", "IC", "DC", "Home", "End", "KP/", "KPEnter"]
KEYS += ["User0", "None", "any", "0x61", "0xe9", "C-\\", "M-\\", "\\", ";", "[NUL]", "WheelUpPane"]
NOT_KEYS = ["", "C-", "M-", "X-a", "C-foo", "Foo", "F13", "ab", "\t", "C-a C-b", "0x", "0xzz"]
NOT_KEYS += ["^ab", "Spacebar", "\x01", "é✓"]


def test_the_table_is_the_plans():
    assert [(s.name, s.values, s.default) for s in switches.SWITCHES] == [
        ("@tmuxkit-prefix", ANY_KEY, "C-a"),
        ("@tmuxkit-herdr-keys", ("on", "off"), "on"),
        ("@tmuxkit-colours", ("auto", "dark", "light", "off"), "auto"),
        ("@tmuxkit-sidebar", ("on", "off"), "on"),
        ("@tmuxkit-pin-sidebar", ("on", "off"), "off"),
        ("@tmuxkit-hotbar", ("on", "off"), "on"),
        ("@tmuxkit-wkt", ("on", "off"), "on"),
        ("@tmuxkit-persist", ("on", "off"), "on"),
        ("@tmuxkit-resume-agents", ("on", "off"), "off"),
    ]


def test_no_switches_set_gives_every_default():
    assert resolve({}) == (DEFAULTS, [])


def test_valid_values_are_taken():
    options = {"@tmuxkit-colours": "light", "@tmuxkit-prefix": "C-Space", "@tmuxkit-wkt": "off"}
    assert resolve(options) == ({**DEFAULTS, **options}, [])


def test_a_bad_value_takes_the_default_and_is_a_problem():
    settings, problems = resolve({"@tmuxkit-colours": "blue", "@tmuxkit-hotbar": "off"})
    assert settings == {**DEFAULTS, "@tmuxkit-hotbar": "off"}
    assert problems == ['@tmuxkit-colours "blue" is not auto, dark, light or off; using auto']


def test_a_prefix_that_is_not_a_key_takes_the_default():
    assert resolve({"@tmuxkit-prefix": "C-foo"}) == (
        DEFAULTS,
        ['@tmuxkit-prefix "C-foo" is not a tmux key; using C-a'],
    )


def test_an_unknown_switch_is_a_problem_and_nothing_else():
    assert resolve({"@tmuxkit-colour": "dark"}) == (DEFAULTS, ["@tmuxkit-colour is not a switch"])


def test_problems_come_in_the_order_tmux_lists_the_options():
    _, problems = resolve({"@tmuxkit-b": "1", "@tmuxkit-wkt": "no", "@tmuxkit-a": "1"})
    assert problems == [
        "@tmuxkit-b is not a switch",
        '@tmuxkit-wkt "no" is not on or off; using on',
        "@tmuxkit-a is not a switch",
    ]


def test_tmuxkits_own_records_are_kept_and_are_not_switches():
    record = {"@tmuxkit-last-status-left": "x"}
    assert resolve(record) == ({**DEFAULTS, **record}, [])


def test_parse_keeps_only_tmuxkit_options_and_decodes_them():
    shown = (
        "@attention ''\n"
        '@tmuxkit-colours "a b"\n'
        "@tmuxkit-prefix C-\\\\\n"
        "@tmuxkitx 1\n"
        "prefix C-b\n"
        'status-format[0] "#[align=left]"\n'
    )
    assert parse(shown) == {"@tmuxkit-colours": "a b", "@tmuxkit-prefix": "C-\\"}


@pytest.mark.parametrize(
    ("shown", "value"),
    [
        ("''", ""),
        ("C-a", "C-a"),
        ('"a b"', "a b"),
        ('"it\'s \\"q\\" #{x} \\$H \\\\ é"', 'it\'s "q" #{x} $H \\ é'),
        ("'a\"b'", 'a"b'),
        ("\\#", "#"),
        ("\\~x", "~x"),
        ("a\\nb", "a\nb"),
        ("\\t", "\t"),
        ("\\033[x", "\x1b[x"),
        ("\\001", "\x01"),
        ("C-\\\\", "C-\\"),
        ('" "', " "),
        ("\\;", ";"),
    ],
)
def test_decode_undoes_tmuxs_quoting(shown, value):
    assert decode(shown) == value


@needs_tmux
def test_parse_reads_back_what_tmux_shows(server):
    expected = {name: server.option("-g", name) for name in CURRENT}
    for number, value in enumerate(AWKWARD):
        server("set-option", "-g", f"@tmuxkit-v{number}", value)
        expected[f"@tmuxkit-v{number}"] = value
    assert parse(server("show-options", "-g")) == expected


@pytest.mark.parametrize("key", KEYS)
def test_a_key(key):
    assert is_key(key)


@pytest.mark.parametrize("key", NOT_KEYS)
def test_not_a_key(key):
    assert not is_key(key)


@needs_tmux
def test_is_key_agrees_with_tmux(server):
    for key in KEYS + NOT_KEYS:
        taken = server.run("set-option", "-g", "prefix2", key)
        assert (taken.returncode == 0) == is_key(key), (key, taken.stderr)
