"""`tmuxkit doctor`: checks what tmuxkit needs, one line per check, and changes nothing."""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import tomllib
from collections.abc import Iterable, Iterator
from fnmatch import fnmatch
from pathlib import Path
from typing import NamedTuple

from tmuxkit import persistence, starter, switches, tmux
from tmuxkit.contract import PIECES
from tmuxkit.keys import HOTBAR

OK, WARN, PROBLEM, SKIP = "ok", "warn", "problem", "skip"
NO_SERVER = "no tmux server is running, so the switches and the bar aren't checked"
# hotbar's wrap of status-format[0] draws the toolbar from this option.
HOTBAR_WRAP = "#{E:@hotbar-toolbar}"
PLUGIN = "switchboard@ai-toolkit"
HAND_WIRED = re.compile(r"\bswitchboard\s+hook\b")
PI_SOURCE = "git:github.com/wmxscott/ai-toolkit"
PI_EXTENSION = "pi/extensions/switchboard.ts"


class Line(NamedTuple):
    status: str
    text: str
    fix: str = ""


def version(text: str) -> tuple[int, ...] | None:
    found = re.search(r"\d+(?:\.\d+)+", text)
    return tuple(int(part) for part in found[0].split(".")) if found else None


def requirement(name: str, needed: str, flag: str, formula: str) -> Line:
    if not shutil.which(name):
        return Line(PROBLEM, f"{name} isn't on PATH", f"brew install {formula}")
    try:
        output = subprocess.run(
            [name, flag], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10
        ).stdout
    except (OSError, subprocess.TimeoutExpired):
        output = ""
    found = version(output)
    if found is None:
        return Line(PROBLEM, f"{name} --version is unreadable", f"brew reinstall {formula}")
    shown = ".".join(map(str, found))
    if found < version(needed):
        return Line(PROBLEM, f"{name} {shown} is older than {needed}", f"brew upgrade {formula}")
    return Line(OK, f"{name} {shown}")


def pieces(settings: switches.Settings) -> Iterator[Line]:
    for piece in PIECES:
        if settings[piece.switch] != "on":
            yield Line(SKIP, f"{piece.name}: {piece.switch} is off")
        else:
            formula = f"wmxscott/tap/{piece.name}"
            yield requirement(piece.name, piece.tested_with, "--version", formula)


def starter_lines() -> Iterator[Line]:
    conf = starter.path()
    if not conf.exists():
        yield Line(PROBLEM, f"{conf} doesn't exist", "tmuxkit setup")
    elif not starter.loads_tmuxkit(conf.read_bytes().decode(errors="replace")):
        text = f"{conf} doesn't load tmuxkit; setup moves it aside and writes one that does"
        yield Line(PROBLEM, text, "tmuxkit setup")
    else:
        yield Line(OK, f"{conf} loads tmuxkit")
    if warning := starter.home_warning(conf):
        yield Line(WARN, *warning)


def server_options() -> dict[str, str] | None:
    """The switches and bar formats of the server in $TMUX, else the default server; None when
    neither runs."""
    try:
        return switches.parse(tmux.run("show-options", "-g", timeout=5))
    except (OSError, subprocess.TimeoutExpired, tmux.TmuxError):
        return None


def switch_lines(options: dict[str, str]) -> Iterator[Line]:
    conf = starter.path()
    for old in options:
        if new := switches.RENAMED.get(old):
            yield Line(WARN, f"{old} is now {new}", f"rename it in {conf}")
    _, problems = switches.resolve(options)
    fix = f"correct it in {conf}, then run: tmux source-file {conf}"
    yield from (Line(PROBLEM, problem, fix) for problem in problems)
    if not problems:
        yield Line(OK, "every @tmuxkit-* option is a switch with a valid value")


def bar(options: dict[str, str]) -> Iterator[Line]:
    settings, _ = switches.resolve(options)
    reload = f"tmux source-file {starter.path()}"
    if settings[HOTBAR] == "on":
        try:
            shown = tmux.run("show-options", "-gv", "status-format[0]", timeout=5)
        except (OSError, subprocess.TimeoutExpired, tmux.TmuxError):
            shown = ""
        if HOTBAR_WRAP in shown:
            yield Line(OK, "hotbar's toolbar is in status-format[0]")
        else:
            text = "hotbar's toolbar isn't in status-format[0], as a status-format set below "
            yield Line(
                PROBLEM, text + "the load line leaves it", f"move that above it, then: {reload}"
            )
    if settings[persistence.PERSIST] == "on":
        count = persistence.saves(options.get("status-right", ""))
        if count == 1:
            yield Line(OK, "continuum's save is in status-right, once")
        elif count == 0:
            text = "continuum's save isn't in status-right, so it doesn't autosave: a status-right "
            if persistence.main_server(current_socket()):
                text += "set below the load line leaves it"
                yield Line(PROBLEM, text, f"move that above it, then: {reload}")
            else:
                text += "set below the load line, or another tmux server when tmuxkit loaded, "
                text += "leaves it"
                fix = f"move that above it or stop that server, then: {reload}"
                yield Line(PROBLEM, text, fix)
        else:
            yield Line(PROBLEM, f"continuum's save is in status-right {count} times", reload)


def socket_dir() -> Path:
    return Path(os.environ.get("TMUX_TMPDIR") or "/tmp", f"tmux-{os.getuid()}").resolve()


def live(path: Path) -> bool:
    with socket.socket(socket.AF_UNIX) as probe:
        probe.settimeout(1)
        try:
            probe.connect(str(path))
        except OSError:
            return False
    return True


def other_servers(ours: Path) -> list[str]:
    """The socket names of the live tmux servers besides the one at `ours`."""
    try:
        found = sorted(socket_dir().iterdir())
    except OSError:
        found = []
    ours = ours.resolve()
    return [
        path.name for path in found if path.resolve() != ours and path.is_socket() and live(path)
    ]


def current_socket() -> Path:
    """The socket of the server in $TMUX, else the default server's."""
    current = os.environ.get("TMUX", "").partition(",")[0]
    return Path(current) if current else socket_dir() / "default"


def servers() -> Iterator[Line]:
    """Other tmux servers: continuum autosaves only while its server is the only one, except on
    the default socket, where tmuxkit keeps its save in status-right."""
    ours = current_socket()
    others = other_servers(ours)
    if others and persistence.main_server(ours):
        text = f"another tmux server is running ({', '.join(others)}), but tmuxkit keeps "
        yield Line(OK, text + "continuum's autosave on the default socket")
        return
    for name in others:
        text = f"another tmux server, {name}, is running, so continuum won't autosave"
        yield Line(PROBLEM, text, f"tmux -L {name} kill-server")
    if not others:
        yield Line(OK, "no other tmux server is running")


def read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def table(data: dict, key: str) -> dict:
    found = data.get(key)
    return found if isinstance(found, dict) else {}


def hand_wired(hooks: object) -> bool:
    return bool(HAND_WIRED.search(json.dumps(hooks)))


def installed(command: str, folder: Path) -> bool:
    return bool(shutil.which(command)) or folder.is_dir()


# Each way an agent reaches switchboard's hooks: what it is, and the command that removes it.
Reach = tuple[str, str]


def once(agent: str, reaches: list[Reach], missing: Line) -> Line:
    if not reaches:
        return missing
    if len(reaches) == 1:
        return Line(OK, f"{agent} reaches switchboard's hooks through {reaches[0][0]}")
    text = f"{agent} reaches switchboard's hooks {len(reaches)} times: "
    text += "; ".join(what for what, _ in reaches)
    return Line(PROBLEM, text, reaches[-1][1])


def claude() -> Line:
    folder = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    if not installed("claude", folder):
        return Line(SKIP, "Claude Code isn't installed")
    entries = read_json(folder / "plugins" / "installed_plugins.json")
    entries = [e for e in table(entries, "plugins").get(PLUGIN) or [] if isinstance(e, dict)]
    # A project's settings can be the user's own file, through a link; that's one scope.
    scopes = {(folder / "settings.json").resolve(): ("user", "")}
    for entry in entries:
        scope, project = entry.get("scope"), entry.get("projectPath")
        if scope in ("project", "local") and project:
            name = "settings.json" if scope == "project" else "settings.local.json"
            cd = f"cd {project} && "
            scopes.setdefault((Path(project) / ".claude" / name).resolve(), (scope, cd))
    reaches: list[Reach] = []
    wired: list[Reach] = []
    for path, (scope, cd) in scopes.items():
        settings = read_json(path)
        if table(settings, "enabledPlugins").get(PLUGIN) is True:
            where = "" if scope == "user" else f" in {path.parent.parent}"
            remove = f"{cd}claude plugin uninstall {PLUGIN} --scope {scope}"
            reaches.append((f"the plugin at {scope} scope{where}", remove))
        if hand_wired(settings.get("hooks")):
            remove = reaches[-1][1] if reaches else f"delete them from {path}"
            wired.append((f"hooks wired by hand in {path}", remove))
    fix = f"claude plugin {'enable' if entries else 'install'} {PLUGIN}"
    missing = Line(PROBLEM, "Claude Code doesn't reach switchboard's hooks", fix)
    return once("Claude Code", reaches + wired, missing)


def codex() -> Line:
    folder = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    if not installed("codex", folder):
        return Line(SKIP, "Codex isn't installed")
    try:
        config = tomllib.loads((folder / "config.toml").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        config = {}
    remove = f"codex plugin remove {PLUGIN}"
    plugin = table(config, "plugins").get(PLUGIN)
    reaches: list[Reach] = []
    if isinstance(plugin, dict) and plugin.get("enabled", True) is True:
        reaches.append(("the plugin", remove))
        trusted = table(table(config, "hooks"), "state")
        if not any(key.startswith(f"{PLUGIN}:") for key in trusted):
            text = "Codex hasn't trusted switchboard's hooks, so they don't run"
            return Line(PROBLEM, text, "start codex, open /hooks, and trust switchboard's with t")
    hooks = folder / "hooks.json"
    if hand_wired(read_json(hooks).get("hooks")):
        reaches.append((f"hooks wired by hand in {hooks}", remove))
    missing = Line(PROBLEM, "Codex doesn't reach switchboard's hooks", f"codex plugin add {PLUGIN}")
    return once("Codex", reaches, missing)


def loads(filters: object, path: str) -> bool:
    """Whether a Pi package's resource filter keeps `path`: a list keeps what its patterns
    match, or everything when it has only ! exclusions."""
    if not isinstance(filters, list):
        return True
    patterns = [str(pattern).removeprefix("./") for pattern in filters]
    keep = [p.lstrip("+") for p in patterns if not p.startswith(("!", "-"))]
    drop = [p[1:] for p in patterns if p.startswith(("!", "-"))]

    def matches(pattern: str) -> bool:
        return fnmatch(path, pattern) or fnmatch(Path(path).name, pattern)

    if not filters or (keep and not any(map(matches, keep))):
        return False
    return not any(map(matches, drop))


def pi() -> Line:
    folder = Path(os.environ.get("PI_CODING_AGENT_DIR") or Path.home() / ".pi" / "agent")
    if not installed("pi", folder):
        return Line(SKIP, "Pi isn't installed")
    reaches: list[Reach] = []
    for package in read_json(folder / "settings.json").get("packages") or []:
        entry = package if isinstance(package, dict) else {"source": package}
        if "ai-toolkit" in str(entry.get("source")) and loads(
            entry.get("extensions"), PI_EXTENSION
        ):
            reaches.append(("ai-toolkit's package", f"pi remove {PI_SOURCE}"))
    for copy in sorted((folder / "extensions").glob("switchboard*")):
        reaches.append((f"a copy in {copy}", f"rm {'-r ' if copy.is_dir() else ''}{copy}"))
    missing = Line(PROBLEM, "Pi doesn't reach switchboard's hooks", f"pi install {PI_SOURCE}")
    return once("Pi", reaches, missing)


def checks() -> Iterator[Line]:
    yield requirement("tmux", "3.8", "-V", "tmux")
    yield requirement("fzf", "0.59", "--version", "fzf")
    options = server_options()
    settings, _ = switches.resolve(options or {})
    yield from pieces(settings)
    yield from starter_lines()
    if options is None:
        yield Line(SKIP, NO_SERVER)
    else:
        yield from switch_lines(options)
        yield from bar(options)
    if settings[persistence.PERSIST] == "on":
        yield from servers()
    yield claude()
    yield codex()
    yield pi()


def render(line: Line) -> str:
    return f"{line.status:<8} {line.text}" + (f"; fix: {line.fix}" if line.fix else "")


def report(lines: Iterable[Line]) -> int:
    failed = False
    for line in lines:
        print(render(line), flush=True)
        failed |= line.status == PROBLEM
    return 1 if failed else 0


def run() -> int:
    return report(checks())
