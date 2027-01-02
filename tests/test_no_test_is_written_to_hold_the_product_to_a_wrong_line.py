"""A test written for a deliberate change never holds the product to a fault.

Measured on a finished program: a guard compared a value with itself, so it always raised. The mutation check turned
the comparison round, no test noticed, and the test then written asserted the fault, against the program's own README.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

import pytest

from app import ci
from app.acceptance import mutation_guided, mutation_retention
from app.agents.specialists import SpecialistOutput
from app.analysis.integration_checks import problems_that_break_the_product
from app.sprint import RemediationCycle

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
SWITCH = "MUTATED_LINE_JUDGED_FIRST"


def _product(root, text, name="walk.py"):
    (root / "src").mkdir(exist_ok=True)
    (root / "src" / name).write_text(text, encoding="utf-8")
    return root


# --- a value compared with itself, known without a model ------------------------------------------------------------


@pytest.mark.parametrize("name, line", [
    ("walk.py", "    if folder == folder:"),
    ("walk.py", "    return entry.size == entry.size and deep"),
    ("walk.js", "  if (item.id === item.id) {"),
    ("Walk.java", "    boolean same = this.path == this.path;"),
    ("walk.go", "\tif err == nil && names[i] == names[i] {"),
])
def test_a_value_compared_with_itself_breaks_the_product(tmp_path, name, line):
    (found,) = [p for p in problems_that_break_the_product(_product(tmp_path, line + "\n", name)) if "itself" in p]

    assert f"src/{name}" in found and "line 1" in found


@pytest.mark.parametrize("name, line", [
    ("walk.py", "    if folder == other.folder:"),
    ("walk.py", "    if value != value:"),  # "not a number"
    ("walk.py", "    if read() == read():"),
    ("walk.py", "    if a + b == b:"),
    ("walk.py", "    if other.size == size:"),
    ("walk.py", "    # x == x"),
    ("walk.py", "    print('a == a')"),
    ("walk.js", "  if (node === node.parent) {"),
    ("walk.js", "  if (names === names[0]) {"),
    ("walk.js", "  if (a == a + 1) {"),
    ("walk.js", "  if (size === size()) {"),
    ("walk.test.js", "  expect(a == a);"),
])
def test_another_comparison_is_not_reported(tmp_path, name, line):
    assert [p for p in problems_that_break_the_product(_product(tmp_path, line + "\n", name)) if "itself" in p] == []


@pytest.mark.parametrize("name, text", [
    ("walk.py", "def is_number(cell):\n    number = float(cell)\n    return number == number and number not in (float('inf'), 0)\n"),
    ("walk.js", "export function known(text) {\n  const value = Number(text);\n  return value === value;\n}\n"),
    ("walk.go", "func known(v float64) bool {\n\treturn v == v\n}\n"),
])
def test_asking_whether_a_value_is_a_number_is_not_reported(tmp_path, name, text):
    """Measured on a finished program that passed every check: its guard against "not a number" was reported as a fault."""
    assert [p for p in problems_that_break_the_product(_product(tmp_path, text, name)) if "itself" in p] == []


def test_no_test_is_asked_for_that_would_notice_a_value_compared_with_itself_changed(tmp_path, monkeypatch):
    monkeypatch.setattr("app.stacks.contract.the_pack",
                        lambda root: (SimpleNamespace(kind="python_service", kept_files=[]), {"project": ""}))
    _product(tmp_path, "def stop(a, b):\n    if a == a:\n        raise OSError\n    return a > b\n")

    found = mutation_guided.probe(tmp_path, ["src/walk.py"], count=6, run_unit=lambda: True, run_suite=lambda: set())

    assert [site["line"] for site in found] == [4]


# --- any other wrong line, judged by the fixer behind the switch ----------------------------------------------------

OLD = "def goes_on(seen):\n    return seen == 0\n"
MENDED = "def goes_on(seen):\n    return True\n"


def _finding():
    return mutation_guided.defect({"file": "src/walk.py", "line": 2, "column": 16, "original": "==",
                                   "replacement": "!=", "text": "    return seen == 0"})


def test_the_fixer_is_told_to_check_the_line_first(monkeypatch):
    monkeypatch.setenv(SWITCH, "on")
    said = mutation_guided.what_settles_it(_finding())

    assert "README" in said and "specification" in said and "`The line was wrong:`" in said
    assert not BANNED.search(said)
    monkeypatch.setenv(SWITCH, "off")
    assert "The product is not wrong here: its tests" in mutation_guided.what_settles_it(_finding())
    assert "The line was wrong" not in mutation_guided.what_settles_it(_finding())


@pytest.fixture
def fixed(tmp_path, monkeypatch):
    """A finding's fix that mended the line, and how it settles given the unit tests passing by the file's text."""
    from app.graph import workflow

    monkeypatch.setenv(SWITCH, "on")
    monkeypatch.setenv("MUTATION_TEST_RETENTION", "on")
    monkeypatch.setattr("app.observability.transcript._run_id_from_config", lambda *a, **k: "r")
    _product(tmp_path, OLD)
    (tmp_path / ".gitignore").write_text(".harness/\n")
    for args in (("init", "-q"), ("config", "user.email", "t@example.com"), ("config", "user.name", "t")):
        assert ci._git(tmp_path, *args).returncode == 0
    ci.commit(tmp_path, "before")
    mutation_retention.remember("r", "defect_fix_1_0", tmp_path)
    _product(tmp_path, MENDED)
    ci.commit(tmp_path, "the fix")

    def settle(passing, decision="The line was wrong: the README says it goes on."):
        source = tmp_path / "src" / "walk.py"
        monkeypatch.setattr(mutation_guided, "_run_the_unit_tests", lambda root: passing(source.read_text()))
        state = {"repository": SimpleNamespace(root_path=str(tmp_path)), "specialist_outputs": {}, "test_round": 1}
        update, _ = workflow._settle_the_fix(
            state, RemediationCycle(sprint_goal="g", defects=[_finding()]), 0, "defect_fix_1_0",
            SpecialistOutput(changed_files=["src/walk.py"], decisions=[decision]), measured="after defect_fix_1_0")
        assert source.read_text() == MENDED
        return update["remediation"].defects[0]

    return settle


def test_a_mended_line_is_settled_by_a_test_that_fails_on_the_old_file(fixed):
    defect = fixed(lambda text: {"old", "goes on"} if text == MENDED else {"old"})

    assert defect.status == "fixed" and "the README says it goes on" in defect.resolution


def test_a_mended_line_no_test_tells_from_the_old_one_stays_open(fixed):
    assert fixed(lambda text: {"old"}).status == "open"


def test_a_line_is_not_taken_as_mended_without_the_fixer_saying_so(fixed):
    assert fixed(lambda text: {"old", "goes on"} if text == MENDED else {"old"}, decision="Kept it short.").status == "open"
