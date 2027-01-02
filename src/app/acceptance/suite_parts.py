"""A suite file as its tests and what they share: where each test's own code begins and ends (LF.2466, LF.2467).

Read before by one rule, "a test runs to where the next one begins", a test owned whatever stood between it and the
next: a decorator of the next test (its table of cases among them), a helper, a table of inputs several tests read.
Measured on a library run with 99 of 107 locked tests passing and every failing one wrong:

- a test rewritten on its own lost the next test's decorator with it, so the next test ran once without its inputs
  instead of once for each case: "the repair left the suite worse, 102 tests where it ran 107", three times;
- the writers then corrected the table several tests read, and the correction was put back twice as a change to the
  test that happens to stand above the table, which the repair was not sent for.

So a test is its own code alone, its decorators included; everything else in the file is shared. And a title is read
as the runner reports it: written `'... month\\'s lines'`, a title cut at its escaped quote matched nothing it was sent
by, so a test ruled wrong was "not sent for repair", its correction was put back three times, and its ruling was
recorded against no test.
"""
from __future__ import annotations

import ast
import re
from typing import NamedTuple

#: A quoted title, a quote written with a backslash in it included: group 1 its quote, group 2 its text as written.
TITLE = r"""(['"`])((?:\\.|(?!\1).)+)\1"""
_ESCAPED = re.compile(r"\\(['\"`\\])")
_A_TITLED_CALL = re.compile(r"(?:test|it)(?:\.\w+)*\s*\(\s*" + TITLE)
#: Where a call that opens a test may end: a closing bracket that ends its line.
_MAY_END = re.compile(r"\)[ \t]*;?[ \t]*(?=\r?\n|\Z)")


def said(title: str) -> str:
    """A title as its runner reports it, from how its source writes it: `month\\'s` is `month's`."""
    return _ESCAPED.sub(r"\1", str(title or ""))


def title_of_the_call(block: str) -> str:
    """The title of the test call `block` begins with, as its runner reports it; "" when it has no quoted one."""
    found = _A_TITLED_CALL.match(block)
    return said(found.group(2)) if found else ""


class OwnCode(NamedTuple):
    """One test's own code: its title, and where in the file it starts and ends."""

    title: str
    start: int
    end: int


def function_tests(text: str) -> list[OwnCode] | None:
    """Each `test_` function of a Python file, its decorators included; None when the file does not parse."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError, RecursionError):
        return None
    lines = [0]
    for line in text.split("\n"):
        lines.append(min(lines[-1] + len(line) + 1, len(text)))
    found: list[OwnCode] = []

    def read(body: list[ast.stmt]) -> None:
        for node in body:
            if isinstance(node, ast.ClassDef):
                read(node.body)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
                first = min([node.lineno, *(item.lineno for item in node.decorator_list)])
                found.append(OwnCode(node.name, lines[first - 1], lines[min(node.end_lineno or first, len(lines) - 1)]))

    read(tree.body)
    return sorted(found, key=lambda test: test.start)


def _where_the_call_ends(block: str) -> int:
    """Where the call `block` begins with ends, its `;` and line end included; the whole block when it is not read."""
    from app.analysis.syntax_balance import outside_every_bracket

    for match in _MAY_END.finditer(block):
        upto = block[:match.end()] + "\n"
        if outside_every_bracket(upto + "x", [len(upto)]):
            end = match.end()
            return end + (2 if block.startswith("\r\n", end) else 1 if block.startswith("\n", end) else 0)
    return len(block)


def _joined(tests: list[OwnCode], text: str) -> tuple[str, dict[str, str]]:
    shared, at, own = [], 0, {}
    for test in tests:
        shared.append(text[at:test.start])
        own[test.title] = text[test.start:test.end]
        at = test.end
    return "".join([*shared, text[at:]]), own


def read(text: str) -> tuple[str, dict[str, str]]:
    """(what the file's tests share, {title: the test's own code}) of a suite file.

    What is shared is everything outside the tests: what stands before the first, and every helper, table and comment
    between two of them or after the last.
    """
    from app.acceptance import suite

    calls = [match.start() for match in suite._A_TEST_CALL.finditer(text)]  # noqa: SLF001 - the suite's own reading
    if calls:
        tests = []
        for at, start in enumerate(calls):
            block = text[start:calls[at + 1] if at + 1 < len(calls) else len(text)]
            tests.append(OwnCode(title_of_the_call(block) or f"#{at}", start, start + _where_the_call_ends(block)))
        return _joined(tests, text)
    parsed = function_tests(text)
    if parsed is not None:
        return _joined(parsed, text)
    head, blocks = suite._the_tests_of(text)  # noqa: SLF001
    return head, dict(blocks)


__all__ = ["OwnCode", "TITLE", "function_tests", "read", "said", "title_of_the_call"]
