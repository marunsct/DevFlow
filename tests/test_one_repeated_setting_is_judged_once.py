"""The same change to one setting a file repeats is raised once and judged once (OR.8, `EQUIVALENT_MUTANTS_REMEMBERED`).

Measured on one run: three mutation findings, each `False` made `True` in `check_same_thread=False` on three lines of
one file, went to three fix stages; each fixer judged its change equivalent for the same reason, the third naming all
three lines. The probe now tries one change of such a setting, its finding names the other lines, and a verdict of
equivalent on it is kept for each of them, so none is asked about again.
"""
from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from app.acceptance import mutation_equivalents, mutation_guided
from app.agents.specialists import SpecialistOutput
from app.sprint import RemediationCycle

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
SOURCE = """import sqlite3


def read(path):
    connection = sqlite3.connect(path, check_same_thread=False)
    return connection


def write(path):
    connection = sqlite3.connect(path, check_same_thread=False)
    return connection


def remove(name):
    connection = sqlite3.connect(name, timeout=5, check_same_thread=False)
    return connection


def over(a, b):
    return a > b
"""
WHY = "every connection is made and used within one call on one thread, so the check never applies"


@pytest.fixture
def product(tmp_path, monkeypatch):
    monkeypatch.setenv("EQUIVALENT_MUTANTS_REMEMBERED", "on")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "store.py").write_text(SOURCE, encoding="utf-8")
    monkeypatch.setattr(
        "app.stacks.contract.the_pack",
        lambda root: (SimpleNamespace(kind="python_service", kept_files=[]), {"project": ""}),
    )
    return tmp_path


def _swaps(survivors):
    return [s for s in survivors if s["original"] == "False"]


def test_the_probe_tries_the_repeated_setting_once_and_names_its_other_lines(product):
    survivors = mutation_guided.probe(product, ["src/store.py"], count=12, run_unit=lambda: True)

    [swap] = _swaps(survivors)
    assert swap["line"] == 5 and swap["repeats"] == [10, 15]
    assert any(s["original"] == ">" for s in survivors)
    steps = mutation_guided.defect(swap).reproduction_steps
    assert "lines 10 and 15 of this file" in steps
    assert mutation_guided.site_of(mutation_guided.defect(swap))["text"].strip() == (
        "connection = sqlite3.connect(path, check_same_thread=False)")


def test_a_verdict_of_equivalent_holds_for_each_line_and_none_is_raised_again(product):
    [swap] = _swaps(mutation_guided.probe(product, ["src/store.py"], count=12, run_unit=lambda: True))
    from app.graph.workflow import _settle_the_fix

    cycle = RemediationCycle(sprint_goal="g", defects=[mutation_guided.defect(swap)])
    state = {"repository": SimpleNamespace(root_path=str(product)), "specialist_outputs": {}, "test_round": 2}
    with patch.object(mutation_guided, "settled", return_value=False):
        update, _ = _settle_the_fix(state, cycle, 0, "defect_fix_2_0", SpecialistOutput(decisions=[f"Equivalent: {WHY}"]),
                                    measured="after defect_fix_2_0")
    assert update["remediation"].defects[0].status == "accepted_risk"

    lines = SOURCE.splitlines()
    for number in (5, 10, 15):
        column = lines[number - 1].index("False")
        site = {"file": "src/store.py", "line": number, "column": column, "original": "False", "replacement": "True"}
        assert mutation_equivalents.is_known(product, site, lines[number - 1]), number
    assert _swaps(mutation_guided.probe(product, ["src/store.py"], count=12, run_unit=lambda: True)) == []


def test_off_each_line_is_its_own_finding_as_before(product, monkeypatch):
    monkeypatch.setenv("EQUIVALENT_MUTANTS_REMEMBERED", "off")

    swaps = _swaps(mutation_guided.probe(product, ["src/store.py"], count=12, run_unit=lambda: True))

    # The few findings a sprint raises are spent on the same setting again.
    assert [s["line"] for s in swaps][:2] == [5, 10]
    assert not any("repeats" in s for s in swaps)


@pytest.mark.parametrize(("text", "changed", "setting"), [
    ("    db = connect(path, check_same_thread=False)", "False", "setting check_same_thread"),
    ("  const options = { recursive: true };", "true", "setting recursive"),
    ("    required = False", "False", "setting required"),
    ("    if ready == False:", "False", "line if ready == False:"),
    ("    return a > b", ">", "line return a > b"),
])
def test_a_setting_is_the_name_its_value_is_given_to_never_a_comparison(text, changed, setting):
    assert mutation_equivalents.setting_of({"column": text.index(changed)}, text) == setting


def test_its_words_avoid_the_product_words():
    said = mutation_guided._the_same_setting_repeated({"line": 5, "repeats": [10, 15]})

    assert said and not BANNED.search(said)
