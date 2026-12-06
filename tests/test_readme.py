"""The README's switches and keys tables against the data init binds from."""

from __future__ import annotations

import re
from pathlib import Path

from tmuxkit import keys, switches

README = Path(__file__).parent.parent / "README.md"
WHERE = {"prefix": "prefix", "no prefix": "root", "copy mode": "copy-mode-vi"}
WHERE["resize mode"] = "resize"
NONE = "—"


def ticked(cell: str) -> list[str]:
    return re.findall(r"`([^`]+)`", cell)


def cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def tables(section: str) -> list[tuple[str, list[dict[str, str]]]]:
    """Each table under the README's `## <section>`, with the `###` heading above it, as rows
    keyed by the table's header."""
    _, title, after = README.read_text(encoding="utf-8").partition(f"\n## {section}\n")
    assert title, f"the README has no {section} section"
    found = []
    heading = section
    lines = iter(after.splitlines())
    for line in lines:
        if line.startswith("## "):
            break
        if line.startswith("### "):
            heading = line[4:]
        elif line.startswith("|"):
            header = cells(line)
            next(lines)
            rows = []
            for row in lines:
                if not row.startswith("|"):
                    break
                rows.append(dict(zip(header, cells(row), strict=True)))
            found.append((heading, rows))
    return found


def test_the_switches_table_is_switches_py():
    [(_, rows)] = tables("Switches")
    documented = [
        (
            *ticked(row["Switch"]),
            row["Values"] if row["Values"] == "a tmux key" else tuple(ticked(row["Values"])),
            *ticked(row["Default"]),
        )
        for row in rows
    ]
    assert documented == [
        (s.name, "a tmux key" if s.values is switches.ANY_KEY else s.values, s.default)
        for s in switches.SWITCHES
    ]


def documented_keys() -> tuple[dict[tuple[str, str], str], dict[tuple[str, str], str | None]]:
    """Each key's heading, and the switch of each key in a table with a Switch column."""
    groups, switched = {}, {}
    for heading, rows in tables("Keys"):
        for row in rows:
            for key in ticked(row["Key"]):
                place = (WHERE[row["Where"]], key)
                assert place not in groups, f"{place} is in the README twice"
                groups[place] = heading
                if "Switch" in row:
                    switched[place] = None if row["Switch"] == NONE else ticked(row["Switch"])[0]
    return groups, switched


def test_the_keys_tables_are_keys_py():
    groups, switched = documented_keys()
    data = {(b.table, b.key): b for b in keys.KEYS}
    assert groups == {place: b.group[0].upper() + b.group[1:] for place, b in data.items()}
    assert switched == {place: data[place].switch for place in switched}
