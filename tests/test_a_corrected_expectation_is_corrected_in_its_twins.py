"""A locked test's expected value, once a repair corrects it, is corrected the same in every other locked test (LF.2111).

Measured on a library run: `test_ac4_headline.py` and `test_ac9_headline.py` each expected
`headline("a  b\\t\\nc") == "A  B\\t\\tC"`, a pair no product meeting the criterion gives. The repair the dispute sent
corrected one copy; the other stayed locked, failed at the release, and the criterion shipped as not delivered.
"""
from __future__ import annotations

from pathlib import Path

from app.acceptance import suite
from app.acceptance.criteria import Criterion
from app.stacks import contract, pack_named
from tests.the_acceptance_review import measured, reviewed

WRONG = 'assert headline("a  b\\t\\nc") == "A  B\\t\\tC"'
RIGHT = 'assert headline("a  b\\t\\nc") == "A  B\\t\\nC"'
SENT = """from wordlib import headline


def test_ac4_keeps_whitespace():
    {line}
    assert headline("x") == "X"
"""
TWIN = """import wordlib


def test_ac9_whitespace_kept():
    assert wordlib.headline("a  b\\t\\nc") == "A  B\\t\\tC"


def test_ac9_other_input():
    assert wordlib.headline("a  b") == "A  B\\t\\tC"


def test_ac9_input_is_the_old_value():
    assert wordlib.headline("A  B\\t\\tC") == "A  B\\t\\tC"
"""


def _a_repair_of_the_first_copy(root: Path) -> Path:
    """Both copies locked; a repair opened for the first, which corrected its expected value."""
    contract.write(root, pack_named("python-library"), "wordlib", "Wordlib")
    folder = suite.directory(root)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "test_ac4_headline.py").write_text(SENT.format(line=WRONG), encoding="utf-8")
    (folder / "test_ac9_headline.py").write_text(TWIN, encoding="utf-8")
    suite.save_criteria(root, [Criterion("AC-4", "Title case keeps whitespace", "brief"),
                               Criterion("AC-9", "Whitespace is kept", "brief")])
    suite.lock(root)
    suite.unlock(root)
    suite.repairing(root, ["test_ac4_keeps_whitespace"])
    (folder / "test_ac4_headline.py").write_text(SENT.format(line=RIGHT), encoding="utf-8")
    return folder


def _the_repair_reviewed(root: Path):
    return reviewed(root, measured(("test_ac4_headline.py::test_ac4_keeps_whitespace", "passed"),
                                   ("test_ac9_headline.py::test_ac9_whitespace_kept", "failed", "AssertionError")))


def test_the_same_call_expecting_the_same_old_value_in_another_locked_file_is_corrected(tmp_path):
    folder = _a_repair_of_the_first_copy(tmp_path)

    _the_repair_reviewed(tmp_path)

    twin = (folder / "test_ac9_headline.py").read_text(encoding="utf-8")
    assert 'assert wordlib.headline("a  b\\t\\nc") == "A  B\\t\\nC"' in twin


def test_another_input_or_the_old_value_as_the_input_is_left_as_locked(tmp_path):
    folder = _a_repair_of_the_first_copy(tmp_path)

    _the_repair_reviewed(tmp_path)

    twin = (folder / "test_ac9_headline.py").read_text(encoding="utf-8")
    assert 'assert wordlib.headline("a  b") == "A  B\\t\\tC"' in twin
    assert 'assert wordlib.headline("A  B\\t\\tC") == "A  B\\t\\tC"' in twin


def test_a_corrected_expectation_in_a_script_test_is_read_with_the_call_it_checks():
    from app.acceptance.same_expectation import corrections

    locked = "test('[AC-4] keeps', () => {\n  expect(headline('a  b')).toBe('A  b');\n});\n"
    repaired = locked.replace("toBe('A  b')", "toBe('A  B')")

    assert [tuple(c) for c in corrections(locked, repaired)] == [("headline('a  b')", "'A  b'", "'A  B'")]
