"""A locked test the evidence says may be wrong is judged against the brief before the product is bent to it
(LF.2382-LF.2385).

Measured over a frozen week of small runs: in 5 of the 9 real hidden losses of delivered runs, a wrong locked test was
made to pass by bending the product, or a right change was put back for breaking it, while the evidence was in hand.
A builder wrote that the locked test's expected value was wrong and the fix belonged to QA, and no dispute followed;
a first fix that followed the specification still failed, and the candidate rewrite asked next passed the test by
breaking the brief's rule; the project's unit test held the brief's rule and was rewritten to agree with the wrong
locked test, or two right changes were put back for breaking it first.

The fix stage and the dispute run as they ship (`the_fix_stage`, the node); the model, the sandbox and the suite's
measurements are the edges stood in for.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

import the_fix_stage
from the_fix_stage import a_defect, a_state

from app import ci
from app.acceptance import suite
from app.acceptance.criteria import Criterion
from app.agents.specialists import SpecialistOutput
from app.agents.suite_dispute import SuiteDispute
from app.graph import engineering, locked_test_judged_first
from app.graph.engineering import after_a_fix as measured_as_it_ships
from app.sprint import Defect

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
PROJECT = "words"
TEST = "test_ac7_a_word_keeps_its_apostrophe"
UNIT = "tests/test_count.py::test_an_apostrophe_stays_inside_a_word"
BRIEF = ("Wordstats counts the words of a text. A word is a run of letters, digits and apostrophes, so an apostrophe "
         "stays inside a word. Numbers are printed in full.")
FAILURE = "AssertionError: assert 'words: 2' == 'words: 3'"
CRITERION = "AC-7: A word is a run of letters, digits and apostrophes"
UNIT_TEST_FILE = '''from words.count import count_words


def test_an_apostrophe_stays_inside_a_word():
    # The brief: an apostrophe stays inside a word.
    assert count_words("it's done") == 2
'''


def _a_locked_workspace(root: Path, *, outcome: str = "failed") -> Path:
    """A locked suite whose AC-7 test is measured `outcome`, and the project's unit test of the same rule."""
    (root / ".project-directory").write_text(f"{PROJECT}\n")
    (root / ".harness").mkdir(parents=True, exist_ok=True)
    (root / ".harness" / "stack-pack.json").write_text(json.dumps({
        "pack": "a-pack-this-host-does-not-have", "project": PROJECT, "acceptance_dir": "acceptance",
        "acceptance_pattern": "test_*.py", "acceptance_report": "test-results/acceptance.xml"}))
    (root / PROJECT / "acceptance").mkdir(parents=True)
    (root / PROJECT / "acceptance" / "test_counts.py").write_text(
        f"def {TEST}(run_cli):\n    assert run_cli(\"it's done\") == 'words: 3'\n")
    (root / PROJECT / "tests").mkdir()
    (root / PROJECT / "tests" / "test_count.py").write_text(UNIT_TEST_FILE)
    suite.save_criteria(root, [Criterion("AC-7", "A word is a run of letters, digits and apostrophes", "brief")])
    suite.lock(root)
    (root / suite.RESULT_FILE).write_text(json.dumps({
        "ran": True, "passed": int(outcome == "passed"), "failed": int(outcome == "failed"),
        "criteria": {"AC-7": {"status": "failing" if outcome == "failed" else "passing",
                              "text": "A word is a run of letters, digits and apostrophes",
                              "tests": [{"name": TEST, "outcome": outcome,
                                         "message": FAILURE if outcome == "failed" else ""}]}}}))
    return root


@pytest.fixture
def no_sandbox(monkeypatch):
    """The project's commands are not run: nothing is reported when a criterion's tests are run on their own."""
    monkeypatch.setattr("app.stacks.scaffold.sandbox_runner",
                        lambda root: lambda argv, category, project: {"returncode": 1, "stdout": ""})


def _the_defect(**extra):
    return a_defect(f"[AC-7] {TEST} fails: an apostrophe splits the word", **extra)


def _a_fix_stage(root: Path, defect, **state_more):
    """The fix stage after a failed fix, a model to ask candidates of; (update, what each step was given)."""
    state = a_state(root, defect, document=SimpleNamespace(text=BRIEF), **state_more)
    return the_fix_stage.run(root, state, candidate_model=SimpleNamespace(name="candidates"),
                             candidate=SpecialistOutput(changed_files=["words/count.py"], tests=[TEST]))


def _the_builder_said(text: str) -> dict:
    return {"specialist_outputs": {"backend_0": SpecialistOutput(changed_files=["words/count.py"], blockers=[text])}}


# --- before a candidate rewrite (LF.2382) -----------------------------------------------------------------------------


def test_a_builder_s_blocker_naming_the_failing_locked_test_sends_it_to_the_judge_before_any_candidate(
        tmp_path, no_sandbox):
    root = _a_locked_workspace(tmp_path)

    update, seen = _a_fix_stage(root, _the_defect(fix_attempts=2), **_the_builder_said(
        f"{TEST} expects 3 words for \"it's done\", but the brief keeps an apostrophe inside a word: the fix belongs "
        "to QA"))

    assert update.get("stage") == "acceptance_dispute" and update["dispute_returns_to"] == "test_and_triage"
    assert seen.candidates == [] and "agent" not in seen.events, "no fixer bends the product first"
    reason = update["dispute_reason"]
    assert TEST in reason and "the fix belongs to QA" in reason
    assert '"A word is a run of letters, digits and apostrophes, so an apostrophe stays inside a word."' in reason
    assert "which the brief supports" in reason and "Quote the brief's sentence" in reason
    assert not BANNED.search(reason)


@pytest.mark.parametrize("what", ["a reading against the brief", "a change that followed the specification",
                                  "a change put back for a unit test"])
def test_other_evidence_on_the_failing_locked_test_sends_it_to_the_judge_first(tmp_path, no_sandbox, what):
    root = _a_locked_workspace(tmp_path)
    defect = _the_defect(fix_attempts=2)
    more: dict = {}
    if what == "a reading against the brief":
        more = {"acceptance_open_problems": [
            f"Held to the brief's own rule: the test {TEST} asserts words: 3, a result the brief never gives; the "
            "brief says \"an apostrophe stays inside a word\", which gives 2 for that input."]}
    elif what == "a change that followed the specification":
        defect = _the_defect(fix_attempts=2, attempts=[{
            "stage": "defect_fix_1_0", "files": ["words/count.py"],
            "did": "Counted words as the specification's rule says: letters, digits and apostrophes",
            "outcome": "left open: its tests still fail"}])
    else:
        (root / ".harness" / "reverted-fixes.json").write_text(json.dumps({"reverts": [{
            "keys": [], "stage": "defect_fix_1_0", "tests": [{"name": f"unit: {UNIT}", "said": "assert 3 == 2"}],
            "other": [], "files": ["words/count.py"], "diff": ""}]}))
        from app.graph import what_a_revert_broke

        data = json.loads((root / what_a_revert_broke.FILE).read_text())
        data["reverts"][0]["keys"] = sorted(what_a_revert_broke._keys(defect))
        (root / what_a_revert_broke.FILE).write_text(json.dumps(data))

    update, seen = _a_fix_stage(root, defect, **more)

    assert update.get("stage") == "acceptance_dispute" and seen.candidates == []
    reason = update["dispute_reason"]
    assert TEST in reason and not BANNED.search(reason)
    if what == "a change put back for a unit test":
        assert "test_an_apostrophe_stays_inside_a_word" in reason
        assert 'assert count_words("it\'s done") == 2' in reason, "the judge is shown the unit test's code"


@pytest.mark.parametrize("blocker", ["The port 3000 was taken while the server started",
                                     "test_ac9_a_freed_place_goes_to_the_first_waiting is wrong"])
def test_without_evidence_on_its_failing_test_the_candidates_are_asked_as_before(tmp_path, no_sandbox, blocker):
    root = _a_locked_workspace(tmp_path)

    update, seen = _a_fix_stage(root, _the_defect(fix_attempts=2), **_the_builder_said(blocker))

    assert update.get("stage") != "acceptance_dispute"
    assert len(seen.candidates) == 1


def test_an_attempt_already_judged_is_not_judged_again(tmp_path, no_sandbox):
    root = _a_locked_workspace(tmp_path)

    update, seen = _a_fix_stage(root, _the_defect(fix_attempts=2), disputed_sprints=["0:0"],
                                **_the_builder_said(f"{TEST} is wrong: the fix belongs to QA"))

    assert update.get("stage") != "acceptance_dispute" and len(seen.candidates) == 1


def test_a_candidate_that_passed_its_test_by_breaking_a_unit_test_sends_the_locked_test_to_the_judge_next(
        tmp_path, no_sandbox):
    """A stuck defect's candidate rewrite passed the locked test and broke the unit test that held the brief; its
    files were put back, and the next attempt asked for candidates again (LF.2385)."""
    from app.graph import candidate_fixes_when_stuck

    root = _a_locked_workspace(tmp_path)
    defect = _the_defect(fix_attempts=2)
    stuck = candidate_fixes_when_stuck.Stuck(root, defect, "defect_fix_1_0", 2, measure=lambda: [f"unit: {UNIT}"])
    assert stuck.holds(["words/count.py"]) is False

    update, seen = _a_fix_stage(root, defect)

    assert update.get("stage") == "acceptance_dispute" and seen.candidates == []
    assert "test_an_apostrophe_stays_inside_a_word" in update["dispute_reason"]


# --- before a revert stands (LF.2383) ---------------------------------------------------------------------------------


def _measured_by_the_fix_guard(monkeypatch, before: ci.Snapshot, after: ci.Snapshot):
    """The fix guard as it ships, its suite's measurements stood in for: `before` the fix and `after` it."""
    monkeypatch.setattr(engineering, "ci_applies", lambda _root: True)
    monkeypatch.setattr(ci, "load", lambda _root, _which: before)
    monkeypatch.setattr(ci, "take", lambda _root, _label: after)
    monkeypatch.setattr(ci, "save", lambda _root, _snap, **_kw: None)
    monkeypatch.setattr(ci, "commit", lambda _root, _message: "c0ffee")
    monkeypatch.setattr(ci, "revert_to", lambda _root, _base: True)
    return lambda *args, **kwargs: measured_as_it_ships(*args, **{**kwargs, "repair_forward": None})


def _snapshot(unit: dict, acceptance: dict) -> ci.Snapshot:
    return ci.Snapshot(label="s", unit=unit, unit_ran=True, acceptance=acceptance, acceptance_ran=True)


def test_a_right_fix_put_back_for_breaking_a_locked_test_sends_that_test_to_the_judge_at_once(
        tmp_path, no_sandbox, monkeypatch):
    """The fix made the unit test holding the brief pass and failed the locked test: before, it was put back and the
    unit test rewritten to agree; a dispute waited for a second revert, and could not name a passing test."""
    monkeypatch.setenv("UNIT_TESTS_YIELD_TO_THE_LOCKED_SUITE", "off")
    root = _a_locked_workspace(tmp_path, outcome="passed")
    measure = _measured_by_the_fix_guard(
        monkeypatch, _snapshot({UNIT: "failed"}, {TEST: "passed"}), _snapshot({UNIT: "passed"}, {TEST: "failed"}))
    state = a_state(root, a_defect("The word count splits an apostrophe"), document=SimpleNamespace(text=BRIEF))

    update, _ = the_fix_stage.run(root, state, measure=measure)

    assert update.get("stage") == "acceptance_dispute"
    assert update["dispute_contested"] == [TEST]
    reason = update["dispute_reason"]
    assert "test_an_apostrophe_stays_inside_a_word" in reason and 'count_words("it\'s done") == 2' in reason
    assert "which the brief supports" in reason and not BANNED.search(reason)


def test_a_fix_put_back_with_no_evidence_on_the_locked_test_is_put_back_as_before(tmp_path, no_sandbox, monkeypatch):
    monkeypatch.setenv("UNIT_TESTS_YIELD_TO_THE_LOCKED_SUITE", "off")
    root = _a_locked_workspace(tmp_path, outcome="passed")
    measure = _measured_by_the_fix_guard(
        monkeypatch, _snapshot({UNIT: "passed"}, {TEST: "passed"}), _snapshot({UNIT: "passed"}, {TEST: "failed"}))
    state = a_state(root, a_defect("The word count splits an apostrophe"), document=SimpleNamespace(text=BRIEF))

    update, _ = the_fix_stage.run(root, state, measure=measure)

    assert update.get("stage") != "acceptance_dispute"


@pytest.mark.parametrize("culprits", [[0, 1], [1]], ids=["the whole batch put back", "one fixer put back"])
def test_a_batch_put_back_for_breaking_a_locked_test_sends_that_test_to_the_judge_once(
        tmp_path, monkeypatch, culprits):
    """Parallel mode measures fixes as a batch: a batch fix put back for breaking a locked test, its change citing the
    brief, goes to the judge at once as a fix alone does; the test is judged once however many fixes broke it."""
    from app.graph.nodes.fixes import defect_fix_gather_node

    root = _a_locked_workspace(tmp_path, outcome="passed")
    names = [f"defect_fix_2_{index}" for index in (0, 1)]
    put_back = [names[index] for index in culprits]
    monkeypatch.setattr(engineering, "after_a_batch",
                        lambda *args, **kwargs: ([f"acceptance: acceptance/test_counts.py \u203a {TEST}"], put_back))
    monkeypatch.setattr("app.graph.workflow._settle_the_fix",
                        lambda state, cycle, index, stage, result, **kwargs: (
                            {"remediation": cycle, "specialist_outputs": state["specialist_outputs"]}, False))
    cited = SpecialistOutput(changed_files=["words/count.py"],
                             decisions=["Kept an apostrophe inside a word, as the brief's rule says"])
    state = a_state(root, a_defect("The word count splits an apostrophe"), a_defect("A word with a digit is split"),
                    document=SimpleNamespace(text=BRIEF), fix_batch=[0, 1], fix_base_commit="base",
                    specialist_outputs={names[0]: cited, names[1]: cited})

    update = defect_fix_gather_node(state, the_fix_stage.CONFIG)

    assert update.get("stage") == "acceptance_dispute" and update["dispute_contested"] == [TEST]
    assert update["dispute_reason"].count(f"- `{TEST}`") == 1, "one test, judged once"
    assert update["fix_batch"] == [] and update["fix_base_commit"] == ""
    assert not BANNED.search(update["dispute_reason"])


# --- the judge rules on a contested test that passes (LF.2383) --------------------------------------------------------


@pytest.mark.parametrize("measured", ["passed", "failed"],
                         ids=["passing now", "failing in the measurement of the change put back"])
def test_the_judge_sees_a_contested_test_that_passes_and_its_ruling_for_the_brief_sends_it_to_repair(
        tmp_path, monkeypatch, measured):
    from app.graph import acceptance_nodes, workflow
    from app.graph.nodes import reviews

    root = _a_locked_workspace(tmp_path, outcome=measured)
    asked: list[str] = []
    repaired: list[list[str]] = []
    ran_alone: list[list[str]] = []

    def judge(state, config, **kwargs):
        asked.append(str(kwargs["initial_request"]))
        return {"__suite_dispute__": SuiteDispute(cannot_pass=[
            f"{TEST} expects 3 words for it's done, while the brief says an apostrophe stays inside a word, so a "
            "right count is 2"])}

    monkeypatch.setattr(workflow, "_run_gated_agent", judge)
    monkeypatch.setattr(workflow, "create_suite_dispute_agent", lambda **kwargs: object())
    monkeypatch.setattr(workflow, "_the_locked_tests_still_failing",
                        lambda state: [(TEST, CRITERION, FAILURE)] if measured == "failed" else [])
    monkeypatch.setattr(acceptance_nodes, "tests_that_fail_alone",
                        lambda root_, names: ran_alone.append(list(names)) or ([], list(names)))
    monkeypatch.setattr(acceptance_nodes, "reopen_the_suite_for",
                        lambda state, broken, **kwargs: repaired.append(list(broken)) or {"stage": "acceptance_author"})
    state = {"repository": SimpleNamespace(root_path=str(root)), "document": SimpleNamespace(text=BRIEF),
             "dispute_returns_to": "test_and_triage", "dispute_contested": [TEST],
             "dispute_reason": "a change that made the unit test pass failed it"}
    ctx = SimpleNamespace(judgement_model=None, checkpointer=None, repo_root=str(root), allow_subdirectories=True)

    update = reviews.acceptance_dispute_node(state, {}, ctx)

    assert TEST in asked[0]
    assert ran_alone == [], "a passing test always passes alone; that says nothing of the brief"
    assert len(repaired) == 1 and any(TEST in item for item in repaired[0])
    assert update["stage"] == "acceptance_author" and update["dispute_contested"] is None


# --- a unit test tied to a locked test waits for the ruling (LF.2384) -------------------------------------------------


def _a_tie_kept_by_a_fix_that_passed_the_locked_test(monkeypatch, root: Path) -> None:
    """A fix made the locked test pass and broke the unit test that held the brief, and was kept for it."""
    monkeypatch.setenv("UNIT_TESTS_YIELD_TO_THE_LOCKED_SUITE", "on")
    measure = _measured_by_the_fix_guard(
        monkeypatch, _snapshot({UNIT: "passed"}, {TEST: "failed"}), _snapshot({UNIT: "failed"}, {TEST: "passed"}))
    assert measure(str(root), "base", "defect_fix_1_0", "[AC-7] apostrophes") == []


def test_the_unit_test_a_kept_fix_broke_goes_to_the_judge_with_the_locked_test_before_any_fixer(
        tmp_path, no_sandbox, monkeypatch):
    root = _a_locked_workspace(tmp_path, outcome="passed")
    _a_tie_kept_by_a_fix_that_passed_the_locked_test(monkeypatch, root)
    from app.graph import workflow

    [raised] = workflow._the_unit_tests_a_kept_fix_broke({"repository": SimpleNamespace(root_path=str(root))})[
        "review_defects"]
    monkeypatch.setattr(workflow, "_the_failing_unit_tests", lambda root_: [UNIT])
    state = a_state(root, Defect(**raised.model_dump()), document=SimpleNamespace(text=BRIEF))

    update, seen = the_fix_stage.run(root, state, candidate_model=SimpleNamespace(name="candidates"))

    assert update.get("stage") == "acceptance_dispute" and update["dispute_contested"] == [TEST]
    assert seen.events == [], "no fixer rewrites the unit test to agree first"
    assert 'count_words("it\'s done") == 2' in update["dispute_reason"]
    assert not BANNED.search(update["dispute_reason"])


@pytest.mark.parametrize("yielding", ["on", "off"], ids=["kept for the locked test", "kept for what it gained"])
def test_a_fix_kept_while_it_broke_a_unit_test_holds_that_unit_test_for_the_brief_s_ruling(
        tmp_path, monkeypatch, yielding):
    monkeypatch.setenv("UNIT_TESTS_YIELD_TO_THE_LOCKED_SUITE", yielding)
    monkeypatch.setenv("KEEP_NET_GAINS", "on")
    locked = {f"[AC-{n}] {TEST} case {n}": "failed" for n in (7, 8, 9)}
    measure = _measured_by_the_fix_guard(
        monkeypatch, _snapshot({UNIT: "passed"}, locked), _snapshot({UNIT: "failed"}, dict.fromkeys(locked, "passed")))

    assert measure(str(tmp_path), "base", "defect_fix_1_0", "[AC-7] apostrophes") == [], "the fix is kept"

    held = locked_test_judged_first.held_for_a_ruling(tmp_path, [UNIT])
    assert "no ruling says which the brief supports" in held and TEST in held


@pytest.mark.parametrize("ruled, rewritten", [(None, False), ("the locked test", True), ("the other side", False)],
                         ids=["no ruling", "the brief supports the locked test", "the brief supports the unit test"])
def test_a_unit_test_tied_to_a_locked_test_is_rewritten_beside_a_green_suite_only_once_the_brief_backs_the_locked_test(
        tmp_path, monkeypatch, ruled, rewritten):
    from test_a_unit_test_file_out_of_step_with_the_product_is_repaired_before_it_is_raised import (
        _Model, _git, _the_sandbox,
    )
    from app.graph import unit_tests_repaired
    from app.graph.workflow import _run_unit_tests_procedurally
    from app.stacks import contract, pack_named

    monkeypatch.setenv("ENV", "development")
    monkeypatch.setenv("UNIT_TEST_QUARANTINE", "off")
    monkeypatch.setenv("UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE", "on")
    monkeypatch.setattr("app.stacks.scaffold.sandbox_runner", _the_sandbox)
    contract.write(tmp_path, pack_named("python-http-api"), PROJECT, "Words")
    (tmp_path / ".project-directory").write_text(f"{PROJECT}\n")
    (tmp_path / PROJECT / "words").mkdir(parents=True)
    (tmp_path / PROJECT / "words" / "__init__.py").write_text("")
    # Bent to the wrong locked test: the apostrophe splits the word.
    (tmp_path / PROJECT / "words" / "count.py").write_text(
        "import re\n\ndef count_words(text):\n    return len(re.findall(r\"[^\\W_']+\", text))\n")
    (tmp_path / PROJECT / "tests").mkdir()
    unit_file = tmp_path / PROJECT / "tests" / "test_count.py"
    unit_file.write_text(UNIT_TEST_FILE)
    (tmp_path / ".gitignore").write_text("test-results/\n.harness/\n__pycache__/\n")
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "built")
    locked_test_judged_first.link(tmp_path, [TEST], ["test_an_apostrophe_stays_inside_a_word"],
                                  "a change that made the locked test pass failed this unit test, and was kept")
    if ruled is not None:
        data = json.loads((tmp_path / ".harness" / "locked-test-rulings.json").read_text())
        data["rulings"] = {TEST: {"supports": ruled}}
        (tmp_path / ".harness" / "locked-test-rulings.json").write_text(json.dumps(data))
    agreeing = UNIT_TEST_FILE.replace('== 2', '== 3')
    passed, output = _run_unit_tests_procedurally(str(tmp_path))
    assert passed is False

    unit_tests_repaired.repaired(tmp_path, model=_Model(agreeing), output=output,
                                 measure=lambda: _run_unit_tests_procedurally(str(tmp_path)))

    assert (unit_file.read_text() == agreeing) is rewritten


# --- what the judge is told -------------------------------------------------------------------------------------------


def test_the_judge_is_told_to_say_which_side_the_brief_supports_in_words_free_of_the_banned_ones(tmp_path):
    reason = locked_test_judged_first.reason(
        tmp_path, BRIEF, {TEST: ["a builder's or fixer's blocker names it: the fix belongs to QA"]},
        criteria=[CRITERION], change="-a\n+b")

    said = " ".join(reason.split())
    assert "say which the brief supports" in said
    assert "Name the locked test only when the brief supports the other side" in said
    assert "Keep it when the brief supports it" in said
    assert not BANNED.search(said)
    assert not BANNED.search(" ".join(locked_test_judged_first.PASSES_NOW.split()))
