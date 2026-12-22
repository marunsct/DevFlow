"""Every capability test quotes its brief and is proven both ways (combined plan 2026-12-22, item 6).

An added held-out test can be wrong in two ways: too strict (a right product fails it) or too loose (it cannot fail),
and it can hold a rule the brief never stated. `scripts/bench/check_added_tests.py` refuses all three: each test quotes
the brief sentence it holds, passes on the family's reference, and fails on a copy of the reference with that rule
broken. The static half runs here over every family; the runs, on a small family made for the test.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _checker():
    spec = importlib.util.spec_from_file_location("bench_check_added_tests", ROOT / "scripts" / "bench" / "check_added_tests.py")
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(ROOT / "scripts" / "bench"))
    spec.loader.exec_module(module)
    return module


CHECKER = _checker()
FAMILIES = CHECKER.families()


def test_there_are_capability_sets_on_at_least_fifteen_families():
    assert len(FAMILIES) >= 15


@pytest.mark.parametrize("bench", FAMILIES, ids=lambda p: p.name)
def test_the_capability_set_quotes_its_brief_counts_its_tests_and_names_a_break_for_each(bench):
    assert CHECKER.static_problems(bench) == []


_BRIEF = "# Kit\n\n## Interface\n`double(n)` returns twice n. Text given to double raises a TypeError.\n"
_TESTS = '''import kit
import pytest


def test_double_doubles():
    """Brief: "`double(n)` returns twice n." """
    assert kit.double(3) == 6


def test_double_refuses_text():
    """Brief: "Text given to double raises a TypeError." """
    with pytest.raises(TypeError):
        kit.double("a")
'''
_RIGHT = "def double(n):\n    if isinstance(n, str):\n        raise TypeError(n)\n    return n * 2\n"
_BREAKS = [
    {"name": "triples", "bug": "", "edits": [{"file": "kit/__init__.py", "old": "return n * 2", "new": "return n * 3"}],
     "caught_by": ["test_double_doubles"]},
    {"name": "repeats-text", "bug": "", "caught_by": ["test_double_refuses_text"],
     "edits": [{"file": "kit/__init__.py", "old": "        raise TypeError(n)\n", "new": "        pass\n"}]},
]


def _family(tmp_path, monkeypatch, tests=_TESTS, right=_RIGHT, breaks=None):
    root = tmp_path / "repo"
    bench = root / "benchmarks" / "kit-lib"
    (bench / "capability").mkdir(parents=True)
    (bench / "reference" / "kit").mkdir(parents=True)
    (bench / "brief.md").write_text(_BRIEF)
    (bench / "bench.json").write_text(json.dumps({"kind": "library", "runner": "pytest", "module": "kit", "tests": 1,
                                                  "capability": {"runner": "pytest", "tests": 2, "any_size": True}}))
    (bench / "capability" / "test_kit_capability.py").write_text(tests)
    (bench / "reference" / "kit" / "__init__.py").write_text(right)
    (bench / "capability-breaks.json").write_text(json.dumps(_BREAKS if breaks is None else breaks))
    monkeypatch.setattr(CHECKER, "ROOT", root)
    monkeypatch.setattr(CHECKER, "BENCHMARKS", root / "benchmarks")
    monkeypatch.setattr(CHECKER, "WORK", tmp_path / "work")
    monkeypatch.setattr(CHECKER.score, "_python_runner", lambda: Path(sys.executable))
    return bench


def test_a_set_that_passes_its_reference_and_fails_each_break_holds(tmp_path, monkeypatch):
    assert CHECKER.check(_family(tmp_path, monkeypatch), say=lambda _: None) == []


def test_a_test_its_break_does_not_fail_is_refused(tmp_path, monkeypatch):
    loose = _TESTS.replace("assert kit.double(3) == 6", "assert kit.double(0) == 0")

    problems = CHECKER.check(_family(tmp_path, monkeypatch, tests=loose), say=lambda _: None)

    assert any("break triples" in p and "does not fail test_double_doubles" in p for p in problems)


def test_a_test_the_reference_fails_is_refused(tmp_path, monkeypatch):
    strict = _TESTS.replace("assert kit.double(3) == 6", "assert kit.double(3) == '6'")

    problems = CHECKER.check(_family(tmp_path, monkeypatch, tests=strict), say=lambda _: None)

    assert any(p.startswith("the reference fails test_double_doubles") for p in problems)


def test_a_test_quoting_words_not_in_the_brief_or_named_by_no_break_is_refused(tmp_path, monkeypatch):
    invented = _TESTS.replace("Text given to double raises a TypeError.", "Text given to double returns None.")

    problems = CHECKER.static_problems(_family(tmp_path, monkeypatch, tests=invented, breaks=_BREAKS[:1]))

    assert any("test_double_refuses_text quotes words that are not in brief.md" in p for p in problems)
    assert any("test_double_refuses_text is named by no break" in p for p in problems)


def test_a_quote_may_join_parts_of_one_sentence_in_order():
    brief = "It reads only numbers from 1 to 3999, and only the **form** to_roman\n writes."
    assert CHECKER.quote_in_brief("It reads only numbers ... the form to_roman writes.", brief)
    assert not CHECKER.quote_in_brief("the form to_roman writes ... It reads only numbers", brief)


def test_a_sibling_holds_its_source_s_set_and_compiled_leftovers_are_not_compared(tmp_path, monkeypatch):
    """Measured on the first full check: a source set's `__pycache__` (written when it ran on its own reference)
    differed from each sibling's, and all ten siblings of one family were refused for it."""
    source = _family(tmp_path, monkeypatch)
    sibling = source.parent / "kit-lib-other"
    (sibling / "capability").mkdir(parents=True)
    (sibling / "brief.md").write_text(_BRIEF)
    (sibling / "bench.json").write_text(json.dumps({"kind": "library", "runner": "pytest", "module": "kit", "tests": 1,
                                                    "tests_from": "kit-lib",
                                                    "capability": {"runner": "pytest", "tests": 2, "any_size": True}}))
    (sibling / "capability" / "test_kit_capability.py").write_text(_TESTS)
    (source / "capability" / "__pycache__").mkdir()
    (source / "capability" / "__pycache__" / "test_kit_capability.cpython-314.pyc").write_bytes(b"compiled here")

    assert CHECKER.static_problems(sibling) == []
    (sibling / "capability" / "test_kit_capability.py").write_text(_TESTS.replace("== 6", "== 6.0"))
    assert any("is not" in p and "unchanged" in p for p in CHECKER.static_problems(sibling))
