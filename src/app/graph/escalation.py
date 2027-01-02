"""What happens when work cannot converge: the last rung of the ladder.

    fix -> fix again -> re-plan the sprint -> re-plan it on the judgement model
        -> escalation: a decision, recorded

Every earlier rung tries again. This one decides. In approval mode the person
reviewing the run is asked, with the problem and the options in front of them;
in auto mode the harness decides the way a software company would - it ships
what works and records, with reasons, what it could not make work - as long as
what works is most of the product. A run that cannot make most of its criteria
pass is stopped rather than shipped.

Two kinds of stuck point reach it. A sprint that cannot be finished (the
default kind). And a design the architecture review is still not satisfied
with after its revisions (`kind: "design"`): the acceptance suite, written
from the brief, is what decides whether the product works, so open design
points are recorded as known risks and building goes on - or, when the person
asked to be asked, they decide.

Before this, every one of these points ended the run, whatever was left
undone and however much already worked.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from langchain_core.runnables import RunnableConfig

from app.acceptance import suite
from app.graph import foundation

logger = logging.getLogger(__name__)

#: Review point: a sprint that cannot be finished.
ESCALATION_REVIEW = "escalation"

#: How many escalations one sprint may have before the run stops: one decision per
#: stuck sprint is the expectation, and a sprint that keeps getting stuck is not
#: converging on anything. A design escalation the person sent back is not one
#: of them (TG.3), nor is a suite held for a person (`app.graph.suite_gate`):
#: a person asking for changes is the run converging on what they want.
#: Counted for each sprint, and for the design apart, not for the run (LF.2400): measured on a medium run, sprint 1
#: and sprint 2 each ended at one escalation, the release sent the run back once for its own unit tests, and the
#: fourth escalation stopped a run whose product passed 89 of its 92 locked tests and every hidden test.
MAX_ESCALATIONS = 3


def _the_cap_s_key(state: Any) -> str:
    """What an escalation is counted under: the design's, or the current sprint's number."""
    return DESIGN if _kind(state) == DESIGN else str(int(state.get("current_sprint_index") or 0) + 1)


def counted_here(state: Any) -> int:
    """The escalations already counted where this one is: in the design, or in the current sprint."""
    return int((state.get("escalations_by_sprint") or {}).get(_the_cap_s_key(state)) or 0)


def _root(state: Any) -> str:
    return state["repository"].root_path


def asks_a_person(state: Any) -> bool:
    """Only when this review point was asked for. A sprint review alone is not
    one: that gate's question is "accept this sprint?", and a stuck sprint must
    not be accepted in one click without the problem in front of the reviewer."""
    from app.graph.workflow import _review_enabled

    return _review_enabled(state, ESCALATION_REVIEW)


def _where_next(state: Any) -> str:
    sprints = list(getattr(state.get("sprint_plan"), "sprints", None) or [])
    index = int(state.get("current_sprint_index") or 0)
    return "sprint_advance" if index < len(sprints) - 1 else "release"


def _failing(state: Any) -> list[dict[str, Any]]:
    from app.graph.acceptance_nodes import _failing_due

    failing, _ = _failing_due(state)
    return failing


def _brief_of(state: Any) -> str:
    return str(getattr(state.get("document"), "text", "") or "")


def the_brief_on(state: Any, texts: list[str]) -> list[str]:
    """Page lines saying, for each added behaviour `texts` ask for, whether the brief asks for it (LF.2113); [] when
    they name none. Measured on a medium run: a gate's finding asked for a test of a rate limit, the person answered
    "implement rate limiting as requested in the brief", and the brief had asked for none - the page never said so."""
    from app.agents.held_to_the_brief import what_the_brief_says

    said = what_the_brief_says(list(texts or []), _brief_of(state))
    if not said:
        return []
    return ["## Does the brief ask for it?", "",
            "What is open names behaviour a specialist's advice or a review may have added. What the brief itself "
            "says of each:", "",
            *(f"- {line}" for line in said), ""]


def _page(state: Any, error: str, failing: list[dict[str, Any]]) -> str:
    lines = [
        "# The sprint could not be finished",
        "",
        "The team tried to fix it, then re-planned the sprint, and it still does not pass.",
        "",
        "## What is wrong",
        "",
        error.strip() or "(no detail recorded)",
        "",
    ]
    if failing:
        lines += ["## Acceptance criteria still failing", ""]
        lines += [f"- {e.get('id')}: {e.get('text')}" for e in failing]
        lines.append("")
    needed = foundation.what_later_work_needs(state, failing) if _where_next(state) == "sprint_advance" else []
    if needed:
        lines += ["## Later sprints build on this", "",
                  "Deferring it would start the next sprint on work that fails:", ""]
        lines += [f"- {reason}" for reason in needed]
        lines.append("")
    lines += the_brief_on(state, [str(e.get("text") or "") for e in failing] + [error])
    lines += [
        "## Your options",
        "",
        "- **Approve**: defer what still fails - recorded with this reason - and carry on with "
        "the rest of the product.",
        "- **Request changes**: say what to do differently; the sprint is planned again with "
        "your guidance.",
        "",
    ]
    return "\n".join(lines)


#: The kind of a stuck design, in `state["escalation"]["kind"]`.
DESIGN = "design"


def _kind(state: Any) -> str:
    return str((state.get("escalation") or {}).get("kind") or "sprint")


def _design_findings(state: Any) -> list[str]:
    return [str(f) for f in (state.get("escalation") or {}).get("findings") or [] if str(f).strip()]


def _design_page(error: str, findings: list[str], *, held: bool = False, brief_on: list[str] = ()) -> str:
    lines = [
        "# The specification review did not converge",
        "",
        error.strip() or "The architecture reviewer still asks for changes.",
        "",
    ]
    if held:
        lines += ["This run delivers thoroughly: no development starts while a finding of a gating severity "
                  "(blocking, major, critical or high) is open, so the run waits for your decision. A gate's "
                  "timeout does not decide it.", ""]
    if findings:
        lines += ["## What the reviewer still asks for", ""]
        lines += [f"- {finding}" for finding in findings]
        lines.append("")
    lines += list(brief_on)
    lines += [
        "## Your options",
        "",
        "- **Approve**: build from the latest specification; these points are recorded as "
        "known risks. The acceptance suite, written from the brief, still decides whether "
        "the product works.",
        "- **Request changes**: say what to do; the architect revises the specification with "
        "your guidance and it is reviewed again.",
        "",
    ]
    return "\n".join(lines)


def _after_the_specification(state: Any) -> str:
    """Where an accepted specification goes next: the person's own review of it, if asked for."""
    from app.graph.workflow import SPECIFICATION_REVIEW, _review_enabled

    return "user_review_specification" if _review_enabled(state, SPECIFICATION_REVIEW) else "scaffold"


def _build_from_the_latest_specification(
    state: Any, update: dict[str, Any], error: str, *, decided_by: str, next_stage: str, model: Any = None
) -> dict[str, Any]:
    from app.agents import specification_rulings
    from app.decisions import record_decision
    from app.graph.workflow import _handing_on

    findings = _design_findings(state)
    if decided_by == "user":
        from app.graph import design_gate

        design_gate.approved_by_the_person(state, update)
    record_decision(
        state, update, point="technical_specification",
        question="The architecture review still asks for changes: how does the run go on?",
        options=["build from the latest specification, recording the open points as known risks",
                 "revise the specification again"],
        decision="build from the latest specification, recording the open points as known risks",
        rationale=(
            f"{error.strip()} The acceptance suite, written from the brief, decides whether the "
            "product works; the open design points are risks for the code review and the release "
            "to weigh, not a reason to stop."
            + ("" if not findings else " Open: " + "; ".join(findings))
        )[:1500],
        decided_by=decided_by,
    )
    # A contradiction settled now is no longer open; the other findings stay the risks they were.
    settled = {r["finding"]: r["decision"] for r in specification_rulings.settle(state, update, model, findings)}
    # A declaration the setup keeps is not the model's to weigh: its rulings are recorded as they are.
    from app.graph.workflow import _as_text, kept_signatures_called_otherwise

    specification_rulings.the_setup_s_declarations_stand(
        state, update, kept_signatures_called_otherwise(state, _as_text(state.get("technical_specification"))))
    known = [
        *(state.get("known_issues") or []),
        *((f"Design review left open: {f}" if n not in settled else f"Design review finding settled by {settled[n]}: {f}")[:600]
          for n, f in enumerate(findings, start=1)),
    ]
    # Built from the latest specification: the file every later reader sees is written again from it (LF.2114).
    from app.graph.nodes.specification import the_approved_specification_written

    the_approved_specification_written(state, update)
    return _handing_on(**update, stage=next_stage, escalation=None, known_issues=known)


def escalation(state: Any, config: RunnableConfig, ctx: Any) -> dict[str, Any]:
    """Decide how stuck work goes on, or ask the person who decides."""
    from app.decisions import record_decision
    from app.graph.workflow import _a_model_to_revise_with
    from app.graph.workflow import _handing_on, _record_document

    error = str((state.get("escalation") or {}).get("error") or "")
    if _kind(state) == SUITE:
        return _the_suite_waits_for_a_person(state, error)
    count = int(state.get("escalation_count") or 0) + 1
    here = counted_here(state) + 1
    root = _root(state)
    update: dict[str, Any] = {"escalation_count": count, "escalations_by_sprint": {
        **(state.get("escalations_by_sprint") or {}), _the_cap_s_key(state): here}}

    if here <= MAX_ESCALATIONS and _kind(state) == DESIGN:
        update["design_escalation_count"] = int(state.get("design_escalation_count") or 0) + 1
        from app.graph import design_gate

        # A finding the specification itself now answers is resolved before the run waits on it (LF.1504).
        held = design_gate.holds_after_checking(state, update)
        if held and not asks_a_person(state):
            # Thorough delivery never builds by itself with a gating design finding open (`app.graph.design_gate`).
            record_decision(
                state, update, point="escalation",
                question="The architecture review still has gating findings open: how does the run go on?",
                options=[design_gate.WAITS, "build from the latest specification, recording them as known risks"],
                decision=design_gate.WAITS,
                rationale=design_gate.why_it_waits(state, int(state.get("architecture_revision_count") or 0)),
            )
        if held or asks_a_person(state):
            _record_document(state, "docs/reviews/escalation.md",
                             _design_page(error, _design_findings(state), held=held,
                                          brief_on=the_brief_on(state, _design_findings(state))))
            return _handing_on(**update, stage="user_review_escalation")
        return _build_from_the_latest_specification(
            state, update, error, decided_by="auto", next_stage=_after_the_specification(state),
            model=_a_model_to_revise_with(getattr(ctx, "judgement_model", None)),
        )

    if here > MAX_ESCALATIONS:
        where = "the design" if _the_cap_s_key(state) == DESIGN else f"sprint {_the_cap_s_key(state)}"
        record_decision(
            state, update, point="escalation",
            question="The run is stuck again: how does it go on?",
            options=["stop the run"], decision="stop the run",
            rationale=f"{here - 1} escalations already in {where}; the run is not converging.",
        )
        return _handing_on(**update, stage="failed", error=error)

    failing = _failing(state)

    if asks_a_person(state):
        _record_document(state, "docs/reviews/escalation.md", _page(state, error, failing))
        return _handing_on(**update, stage="user_review_escalation")

    criteria = suite.criteria(root)
    if not criteria:
        record_decision(
            state, update, point="escalation",
            question="The sprint could not be finished: how does the run go on?",
            options=["stop the run"], decision="stop the run",
            rationale="There is no acceptance suite to say what works, so nothing can be shipped with confidence.",
        )
        return _handing_on(**update, stage="failed", error=error)

    deferred = suite.deferred(root)
    # A criterion an earlier sprint accepted is lost only when a test that sprint passed fails now, not when a later
    # sprint's test carrying its tag does (LF.2399, `accepted_sprints`).
    from app.graph import accepted_sprints

    lost = [e for e in failing if e.get("id") not in deferred]
    still_held = set(accepted_sprints.still_held_from_an_earlier_sprint(state, lost))
    after = len(deferred) + len([e for e in lost if e.get("id") not in still_held])
    from app.graph import undelivered

    # By tests as well as criteria: one failing test of a criterion that holds thirty is not that criterion lost (M2.26).
    if undelivered.more_than_half(len(deferred), [e for e in lost if e.get("id") not in still_held], len(criteria)):
        record_decision(
            state, update, point="escalation",
            question="The sprint could not be finished: how does the run go on?",
            options=["defer the failing criteria and continue", "stop the run"],
            decision="stop the run",
            rationale=(
                f"Deferring {', '.join(str(e.get('id')) for e in failing)} would leave {after} of "
                f"{len(criteria)} criteria undelivered - more than half the product."
                + (f" Not counted: {', '.join(sorted(still_held))}, accepted in an earlier sprint, whose tests of "
                   "then still pass." if still_held else "")
            ),
        )
        return _handing_on(**update, stage="failed", error=error)

    if _where_next(state) == "sprint_advance":
        needed = foundation.what_later_work_needs(state, failing)
        if needed:
            return _the_foundation_first(state, update, failing, error, needed)

    # A part of a brief built in parts defers no criterion the interface it hands to the next part names, last sprint
    # included: the next part is built on that interface (`graph.chained_parts`, behind
    # `MEDIUM_BRIEF_AS_CHAINED_PARTS`). Planned again once, then stopped, its partial delivery said. Any other failing
    # criterion is deferred as in any run, a stated cut of the part (LF.2448).
    from app.graph import chained_parts

    bound = chained_parts.must_not_defer(
        state, [str(e.get("id", "")) for e in failing if str(e.get("id", "")).startswith("AC-")])
    if bound and not chained_parts.may_go_on(state):
        return _the_foundation_first(state, update, failing, error,
                                     [f"{chained_parts.NO_DEFERRAL_SAID} ({', '.join(bound)})"])

    return _defer_and_continue(state, update, failing, error, decided_by="auto", ctx=ctx)


#: The kind of an acceptance suite held for a person (`app.graph.suite_gate`), in `state["escalation"]["kind"]`.
from app.graph.suite_gate import SUITE  # noqa: E402 - beside the other kind


def _the_suite_waits_for_a_person(state: Any, error: str) -> dict[str, Any]:
    """Thorough delivery locks no suite with a gating finding open: the run waits for a person, whoever it asked.

    Not counted toward `MAX_ESCALATIONS`: only a person answers it, so it cannot keep a run stuck on its own.
    """
    from app.decisions import record_decision
    from app.graph import suite_gate
    from app.graph.workflow import _handing_on, _record_document

    update: dict[str, Any] = {}
    findings = suite_gate.the_open_findings_text(state)
    # Whether the brief asks for what the findings want tested, in the person's own words to answer from (LF.2113).
    from app.agents.held_to_the_brief import what_the_brief_says

    said = what_the_brief_says(findings, _brief_of(state))
    rationale = error or suite_gate.why_it_waits(state, int(state.get("acceptance_round") or 1))
    record_decision(
        state, update, point="escalation",
        question="The acceptance suite still has findings of a gating severity open: how does the run go on?",
        options=[suite_gate.WAITS, "lock the suite with them recorded as open"],
        decision=suite_gate.WAITS,
        rationale=rationale + (" Does the brief ask for it? " + "; ".join(said) if said else ""),
    )
    page = suite_gate.page(error, findings)
    brief_on = the_brief_on(state, findings)
    if brief_on:
        at = page.find("## Your options")
        page = page[:at] + "\n".join(brief_on) + "\n" + page[at:] if at >= 0 else page + "\n" + "\n".join(brief_on)
    _record_document(state, "docs/reviews/escalation.md", page)
    return _handing_on(**update, stage="user_review_escalation")


def _the_foundation_first(
    state: Any, update: dict[str, Any], failing: list[dict[str, Any]], error: str, needed: list[str]
) -> dict[str, Any]:
    """Plan the stuck sprint again with what later sprints need of it named, or stop the run there (LF.1264).

    Never the next sprint on it: measured on one run, a sign-up and sign-in sprint was deferred past at 5 of its 18
    tests, and the next sprint, every test of which signs up first, ran fifteen hours without one more test passing.
    """
    from app.decisions import record_decision
    from app.graph.workflow import MAX_MILESTONE_REVISIONS, _handing_on

    index = int(state.get("current_sprint_index") or 0)
    sprints = list(getattr(state.get("sprint_plan"), "sprints", None) or [])
    goal = str(getattr(sprints[index], "goal", "") or "") if index < len(sprints) else ""
    deferring = [str(e.get("id")) for e in failing if str(e.get("id", "")).startswith("AC-")]
    replans = int(state.get("sprint_replan_count") or 0)
    replanned = [int(n) for n in state.get("foundation_replanned_sprints") or []]
    options = ["defer what fails and continue", f"plan sprint {index + 1} again", "stop the run"]
    question = "The sprint could not be finished, and later sprints build on it: how does the run go on?"
    evidence = "; ".join(needed)
    if replans < MAX_MILESTONE_REVISIONS and index not in replanned:
        record_decision(
            state, update, point="escalation", question=question, options=options,
            decision=f"plan sprint {index + 1} again for its foundation",
            rationale=(f"Deferring {', '.join(deferring)} would build the next sprint on work that fails: {evidence}. "
                       f"{replans} of {MAX_MILESTONE_REVISIONS} re-plans used. {error.strip()}")[:1500],
            affects=deferring,
        )
        return _handing_on(
            **update,
            stage="technical_lead",
            escalation=None,
            revision_comments=[foundation.replan_guidance(index + 1, goal, deferring, needed)
                               + foundation.the_last_measurement(state, deferring)],
            specialist_outputs={},
            remediation=None,
            test_round=0,
            defect_cursor=0,
            milestone_revision_count=0,
            sprint_replan_count=replans + 1,
            foundation_replanned_sprints=sorted({*replanned, index}),
            foundation_replanned_at=datetime.now(timezone.utc).isoformat(),
        )
    why = (f"Not deliverable: sprint {index + 1} ({goal.strip() or 'the current sprint'}) is the foundation later "
           f"sprints build on, and {', '.join(deferring)} still fail after it was planned again: {evidence}.")
    record_decision(
        state, update, point="escalation", question=question, options=options, decision="stop the run",
        rationale=f"{why} {error.strip()}"[:1500], affects=deferring,
    )
    return _handing_on(**update, stage="failed", error=f"{why}\n\n{error}".strip())


def _defer_and_continue(
    state: Any, update: dict[str, Any], failing: list[dict[str, Any]], error: str, *, decided_by: str,
    ctx: Any = None,
) -> dict[str, Any]:
    from app.decisions import record_decision
    from app.graph.workflow import _handing_on

    root = _root(state)
    reason = (error.strip().splitlines() or ["could not be made to pass"])[0][:200]
    to_defer = {
        str(e.get("id")): f"could not be made to pass after fixes and re-planning ({reason})"
        for e in failing if str(e.get("id", "")).startswith("AC-")
    }
    if to_defer:
        suite.defer(root, to_defer)
    # The code review still reads the sprint, once, and its major findings get one fix pass and reach the release
    # (PQ.4): ahead of the measurement below, so a kept fix is in the baseline the next sprint is measured against.
    # A local run's context names no model at all (LF.1644): the review is asked of the deployment's own model, as
    # every stage builds it, never skipped on None - three runs of one day released "No review read the product's code".
    from app.graph import review_after_escalation
    from app.graph.context import a_model_to_call

    reviewed = review_after_escalation.review_and_fix(state, a_model_to_call(ctx),
                                                      _the_fixer_s_model(state, ctx))
    # The run goes on from here, so this is the state the next sprint is
    # measured against and the one this sprint's record counts. Without it the
    # record reported the last accepted sprint's counts - one run's sprint 4
    # read "96 tests, 85 passed" when CI had just measured 110 of 115.
    from app.graph import engineering

    open_unit_tests = engineering.accepted_state(root)
    _record_the_sprint_accepted(state, root, error)
    record_decision(
        state, update, point="escalation",
        question="The sprint could not be finished: how does the run go on?",
        options=["defer what fails and continue", "stop the run"],
        decision=(
            f"defer {', '.join(sorted(to_defer))} and continue" if to_defer
            else "accept the sprint with its open problems recorded as known issues"
        ),
        rationale=error,
        decided_by=decided_by,
        affects=sorted(to_defer),
    )
    known = [*(state.get("known_issues") or []), *([error[:600]] if error and not to_defer else [])]
    accepted_attempt = _the_failed_attempt_accepted(state, update)
    known += review_after_escalation.recorded(state, update, reviewed)
    return _handing_on(
        **{**update, **accepted_attempt},
        stage=_where_next(state),
        escalation=None,
        known_issues=known,
        # What the release may ship failing. Only a sprint accepted as it stands accepted them: deferring a criterion
        # decides about that criterion, and a design finding in `known_issues` says nothing about any test.
        unit_failures_accepted_at_an_escalation=sorted({
            *(state.get("unit_failures_accepted_at_an_escalation") or []),
            *([] if to_defer else open_unit_tests or []),
        }),
    )


def _record_the_sprint_accepted(state: Any, root: str, error: str) -> None:
    """The sprint goes on as it stands, so its end is recorded as an accepted sprint's is (`commit_milestone`: a commit
    and its `sprint-<n>` tag). Measured on the live app: runs whose every sprint was accepted at an escalation released
    with no `sprint-<n>` tag at all, so the preview of the accepted sprint answered "No sprint has been accepted yet",
    and "what changed since the last accepted sprint" compared against the scaffold. Never fails the run."""
    try:
        from app.tools.version_control import commit_milestone

        index = int(state.get("current_sprint_index") or 0)
        sprints = list(getattr(state.get("sprint_plan"), "sprints", None) or [])
        goal = str(getattr(sprints[index], "goal", "") or "") if index < len(sprints) else ""
        reason = (error.strip().splitlines() or [""])[0][:300]
        commit_milestone(root, sprint=index + 1, goal=goal or "accepted at an escalation",
                         summary=f"Accepted at an escalation, as it stands: {reason}".strip().rstrip(":"))
    except Exception:  # noqa: BLE001 - history is a convenience, not the run
        logger.warning("Could not record the sprint accepted at an escalation", exc_info=True)


def _the_fixer_s_model(state: Any, ctx: Any) -> Any:
    """The model the review's one fix pass rewrites with: the build model a fix stage runs on, else a model a helper
    can call (the deployment's default when the run names none, LF.1644); None only when no model can be had."""
    from app.graph.context import a_model_to_call
    from app.graph.review_after_escalation import FIX_STAGE

    try:
        chosen = ctx.the_build_model(state, FIX_STAGE, reasons=True) if ctx is not None else None
    except Exception:  # noqa: BLE001 - a model a helper can call instead
        chosen = None
    try:
        return a_model_to_call(ctx, chosen)
    except Exception:  # noqa: BLE001 - no fix pass; the review's findings are still named at release
        return None


def _the_failed_attempt_accepted(state: Any, update: dict[str, Any]) -> dict[str, Any]:
    """The `sprint_attempts` update marking this sprint's last failed attempt as the one accepted here.

    The sprint goes on as it stands, so its record closes that attempt rather
    than adding one. Measured on one run: an escalation accepted a sprint's
    fifth attempt, and its record read "Attempts: 6", the sixth "Completed"
    with the fifth's rounds and defects, for an attempt that never ran.
    """
    index = state.get("current_sprint_index", 0)
    attempts = [dict(entry) for entry in (update.get("sprint_attempts") or state.get("sprint_attempts") or [])]
    mine = [at for at, entry in enumerate(attempts) if entry.get("sprint_index") == index]
    if not mine or attempts[mine[-1]].get("status") == "Completed":
        return {}
    decided = [record for record in update.get("decisions") or [] if isinstance(record, dict)]
    attempts[mine[-1]]["accepted_at_escalation"] = str((decided[-1] if decided else {}).get("decision") or "accepted")
    return {"sprint_attempts": attempts}


def _approved_by_the_gate_s_timeout(state: Any) -> bool:
    """Whether the escalation gate's last answer was its timeout's, not a person's."""
    answers = [record for record in state.get("decisions") or []
               if isinstance(record, dict) and record.get("point") == ESCALATION_REVIEW]
    return bool(answers) and answers[-1].get("decided_by") == "timeout"


def _waits_again_for_a_person(state: Any) -> dict[str, Any]:
    """The escalation gate opened again: its timeout approved gating findings, which only a person may."""
    from app.decisions import record_decision
    from app.graph import design_gate, suite_gate
    from app.graph.workflow import _handing_on

    update: dict[str, Any] = {}
    if _kind(state) == SUITE:
        record_decision(
            state, update, point="escalation",
            question="The escalation gate's timeout approved locking the suite with gating findings open: is it locked?",
            options=[suite_gate.WAITS, "lock the suite as it stands"],
            decision=suite_gate.WAITS,
            rationale="A timeout is nobody's decision, and thorough delivery locks a suite with a gating finding open "
                      "only when a person approves it. Open: " + "; ".join(suite_gate.the_open_findings_text(state)),
        )
    else:
        record_decision(
            state, update, point="escalation",
            question="The escalation gate's timeout approved building with gating design findings open: does the run build?",
            options=[design_gate.WAITS, "build from the latest specification"],
            decision=design_gate.WAITS,
            rationale="A timeout is nobody's decision, and thorough delivery builds with a gating design finding open "
                      "only when a person approves it. Open: " + "; ".join(design_gate.the_open_findings_text(state)),
        )
    reviews = {point: review for point, review in (state.get("reviews") or {}).items() if point != ESCALATION_REVIEW}
    return _handing_on(**update, stage="user_review_escalation", reviews=reviews)


def accept(state: Any, config: RunnableConfig, ctx: Any) -> dict[str, Any]:
    """The person approved going on: defer what fails, or build from the design, and continue."""
    error = str((state.get("escalation") or {}).get("error") or "")
    if _kind(state) == SUITE:
        from app.graph import suite_gate
        from app.graph.workflow import _handing_on

        if _approved_by_the_gate_s_timeout(state) and suite_gate.holds(state):
            return _waits_again_for_a_person(state)
        # Back to the review, which locks the suite as it stands with each finding recorded as the person's.
        update: dict[str, Any] = {}
        suite_gate.approved_by_the_person(state, update)
        return _handing_on(**update, stage="acceptance_review", escalation=None)
    if _kind(state) == DESIGN and _approved_by_the_gate_s_timeout(state):
        from app.graph import design_gate

        if design_gate.holds(state):
            return _waits_again_for_a_person(state)
    if _kind(state) == DESIGN:
        # They have just read the specification's open points; asking them to
        # review the same specification again would be the same question twice.
        # No ruling here: the person chose with the open points in front of them, and none was shown to them.
        return _build_from_the_latest_specification(state, {}, error, decided_by="user", next_stage="scaffold")
    return _defer_and_continue(state, {}, _failing(state), error, decided_by="user", ctx=ctx)


def retry(state: Any, config: RunnableConfig, ctx: Any) -> dict[str, Any]:
    """The person asked for another way: revise the design, or plan the sprint again, with their guidance."""
    from app.graph.workflow import _handing_on

    guidance = [c for c in state.get("revision_comments") or [] if str(c).strip()]
    if _kind(state) == SUITE:
        # The suite's writers revise it with the open findings and the guidance; its next review reads them again.
        from app.graph import suite_gate

        return _handing_on(
            stage="acceptance_author",
            escalation=None,
            acceptance_feedback=[finding.get("text") for finding in suite_gate.open_findings(state)],
            revision_comments=guidance,
        )
    if _kind(state) == DESIGN:
        # A fresh round of reviews: the architect revises with the guidance
        # (its request carries `revision_comments`), and a review that still
        # does not converge comes back here. The escalation the person sent
        # back is not counted toward MAX_ESCALATIONS (TG.3): counted, a
        # thorough run whose person kept asking for changes would stop as
        # failed on its fourth escalation, for the person's own answers.
        from app.agents import specification_rulings

        specification_rulings.forget(_root(state))
        return _handing_on(
            stage="principal_architect",
            escalation=None,
            revision_comments=guidance,
            architecture_revision_count=0,
            escalation_count=max(int(state.get("escalation_count") or 0) - 1, 0),
            design_escalation_count=max(int(state.get("design_escalation_count") or 0) - 1, 0),
            escalations_by_sprint={**(state.get("escalations_by_sprint") or {}),
                                   DESIGN: max(counted_here(state) - 1, 0)},
        )
    return _handing_on(
        stage="technical_lead",
        escalation=None,
        # The milestone plan stays, so the lead revises it with the guidance
        # rather than planning from nothing without it.
        revision_comments=guidance,
        specialist_outputs={},
        remediation=None,
        test_round=0,
        defect_cursor=0,
        milestone_revision_count=0,
        sprint_replan_count=0,
    )
