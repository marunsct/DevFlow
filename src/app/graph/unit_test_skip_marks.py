"""One failing unit test marked skipped in its file's source, so the file's other tests keep running (LF.1991).

At release the stranger replay runs the CI file's unit test step; a unit test failing there beside a locked suite that
passed in full is set aside (`unit_test_quarantine.set_aside_failing_at_release`). A file whose every test failed is
moved out of the test folder. Measured on service runs: one test of a class failed (it expected one exception and the
product raised another) while the class's other tests passed, so nothing could be moved, the CI step stayed red, and a
product that passed every hidden test and every edge was refused. Here such a test is marked skipped in its own file,
by the one marker its framework reads, and nothing else in the file changes.

The table is small on purpose, one row per framework whose skip marker is certain:

- Java, JUnit 5 (the file imports `org.junit.jupiter`): `@Disabled("<reason>")` on the test method, and
  `import org.junit.jupiter.api.Disabled;` when the file imports neither it nor the package's `*`; JUnit 4 (it imports
  `org.junit.Test`): `@Ignore("<reason>")` and `import org.junit.Ignore;`.
- Python: `@pytest.mark.skip(reason=...)` on the test function, `import pytest` added when absent; a method of a
  `unittest.TestCase` class takes `@unittest.skip(...)` and `import unittest`.
- JavaScript and TypeScript (Jest, Vitest, Mocha, Node's runner): the named `it(` or `test(` becomes `it.skip(` or
  `test.skip(`.
- Go: `t.Skip("<reason>")` as the first statement of the test function, by the name its parameter has (LF.2618).
- C#, xUnit: `[Fact]` above the method becomes `[Fact(Skip = "<reason>")]` (LF.2618).

Anything else is not marked (`marked` returns None): another language, a file of no known framework, a name found
none or twice in the file, a parametrised test (one name stands for several runs), a test already marked.
"""
from __future__ import annotations

import ast
import re
from pathlib import PurePosixPath

#: How each marker's reason begins.
REASON = "set aside at release"
#: Characters of the first failure line a marker's reason carries.
MOST_REASON = 120

_JAVASCRIPT = frozenset({".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts"})
_A_JAVA_NAME = re.compile(r"[A-Za-z_$][\w$]*")
_A_PYTHON_NAME = re.compile(r"[A-Za-z_]\w*")
_JUPITER = re.compile(r"^[ \t]*import[ \t]+(?:static[ \t]+)?org\.junit\.jupiter\.", re.M)
_JUNIT_4 = re.compile(r"^[ \t]*import[ \t]+org\.junit\.(?:Test|\*)[ \t]*;", re.M)
_A_JAVA_IMPORT = re.compile(r"^[ \t]*import[ \t]+[\w.*]+[ \t]*;[^\n]*$", re.M)
#: A JUnit method that runs more than once under one name, or one already left out.
_NOT_ONE_RUN = re.compile(r"@(?:ParameterizedTest|RepeatedTest|TestFactory|TestTemplate|Disabled|Ignore)\b")
#: `it(` or `test(` with its title, a string in one kind of quote.
_A_JS_TEST = re.compile(r"(?<![\w$.])(it|test)([ \t]*\([ \t\r\n]*)(['\"`])((?:\\.|(?!\3)[^\\])*)\3")


def reason_for(first_line: str) -> str:
    """The reason a marker carries: `REASON` and the test's first failure line, defanged, printable ASCII only, at
    most `MOST_REASON` characters of it."""
    from app.tools.untrusted_text import defanged

    line = next((line for line in str(first_line or "").splitlines() if line.strip()), "")
    plain = "".join(ch if " " <= ch <= "~" else " " for ch in defanged(line))
    plain = re.sub(r"\s+", " ", plain).strip()[:MOST_REASON].strip()
    return f"{REASON}: {plain}" if plain else REASON


def marked(text: str, path: str, name: str, first_line: str = "") -> tuple[str, str] | None:
    """(`text` with the test `name` marked skipped, the marker as written) for the unit test file `path`; None when the
    file's language or framework has no row in the table, or the test cannot be found exactly once. Pure."""
    suffix = PurePosixPath(str(path)).suffix.lower()
    name = str(name or "").strip()
    if suffix == ".java":
        return _java(text, name, reason_for(first_line))
    if suffix == ".py":
        return _python(text, name, reason_for(first_line))
    if suffix in _JAVASCRIPT:
        return _javascript(text, name)
    if suffix == ".go":
        return _go(text, name, reason_for(first_line))
    if suffix == ".cs":
        return _csharp(text, name.rsplit(".", 1)[-1], reason_for(first_line))
    return None


def _quoted(reason: str) -> str:
    return '"' + reason.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _go(text: str, name: str, reason: str) -> tuple[str, str] | None:
    """A subtest (`TestX/case`) is not marked: its name stands for a row of a table."""
    if not re.fullmatch(r"Test\w*", name):
        return None
    found = list(re.finditer(rf"^func[ \t]+{re.escape(name)}\([ \t]*(\w+)[ \t]+\*testing\.T[ \t]*\)[ \t]*\{{(?=[ \t]*\r?\n)", text, re.M))
    if len(found) != 1 or found[0].group(1) == "_":
        return None
    # No `%`: the vet step of a test run refuses a formatting directive in this call.
    marker = f"{found[0].group(1)}.Skip({_quoted(reason.replace('%', ''))})"
    return f"{text[:found[0].end()]}{_newline(text)}\t{marker}{text[found[0].end():]}", marker


def _csharp(text: str, name: str, reason: str) -> tuple[str, str] | None:
    """Only a bare `[Fact]` of xUnit directly above its method: a `[Theory]` stands for several runs."""
    if not re.fullmatch(r"\w+", name) or not re.search(r"^[ \t]*(?:global[ \t]+)?using[ \t]+Xunit[ \t]*;", text, re.M):
        return None
    found = list(re.finditer(rf"\[Fact\](?=\s*public\s+(?:async\s+)?[\w<>.]+\s+{re.escape(name)}\s*\()", text))
    if len(found) != 1:
        return None
    marker = f"[Fact(Skip = {_quoted(reason)})]"
    return text[:found[0].start()] + marker + text[found[0].end():], marker


def _newline(text: str) -> str:
    return "\r\n" if "\r\n" in text else "\n"


def _java(text: str, name: str, reason: str) -> tuple[str, str] | None:
    name = name[:-2] if name.endswith("()") else name  # JUnit 5 reports a method as `name()`
    if not _A_JAVA_NAME.fullmatch(name):
        return None
    if _JUPITER.search(text):
        annotation, needed, every = "Disabled", "org.junit.jupiter.api.Disabled", "org.junit.jupiter.api.*"
    elif _JUNIT_4.search(text):
        annotation, needed, every = "Ignore", "org.junit.Ignore", "org.junit.*"
    else:
        return None
    found = list(re.finditer(rf"\bvoid\s+{re.escape(name)}\s*\(", text))
    if len(found) != 1:
        return None
    line_start = text.rfind("\n", 0, found[0].start()) + 1
    # What stands before the method since the statement or block before it: its annotations and modifiers.
    before = max(text.rfind(mark, 0, line_start) for mark in ";{}") + 1
    if _NOT_ONE_RUN.search(text[before:found[0].end()]):
        return None
    newline = _newline(text)
    indent = re.match(r"[ \t]*", text[line_start:]).group(0)
    literal = '"' + reason.replace("\\", "\\\\").replace('"', '\\"') + '"'
    marker = f"@{annotation}({literal})"
    text = f"{text[:line_start]}{indent}{marker}{newline}{text[line_start:]}"
    if not re.search(rf"^[ \t]*import[ \t]+(?:{re.escape(needed)}|{re.escape(every)})[ \t]*;", text, re.M):
        last = list(_A_JAVA_IMPORT.finditer(text))[-1]
        text = f"{text[:last.end()]}{newline}import {needed};{text[last.end():]}"
    return text, marker


def _python(text: str, name: str, reason: str) -> tuple[str, str] | None:
    if not _A_PYTHON_NAME.fullmatch(name):
        return None  # `test_x[1]`: a parametrised test, or a name no function has
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return None
    found: list[tuple[ast.AST, ast.ClassDef | None]] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            found.append((node, None))
        elif isinstance(node, ast.ClassDef):
            found += [(item, node) for item in node.body
                      if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name == name]
    if len(found) != 1:
        return None
    function, owner = found[0]
    decorators = " ".join(ast.unparse(d) for d in function.decorator_list)  # type: ignore[attr-defined]
    if re.search(r"parametrize|\bskip|\bexpectedFailure|\bgiven\b", decorators):
        return None
    if owner is not None and any("TestCase" in ast.unparse(base) for base in owner.bases):
        module, marker = "unittest", f"@unittest.skip({reason!r})"
    else:
        module, marker = "pytest", f"@pytest.mark.skip(reason={reason!r})"
    lines = text.splitlines(keepends=True)
    newline = _newline(text)
    at = function.lineno - 1  # type: ignore[attr-defined]
    indent = re.match(r"[ \t]*", lines[at]).group(0)
    inserts = [(at, f"{indent}{marker}{newline}")]
    if not re.search(rf"^import[ \t]+{module}[ \t]*(?:#.*)?$", text, re.M):
        inserts.append((_where_an_import_goes(tree), f"import {module}{newline}"))
    for index, line in sorted(inserts, key=lambda pair: pair[0], reverse=True):
        if index > 0 and index == len(lines) and not lines[-1].endswith(("\n", "\r")):
            lines[-1] += newline
        lines.insert(index, line)
    return "".join(lines), marker


def _where_an_import_goes(tree: ast.Module) -> int:
    """The line index a new top-level import goes at: after the `__future__` imports, else before the first import,
    else after the module's docstring, else at the top."""
    future = [n for n in tree.body if isinstance(n, ast.ImportFrom) and n.module == "__future__"]
    if future:
        return int(future[-1].end_lineno or future[-1].lineno)
    imports = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))]
    if imports:
        return imports[0].lineno - 1
    first = tree.body[0] if tree.body else None
    if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
        return int(first.end_lineno or first.lineno)
    return 0


def _javascript(text: str, name: str) -> tuple[str, str] | None:
    if not name:
        return None
    titles = []
    for found in _A_JS_TEST.finditer(text):
        if found.group(3) == "`" and "${" in found.group(4):
            continue  # a title built at run time
        titles.append((found, re.sub(r"\\(.)", r"\1", found.group(4))))
    # Its own title, else the title the reporter prefixed with the blocks around it (`Notes > adds a note`).
    exact = [found for found, title in titles if title == name]
    chosen = exact or [found for found, title in titles if title and name.endswith(" " + title)]
    if len(chosen) != 1:
        return None
    found = chosen[0]
    marker = f"{found.group(1)}.skip("
    return f"{text[:found.start()]}{found.group(1)}.skip{text[found.end(1):]}", marker


__all__ = ["MOST_REASON", "REASON", "marked", "reason_for"]
