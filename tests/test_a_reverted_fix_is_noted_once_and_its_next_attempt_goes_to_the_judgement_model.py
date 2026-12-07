"""A reverted fix is noted once on its defect, and the defect's next attempt goes to the judgement model, once.

Found in a code review of the defect-fix loop: each reverted fix appended the same ~400-character note to its
defect's actual behaviour, and `rewritten_fixes.what_failed` put the defect's own words first and cut the runner's
output from the end. After three reverts the notes were about 4,200 characters and the output was cut at test 23 of
79. The note is now one, counting the reverts and the locked tests they broke, and what the runner printed keeps at
least half of the budget.

Both reverted fixes in one live run came from the local build model, whose fixes are the weak link; the attempt
right after a revert ran on it again. The revert is the proven failure signal: the next attempt goes to the
judgement model, capped at one such escalation per defect because a second revert reaches the generic rung on its
own (Initiative L.4).
"""
from __future__ import annotations

import re
from types import SimpleNamespace

import the_fix_stage

from app.graph import rewritten_fixes, workflow
from app.sprint import Defect, RemediationCycle

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
LOCKED = "acceptance: notes.spec.js › [AC-2] lists the notes"


def _defect(actual: str = "The list is empty after a note is added.", **extra) -> Defect:
    return Defect(description="[AC-1] Add a note", severity="major", reproduction_steps="r", expected_behavior="e",
                  actual_behavior=actual, owner="backend", affected_files=["src/notes.js"], **extra)


def _cycle(*defects: Defect) -> RemediationCycle:
    return RemediationCycle(sprint_goal="Sprint 2", defects=list(defects) or [_defect()])


def _reverted(cycle: RemediationCycle, times: int, broke: list[str], index: int = 0) -> RemediationCycle:
    for _ in range(times):
        cycle = workflow._noted_as_reverted(cycle, [index], broke)
    return cycle


def test_three_reverts_leave_one_note_that_counts_them() -> None:
    once = _reverted(_cycle(), 1, [LOCKED, "unit: notes.test.js › adds"]).defects[0].actual_behavior
    thrice = _reverted(_cycle(), 3, [LOCKED, "unit: notes.test.js › adds"]).defects[0].actual_behavior

    assert thrice.startswith("The list is empty after a note is added.")
    assert thrice.count("A fix was tried and reverted") == 1
    assert thrice.count("If the behaviour this sprint delivers is different") == 1
    assert "Fixes of this defect reverted so far: 3." in thrice
    assert len(thrice) < len(once) + 300
    assert not BANNED.search(thrice)


def test_one_revert_escalates_the_next_attempt_and_a_second_is_left_to_the_generic_rung() -> None:
    """The cap protects cost: two reverts have pushed `failed_fix_tries` to the rung, and the ladder escalates on its
    own. Two reverts against one locked test call for a dispute."""
    once = _reverted(_cycle(), 1, [LOCKED])
    twice = _reverted(_cycle(), 2, [LOCKED])

    assert workflow._a_revert_escalates_this_fix(_cycle(), 0) is False
    assert workflow._a_revert_escalates_this_fix(once, 0) is True
    assert workflow._a_revert_escalates_this_fix(twice, 0) is False
    assert workflow._a_locked_test_two_fixes_broke(once) == ""
    assert workflow._a_locked_test_two_fixes_broke(twice) == LOCKED


def test_only_the_reverted_defect_escalates() -> None:
    cycle = _reverted(_cycle(_defect(), _defect()), 1, [LOCKED], index=1)

    assert workflow._a_revert_escalates_this_fix(cycle, 0) is False
    assert workflow._a_revert_escalates_this_fix(cycle, 1) is True


def test_a_batch_revert_escalates_and_then_a_revert_alone_counts_two() -> None:
    batch = workflow._noted_as_reverted(_cycle(), [0], [LOCKED], in_a_batch=True)
    assert workflow._a_revert_escalates_this_fix(batch, 0) is True

    cycle = workflow._noted_as_reverted(batch, [0], ["acceptance: notes.spec.js › [AC-3] deletes"])
    said = cycle.defects[0].actual_behavior

    assert "A batch of fixes including this one" not in said
    assert "Fixes of this defect reverted so far: 2." in said
    assert workflow._a_locked_test_two_fixes_broke(cycle) == ""


def test_what_came_after_the_note_is_kept_when_the_note_is_replaced() -> None:
    cycle = _reverted(_cycle(), 1, [LOCKED])
    later = cycle.defects[0].actual_behavior + "\nThe harness loaded it: `sqlite3` loads in this project."
    cycle = _reverted(_cycle(_defect(later)), 1, [LOCKED])
    said = cycle.defects[0].actual_behavior

    assert "The harness loaded it" in said and said.count("A fix was tried and reverted") == 1


def test_both_fix_stages_send_the_fix_after_one_revert_to_the_judgement_model(monkeypatch, tmp_path) -> None:
    """The single fixer and the batched one; one failed try is below the generic rung, so without a revert the
    build model fixes it."""
    from app.models.roles import escalate_after

    assert 1 < escalate_after()
    plain = the_fix_stage.a_defect("AC-4 Delete: removes every record", fix_attempts=1)
    reverted = _reverted(_cycle(plain), 1, [LOCKED]).defects[0]
    for node in ("defect_remediation", "defect_fix_worker"):
        for defect, model in ((plain, "build"), (reverted, "judge")):
            build, _ = the_fix_stage.two_models(monkeypatch)
            state = the_fix_stage.a_state(tmp_path, defect, __fix_index=0)
            _, seen = the_fix_stage.run(tmp_path, state, node=node, model=build)
            assert [chosen.name for chosen in seen.agent_models] == [model], node


def test_the_runner_s_output_keeps_half_of_the_budget_after_a_long_defect(tmp_path) -> None:
    budget = rewritten_fixes.MOST_FAILURE_CHARACTERS
    defect = SimpleNamespace(description="d", actual_behavior="The page is blank. " * 400, reproduction_steps="")
    printed = "\n".join(f"not ok {n} - case {n} fails" for n in range(1, 80))

    failure = rewritten_fixes.what_failed(defect, tmp_path, {"command": "npm test", "stdout": printed})

    assert len(failure) <= budget
    assert failure.startswith("The page is blank.")
    assert rewritten_fixes.THE_LAST_FAILING_COMMAND in failure
    assert "not ok 79 - case 79 fails" in failure


def test_a_short_failure_is_handed_over_as_it_was(tmp_path) -> None:
    defect = SimpleNamespace(description="d", actual_behavior="It fails.", reproduction_steps="Open it.")

    failure = rewritten_fixes.what_failed(defect, tmp_path, {"command": "npm test", "stdout": "1 failing"})

    assert failure == f"It fails.\n\nOpen it.\n\n{rewritten_fixes.THE_LAST_FAILING_COMMAND}\nnpm test\n1 failing"
