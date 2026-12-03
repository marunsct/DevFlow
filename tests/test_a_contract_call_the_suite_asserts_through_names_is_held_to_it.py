"""A library's contract call line is held to the locked suite also where the suite names its values (LF.2021).

Measured on a library run: every hidden test and the whole locked suite passed, and the release was "not deliverable" on
one line, `AC-8 call truncate('Hello, World!', 8) -> 'He...'` ("it returned 'Hello...'"). The brief's rule (the first
`limit - len(suffix)` characters, then the suffix, `limit` characters in all) gives 'Hello...'; the line's example was
wrong. The locked suite made that same call and asserted 'Hello...', but through names:

    text = "Hello, World!"
    result = truncate(text, 8)
    expected = text[:5] + "..."
    assert result == expected

and the suite reader (OR.23) followed only literal arguments and literal results, so it never saw the disagreement.
The suite and the lines are from that run (`tests/captured/a-library-contract-line-the-suite-asserts-through-names/`,
the package renamed); the package is a small real one, run by a local runner under the sandbox's own rule.
"""
from __future__ import annotations

import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from app.acceptance import contract_calls, interface_contract as ic
from app.acceptance import suite
from app.stacks import contract, pack_named
from app.tools import sandbox

SUITE = (Path(__file__).parent / "captured" / "a-library-contract-line-the-suite-asserts-through-names"
         / "test_acceptance.py.txt").read_text()
WRONG = "AC-8 call wordsmith.truncate('Hello, World!', 8) -> 'He...'"
LINES = [
    "AC-6 call wordsmith.slugify('Hello, World!') -> 'hello-world'",
    "AC-7 call wordsmith.word_count('a b\\nc') -> 3",
    "AC-7 call wordsmith.word_count('') -> 0",
    "AC-8 call wordsmith.truncate('Hello, World!', 20) -> 'Hello, World!'",
    "AC-8 call wordsmith.truncate('Hello, World!', 13) -> 'Hello, World!'",
    WRONG,
    "AC-11 call wordsmith.truncate('Hello, World!', 2) raises ValueError",
    "AC-9 call wordsmith.title_case('hello\\tworld\\n') -> 'Hello\\tWorld\\n'",
]

LIBRARY = textwrap.dedent('''
    import re

    __all__ = ["slugify", "word_count", "truncate", "title_case"]


    def slugify(text):
        return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


    def word_count(text):
        return len(text.split())


    def truncate(text, limit, suffix="..."):
        if limit < len(suffix):
            raise ValueError("the limit is shorter than the suffix")
        return text if len(text) <= limit else text[:KEEP] + suffix


    def title_case(text):
        return re.sub(r"\\S+", lambda m: m.group(0)[:1].upper() + m.group(0)[1:].lower(), text)
''')


def _released(tmp_path, monkeypatch, keep="limit - len(suffix)"):
    package = tmp_path / "wordsmith" / "wordsmith"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text(LIBRARY.replace("KEEP", keep))
    (tmp_path / "wordsmith" / "acceptance").mkdir()
    (tmp_path / "wordsmith" / "acceptance" / "test_acceptance.py").write_text(SUITE)
    contract.write(tmp_path, pack_named("python-library"), "wordsmith", "Word Smith", "wordsmith")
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

    return runner


def _broken(gaps):
    return [g for g in gaps if "does not keep its interface contract" in g]


def test_a_right_library_is_not_failed_on_a_line_the_suite_contradicts_through_names(tmp_path, monkeypatch):
    runner = _released(tmp_path, monkeypatch)

    gaps = ic.what_the_contract_checks_find(tmp_path, runner=runner)

    assert _broken(gaps) == [], gaps


def test_a_library_that_gives_neither_result_still_breaks_the_line(tmp_path, monkeypatch):
    runner = _released(tmp_path, monkeypatch, keep="2")

    broken = _broken(ic.what_the_contract_checks_find(tmp_path, runner=runner))

    assert len(broken) == 1 and "'Hello...'" in broken[0] and "it returned 'He...'" in broken[0], broken


def test_only_the_line_the_suite_contradicts_moves(tmp_path):
    (tmp_path / "test_acceptance.py").write_text(SUITE)
    checks, _ = ic.parse(LINES)

    held, said = contract_calls.held_to_the_suite(checks, tmp_path)

    assert [c.line for c in held] == [
        "AC-8 call wordsmith.truncate('Hello, World!', 8) -> 'Hello...'" if c.line == WRONG else c.line for c in checks]
    assert len(said) == 1 and WRONG in said[0]


@pytest.mark.parametrize("body", [
    # a parameter of the test hides the top-level name
    'text = "Hello, World!"\n\n'
    '@pytest.mark.parametrize("text", ["Goodbye, World!"])\n'
    'def test_it(text):\n    assert wordsmith.truncate(text, 8) == "Goodb..."\n',
    # a name given another value in a way not followed is forgotten
    'def test_it():\n    text = "Hello"\n    text += ", World!"\n    assert wordsmith.truncate(text, 8) == "Hi..."\n',
    # a list changed in place is not followed
    'def test_it():\n    parts = ["Hi"]\n    parts.append("!")\n    assert wordsmith.truncate("Hello, World!", 8) == parts\n',
    # a name given in one test does not stand in the next
    'def test_one():\n    text = "Hello, World!"\n\ndef test_two(text):\n'
    '    assert wordsmith.truncate(text, 8) == "Hi..."\n',
], ids=["parameter", "rebound", "changed-in-place", "another-test"])
def test_a_name_the_reader_cannot_be_sure_of_holds_no_line(tmp_path, body):
    (tmp_path / "test_it.py").write_text(body)
    checks, _ = ic.parse([WRONG])

    held, said = contract_calls.held_to_the_suite(checks, tmp_path)

    assert held == checks and said == []
