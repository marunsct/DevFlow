"""With `GREEN_PRODUCT_IN_ONE_PASS`, a product that passes its locked suite goes to release in one pass (LF.2571).

Measured over 156 runs: 27% of all minutes came after the product first passed its whole locked suite. 92 of 141 such
products were planned again or held for review findings, did no better in their hidden tests than those that went
straight on, and 15 of them were broken by the work. Each finding now has one fixer, held to the files it names, and a
fix that leaves the product less green is put back.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from langchain_core.messages import AIMessage

from app import ci, completion_verdict
from app.acceptance import suite
from app.acceptance.criteria import number
from app.agents.milestone_reviewer import MilestoneReviewOutput
from app.graph import delivery, engineering
from app.stacks import pack_named
from app.stacks.scaffold import scaffold
from app.tools.version_control import initialise_repository
from workflow_node_stubs import run_a_milestone_review

PACK = pack_named("browser-javascript")
SWITCH = "GREEN_PRODUCT_IN_ONE_PASS"
PRODUCT_FILE, OTHER_FILE = "notes/src/notes.js", "notes/src/store.js"
AS_IT_WAS = "export function add(notes, text) { return [...notes, text]; }\n"
FIXED = "export function add(notes, text) { return text ? [...notes, text] : notes; }\n"
FINDING = {"category": "correctness", "severity": "major", "affected_files": [PRODUCT_FILE],
           "description": "AC-1: add() keeps an empty note, which nobody can read",
           "required_remediation": "Leave an empty note out."}
ADVICE = "[Database] not built: DB-3: src/notes.js bounds the length of a note"


class Runner:
    """Writes the report each test command would have written; `says` may change an outcome or refuse the run."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.unit = {"adds": "passed"}
        self.acceptance = {"[AC-1] adds": "passed", "[AC-2] deletes": "passed"}
        self.red_when: dict[str, Any] = {}
        self.refuses = lambda: False

    def __call__(self, argv, category, working_directory):
        if category == "test":
            if self.refuses():
                return {"returncode": "137", "stdout": "", "stderr": "", "error": "", "refused": "no memory left"}
            unit = list(argv) == PACK.commands(working_directory)["unit_test"]
            tests = {name: "failed" if name in self.red_when and self.red_when[name]() else outcome
                     for name, outcome in (self.unit if unit else self.acceptance).items()}
            cases = "".join(
                f"<testcase name='{name}'>" + ("<failure message='no'/>" if outcome == "failed" else "") + "</testcase>"
                for name, outcome in tests.items())
            target = self.root / working_directory / (PACK.unit_report if unit else PACK.acceptance_report)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(f"<testsuites><testsuite>{cases}</testsuite></testsuites>")
        return {"returncode": "0", "stdout": "", "stderr": ""}


class Builder:
    """The build model: rewrites the file it is asked for with `content`, and does `then` as it answers."""

    def __init__(self, content: str = FIXED, then=lambda: None) -> None:
        self.content, self.then, self.asked = content, then, []

    def invoke(self, messages, **kwargs):
        self.asked.append("\n".join(str(message.content) for message in messages))
        self.then()
        return AIMessage(content=f"```js\n{self.content}```")


@pytest.fixture
def product(tmp_path, monkeypatch):
    """A product whose locked suite passes in full, measured and accepted."""
    initialise_repository(tmp_path)
    smoke = Runner(tmp_path)
    smoke.acceptance = {"smoke": "passed"}
    assert scaffold(tmp_path, PACK, "notes", "Notes", run=smoke).ok
    suite.save_criteria(tmp_path, number("# Brief\n## Features\n- Add a note\n- Delete a note\n"))
    spec = tmp_path / "notes" / "acceptance" / "notes.spec.js"
    spec.parent.mkdir(parents=True, exist_ok=True)
    spec.write_text("test('[AC-1] adds', ()=>{});\ntest('[AC-2] deletes', ()=>{});\n")
    suite.lock(tmp_path)
    (tmp_path / PRODUCT_FILE).write_text(AS_IT_WAS)
    (tmp_path / OTHER_FILE).write_text("export const kept = [];\n")
    runner = Runner(tmp_path)
    monkeypatch.setattr("app.stacks.scaffold.sandbox_runner", lambda root: runner)
    monkeypatch.setattr("app.graph.workflow._stop_if_cancelled", lambda run_id: None)
    ci.commit(tmp_path, "The sprint's work")
    engineering.accepted_state(str(tmp_path))
    monkeypatch.setenv(SWITCH, "on")
    return SimpleNamespace(root=tmp_path, runner=runner, file=tmp_path / PRODUCT_FILE,
                           reads=lambda text: (lambda: text in (tmp_path / PRODUCT_FILE).read_text()))


def _a_review(*findings: dict[str, Any]) -> MilestoneReviewOutput:
    return MilestoneReviewOutput.model_validate({
        "status": "changes_required" if findings else "accepted", "acceptance_evidence": "read",
        "documentation_reviewed": True, "tests_reviewed": True, "findings": list(findings)})


def _reviewed(monkeypatch, product, builder: Builder, *findings: dict[str, Any], **state: Any) -> dict[str, Any]:
    monkeypatch.setattr("app.graph.escalation._the_fixer_s_model", lambda state, ctx: builder)
    plan = SimpleNamespace(selected_sprint_goal="Notes", milestone_scope=[], delegated_tasks=[])
    return run_a_milestone_review(monkeypatch, product.root, review=_a_review(*findings), milestone_plan=plan,
                                  **state).update


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True).stdout


def _was_put_back(update: dict[str, Any]) -> bool:
    return "its one fix was put back" in json.dumps(update["decisions"])


def _at_release(update: dict[str, Any]) -> list[str]:
    from app.graph import one_pass_when_green, open_findings_at_release

    return [*open_findings_at_release.at_release(update, ""), *one_pass_when_green.at_release(update)]


def test_a_finding_on_a_green_product_has_one_fixer_and_the_sprint_goes_on(product, monkeypatch):
    builder = Builder()

    update = _reviewed(monkeypatch, product, builder, FINDING)

    assert update["stage"] not in ("technical_lead", "failed")
    assert (len(builder.asked), product.file.read_text()) == (1, FIXED)
    (said,) = _at_release(update)
    assert "add() keeps an empty note" in said and completion_verdict.verdict([said]) == completion_verdict.DELIVERED
    assert "one fixer for each finding" in json.dumps(update["decisions"])


def test_off_the_finding_sends_the_sprint_to_the_lead_and_no_fixer_is_asked(product, monkeypatch):
    monkeypatch.delenv(SWITCH)
    builder = Builder()

    update = _reviewed(monkeypatch, product, builder, FINDING)

    assert (update["stage"], builder.asked, product.file.read_text()) == ("technical_lead", [], AS_IT_WAS)


@pytest.mark.parametrize("turns_red", ["[AC-2] deletes", "adds"], ids=["a locked test", "a unit test"])
def test_a_fix_that_breaks_a_test_is_put_back_and_the_finding_is_a_known_defect(product, monkeypatch, turns_red):
    product.runner.red_when = {turns_red: product.reads("text ?")}
    files = _git(product.root, "ls-tree", "-r", "HEAD", "--", "notes")

    update = _reviewed(monkeypatch, product, Builder(), FINDING)

    assert update["stage"] != "technical_lead", "a fix put back is no reason for a new plan"
    assert _was_put_back(update)
    assert product.file.read_text() == AS_IT_WAS
    assert _git(product.root, "ls-tree", "-r", "HEAD", "--", "notes") == files
    assert suite.last_result(product.root)["failed"] == 0, "the product put back is the one last measured"
    assert completion_verdict.verdict(_at_release(update)) == completion_verdict.DELIVERED_WITH_KNOWN_DEFECTS


def test_a_fix_that_writes_a_file_the_finding_does_not_name_is_put_back_whole(product, monkeypatch):
    def also_writes():
        (product.root / OTHER_FILE).write_text("export const kept = null;\n")
        (product.root / "notes/src/new.js").write_text("export {};\n")

    assert _was_put_back(_reviewed(monkeypatch, product, Builder(then=also_writes), FINDING))

    assert product.file.read_text() == AS_IT_WAS
    assert (product.root / OTHER_FILE).read_text() == "export const kept = [];\n"
    assert not (product.root / "notes/src/new.js").exists()


def test_a_fix_nobody_could_measure_is_put_back(product, monkeypatch):
    from app.acceptance import unmeasured

    monkeypatch.setattr(unmeasured, "why", lambda outcome, **kwargs: str(outcome.get("refused") or ""))
    monkeypatch.setattr(unmeasured, "once_more", lambda measure, why: measure())
    product.runner.refuses = product.reads("text ?")

    update = _reviewed(monkeypatch, product, Builder(), FINDING)

    assert product.file.read_text() == AS_IT_WAS
    assert update["stage"] != "technical_lead" and _was_put_back(update)


def test_a_run_stopped_in_the_middle_of_a_fix_leaves_the_product_as_it_was(product, monkeypatch):
    from app.graph import one_pass_when_green as one_pass

    def stopped_half_way(finding):
        product.file.write_text("half a")
        raise KeyboardInterrupt

    monkeypatch.setattr(one_pass, "_the_rewrite", lambda *args: stopped_half_way)

    with pytest.raises(KeyboardInterrupt):
        _reviewed(monkeypatch, product, Builder(), FINDING)

    assert product.file.read_text() == AS_IT_WAS and not (product.root / one_pass.UNDER_WAY).exists()


@pytest.mark.parametrize(("committed_since", "reads"), [(False, AS_IT_WAS), (True, "half a")])
def test_what_a_killed_process_left_is_taken_back_unless_work_was_committed_since(product, committed_since, reads):
    from app.graph import one_pass_when_green as one_pass

    (product.root / one_pass.UNDER_WAY).write_text(json.dumps({"base": ci.head(product.root)}))
    product.file.write_text("half a")
    if committed_since:
        ci.commit(product.root, "later work")

    one_pass.put_back_a_fix_cut_short(product.root)

    assert product.file.read_text() == reads and not (product.root / one_pass.UNDER_WAY).exists()


@pytest.mark.parametrize("why", ["a locked test fails", "the product does not start"])
def test_a_product_that_is_not_green_is_planned_again_as_before(product, monkeypatch, why):
    if why == "a locked test fails":
        product.runner.acceptance["[AC-2] deletes"] = "failed"
        product.file.write_text(AS_IT_WAS + "// changed\n")
        suite.run(product.root)
    else:
        path = product.root / suite.RESULT_FILE
        path.write_text(json.dumps({**suite.last_result(product.root), "problem": suite.PRODUCT_DID_NOT_START}))
    builder = Builder()

    update = _reviewed(monkeypatch, product, builder, FINDING)

    assert (update["stage"], builder.asked) == ("technical_lead", [])


def test_a_fix_that_cannot_be_put_back_leaves_the_finding_to_the_lead(product, monkeypatch):
    product.runner.red_when = {"[AC-2] deletes": product.reads("text ?")}
    monkeypatch.setattr(ci, "revert_to", lambda root, commit: False)

    assert _reviewed(monkeypatch, product, Builder(), FINDING)["stage"] == "technical_lead"


def test_a_finding_that_names_no_file_is_named_at_release_and_costs_no_plan(product, monkeypatch):
    builder = Builder()
    vague = {**FINDING, "affected_files": [], "description": "AC-1: an empty note is kept, which nobody can read"}

    update = _reviewed(monkeypatch, product, builder, vague)

    assert update["stage"] != "technical_lead" and not builder.asked
    assert completion_verdict.verdict(_at_release(update)) == completion_verdict.DELIVERED_WITH_KNOWN_DEFECTS


def test_a_kept_fix_whose_quoted_code_is_gone_has_nothing_left_to_say_at_release(product, monkeypatch):
    quoting = {**FINDING, "description": "AC-1: `return [...notes, text];` keeps an empty note"}

    update = _reviewed(monkeypatch, product, Builder(), quoting)

    assert product.file.read_text() == FIXED and _at_release(update) == []


def test_a_kept_fix_nothing_checked_leaves_a_finding_of_destroyed_data_open(product, monkeypatch):
    destroys = {**FINDING, "severity": "blocking",
                "description": "AC-1: opening the page deletes every stored note of the person"}

    update = _reviewed(monkeypatch, product, Builder(), destroys)

    assert product.file.read_text() == FIXED
    assert completion_verdict.verdict(_at_release(update)) == completion_verdict.NOT_DELIVERABLE


def _reviewed_with_advice_not_built(monkeypatch, product, builder: Builder) -> dict[str, Any]:
    return _reviewed(monkeypatch, product, builder, advice_review_cycle="0:0", advice_findings={"database": [ADVICE]})


def test_adopted_advice_not_built_has_one_fixer_and_is_not_sent_back(product, monkeypatch):
    builder = Builder()

    update = _reviewed_with_advice_not_built(monkeypatch, product, builder)

    (gap,) = update["advice_open_gaps"]
    assert update["stage"] != "technical_lead" and len(builder.asked) == 1
    assert "had one fix" in gap and "DB-3" in gap


def test_off_adopted_advice_not_built_is_sent_back_to_the_lead(product, monkeypatch):
    monkeypatch.delenv(SWITCH)
    builder = Builder()

    assert _reviewed_with_advice_not_built(monkeypatch, product, builder)["stage"] == "technical_lead"
    assert not builder.asked


def _released(product, builder: Builder) -> dict[str, Any]:
    state = {"repository": SimpleNamespace(root_path=str(product.root)), "current_sprint_index": 0,
             "sprint_findings": [{"round": 1, "source": "security", "severity": "high", "gating": True,
                                  "remediation": "Leave it out.",
                                  "description": "src/notes.js keeps an empty note anyone can send without end"}]}
    ctx = SimpleNamespace(judgement_model=None, checkpointer=None, repo_root=str(product.root),
                          allow_subdirectories=True, the_build_model=lambda *args, **kwargs: builder)
    return delivery.release(state, {"configurable": {}}, ctx)


@pytest.mark.parametrize(("switch", "stage", "text"), [("on", "complete", FIXED), ("off", "technical_lead", AS_IT_WAS)])
def test_a_finding_first_met_at_release_has_its_one_fixer_there_and_holds_nothing(product, monkeypatch, switch, stage,
                                                                                  text):
    from app.acceptance import stranger_replay

    monkeypatch.setenv(SWITCH, switch)
    monkeypatch.setenv("GATING_FINDING_HOLDS_RELEASE", "on")
    monkeypatch.setattr(stranger_replay, "what_a_stranger_finds", lambda root, runner=None: [])
    (product.root / "notes" / "README.md").write_text("# Notes\n\nOpen `index.html`.\n")

    update = _released(product, Builder())

    assert (update["stage"], product.file.read_text()) == (stage, text)


def test_a_sprint_s_finding_left_open_by_the_pass_goes_to_the_next_sprint_s_lead(product, monkeypatch):
    from app.sprint.record import carried_from

    update = _reviewed(monkeypatch, product, Builder(AS_IT_WAS), FINDING)

    (line,) = carried_from(update["sprint_findings"], 1, update["sprint_reviews"])
    assert "add() keeps an empty note" in line


def test_past_the_most_fixers_a_finding_is_left_open(product, monkeypatch):
    from app.graph import one_pass_when_green as one_pass

    builder = Builder(AS_IT_WAS)
    ctx = SimpleNamespace(the_build_model=lambda *args, **kwargs: builder)
    state = {"repository": SimpleNamespace(root_path=str(product.root)), "current_sprint_index": 0}
    findings = [one_pass.Finding(f"number {n} of these", files=(PRODUCT_FILE,)) for n in range(8)]

    outcomes = one_pass.over(state, ctx, findings)

    assert len(builder.asked) == 6 and len(outcomes) == 8 and {one.became for one in outcomes} == {"open"}


def test_the_fixer_is_told_what_must_still_pass_and_where_it_may_change_in_no_banned_word(product, monkeypatch):
    from app.graph import one_pass_when_green as one_pass

    builder = Builder()
    _reviewed(monkeypatch, product, builder, FINDING)

    assert "every one must still pass after the change" in builder.asked[0]
    assert "only in the files named here" in builder.asked[0]
    words = " ".join([one_pass.WHAT_IS_WANTED, one_pass.SAID, one_pass.GIVEN_AT_RELEASE, one_pass.ADVICE_GIVEN,
                      one_pass.ADVICE_LEFT])
    assert not re.search(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", words, re.I)
