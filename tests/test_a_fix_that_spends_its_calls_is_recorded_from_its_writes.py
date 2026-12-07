"""A fix stage that used all its model calls is recorded from its writes, not started over twice more (plan item AO).

Measured live: fix stages kept editing to the last call, ignored the warning
that the budget was nearly spent, and were started over on a fresh
conversation twice more - three conversations of forty calls for one defect,
with the first's edits already on disk. The harness holds the receipts of what
was written and lets the measurement after the fix decide. And a criterion the
locked suite measured green after the fix is fixed whether or not the fixer
named a regression test: the suite is its regression test.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, ToolMessage

from app import ci
from app.agents.specialists import SpecialistOutput
from app.graph.workflow import (
    UNIT_TESTS_FAIL,
    _a_fix_recorded_from_its_writes,
    _files_the_conversation_wrote,
    _settle_the_fix,
)
from app.sprint import Defect, RemediationCycle

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


def _result(*writes, failed=()):
    messages = []
    for number, (tool, path) in enumerate(writes):
        call_id = f"c{number}"
        messages.append(AIMessage(content="", tool_calls=[{"name": tool, "args": {"relative_path": path}, "id": call_id}]))
        ok = path not in failed
        messages.append(ToolMessage(
            content='{"path": "%s", "status": "edited"}' % path if ok else '{"error": "Refusing this write"}',
            tool_call_id=call_id,
        ))
    return {"messages": messages}


def test_the_files_a_conversation_wrote_come_from_its_successful_writes():
    result = _result(("edit_artifact", "app/a.py"), ("write_artifact", "app/b.py"), ("edit_artifact", "app/a.py"),
                     ("edit_artifact", "app/c.py"), failed=("app/c.py",))

    assert _files_the_conversation_wrote(result) == ["app/a.py", "app/b.py"]


@pytest.mark.parametrize("stage, path", [
    ("defect_fix_2_8", "app/a.py"),
    # Measured on one run: a builder wrote the product, ran out of calls twice, and was started over each time:
    # about 30 minutes. The test round after it measures what was written, as for a fix.
    ("specialist_ui_ux_2", "app/src/App.tsx"),
])
def test_a_stage_that_wrote_files_is_recorded_from_them(stage, path):
    recorded = _a_fix_recorded_from_its_writes(stage, _result(("edit_artifact", path)))

    assert isinstance(recorded, SpecialistOutput)
    assert recorded.changed_files == [path]
    assert not BANNED.search(" ".join(recorded.decisions))


def test_a_stage_that_wrote_nothing_or_is_not_a_fix_is_started_over_as_before():
    assert _a_fix_recorded_from_its_writes("defect_fix_2_8", _result()) is None
    assert _a_fix_recorded_from_its_writes("product_manager", _result(("edit_artifact", "app/a.py"))) is None


class _Fixer:
    """A fix stage that edits a file and gives no answer; stopped at its budget or not."""

    def __init__(self, stopped: bool):
        self.stopped, self.calls = stopped, 0

    def invoke(self, request, config=None):  # noqa: ARG002
        from app.agents.settled_answer import BUDGET_STOP_MARKER

        self.calls += 1
        last = AIMessage(content="Still editing.", additional_kwargs={BUDGET_STOP_MARKER: True} if self.stopped else {})
        return {"messages": [*_result(("edit_artifact", "app/a.py"))["messages"], last], "structured_response": None}


def _the_fix_stage_ends(tmp_path, stopped: bool) -> dict:
    from app.graph.workflow import _run_gated_agent

    return _run_gated_agent(
        {"stage": "defect_fix_2_8", "repository": SimpleNamespace(root_path=str(tmp_path))},
        {"configurable": {"thread_id": "outer"}},
        stage_name="defect_fix_2_8", agent=_Fixer(stopped), initial_request={"messages": []},
        output_key="__fix_result__", next_stage="defect_remediation",
    )


def test_the_no_answer_path_uses_it_only_when_the_budget_stopped_the_stage(tmp_path):
    stopped = _the_fix_stage_ends(tmp_path, stopped=True)
    assert stopped["__fix_result__"].changed_files == ["app/a.py"]
    assert stopped["stage"] == "defect_remediation"

    # A fix that merely ended without an answer is reminded and then started
    # over, as before: its writes are not taken as its answer.
    unanswered = _the_fix_stage_ends(tmp_path, stopped=False)
    assert "__fix_result__" not in unanswered


LABEL = "after defect_fix_1_0"


def _settled(tmp_path, description, acceptance, unit=None):
    ci.save(tmp_path, ci.Snapshot(label=LABEL, acceptance=acceptance, acceptance_ran=bool(acceptance), unit=unit or {}, unit_ran=bool(unit)))
    defect = Defect(
        description=description, severity="major", reproduction_steps="r", expected_behavior="e",
        actual_behavior="a", owner="backend", regression_test_required=True,
    )
    cycle = RemediationCycle(sprint_goal="g", defects=[defect])
    state = {"repository": SimpleNamespace(root_path=str(tmp_path)), "specialist_outputs": {}}
    fix = SpecialistOutput(changed_files=["src/notes.ts"])  # names no regression test
    update, _ = _settle_the_fix(state, cycle, 0, "defect_fix_1_0", fix, measured=LABEL)
    return update["remediation"].defects[0]


CRITERION = "[AC-3] Lists a new note - the acceptance suite says this does not work yet."
AC_3 = "tests/ac-3.spec.ts › AC-3 lists a new note"
UNIT = "tests/test_auth.py › test_login"


@pytest.mark.parametrize("description, acceptance, unit", [
    (CRITERION, {AC_3: "passed"}, None),
    # Measured live: a fix for 'The unit tests fail' was left open for naming no regression test.
    (UNIT_TESTS_FAIL + " The runner's output ends:\n7 errors", {}, {UNIT: "passed"}),
], ids=["criterion", "unit run"])
def test_what_was_measured_green_is_fixed_though_the_fixer_named_no_test(tmp_path, description, acceptance, unit):
    assert _settled(tmp_path, description, acceptance, unit).status == "fixed"


@pytest.mark.parametrize("description, acceptance, unit", [
    (CRITERION, {AC_3: "failed"}, None),
    ("The note store loses the last note on save", {}, None),
    (UNIT_TESTS_FAIL + " The runner's output ends:\n7 errors", {}, {UNIT: "failed"}),
], ids=["criterion red", "no criterion and no named test", "unit run still red"])
def test_what_is_still_red_or_needs_a_named_test_stays_open(tmp_path, description, acceptance, unit):
    assert _settled(tmp_path, description, acceptance, unit).status != "fixed"
