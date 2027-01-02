"""What the TypeScript packs' type checkers print, and which of it is certain (M2.43).

Measured on a medium browser product: the shell handed a screen `onSignedIn` while the screen called `onAuthenticated`,
so signing in through the page did nothing. The page's build strips the types unread, so the compiler, which names the
fault and its line, never ran; three page tests failed at every round and the screen was rewritten four times.

A strict type check also says much that is no fault when the code runs: a value that may be null, an event's target read
too loosely, a parameter with no type. Those are left out here, so a builder or a fixer is sent only what fails.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

#: `tsc` over the project's own configuration: it writes nothing.
TSC = ("npx", "tsc", "--noEmit", "-p", "tsconfig.json")
#: The same for single-file components, each by its framework's own checker.
VUE_TSC = ("npx", "vue-tsc", "--noEmit", "-p", "tsconfig.json")
SVELTE_CHECK = ("npx", "svelte-check", "--tsconfig", "./tsconfig.json", "--output", "machine-verbose")
NGC = ("npx", "ngc", "-p", "tsconfig.app.json", "--noEmit")

_COLOURS = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
#: `src/App.tsx(12,5): error TS2322: ...`, and `src/app/app.html:12:5 - error NG8002: ...` of a checker that prints for
#: people.
_AN_ERROR = re.compile(
    r"^(?P<file>[^\s(:][^(:]*)(?:\((?P<line>\d+),\d+\):|:(?P<at>\d+):\d+\s+-)\s+error\s+(?P<code>(?:TS|NG)-?\d+):\s+"
    r"(?P<message>.*)$")

#: A name, a module, an export or a member that is not there; a type imported as a value.
_NOT_THERE = frozenset({2304, 2305, 2306, 2307, 2339, 2551, 2552, 2614, 2724, 2792, 1484, 1485})
#: A call with too few or too many arguments; a part handed a property it does not take, or not one it needs.
_DOES_NOT_FIT = frozenset({2554, 2555, 2353, 2559, 2561, 2739, 2740, 2741})
#: A value of the wrong kind: certain when a part is missing from it, a type's opinion when it may only be empty.
_THE_WRONG_KIND = frozenset({2322, 2345, 2769})
#: A template's own: an element nothing declares, a property or event the element does not have.
_TEMPLATE = frozenset({8001, 8002})

_A_PART_IS_MISSING = re.compile(
    r"does not exist (?:on|in) type|is missing in type|missing the following properties|too few arguments"
    r"|No overload matches|has no properties in common", re.I)
#: The browser's own general types: the code reads them rightly and the types say only that they are general.
_A_GENERAL_TYPE = re.compile(
    r"on type '(?:never|unknown|object|\{\}|[^']*\b(?:EventTarget|Event|Element|HTMLElement|Node|Window & typeof globalThis)\b"
    r"[^']*)'")


def _errors(output: str) -> list[tuple[str, int, int, str]]:
    """Every error the checker printed: (file, line, code, its message with the innermost line of its explanation)."""
    found: list[tuple[str, int, int, str]] = []
    lines = _COLOURS.sub("", str(output or "")).splitlines()
    for at, line in enumerate(lines):
        opened = line.find("{")
        if opened >= 0 and '"type"' in line:  # one JSON object a line, its lines counted from 0
            try:
                said = json.loads(line[opened:])
                if str(said.get("type") or "").upper() == "ERROR":
                    parts = [part.strip() for part in str(said.get("message") or "").splitlines() if part.strip()]
                    message = " ".join(dict.fromkeys([*parts[:1], *parts[-1:]]))
                    code = str(said.get("code") or "")
                    found.append((str(said.get("filename") or ""), int((said.get("start") or {}).get("line") or 0) + 1,
                                  int(code) if code.isdigit() else 0, message))
            except (ValueError, TypeError, AttributeError):
                pass
            continue
        match = _AN_ERROR.match(line.strip())
        if match is None:
            continue
        message = match["message"].strip()
        below = []
        for following in lines[at + 1:]:
            if not following[:1].isspace():
                break
            if following.strip():
                below.append(following.strip())
        if below and match["line"] and below[-1] != message:
            message = f"{message} {below[-1]}"
        code = int(re.sub(r"\D", "", match["code"])[-4:])
        found.append((match["file"].strip(), int(match["line"] or match["at"]), code, message))
    return found


def certain_errors(output: str) -> list[tuple[str, int, int, str]]:
    """The checker's errors that say the code fails when it runs: a name that is not there, or parts that do not fit."""
    kept = []
    for file, line, code, message in _errors(output):
        if not file or "node_modules" in file or _A_GENERAL_TYPE.search(message):
            continue
        if code in _NOT_THERE or code in _DOES_NOT_FIT or code in _TEMPLATE or (
                code in _THE_WRONG_KIND and _A_PART_IS_MISSING.search(message)):
            kept.append((file, line, code, message))
    return kept


_AN_IMPORT = re.compile(r"""\bimport\s+(?:type\s+)?(?P<names>[^;'"]*?)\s+from\s*['"](?P<module>\.[^'"]*)['"]""")
_A_NAME = re.compile(r"[A-Za-z_$][\w$]*")
_AN_ELEMENT = re.compile(r"<([A-Z][\w$]*)")


def names_from_other_files(text: str, line: int) -> list[tuple[str, str]]:
    """(name, the relative module it is imported from) for what line `line` uses of the product's other files; for a
    property of an element written over several lines, the element's."""
    modules: dict[str, str] = {}
    for match in _AN_IMPORT.finditer(text):
        for part in match["names"].strip("{} \n").replace("{", ",").replace("}", ",").split(","):
            found = _A_NAME.findall(part.replace("* as ", " ").replace("type ", " "))
            if found:
                modules[found[-1]] = match["module"]
    lines = text.splitlines()
    if not 1 <= line <= len(lines):
        return []
    here = [name for name in _A_NAME.findall(lines[line - 1]) if name in modules]
    if not here:
        for earlier in reversed(lines[max(0, line - 40):line]):
            opened = _AN_ELEMENT.findall(earlier)
            if opened:
                here = [opened[-1]] if opened[-1] in modules else []
                break
    return [(name, modules[name]) for name in dict.fromkeys(here)]


#: How an imported module's name becomes a file, tried in order.
_SUFFIXES = ("", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".vue", ".svelte", "/index.ts", "/index.tsx", "/index.js")


def other_side(project: Path, file: str, line: int) -> list[tuple[str, str]]:
    """(name, file of the project that defines it) for what line `line` of `file` uses of the product's other files."""
    base = Path(project).resolve()
    try:
        used = names_from_other_files((base / file).read_text(encoding="utf-8", errors="replace"), line)
    except OSError:
        return []
    found = []
    for name, module in used:
        stem = (base / file).parent / module
        for candidate in (Path(f"{stem}{suffix}") for suffix in _SUFFIXES):
            if candidate.is_file():
                where = candidate.resolve()
                if where.is_relative_to(base):
                    found.append((name, where.relative_to(base).as_posix()))
                break
    return found


def checked_by(command: tuple[str, ...]) -> dict[str, object]:
    """The fields of a pack whose types `command` checks."""
    return {"typecheck": command, "type_errors": certain_errors, "other_side": other_side}


__all__ = ["NGC", "SVELTE_CHECK", "TSC", "VUE_TSC", "certain_errors", "checked_by", "names_from_other_files", "other_side"]
