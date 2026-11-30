"""A library's contract call line that the locked suite contradicts is held to the suite (OR.23).

Measured on a library run: 8 of 8 hidden tests and 37 locked tests passed, and the release was not deliverable on one
line, `AC-9 call textkit.title_case('test') -> 'Text'` ("it returned 'Test'"), while the locked suite asserted
`textkit.title_case("test") == "Test"` and passed. The line and the suite are from that run
(`tests/captured/a-library-contract-line-the-locked-suite-asserts-otherwise/`); the package is a small real one, and
the sandbox's container is replaced by a local runner under the sandbox's own rule.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

from app.acceptance import contract_calls, interface_contract as ic
from app.acceptance import suite
from app.stacks import contract, pack_named
from app.tools import sandbox

CAPTURED = Path(__file__).parent / "captured" / "a-library-contract-line-the-locked-suite-asserts-otherwise"
LINES = json.loads((CAPTURED / "contract.json").read_text())["interface_contract"]
SUITE = (CAPTURED / "test_ac10_interface_examples.py.txt").read_text()
WRONG = "AC-9 call textkit.title_case('test') -> 'Text'"

LIBRARY = textwrap.dedent('''
    import re

    __all__ = ["slugify", "word_count", "truncate", "title_case"]


    def slugify(text):
        return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


    def word_count(text):
        return len(text.split())


    def truncate(text, limit, suffix="..."):
        if len(suffix) >= limit:
            raise ValueError("the limit is not longer than the suffix")
        return text if len(text) <= limit else text[: limit - len(suffix)] + suffix


    def title_case(text):
        return re.sub(r"(?<![\\w'])(\\w)(\\w*)", lambda m: m.group(1).upper() + m.group(2).lower(), TITLE(text))
''')


def _released(tmp_path, monkeypatch, title="str"):
    package = tmp_path / "textkit" / "textkit"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text(LIBRARY.replace("TITLE", title))
    (tmp_path / "textkit" / "acceptance").mkdir()
    (tmp_path / "textkit" / "acceptance" / "test_ac10_interface_examples.py").write_text(SUITE)
    contract.write(tmp_path, pack_named("python-library"), "textkit", "Text Kit", "textkit")
    state: dict = {}
    monkeypatch.setattr(suite, "_state", lambda root: state)
    monkeypatch.setattr(suite, "_save_state", lambda root, data: state.update(data))
    ic.record_at_lock(tmp_path, LINES)

    def runner(argv, category, working_directory):
        allowed = sandbox.validate_command(argv, "testing_specialist", tmp_path)
        local = [sys.executable, *allowed[1:]] if os.path.basename(allowed[0]) in ("python", "python3") else allowed
        done = subprocess.run(local, cwd=tmp_path / working_directory, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=60)
        return {"returncode": done.returncode, "stdout": done.stdout, "stderr": done.stderr}

    return runner, state


def _broken(gaps):
    return [g for g in gaps if "does not keep its interface contract" in g]


def test_a_correct_library_is_not_failed_on_a_line_the_suite_contradicts(tmp_path, monkeypatch):
    runner, state = _released(tmp_path, monkeypatch)

    gaps = ic.what_the_contract_checks_find(tmp_path, runner=runner)

    assert _broken(gaps) == [], gaps
    assert [h.split(" (")[0] for h in state[ic.HELD_TO_THE_SUITE]] == [WRONG]


def test_the_line_is_held_to_the_suite_at_the_lock_and_no_other_line_moves(tmp_path, monkeypatch):
    _, state = _released(tmp_path, monkeypatch)

    locked = {c["line"]: c for c in state["interface_contract"]}

    assert "AC-9 call textkit.title_case('test') -> 'Test'" in locked
    assert WRONG not in locked
    assert len(locked) == len(LINES)
    assert sum(line not in LINES for line in locked) == 1


def test_a_product_that_gives_neither_still_breaks_the_contract(tmp_path, monkeypatch):
    runner, _ = _released(tmp_path, monkeypatch, title="(lambda t: t.upper().replace('T', 'X'))")

    broken = _broken(ic.what_the_contract_checks_find(tmp_path, runner=runner))

    assert "[AC-9] AC-9 call textkit.title_case('test') -> 'Test' - it returned 'Xesx'" in " ".join(broken), broken


def test_a_line_whose_call_no_test_asserts_is_checked_as_written(tmp_path):
    (tmp_path / "test_other.py").write_text('def test_it():\n    assert textkit.title_case("hello") == "Hello"\n')
    checks, _ = ic.parse([WRONG])

    held, said = contract_calls.held_to_the_suite(checks, tmp_path)

    assert held == checks and said == []


def test_a_line_the_suite_shares_or_disputes_with_itself_stands(tmp_path):
    (tmp_path / "test_a.py").write_text('def test_a():\n    result = textkit.title_case("test")\n'
                                        '    assert result == "Text"\n')
    (tmp_path / "test_b.js").write_text("test('b', () => { expect(title_case('test')).toBe('Test'); });\n")
    checks, _ = ic.parse([WRONG])

    held, said = contract_calls.held_to_the_suite(checks, tmp_path)

    assert held == checks and said == []


def test_a_javascript_suite_s_assertion_holds_the_line(tmp_path):
    (tmp_path / "words.test.js").write_text(
        "import { words } from 'strkit';\n"
        "test('splits', () => {\n  const result = words(\"a b\");\n  expect(result).toEqual(['a', 'b']);\n});\n")
    checks, _ = ic.parse(['AC-1 call strkit.words("a b") -> ["a b"]'])

    held, said = contract_calls.held_to_the_suite(checks, tmp_path)

    assert held[0].returns == "['a', 'b']" and len(said) == 1
