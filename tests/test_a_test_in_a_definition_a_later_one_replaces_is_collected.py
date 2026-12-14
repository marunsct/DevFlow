"""A locked test file never holds a test inside a definition a later one of the same name replaces (LF.2204).

Measured on one run: a repair of the locked acceptance file opened a second `class TestTruncate` below a test it had
added to the first. Python binds a name to its last definition, so that test was never collected; the release said
"written but never ran", three rounds of writers told to "make it a test of its own" left it there, and the run ended
failed on a product its hidden tests passed whole. The harness now gives the earlier definition a name of its own when
the suite is locked, and the never-ran finding names the duplicate definition.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from app.acceptance import junit, shadowed_definitions, suite
from app.acceptance.criteria import number

BRIEF = """# Brief
## Features
- Count the words in a text
- Shorten a text
"""

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

#: The measured shape: a test added after a class's docstring, then the class opened again under the same name.
CLASS_WRITTEN_TWICE = '''import unittest


class TestWordCount(unittest.TestCase):
    def test_ac1_word_count_documented_example(self):
        self.assertEqual(1, 1)


class TestTruncate(unittest.TestCase):
    """AC-2: shorten a text."""

    def test_ac1_word_count_punctuation_adjacent_to_words(self):
        self.assertEqual(3, 3)


class TestTruncate(unittest.TestCase):
    """AC-2: shorten a text."""

    def test_ac2_truncate_shorter_than_limit_unchanged(self):
        self.assertEqual(2, 2)
'''


def _suite(root: Path, text: str) -> Path:
    (root / ".project-directory").write_text("textkit\n")
    suite.save_criteria(root, number(BRIEF))
    target = root / "textkit" / "acceptance" / "test_acceptance.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text)
    return target


def _collected(text: str) -> set[str]:
    """The test methods Python's own binding leaves reachable from the module's test classes."""
    namespace: dict = {}
    exec(compile(text, "test_acceptance.py", "exec"), namespace)  # noqa: S102 - the test's own fixture text
    return {name for value in namespace.values() if isinstance(value, type) and value.__name__.startswith("Test")
            for name in vars(value) if name.startswith("test_")}


def test_a_suite_locked_with_a_class_written_twice_collects_every_test(tmp_path) -> None:
    target = _suite(tmp_path, CLASS_WRITTEN_TWICE)
    assert "test_ac1_word_count_punctuation_adjacent_to_words" not in _collected(CLASS_WRITTEN_TWICE)

    suite.lock(tmp_path)

    locked = (tmp_path / suite.SNAPSHOT_DIR / "textkit" / "acceptance" / "test_acceptance.py").read_text()
    assert _collected(locked) == {
        "test_ac1_word_count_documented_example",
        "test_ac1_word_count_punctuation_adjacent_to_words",
        "test_ac2_truncate_shorter_than_limit_unchanged",
    }
    assert target.read_text() == locked


def test_a_never_ran_finding_names_the_definition_written_twice(tmp_path) -> None:
    _suite(tmp_path, CLASS_WRITTEN_TWICE)
    result = suite.AcceptanceResult(
        ran=True, exit_code=0, command="pytest acceptance",
        report=junit.Report(found=True, tests=[
            junit.TestResult(name="test_ac1_word_count_documented_example"),
            junit.TestResult(name="test_ac2_truncate_shorter_than_limit_unchanged"),
        ]),
    )

    problems = suite.tests_the_runner_never_ran(tmp_path, result)

    assert len(problems) == 1
    assert "TestTruncate" in problems[0] and "lines 9 and 16" in problems[0]
    assert not BANNED.search(problems[0])


@pytest.mark.parametrize("suffix, text, renamed_line", [
    # A Python test function written twice at the top level.
    (".py", "def test_ac1_a():\n    assert 1\n\n\ndef test_ac1_a():\n    assert 2\n", "def test_ac1_a_2():"),
    # A Ruby test method written twice in one class.
    (".rb", "class WordsTest < Minitest::Test\n  def test_ac1_a\n    assert true\n  end\n\n"
            "  def test_ac1_a\n    assert true\n  end\nend\n", "  def test_ac1_a_2"),
])
def test_the_earlier_of_two_tests_of_one_name_is_given_a_name_of_its_own(suffix, text, renamed_line) -> None:
    new, said = shadowed_definitions.renamed(text, suffix)

    assert renamed_line in new.splitlines()
    assert len(said) == 1


@pytest.mark.parametrize("suffix, text", [
    # A helper written twice holds no test: what it does is the file's own business.
    (".py", "def make():\n    return 1\n\n\ndef make():\n    return 2\n\n\ndef test_ac1_a():\n    assert make()\n"),
    # One method name in two different classes replaces nothing.
    (".py", "class TestA:\n    def test_ac1_x(self):\n        pass\n\n\nclass TestB:\n    def test_ac1_x(self):\n"
            "        pass\n"),
    # A language whose compiler refuses a second definition is left to its compiler.
    (".go", "func TestAc1A(t *testing.T) {}\n\nfunc TestAc1A(t *testing.T) {}\n"),
])
def test_a_file_with_no_test_a_later_definition_replaces_is_left_as_written(suffix, text) -> None:
    assert shadowed_definitions.renamed(text, suffix) == (text, [])
