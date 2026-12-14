"""A test file's definition that a later one of the same name replaces, so the runner never collects its tests (LF.2204).

Measured on one run: a repair of the locked acceptance file added a test after a class's docstring and opened a second
`class TestTruncate` below it. Python binds a name to its last definition, so the first class - and the one test in it -
was never collected. The release saw "written but never ran"; three rounds of writers, told to make it "a test of its
own", did not move it, and the run ended failed on a product its hidden tests passed whole.

So the harness finds such a definition itself and gives the earlier one a name of its own (`TestTruncate_2`), which
keeps every test in the file collected and changes no test's code. Which definitions a later one replaces is the
language's (`LanguageSupport.replaced_by_a_redefinition`); a definition is renamed only when it holds a test
(`LanguageSupport.test_starts`), so a helper is never touched. Scope is read from indentation: two definitions of one
name replace each other only at the same indent inside the same enclosing definition.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Shadowed:
    """A definition a later one of the same name replaces: its name and the 1-based lines of both."""

    name: str
    line: int
    replaced_at: int


@dataclass(frozen=True)
class _Definition:
    name: str
    index: int
    indent: int
    scope: tuple[int, ...]
    span: tuple[int, int]


def _readings(suffix: str) -> tuple[tuple[re.Pattern[str], ...], tuple[re.Pattern[str], ...]] | None:
    """(definition patterns, test-start patterns) of the language a file of `suffix` is written in, or None."""
    from app.stacks.languages import LANGUAGES, Gap

    for row in LANGUAGES:
        if suffix.lower() not in row.suffixes:
            continue
        if isinstance(row.replaced_by_a_redefinition, Gap) or isinstance(row.test_starts, Gap):
            return None
        return (tuple(re.compile(pattern) for pattern in row.replaced_by_a_redefinition),
                tuple(re.compile(pattern, re.M) for pattern in row.test_starts))
    return None


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(" \t"))


def _definitions(lines: Sequence[str], patterns: Iterable[re.Pattern[str]]) -> list[_Definition]:
    found: list[_Definition] = []
    open_: list[_Definition] = []
    patterns = tuple(patterns)
    for index, line in enumerate(lines):
        match = next((m for pattern in patterns if (m := pattern.match(line))), None)
        if match is None:
            continue
        indent = _indent(line)
        while open_ and open_[-1].indent >= indent:
            open_.pop()
        definition = _Definition(match.group("name"), index, indent, tuple(d.index for d in open_), match.span("name"))
        found.append(definition)
        open_.append(definition)
    return found


def _block(lines: Sequence[str], definition: _Definition) -> str:
    """The definition's own line and every line after it indented deeper, blank lines included."""
    end = definition.index + 1
    while end < len(lines) and (not lines[end].strip() or _indent(lines[end]) > definition.indent):
        end += 1
    return "".join(lines[definition.index:end])


def _the_replaced(lines: Sequence[str], suffix: str) -> list[tuple[_Definition, _Definition]]:
    """Each (earlier definition holding a test, the last definition that replaces it)."""
    readings = _readings(suffix)
    if readings is None:
        return []
    patterns, test_starts = readings
    definitions = _definitions(lines, patterns)
    last: dict[tuple[tuple[int, ...], int, str], _Definition] = {}
    for definition in definitions:
        last[(definition.scope, definition.indent, definition.name)] = definition
    replaced = []
    for definition in definitions:
        later = last[(definition.scope, definition.indent, definition.name)]
        if later is definition:
            continue
        if any(start.search(_block(lines, definition)) for start in test_starts):
            replaced.append((definition, later))
    return replaced


def shadowed(text: str, suffix: str) -> list[Shadowed]:
    """The definitions in a test file of `suffix` that hold a test and that a later one of the same name replaces."""
    lines = (text or "").splitlines(keepends=True)
    return [Shadowed(earlier.name, earlier.index + 1, later.index + 1) for earlier, later in _the_replaced(lines, suffix)]


def renamed(text: str, suffix: str) -> tuple[str, list[str]]:
    """`text` with each replaced definition holding a test given a name of its own, and what was renamed."""
    lines = (text or "").splitlines(keepends=True)
    replaced = _the_replaced(lines, suffix)
    if not replaced:
        return text, []
    taken = set(re.findall(r"\w+", text))
    said = []
    for earlier, later in replaced:
        number = 2
        while f"{earlier.name}_{number}" in taken:
            number += 1
        new = f"{earlier.name}_{number}"
        taken.add(new)
        line = lines[earlier.index]
        lines[earlier.index] = line[:earlier.span[0]] + new + line[earlier.span[1]:]
        said.append(f"`{earlier.name}` at line {earlier.index + 1}, replaced by the one at line {later.index + 1}, "
                    f"renamed `{new}`")
    return "".join(lines), said


def rename_in(paths: Iterable[Path], root: Path) -> list[str]:
    """Rename every replaced definition holding a test in these files, in place; what was renamed. Never raises."""
    changed: list[str] = []
    for path in paths:
        try:
            text = path.read_text(encoding="utf-8")
            new, said = renamed(text, path.suffix)
            if not said:
                continue
            path.write_text(new, encoding="utf-8")
            shown = path.relative_to(root).as_posix() if path.is_relative_to(root) else str(path)
            changed += [f"{shown}: {each}" for each in said]
        except Exception:  # noqa: BLE001 - the file stays as written
            logger.debug("Could not read %s for definitions a later one replaces", path, exc_info=True)
    if changed:
        logger.warning("Renamed test definitions a later one of the same name replaced, so their tests are collected: "
                       "%s", "; ".join(changed))
    return changed


def why_never_collected(text: str, suffix: str, test_name: str) -> str:
    """Why `test_name` is never collected when it sits in, or is, a definition a later one replaces; "" otherwise."""
    lines = (text or "").splitlines(keepends=True)
    for earlier, later in _the_replaced(lines, suffix):
        if earlier.name != test_name and not re.search(rf"\b{re.escape(test_name)}\b", _block(lines, earlier)):
            continue
        return (f"`{earlier.name}` is defined twice at one level of this file (lines {earlier.index + 1} and "
                f"{later.index + 1}): the later definition replaces the earlier, so everything in the earlier is "
                f"never collected. Give the earlier one a name of its own, or move its tests into the later one.")
    return ""
