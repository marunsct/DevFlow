"""The suite read against itself before it is locked (LF.2427-LF.2429, LF.2431). Always on: these are test faults.

Measured over a frozen week of small runs, three shapes of wrong locked test that no check looked for, each a product
bent to it or a test that could never pass:

- two tests of a league service's file created a team under the same name, `Red Lions ${SUFFIX}` with `SUFFIX` made
  once when the file loads, and both expected 201, while a third test of the suite expected a taken name refused 409:
  the suite could pass only on a product that accepts an exact duplicate, and a fixer made the product do that;
- a word-statistics tool's test compared its own helper's answer with a literal list (`assert expected_words(text) ==
  [...]`): neither side came from the product, so the test failed the same whatever was built, and two right fixes
  were put back for "breaking" it;
- a page's test asserted a hidden record's row hidden, then used that row's own control: a step on what the test had
  just shown is not there.

So before the lock each is named, for the suite's writers to settle:

- `tests_that_create_one_unique_value_twice` (a): two tests of one file whose create of a record at one route sends
  the same values - literals, or literals whose code inside is only names made once for the file - and each expects a
  success, where another create at that route in the suite expects 409 (the suite's own word that the value is unique).
  A command or a library, whose harness-kept setup gives each test its own store, is not read.
- `checks_that_never_read_the_product` (b): a check every value of which the test wrote or worked out itself - a
  literal, a name bound only to such values, a call of a helper of the suite whose code only works on such values -
  in a test that reads the product elsewhere. Anything else (a test's parameter, a name the harness's files give, a
  call of anything not the suite's own, a call given a route) may come from the product and is never named.
- `steps_on_what_the_test_showed_absent` (c): a call at a route after which the test expects 404 or 410, followed by a
  call at the same route that expects a success, with no create between (a `POST` or a `PUT` may make it again; a
  `DELETE` may be answered alike twice); and, where the stack's pack reads its page tests, a step on a locator the
  test has just asserted is not on the page (`uses_of_what_was_shown_absent`).
- `repairs_that_dropped_their_distinguishing_input` (LF.2431): a test under repair whose locked version gave an input
  no other test gives, and whose repaired version gives none of its own: measured on one run, a dispute repair of the
  one test of an uneven share swapped its amount for the brief's evenly dividing example, which the product already
  passed, and kept the test's name.

What a test is, which lines check, and how a setting is read when a file loads come from the language table
(`app.stacks.languages`: `test_starts`, `assertion_lines`, `setting_read_at_load`, the literal and interpolation
spellings); the helpers a suite defines come from the code graph's syntax-tree reading
(`app.analysis.parsed_definitions`) and the names it uses of the product's files from the code graph
(`app.analysis.project_graph`). Nothing here names a language, a framework or a runner. Every function never raises.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

logger = logging.getLogger(__name__)

#: The most findings each check gives.
MOST_FINDINGS = 8
#: Lines one statement is read across, at most, to its brackets' close.
MOST_STATEMENT_LINES = 12
#: Characters of a line quoted in a finding.
MOST_QUOTED = 160

_QUOTES = "'\"`"
_A_NAME = re.compile(r"[A-Za-z_$][\w$]*")
_A_NUMBER = re.compile(r"-?\d+(?:\.\d+)?")
#: A route or an address given as a literal: `'/teams'`, `"http://localhost:3000/teams"`.
_A_ROUTE = re.compile(r"^(?:/[^\s]*|[a-z][a-z0-9+.-]*://\S*)$", re.I)
#: The status a window of a test expects, as a number outside a literal.
_SUCCESS = re.compile(r"^2\d\d$")
_TAKEN = "409"
_GONE = ("404", "410")
#: A call that makes a record, made again by a `PUT`, or answered alike twice by a `DELETE`: the protocol's own words.
_CREATES = re.compile(r"(?i)\bpost\b")
_MAKES_OR_REMOVES = re.compile(r"(?i)\b(?:post|put|delete|del)\b")
_REMOVES = re.compile(r"(?i)\b(?:delete|del)\b")
#: A comment line, as the table's languages write one (a Rust or PHP attribute, `#[...]`, is not).
_A_COMMENT_LINE = re.compile(r"^\s*(?://|#(?!\[)|/\*|\*)")
#: A call whose name says it checks, in the words test helpers are named with across languages: `assertSuccess(`.
_A_CHECK_BY_NAME = re.compile(r"(?i)(?<![\w$])(?:assert|expect|verify|check|should|must)\w*\s*[(!]")


# --- reading a line ---------------------------------------------------------------------------------------------------


@dataclass
class _Read:
    """What one line or statement holds: its literals and numbers, and the names that start an expression (`roots`),
    each with whether it is called; the roots inside a literal's code are kept apart (`inside`)."""

    literals: list[str] = field(default_factory=list)
    prefixed: list[tuple[str, str, str]] = field(default_factory=list)
    numbers: list[str] = field(default_factory=list)
    roots: list[tuple[str, bool]] = field(default_factory=list)
    inside: list[tuple[str, bool]] = field(default_factory=list)
    #: Whether anything is called in it, a member included: `request.post(...)`.
    calls: bool = False


def _codes_in(body: str, prefix: str) -> list[str]:
    from app.stacks.languages import FORMATTED, FORMATTING_PREFIX, INTERPOLATIONS

    codes = [m.group("code") for pattern in INTERPOLATIONS for m in re.finditer(pattern, body)]
    if prefix and FORMATTING_PREFIX.match(prefix):
        codes += [m.group("code").split("!")[0].split(":")[0] for m in re.finditer(FORMATTED, body)]
    return codes


def _previous(code: str, at: int) -> str:
    k = at - 1
    while k >= 0 and code[k] in " \t":
        k -= 1
    return code[k] if k >= 0 else ""


def _next(code: str, at: int) -> str:
    k = at
    while k < len(code) and code[k] in " \t":
        k += 1
    return code[k:k + 2]


def _read(code: str) -> _Read:
    """`code` read as tokens: literals (with a prefix that opens them), numbers and the names that begin an expression.

    A name after `.`, `->` or `::` is a member, not a root; a name followed by `:` after `{`, `,` or `(`, or by `=` after
    `(` or `,`, is a key or an argument's name."""
    from app.stacks.languages import LITERAL_PREFIX

    found = _Read()
    i, n = 0, len(code)
    while i < n:
        char = code[i]
        if char in _QUOTES:
            quote = code[i:i + 3] if code[i:i + 3] in ("'''", '"""') else char
            end, k = -1, i + len(quote)
            while k < n:
                if code[k] == "\\":
                    k += 2
                    continue
                if code.startswith(quote, k):
                    end = k
                    break
                k += 1
            if end < 0:
                end = n
            body = code[i + len(quote):end]
            prefix = ""
            j = i - 1
            while j >= 0 and (code[j].isalpha() or code[j] in "$@"):
                j -= 1
            if j + 1 < i and (LITERAL_PREFIX.match(code[j + 1:i]) or code[j + 1:i] in ("$", "@", "$@", "@$")):
                prefix = code[j + 1:i]
            found.literals.append(body)
            found.prefixed.append((prefix, quote, body))
            for inner in _codes_in(body, prefix):
                inner_read = _read(inner)
                found.inside.extend(inner_read.roots + inner_read.inside)
            i = end + len(quote)
            continue
        if char.isdigit() and (i == 0 or not (code[i - 1].isalnum() or code[i - 1] in "_$.")):
            match = _A_NUMBER.match(code, i)
            if match:
                found.numbers.append(match.group())
                i = match.end()
                continue
        if char.isalpha() or char in "_$":
            match = _A_NAME.match(code, i)
            name = match.group()
            end = match.end()
            if end < n and code[end] in _QUOTES and (LITERAL_PREFIX.match(name) or name in ("$", "@")):
                i = end
                continue
            before = _previous(code, i)
            # A spread (`...items`) is no member's dot.
            member = ((before == "." and code[max(0, i - 3):i].strip() != "...")
                      or code[max(0, i - 2):i] in ("->", "::"))
            ahead = _next(code, end)
            called = ahead[:1] == "(" or ahead[:2] == "!("
            key = bool(before) and ((ahead[:1] == ":" and ahead[:2] != "::" and before in "{,(")
                                    or (ahead[:1] == "=" and ahead[:2] not in ("==", "=>") and before in "(,"))
            found.calls = found.calls or called
            if not member and not key:
                found.roots.append((name, called))
            i = end
            continue
        i += 1
    return found


def _blanked(code: str) -> str:
    """`code` with each literal's text blanked, its quotes and every position kept: brackets and `=` read as code."""
    out = list(code)
    i, n = 0, len(code)
    while i < n:
        if code[i] in _QUOTES:
            quote = code[i:i + 3] if code[i:i + 3] in ("'''", '"""') else code[i]
            k = i + len(quote)
            while k < n and not code.startswith(quote, k):
                if code[k] == "\\":
                    out[k] = " "
                    k += 1
                if k < n and code[k] != "\n":
                    out[k] = " "
                k += 1
            i = k + len(quote)
            continue
        i += 1
    return "".join(out)


def _depth(code: str) -> int:
    blank = _blanked(code)
    return sum(blank.count(c) for c in "([{") - sum(blank.count(c) for c in ")]}")


#: A line a statement goes on after: it ends on an operator, or the next begins with one.
_GOES_ON = re.compile(r"(?:[=+,(\[?\\]|&&|\|\||=>)\s*$")
_A_BLOCK_OPENER = re.compile(r"(?:\)|=>|\b(?:try|else|do|finally))\s*(?P<brace>\{)\s*$")
_GOES_ON_FROM = re.compile(r"^\s*(?:\.(?!\.\.)|\?|:(?!:)|&&|\|\||\+|-(?!-))")


def _statement(lines: list[str], at: int) -> tuple[str, int]:
    """The statement starting at line `at`: to where its brackets close and no line ends or begins on an operator, at
    most `MOST_STATEMENT_LINES`; and the index of its last line."""
    text, end = lines[at], at
    # A line that opens a block (`try {`, `if (...) {`, `... => {`) is a statement of its own: the block's lines are
    # read one by one, as a language that opens a block with `:` has them.
    opens = _A_BLOCK_OPENER.search(_blanked(text))
    if opens and _depth(text[:opens.start("brace")]) <= 0:
        return text, end
    while end + 1 < len(lines) and end - at < MOST_STATEMENT_LINES and (
            _depth(text) > 0 or _GOES_ON.search(_blanked(lines[end])) or _GOES_ON_FROM.match(lines[end + 1])):
        end += 1
        text += "\n" + lines[end]
    return text, end


_ASSIGNMENT = re.compile(r"(?<![=!<>:+\-*/%&|^~])(?::=|=)(?![=>~])")


def _binding(code: str, *, aliases: bool = True) -> tuple[list[str], str] | None:
    """(the names a statement binds, what it binds them to), or None: an assignment at the statement's top, a loop's
    `for x in/of y`, or a `... as x` (with `aliases`: at a file's top an alias is an import's name)."""
    blank = _blanked(code)
    depth = 0
    for k, char in enumerate(blank):
        if char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
        elif depth == 0 and char in ":=" and _ASSIGNMENT.match(blank, k):
            width = 2 if blank[k:k + 2] == ":=" else 1
            return [name for name, _ in _read(code[:k]).roots], code[k + width:]
    loop = re.match(r"\s*for\b\s*\(?\s*(?:const|let|var|val)?\s*(?P<lhs>[^=;]+?)\s+(?:in|of)\s+(?P<rhs>.+)$", blank, re.S)
    if loop:
        return [n for n, _ in _read(code[loop.start("lhs"):loop.end("lhs")]).roots], code[loop.start("rhs"):]
    alias = re.search(r"\bas\s+(?P<name>[A-Za-z_$][\w$]*)\s*:?\s*$", blank) if aliases else None
    if alias:
        return [alias.group("name")], code[:alias.start()]
    return None


# --- the suite as read ------------------------------------------------------------------------------------------------


@dataclass
class _Test:
    file: str
    name: str
    lines: list[str]
    first: int


@dataclass
class _File:
    relative: str
    text: str
    lines: list[str]
    tests: list[_Test]
    #: Names bound at the file's top, outside every test and helper, to what.
    top: dict[str, list[str]]
    #: Lines that read a setting as the file loads.
    settings: set[str]
    #: The suite's own helpers this file defines: name -> (their parameters, their body's lines).
    helpers: dict[str, tuple[set[str], list[str]]]


def _kept_by_the_harness(root: Path) -> set[str]:
    """The suite's files the pack keeps (its setup, its helpers): the harness's, not the writers'."""
    try:
        from app.stacks import contract

        found = contract.the_pack(root)
        if found is None:
            return set()
        pack, data = found
        project = str((data or {}).get("project") or "")
        project = project if project not in (".", "") else ""
        return {f"{project}/{path}".lstrip("/") if project else path for path in getattr(pack, "kept_files", ()) or ()}
    except Exception:  # noqa: BLE001 - none known
        return set()


def _patterns(path: str, field_name: str) -> list[re.Pattern[str]]:
    from app.analysis.stand_in_tests import row_for
    from app.stacks.languages import Gap

    row = row_for(path)
    value = getattr(row, field_name, None) if row is not None else None
    if value is None or isinstance(value, Gap):
        return []
    return [re.compile(pattern) for pattern in value]


def _is_check(path: str, line: str) -> bool:
    if _A_COMMENT_LINE.match(line):
        return False
    patterns = _patterns(path, "assertion_lines")
    return any(p.search(line) for p in patterns)


def _checks(path: str, statement: str) -> bool:
    """Whether a statement makes a check: by its language's spellings, or by a call whose name says it checks
    (`expectNoteNotFound(...)`, `assert_refused(...)`)."""
    return any(_is_check(path, line) for line in statement.splitlines()) or bool(_A_CHECK_BY_NAME.search(statement))


def _helpers(relative: str, text: str, lines: list[str], tests: list[_Test]) -> dict[str, tuple[set[str], list[str]]]:
    """The functions this suite file defines that are not its tests, by the syntax tree: their parameters and body."""
    from app.analysis.parsed_definitions import read

    parsed = read(relative, text)
    if parsed is None:
        return {}
    names = {test.name for test in tests}
    found: dict[str, tuple[set[str], list[str]]] = {}
    twice: set[str] = set()
    for definition in parsed.definitions:
        if definition.kind not in ("function", "method") or definition.name in names:
            continue
        if definition.name in found:
            twice.add(definition.name)
        head = lines[definition.first - 1] if 0 < definition.first <= len(lines) else ""
        at = head.find(definition.name)
        opened = head.find("(", at + len(definition.name)) if at >= 0 else -1
        params: set[str] = set()
        if opened >= 0:
            depth, k = 0, opened
            while k < len(head):
                depth += {"(": 1, ")": -1}.get(head[k], 0)
                if depth == 0:
                    break
                k += 1
            params = set(_A_NAME.findall(_blanked(head[opened + 1:k])))
        found[definition.name] = (params, lines[definition.first:definition.last])
    return {name: value for name, value in found.items() if name not in twice}


def _read_suite(root: str | Path) -> list[_File]:
    from app.acceptance import suite
    from app.analysis.shared_store_tests import tests_in

    root = Path(root)
    kept = _kept_by_the_harness(root)
    files: list[_File] = []
    for path in suite.suite_files(root):
        relative = path.relative_to(root).as_posix()
        if relative in kept or not _patterns(relative, "test_starts"):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        lines = text.splitlines()
        tests = []
        for one in tests_in(relative, text):
            first = text.count("\n", 0, one.start)
            # A test's end is where the next one starts: the line it starts on is not this test's.
            last = text.count("\n", 0, max(one.start, one.end - 1))
            tests.append(_Test(relative, one.name, lines[first:last + 1], first))
        helpers = _helpers(relative, text, lines, tests)
        inside: set[int] = set()
        for test in tests:
            inside.update(range(test.first, test.first + len(test.lines)))
        try:
            from app.analysis.parsed_definitions import read

            parsed = read(relative, text)
            for definition in parsed.definitions if parsed is not None else ():
                if definition.kind in ("function", "method", "class"):
                    inside.update(range(definition.first - 1, definition.last))
        except Exception:  # noqa: BLE001 - the tests' own lines alone
            pass
        settings = [p for p in _patterns(relative, "setting_read_at_load")]
        top: dict[str, list[str]] = {}
        read_at_load: set[str] = set()
        index = 0
        while index < len(lines):
            if index in inside or not lines[index].strip() or _A_COMMENT_LINE.match(lines[index]):
                index += 1
                continue
            statement, end = _statement(lines, index)
            bound = _binding(statement, aliases=False)
            if bound is not None:
                for name in bound[0]:
                    top.setdefault(name, []).append(bound[1])
                    if any(p.search(statement) for p in settings):
                        read_at_load.add(name)
            index = end + 1
        files.append(_File(relative, text, lines, tests, top, read_at_load, helpers))
    return files


def _product_names(root: str | Path, files: list[_File]) -> tuple[set[str], set[str]]:
    """The names the suite's files use of the product's own files, by the code graph; and the ways a literal may name
    one of those files - its path from the project, with and without its suffix, as a dotted module, and its top
    folder - so `import_module("shop.app")` or a program's path given to a process reaches the product."""
    names: set[str] = set()
    paths: set[str] = set()
    try:
        from app.acceptance import suite
        from app.analysis import project_graph
        from app.tools.repository import pinned_project_directory

        graph = project_graph.build(root)
        directory = suite.directory(root)
        under = Path(directory).resolve().relative_to(Path(root).resolve()).as_posix() if directory else ""
        project = (pinned_project_directory(root) or "").strip("/")
        for one in files:
            for name, target in ((graph.get(one.relative) or {}).get("uses") or {}).items():
                if not under or not str(target).startswith(under + "/"):
                    names.add(name)
        for relative in graph:
            if under and (relative == under or relative.startswith(under + "/")):
                continue
            inside = relative[len(project) + 1:] if project and relative.startswith(project + "/") else relative
            stem = inside.rsplit(".", 1)[0]
            paths.update({inside, stem, stem.replace("/", ".")})
            if "/" in stem:
                paths.add(stem.split("/", 1)[0])
    except Exception:  # noqa: BLE001 - none known
        logger.debug("Could not read the product's names", exc_info=True)
    return names, {path for path in paths if path and path not in (".", "..")}


def _names_a_product_file(literal: str, paths: set[str]) -> bool:
    text = literal.strip().lstrip("./").removeprefix("../")
    while text.startswith("../"):
        text = text[3:]
    return bool(text) and (text in paths or text.rsplit(".", 1)[0] in paths)


# --- what comes from the product --------------------------------------------------------------------------------------


class _Own:
    """Whether a value was written or worked out by the suite itself, never read from the product."""

    def __init__(self, files: list[_File], product: tuple[set[str], set[str]]) -> None:
        self.helpers: dict[str, tuple[set[str], list[str]]] = {}
        self.top: dict[str, list[str]] = {}
        self.read_at_load: set[str] = set()
        twice: set[str] = set()
        for one in files:
            for name, value in one.helpers.items():
                if name in self.helpers:
                    twice.add(name)
                self.helpers[name] = value
            for name, rhs in one.top.items():
                self.top.setdefault(name, []).extend(rhs)
            self.read_at_load |= one.settings
        for name in twice:
            self.helpers.pop(name, None)
        self.product, self.paths = product
        self._helper_own: dict[str, bool] = {}
        self._top_own: dict[str, bool] = {}

    def helper(self, name: str) -> bool:
        if name in self._helper_own:
            return self._helper_own[name]
        if name not in self.helpers or name in self.product:
            return False
        self._helper_own[name] = True  # a helper calling itself is judged by the rest of its code
        params, body = self.helpers[name]
        local = _bindings(body)
        verdict = all(self.expression(_read(line), local, params) for line in body
                      if line.strip() and not _A_COMMENT_LINE.match(line))
        self._helper_own[name] = verdict
        return verdict

    def top_level(self, name: str) -> bool:
        if name in self._top_own:
            return self._top_own[name]
        if name not in self.top or name in self.read_at_load or name in self.product:
            return False
        self._top_own[name] = True
        verdict = all(self.expression(_read(rhs), {}, set(), at_load=True) for rhs in self.top[name])
        self._top_own[name] = verdict
        return verdict

    def name(self, name: str, local: dict[str, list[str]], params: set[str], shadowed: set[str],
             seen: set[str]) -> bool:
        from app.stacks.languages import VALUE_WORDS

        if name in VALUE_WORDS:
            return True
        if name in shadowed:
            return False
        if name in local:
            if name in seen:
                return True
            return all(self.expression(_read(rhs), local, params, shadowed=shadowed, seen=seen | {name})
                       for rhs in local[name])
        if name in params:
            return True
        return self.top_level(name)

    def expression(self, read: _Read, local: dict[str, list[str]], params: set[str], *, at_load: bool = False,
                   shadowed: set[str] = frozenset(), seen: set[str] = frozenset()) -> bool:
        """Whether every value of `read` is the suite's own. At a file's top, as it loads, a member of a name nothing
        binds (a module's function: `re.compile(...)`) is the suite's own too; anywhere else it may reach the product."""
        from app.stacks.languages import VALUE_WORDS

        for name, called in [*read.roots, *read.inside]:
            if name in VALUE_WORDS:
                continue
            if name in self.product:
                return False
            if called:
                if name in local or name in params:
                    if not self.name(name, local, params, shadowed, seen):
                        return False
                    continue
                if name in shadowed or not self.helper(name):
                    return False
                continue
            if self.name(name, local, params, shadowed, seen):
                continue
            if at_load and name not in self.top and name not in self.product:
                continue
            return False
        # A call given a route or an address reaches a service, and a literal naming a file of the product reaches the
        # product, whoever makes it.
        if read.calls and any(_A_ROUTE.match(lit.strip()) for lit in read.literals):
            return False
        return not any(_names_a_product_file(lit, self.paths) for lit in read.literals)


def _bindings(lines: list[str]) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    index = 0
    while index < len(lines):
        if not lines[index].strip() or _A_COMMENT_LINE.match(lines[index]):
            index += 1
            continue
        statement, end = _statement(lines, index)
        bound = _binding(statement)
        if bound is not None:
            for name in bound[0]:
                found.setdefault(name, []).append(bound[1])
        index = end + 1
    return found


_A_BLOCK_OPENS = re.compile(r"(?::|\{|\bdo|\bthen)\s*$")


def _changed_by(statement: str, names: Iterable[str]) -> set[str]:
    """The names of `names` a statement changes, at any depth: assigned (`x = ...`, `x[k] = ...`, `x.k = ...`), or
    called on (`x.push(...)`, `x.append(...)`)."""
    blank = _blanked(statement)
    changed = set()
    for name in names:
        written = re.escape(name)
        if re.search(rf"(?<![\w$.]){written}\s*(?:\[[^\]]*\]\s*|\.\s*[A-Za-z_$][\w$]*\s*)?"
                     rf"(?:[-+*/%|&^]?=(?![=>])|:=)", blank) or re.search(
                         rf"(?<![\w$.]){written}\s*\.\s*[A-Za-z_$][\w$]*\s*\(", blank):
            changed.add(name)
    return changed


def _filled_by_the_product(body: list[str], own: "_Own", local: dict[str, list[str]], shadowed: set[str]) -> set[str]:
    """The names a test binds that a statement which may read the product changes - a list a page's handler pushes to,
    a flag a loop over the product's answer sets, a value a callback assigns: whatever they were bound to first, they
    may hold what the product gave. A statement inside a block such a statement opens is read as one of them."""
    tainted: set[str] = set()
    opened: list[int] = []
    index = 0
    while index < len(body):
        line = body[index]
        if not line.strip() or _A_COMMENT_LINE.match(line):
            index += 1
            continue
        indent = len(line) - len(line.lstrip())
        while opened and indent <= opened[-1]:
            opened.pop()
        statement, end = _statement(body, index)
        reads = not own.expression(_read(statement), local, set(), shadowed=shadowed | tainted)
        if reads or opened:
            tainted |= _changed_by(statement, local)
        if reads and _A_BLOCK_OPENS.search(_blanked(statement.splitlines()[-1])):
            opened.append(indent)
        index = end + 1
    return tainted


def _without_the_check_words(path: str, code: str) -> str:
    """A check's statement without the words that make it a check (`expect(`, `assert`, `self.assertEqual(`), and the
    object it is called on: what is left is what it compares."""
    for pattern in _patterns(path, "assertion_lines"):
        code = pattern.sub(lambda m: "\x01(" if m.group().rstrip().endswith("(") else " ", code)
    # The object a check is called on (`$this->assertSame(`) is part of the check's words.
    code = re.sub(r"[A-Za-z_$][\w$]*\s*\x01", "", code)
    return code.replace("\x01", "")


def _shadowed(test: _Test) -> set[str]:
    """The names a test's opening line gives it - its parameters - which hide any of the file's of the same name."""
    from app.stacks.languages import VALUE_WORDS

    return {name for name, _ in _read(test.lines[0] if test.lines else "").roots} - VALUE_WORDS


def _quoted(line: str) -> str:
    return " ".join(line.split())[:MOST_QUOTED]


# --- (b) a check that never reads the product -------------------------------------------------------------------------


def _failed_at(result: Any, test: str, path: str, line: int, statement: str) -> bool:
    """Whether `result` shows the test `test` failing at the check written at `line` of `path` (1-based): its runner's
    message names the file and line, or quotes the check."""
    if result is None or not getattr(result, "ran", False):
        return False
    first = " ".join(statement.splitlines()[0].split()) if statement.strip() else ""
    for one in getattr(getattr(result, "report", None), "tests", None) or ():
        name = str(getattr(one, "name", "") or "")
        if getattr(one, "outcome", "") != "failed" or not (name == test or name.endswith(test) or test in name):
            continue
        message = str(getattr(one, "message", "") or "")
        if re.search(rf"{re.escape(Path(path).name)}:{line}\b", message):
            return True
        if len(first) >= 12 and first in " ".join(message.split()):
            return True
    return False


def checks_that_never_read_the_product(root: str | Path, result: Any = None) -> list[str]:
    """A finding for each check of a test neither side of which comes from the product (LF.2428); [] when none.

    Named before any measurement when the check compares literals alone or a value a helper of the suite worked out;
    any other such check (a test's own value checked, `tooLong.length` against 281) is named only when `result` shows
    the test failing at it: such a check that holds costs nothing, one that fails fails on every product."""
    try:
        from app.stacks.languages import VALUE_WORDS

        files = _read_suite(root)
        own = _Own(files, _product_names(root, files))
        findings: list[str] = []
        for one in files:
            for test in one.tests:
                body = test.lines[1:]
                local = _bindings(body)
                shadowed = _shadowed(test)
                shadowed |= _filled_by_the_product(body, own, local, shadowed)
                reads_the_product = False
                named: list[tuple[str, list[str], int]] = []
                opened: list[int] = []
                index = 0
                while index < len(body):
                    line = body[index]
                    if not line.strip() or _A_COMMENT_LINE.match(line):
                        index += 1
                        continue
                    indent = len(line) - len(line.lstrip())
                    while opened and indent <= opened[-1]:
                        opened.pop()
                    statement, end = _statement(body, index)
                    if _is_check(one.relative, line):
                        compared = _read(_without_the_check_words(one.relative, statement))
                        names = [n for n, _ in [*compared.roots, *compared.inside] if n not in VALUE_WORDS]
                        # A message is not a side: a check of two values compares values, not sentences.
                        values = [lit for lit in compared.literals if lit.strip() and not re.search(r"\s", lit.strip())]
                        enough = bool(names) or len(values) + len(compared.numbers) >= 2
                        # Inside a block a statement reading the product opens, the check is reached only on what
                        # the product gave.
                        if not opened and enough and own.expression(compared, local, set(), shadowed=shadowed):
                            helpers = [n for n, called in compared.roots if called and n in own.helpers]
                            named.append((statement, helpers, test.first + 2 + index))
                        elif names:
                            reads_the_product = True
                    elif not own.expression(_read(statement), local, set(), shadowed=shadowed):
                        reads_the_product = True
                        if _A_BLOCK_OPENS.search(_blanked(statement.splitlines()[-1])):
                            opened.append(indent)
                    index = end + 1
                if not reads_the_product:
                    continue
                for statement, helpers, line in named:
                    measured = _failed_at(result, test.name, one.relative, line, statement)
                    literals_alone = not [n for n, _ in [*_read(_without_the_check_words(one.relative, statement)).roots]
                                          if n not in VALUE_WORDS]
                    if not (helpers or literals_alone or measured):
                        continue
                    worked = (f", worked out by the suite's own {', '.join(f'`{h}`' for h in helpers)}"
                              if helpers else "")
                    worked += (" - and the measurement shows the test failing at this very check" if measured else "")
                    findings.append(
                        f"`{test.name}` in `{one.relative}` checks `{_quoted(statement)}`, and neither side of it comes "
                        f"from the product: each value in it is written in the test{worked}. Such a check passes or "
                        "fails the same whatever is built, so it proves nothing about the criterion, and a check that "
                        "fails this way fails on every product. Compare what the product gives (its answer, its "
                        "output, what it shows) with the value the brief gives, worked out from the brief's words, or "
                        "take the check out where another check of the test already compares the product's answer. "
                        "This is about the test, not the product.")
        return findings[:MOST_FINDINGS]
    except Exception:  # noqa: BLE001 - a check that cannot read the suite finds nothing
        logger.debug("Could not read the suite's checks against the product", exc_info=True)
        return []


# --- (a) and (c): calls at a route and what each expects ---------------------------------------------------------------


@dataclass
class _Call:
    """A statement of a test holding a route literal: the route as written, the values it sends, what its window expects,
    whether it makes or removes a record, and whether its values are the test's own."""

    test: _Test
    at: int
    route: str
    values: tuple[str, ...]
    statuses: tuple[str, ...]
    creates: bool
    makes_or_removes: bool
    its_own: bool
    line: str
    #: Whether it removes a record (`DELETE`), and its call as sent, spacing evened: two calls alike in every word.
    removes: bool = False
    sent: str = ""
    #: The names its route is written with: `id` in `/teams/${id}`, `kept` in `'/notes/' + kept.id`.
    route_names: tuple[str, ...] = ()
    #: The route as a finding names it: its literal.
    shown: str = ""
    #: Values made once for the file that it sends worked on (another case, other spacing): a refusal compares them.
    variants: tuple[str, ...] = ()


def _the_route(literal: str) -> str:
    text = literal.strip()
    if "://" in text:
        text = "/" + text.split("://", 1)[1].partition("/")[2]
    return text


def _the_route_argument(statement: str, literal: str) -> str:
    """The whole argument a route literal is written in - `'/notes/' + kept.id`, `` `/teams/${id}` `` - spacing evened;
    the literal alone when it is not an argument of its own."""
    blank = _blanked(statement)
    at = statement.find(literal)
    if at < 1:
        return " ".join(literal.split())
    start, depth = at - 1, 0
    while start >= 0:
        char = blank[start]
        if char in ")]}":
            depth += 1
        elif char in "([{":
            if depth == 0:
                break
            depth -= 1
        elif char == "," and depth == 0:
            break
        start -= 1
    if start < 0 or blank[start] not in "(,":
        return " ".join(literal.split())
    end, depth = at, 0
    while end < len(blank):
        char = blank[end]
        if char in "([{":
            depth += 1
        elif char in ")]}":
            if depth == 0:
                break
            depth -= 1
        elif char == "," and depth == 0:
            break
        end += 1
    return " ".join(statement[start + 1:end].split())


def _calls(one: _File, made_anew: frozenset[str]) -> list[_Call]:
    found: list[_Call] = []
    for test in one.tests:
        body = test.lines[1:]
        local = _bindings(body)
        index = 0
        while index < len(body):
            line = body[index]
            if not line.strip() or _A_COMMENT_LINE.match(line):
                index += 1
                continue
            statement, end = _statement(body, index)
            read = _read(statement)
            routes = [lit for lit in read.literals if _A_ROUTE.match(lit.strip())]
            if not routes or not read.calls:
                index = end + 1
                continue
            # What the statement expects: its own numbers, and those of the lines to its first check.
            window = [statement]
            if not _checks(one.relative, statement):
                k = end + 1
                while k < len(body):
                    later, later_end = _statement(body, k)
                    window.append(later)
                    if _checks(one.relative, later):
                        break
                    k = later_end + 1
                    if len(window) > 4:
                        break
            statuses = tuple(n for text in window for n in _read(text).numbers if re.fullmatch(r"[1-5]\d\d", n))
            outside = _blanked(statement)
            said = [lit.strip() for lit in read.literals]
            # A method given as a literal is written as the protocol writes it: `'POST'`, never a label `'delete'`.
            creates = bool(_CREATES.search(outside)) or "POST" in said
            changes = bool(_MAKES_OR_REMOVES.search(outside)) or bool({"POST", "PUT", "DELETE"} & set(said))
            bound = _binding(statement)
            sent = bound[1] if bound is not None else statement
            sent_read = _read(sent)
            # A name the test binds once to a value made once for the file - a literal, or one whose code is only names
            # the file binds at its top - sends that value: `name` of `` const name = `Red Lions ${SUFFIX}` ``.
            sent_names = {name for name, _ in sent_read.roots if name in local
                          and name not in (bound[0] if bound else ())}
            once = {name: _made_once_for_the_file(local[name], one, local) for name in sent_names}
            # Sent whole, such a name sends its value; worked on (`submitted.toUpperCase()`, `name + '-2'`), it sends a
            # value of the test's own - one a refusal of the value written another way may still compare alike.
            whole = {name for name in sent_names if once[name] is not None and _sent_whole(sent, name)}
            # A value of the test's own: a name it binds to anything else or works on, code inside a literal that is not
            # only names made once for the file, or a helper that makes a new value on every call.
            its_own = any(name not in whole for name in sent_names) or any(
                called or name in local or name not in one.top for name, called in sent_read.inside) or any(
                called and name in made_anew for name, called in sent_read.roots)
            values = tuple(sorted({*(lit for lit in sent_read.literals if _a_value_sent(lit)),
                                   *(lit for name in whole for lit in once[name] or ())}))
            variants = tuple(sorted({lit for name in sent_names - whole for lit in once[name] or ()}))
            argument = _the_route_argument(statement, routes[0])
            route_read = _read(argument)
            route = argument if argument != " ".join(routes[0].split()) else _the_route(routes[0])
            found.append(_Call(test, index, route, values, statuses, creates, changes, its_own, statement,
                               removes=bool(_REMOVES.search(outside)) or "DELETE" in said,
                               sent=" ".join(sent.split()),
                               route_names=tuple(n for n, _ in [*route_read.roots, *route_read.inside]),
                               shown=_the_route(routes[0]), variants=variants))
            index = end + 1
    return found


#: Code inside a literal (`${...}`, `{...}`, `#{...}`): a call there makes its value anew.
_INTERPOLATED_CODE = re.compile(r"[$#]?\{([^{}]*)\}")


def _sent_whole(sent: str, name: str) -> bool:
    """Whether `sent` sends `name` as it is - an argument, a field's value or a shorthand field of its own - and never
    works on it."""
    blank = _blanked(sent)
    uses = list(re.finditer(rf"(?<![\w.$]){re.escape(name)}(?![\w$])", blank))
    return bool(uses) and all(re.match(r"\s*(?:[,)}\]]|$)", blank[use.end():]) and
                              re.search(r"(?:[({\[,:]|=>?)\s*$", blank[:use.start()]) for use in uses)


def _made_once_for_the_file(texts: list[str], one: _File, local: dict[str, list[str]]) -> tuple[str, ...] | None:
    """The values a name bound once in a test to `texts` holds, where they are made once for the file - literals, with
    nothing in them but names the file binds at its top, never called and never bound in the test - else None."""
    if len(texts) != 1:
        return None
    from app.stacks.languages import VALUE_WORDS

    read = _read(texts[0])
    values = [lit for lit in read.literals if _a_value_sent(lit)]
    if not values or read.calls or any(n not in VALUE_WORDS for n, _ in read.roots):
        return None
    if any(called or name in local or name not in one.top for name, called in read.inside):
        return None
    if any("(" in code for lit in values for code in _INTERPOLATED_CODE.findall(lit)):
        return None
    return tuple(values)


#: A literal a call sends that is the protocol's, not a record's value: a method, a header's name, a media type.
_THE_PROTOCOL_S = re.compile(r"^(?:[A-Z]+|[A-Za-z]+(?:-[A-Za-z]+)+|[a-z]+/[\w.+-]+(?:;.*)?)$")


def _a_value_sent(literal: str) -> bool:
    text = literal.strip()
    return bool(text) and not _A_ROUTE.match(text) and not _THE_PROTOCOL_S.match(text)


def _alike(value: str) -> str:
    """A value as a refusal of the same value written another way compares it: case and spacing aside."""
    return " ".join(value.split()).casefold()


def _no_store_of_its_own(root: str | Path) -> bool:
    """Whether the product has nothing to start - a command or a library - whose harness-kept setup gives each test a
    store of its own."""
    try:
        from app.acceptance import start_output
        from app.stacks import contract

        found = contract.the_pack(root)
        return found is not None and start_output.has_nothing_to_start(found)
    except Exception:  # noqa: BLE001 - read as a service
        return False


def tests_that_create_one_unique_value_twice(root: str | Path) -> list[str]:
    """A finding for each value two tests of one file create a record with at one route, each expecting a success,
    where a create at that route elsewhere in the suite expects 409 (LF.2427); [] when none."""
    try:
        if _no_store_of_its_own(root):
            return []
        from app.acceptance import suite

        files = _read_suite(root)
        made_anew = suite.helpers_whose_result_differs_each_call(root)
        every = {one.relative: _calls(one, made_anew) for one in files}
        # The suite's own word that a value is unique at a route: a create there sending it, or it written another
        # way, expects 409.
        unique: dict[str, set[str]] = {}
        for calls in every.values():
            for call in calls:
                if call.creates and _TAKEN in call.statuses:
                    unique.setdefault(call.route, set()).update(_alike(value) for value in (*call.values,
                                                                                            *call.variants))
        findings: list[str] = []
        for relative, calls in every.items():
            by_value: dict[tuple[str, tuple[str, ...]], list[_Call]] = {}
            for call in calls:
                if (call.creates and unique.get(call.route, set()) & {_alike(v) for v in call.values} and not call.its_own
                        and any(_SUCCESS.match(s) for s in call.statuses) and _TAKEN not in call.statuses):
                    by_value.setdefault((call.route, call.values), []).append(call)
            for (route, values), made in by_value.items():
                tests = list(dict.fromkeys(call.test.name for call in made))
                if len(tests) < 2:
                    continue
                shown = ", ".join(f"'{value}'" for value in values[:3])
                findings.append(
                    f"{' and '.join(f'`{t}`' for t in tests[:4])} in `{relative}` each create a record at "
                    f"`{made[0].shown}` with "
                    f"{shown} and each expect a success, while the suite also expects a create there to be "
                    "refused 409 as already taken. The suite runs against one store and a value made once for the file "
                    "is the same in every test of it, so whichever runs second is refused on any product that keeps "
                    "the rule: the suite can pass only on a product that accepts a duplicate. Give each test a value "
                    "of its own, made inside that test at run time, and use it throughout that test; a test that "
                    "means to make the same value twice expects the second to be refused. This is about the test, not "
                    "the product.")
        return findings[:MOST_FINDINGS]
    except Exception:  # noqa: BLE001 - a check that cannot read the suite finds nothing
        logger.debug("Could not read the suite's creates of one value", exc_info=True)
        return []


def steps_on_what_the_test_showed_absent(root: str | Path) -> list[str]:
    """A finding for each step of a test that uses what the same test has just shown is not there (LF.2429); [] when
    none: a call at a route expected 404 or 410, then one at the same route expected to succeed, with no create or
    removal between; and, where the stack's pack reads its page tests, a step on a locator just asserted absent."""
    try:
        files = _read_suite(root)
        findings: list[str] = []
        for one in files:
            calls = _calls(one, frozenset())
            # A removal at a route records are made at removes one of them, chosen by what else it sends: the route
            # itself is still there.
            collections = {call.route for call in calls if call.creates}
            for test in one.tests:
                mine = [call for call in calls if call.test is test]
                body = test.lines[1:]
                for k, gone in enumerate(mine):
                    success = any(_SUCCESS.match(x) for x in gone.statuses)
                    refused = any(x.startswith("4") for x in gone.statuses)
                    removed = gone.removes and success and not refused and gone.route not in collections
                    shown_gone = any(x in _GONE for x in gone.statuses) and not success
                    if not (removed or shown_gone):
                        continue
                    for later in mine[k + 1:]:
                        if later.creates or (later.makes_or_removes and not later.removes):
                            break
                        between = "\n".join(body[gone.at + 1:later.at])
                        if _changed_by(between, gone.route_names):
                            break
                        if later.removes or later.route != gone.route:
                            continue
                        expects = any(_SUCCESS.match(x) for x in later.statuses) and not any(
                            x.startswith("4") for x in later.statuses)
                        # Shown gone by a call alike in every word, or removed by the test itself.
                        if expects and (removed or later.sent == gone.sent):
                            how = ("removes it" if removed else
                                   f"expects it to be gone ({'/'.join(x for x in gone.statuses if x in _GONE)})")
                            findings.append(
                                f"`{test.name}` in `{one.relative}` {how} at `{gone.shown}`, then uses it again and "
                                f"expects a success: `{_quoted(later.line)}`. Nothing between makes it again, so that "
                                "step acts on what the test has just shown is not there and fails on every product "
                                "that keeps the first answer. Make the record again first, or expect the step to be "
                                "refused as the brief says. This is about the test, not the product.")
                            break
            from app.stacks.languages import helper_readings_by_suffix

            reading = helper_readings_by_suffix().get(Path(one.relative).suffix.lower())
            read_page = getattr(reading, "uses_of_what_was_shown_absent", None)
            if callable(read_page):
                for line, title, name in read_page(one.text):
                    findings.append(
                        f"`{title}` in `{one.relative}` (line {line}) asserts `{name}` is not on the page, and its next "
                        f"step acts on what `{name}` finds: no step between could bring it back, so the step waits for "
                        "something the test has just shown is not there, on every product. Bring it back first (the "
                        "step the brief names for it), or check what the brief says happens instead. This is about the "
                        "test, not the product.")
        return list(dict.fromkeys(findings))[:MOST_FINDINGS]
    except Exception:  # noqa: BLE001 - a check that cannot read the suite finds nothing
        logger.debug("Could not read the suite's steps on what it showed absent", exc_info=True)
        return []


# --- LF.2431: a repair keeps the test's distinguishing input ----------------------------------------------------------


def _inputs(path: str, block: str) -> set[str]:
    """The values a test gives the product: the literals and numbers of its lines that are not checks, its opening line
    (its title) and comments aside."""
    found: set[str] = set()
    for line in block.splitlines()[1:]:
        if not line.strip() or _A_COMMENT_LINE.match(line) or _is_check(path, line) or _A_CHECK_BY_NAME.search(line):
            continue
        read = _read(line)
        found.update(value for value in read.literals if value.strip())
        found.update(read.numbers)
    return found


def _repairs_that_dropped_their_distinguishing_input(root: str | Path) -> list[tuple[str, str, str, str, set[str],
                                                                                  list[str], list[str]]]:
    """(file, test, its text as locked, its text now, the inputs it dropped, the tests giving what it gives now, those of
    them the product passed) for each test under repair whose locked version gave an input no other test of the suite
    gives, and whose repaired version keeps none of those and gives nothing other tests do not."""
    from app.acceptance import suite, suite_repair

    state = suite._state(root)
    under_repair = [str(name) for name in state.get("repairing") or []]
    if "lock" in state or not under_repair:
        return []
    shown = suite_repair.shown_by_the_harness(root)
    root_path = Path(root)
    locked = suite._the_files_of(root_path / suite.SNAPSHOT_DIR)
    now: dict[tuple[str, str], str] = {}
    before: dict[tuple[str, str], str] = {}
    for path in suite.suite_files(root):
        relative = path.relative_to(root_path).as_posix()
        text = path.read_text(encoding="utf-8", errors="replace")
        for title, block in suite._tests_by_name(relative, text).items():
            now[(relative, title)] = block
        if relative in locked:
            for title, block in suite._tests_by_name(relative, locked[relative]).items():
                before[(relative, title)] = block
    passed = {str(t.get("name", "")) for c in (suite.last_result(root).get("criteria") or {}).values()
              if isinstance(c, dict) for t in c.get("tests") or [] if isinstance(t, dict)
              and t.get("outcome") == "passed"}
    found = []
    for (relative, title), block in now.items():
        was = before.get((relative, title))
        if was is None or was == block:
            continue
        if not any(suite._same_test(title, name) for name in under_repair) or any(
                suite._same_test(title, name) for name in shown):
            continue
        others = {key: _inputs(key[0], other) for key, other in now.items() if key != (relative, title)}
        given_elsewhere = set().union(*others.values()) if others else set()
        distinct_before = _inputs(relative, was) - given_elsewhere
        after = _inputs(relative, block)
        if not distinct_before or distinct_before & after or after - given_elsewhere:
            continue
        sharing = [key[1] for key, values in others.items() if values & after]
        passing = [name for name in sharing if any(suite._same_test(name, p) for p in passed)]
        found.append((relative, title, was, block, distinct_before, sharing, passing))
    return found


def repairs_that_dropped_their_distinguishing_input(root: str | Path) -> list[str]:
    """A finding for each test under repair that `_repairs_that_dropped_their_distinguishing_input` names (LF.2431); []
    when none. Never raises."""
    try:
        findings = []
        for relative, title, _, _, dropped, sharing, passing in _repairs_that_dropped_their_distinguishing_input(root):
            alike = (f" - the inputs of {', '.join(f'`{n}`' for n in (passing or sharing)[:3])}"
                     + (", which the product already passed" if passing else "")) if sharing else ""
            findings.append(
                f"`{relative}`: the repair of `{title}` took out the input(s) no other test gives - "
                + ", ".join(f"'{value[:60]}'" for value in sorted(dropped)[:4])
                + f" - and what it gives now, other tests already give{alike}. The test keeps its name and no longer "
                "tells apart the case it was locked to show. A repair corrects what is wrong in the test, never its "
                "point: keep a case of its own that a product missing the criterion's point fails, with its expected "
                "value worked out from the brief's words for that case. This is about the test, not the product.")
        return findings[:MOST_FINDINGS]
    except Exception:  # noqa: BLE001 - the review reads the suite as it is
        logger.debug("Could not read the repair's inputs", exc_info=True)
        return []


def put_back_repairs_that_dropped_their_distinguishing_input(root: str | Path) -> list[str]:
    """Each test `repairs_that_dropped_their_distinguishing_input` names, put back as it was locked; the titles. At the
    review's limit no round is left to send it back, and a test locked on a case others already show is the loss this
    guards against (LF.2431). Never raises."""
    try:
        put_back = []
        for relative, title, was, block, *_ in _repairs_that_dropped_their_distinguishing_input(root):
            path = Path(root) / relative
            text = path.read_text(encoding="utf-8", errors="replace")
            if text.count(block) == 1:
                path.write_text(text.replace(block, was, 1), encoding="utf-8")
                put_back.append(title)
        return put_back
    except Exception:  # noqa: BLE001 - the suite stays as the writers left it
        logger.debug("Could not put back the repaired tests' inputs", exc_info=True)
        return []


__all__ = ["checks_that_never_read_the_product", "put_back_repairs_that_dropped_their_distinguishing_input",
           "repairs_that_dropped_their_distinguishing_input",
           "steps_on_what_the_test_showed_absent", "tests_that_create_one_unique_value_twice"]

