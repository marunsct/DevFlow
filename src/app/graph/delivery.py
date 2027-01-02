"""Shipping: the evidence a review is shown, the release gate, and change requests.

    milestone accepted -> [sprint review, with evidence] -> next sprint ... -> release
    release -> [release review] -> complete
    a review's requested change -> change_request -> QA proves it -> the sprint again

A person reviewing a sprint is shown what a software company would show them:
which criteria now pass, what changed, screenshots of the product doing it, the
decisions taken and what is still open. A change they ask for becomes a change
request with its own acceptance test, so it is followed to closure rather than
read once and forgotten.
"""

from __future__ import annotations

import re

from app.observability.degraded import degraded
from app.tools.version_control import git_safely  # noqa: E402

import logging
import subprocess
from pathlib import Path
from typing import Any

from langchain_core.runnables import RunnableConfig

from app.acceptance import suite
from app import completion_verdict
from app.graph import release_with_failing_unit_tests
from app.stacks import contract

logger = logging.getLogger(__name__)

#: Review point: the finished product, before the run completes.
RELEASE_REVIEW = "release"

#: How many times the release gate sends the last sprint back before it
#: escalates. The last sprint's own gate already required every criterion, so a
#: failure here is a regression or a change request added since.
MAX_RELEASE_ATTEMPTS = 2

MOST_SCREENSHOTS = 24
MOST_DIFF_LINES = 40


def _root(state: Any) -> str:
    return state["repository"].root_path


# --- evidence ----------------------------------------------------------------

def screenshots(root: str | Path) -> list[str]:
    """Workspace-relative paths of the screenshots the last acceptance run kept."""
    found = contract.the_pack(root)
    if found is None:
        return []
    pack, record = found
    if not pack.evidence_dir:
        return []
    base = Path(root) / str(record.get("project") or "") / pack.evidence_dir
    if not base.is_dir():
        return []
    shots = sorted(path for path in base.rglob("*.png") if path.is_file())
    return [path.relative_to(Path(root)).as_posix() for path in shots[:MOST_SCREENSHOTS]]


def _what_changed(root: str, since: str | None) -> str:
    if not since:
        return ""
    try:
        result = subprocess.run(
            [*git_safely(), "diff", "--stat", since, "HEAD", "--", ".", ":(exclude)docs"],
            cwd=root, capture_output=True, text=True, errors="replace", timeout=30, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    lines = result.stdout.strip().splitlines()
    if len(lines) > MOST_DIFF_LINES:
        lines = [*lines[: MOST_DIFF_LINES - 1], f"... and {len(lines) - MOST_DIFF_LINES + 1} more lines", lines[-1]]
    return "\n".join(lines)


def _previous_sprint_tag(root: str, sprint_number: int) -> str | None:
    """The tag the last sprint left, or the first commit."""
    try:
        if sprint_number > 1:
            tag = f"sprint-{sprint_number - 1}"
            check = subprocess.run(
                [*git_safely(), "rev-parse", "--verify", "--quiet", tag],
                cwd=root, capture_output=True, text=True, errors="replace", timeout=10, check=False,
            )
            if check.returncode == 0:
                return tag
        first = subprocess.run(
            [*git_safely(), "rev-list", "--max-parents=0", "HEAD"],
            cwd=root, capture_output=True, text=True, errors="replace", timeout=10, check=False,
        )
        return first.stdout.strip().splitlines()[0] if first.stdout.strip() else None
    except (OSError, subprocess.SubprocessError, IndexError):
        return None


def evidence(state: Any, sprint_number: int, goal: str, heading: str = "") -> str:
    """The page a reviewer reads: criteria, changes, screenshots, decisions, open items."""
    root = _root(state)
    saved = suite.last_result(root)
    lines = [f"# {heading or f'Sprint {sprint_number} review'}: {goal}", ""]
    criteria = list((saved.get("criteria") or {}).values()) + list((saved.get("change_requests") or {}).values())
    if criteria:
        lines += ["## Acceptance criteria", "", "| | Criterion | Status |", "|---|---|---|"]
        for entry in criteria:
            lines.append(f"| {entry.get('id')} | {entry.get('text')} | {str(entry.get('status', '')).upper()} |")
        lines += [
            "",
            f"Measured by the harness: `{saved.get('command')}` - {saved.get('passed', 0)} passed, "
            f"{saved.get('failed', 0)} failed.",
            "",
        ]
    # The support tier, where the result is read (Initiative AG): it was stated
    # in the stack decision only.
    try:
        from app.stacks import contract, pack_named, support_tier

        found = contract.the_pack(root)  # a proven custom setup's too (HR2.SS.6)
        lines += [support_tier(found[0] if found else None), ""]
    except Exception:  # noqa: BLE001 - the page stands without it
        pass
    changed = _what_changed(root, _previous_sprint_tag(root, sprint_number))
    if changed:
        lines += ["## What changed", "", "```", changed, "```", ""]
    shots = screenshots(root)
    if shots:
        lines += ["## Screenshots", ""] + [f"- `{path}`" for path in shots] + [""]
    decisions = [d for d in state.get("decisions") or [] if isinstance(d, dict)]
    if decisions:
        lines += ["## Decisions", ""]
        lines += [
            f"- **{d.get('id')}** {d.get('question')} - {d.get('decision')} ({d.get('decided_by')})"
            for d in decisions[-12:]
        ]
        lines.append("")
    open_items = [
        *suite.open_problems_still_true(root, state.get("acceptance_open_problems") or []),
        *(f"{cid}: {text}" for cid, text in suite.change_requests(root).items()
          if (saved.get("change_requests") or {}).get(cid, {}).get("status") != "passed"),
    ]
    deferred = suite.deferred(root)
    if open_items or deferred:
        lines += ["## Open", ""]
        lines += [f"- {item}" for item in open_items]
        lines += [f"- {cid} deferred: {why}" for cid, why in deferred.items()]
        lines.append("")
    gaps, notes = completion_verdict.split(state.get("completion_gaps"))
    cuts = [note for note in notes if completion_verdict.is_a_cut(note)]
    known_defects = [note for note in notes if completion_verdict.is_a_known_defect(note)]
    notes = [note for note in notes if not completion_verdict.is_a_cut(note) and note not in known_defects]
    if gaps:
        # The release page must carry what the release knew it did not prove,
        # beside the counts it measured - a record that says "verified" over a
        # shipped gap is how a 1/10 product came to read as a success.
        # Initiative J.5: every record cites the verdict it actually got.
        lines += [
            "## Completion gaps", "",
            "What means this product may not work - a completed run with these is not deliverable:",
            "",
        ]
        lines += [f"- {gap}" for gap in gaps]
        lines.append("")
    if known_defects:
        # A code review's major finding still open after an escalation's one fix pass (PQ.4), or a release check
        # calibrated as a known defect (LF.2203): delivered with it, named.
        lines += ["## Known defects", "", "Defects known at release, delivered with them named:", ""]
        lines += [f"- {defect}" for defect in known_defects]
        lines.append("")
    if cuts:
        # A criterion shipped with no proof is a stated scope cut (LR.21): named for the reader, apart from the gaps.
        lines += ["## Scope cuts", "", "Criteria this release ships without proof from the locked suite:", ""]
        lines += [f"- {cut}" for cut in cuts]
        lines.append("")
    if notes:
        lines += [
            "## Notes for the reader", "",
            "What this release did not prove or set aside, with nothing measured against the product:",
            "",
        ]
        lines += [f"- {note}" for note in notes]
        lines.append("")
    return "\n".join(lines)


def write_evidence(state: Any, sprint_number: int, goal: str, heading: str = "") -> str:
    """Write the evidence page for this review; returns its workspace path."""
    relative = (
        "docs/reviews/release-evidence.md" if heading else f"docs/reviews/sprint-{sprint_number}-evidence.md"
    )
    try:
        target = Path(_root(state)) / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(evidence(state, sprint_number, goal, heading), encoding="utf-8")
    except Exception:  # noqa: BLE001 - evidence must never stop a review
        logger.warning("Could not write the review evidence", exc_info=True)
    return relative


# --- the release gate --------------------------------------------------------

def _clear_the_run_s_own_data(root: str) -> None:
    """Empty the data folders the run's own starts filled, as at the first clearing (HR2.PR.11). Never raises."""
    from app.stacks import release_audits, run_created
    from app.tools.repository import PROJECT_MARKER

    run_created.remove(root)
    try:
        marker = Path(root) / PROJECT_MARKER
        if marker.is_file():
            release_audits.remove_the_run_s_own_data(root, marker.read_text(encoding="utf-8").strip(),
                                                     marker.stat().st_mtime)
    except OSError:
        logger.debug("Could not clear the product's data after starting it again", exc_info=True)


def _unit_tests_failing(root: str) -> list[str]:
    """The project's unit tests failing now, or [] - never raises."""
    try:
        from app import ci

        # A kept run that wrote no report says nothing of any test: the release measures again (`ci`).
        ci.forget_a_run_without_a_report(root)
        return ci.unit_failures(root)
    except Exception as error:  # noqa: BLE001 - a run that cannot be made holds nothing back
        degraded("release.unit_tests", error)
        return []


def _what_they_say(root: str, failing: list[str]) -> str:
    """What each of these failing unit tests said, from the runner's report; "" when it names none of them."""
    from app import ci
    from app.tools.untrusted_text import defanged

    said = {name: text for name, text in ci.unit_failure_messages_in_the_pack_s_report(root).items() if name in failing}
    return f"\nWhat each says:\n{defanged(ci.each_failing_unit_test(said), 2_400)}" if said else ""


#: How the release's note of unit tests it could not run begins; a note, not a failure (`completion_verdict`).
UNIT_TESTS_NOT_CHECKED = "Not checked: the project's own unit tests could not be run at release"


def _unit_tests_not_checked(root: str) -> list[str]:
    """The note of a release whose unit run could not be taken, just after it was tried; [] when it was."""
    from app import ci
    from app.acceptance import unmeasured

    why = unmeasured.last(root, ci.UNIT_TESTS_MEASURED)
    return [f"{UNIT_TESTS_NOT_CHECKED}: {why[:300]}."] if why else []


def unit_gaps_after_the_replay(root: Any, gaps: list[str], noted_before: list[str],
                               shipped_failing: list[str]) -> list[str]:
    """`gaps` with the notes of the unit tests set aside as they are once the stranger replay ran: it sets aside the
    unit tests its CI run fails on beside a green locked suite (LF.1954), so the notes written before it no longer
    name them all, and a test it set aside no longer ships failing. `gaps` unchanged when it set none aside."""
    from app.graph import unit_test_quarantine

    noted_now = unit_test_quarantine.release_note(root)
    if noted_now == noted_before:
        return gaps
    still = unit_test_quarantine.without_those_set_aside(root, shipped_failing) if shipped_failing else []
    kept = [gap for gap in gaps if gap not in noted_before and release_with_failing_unit_tests.SHIPS_FAILING not in gap]
    return [*kept, *([_the_failing_unit_tests_gap(root, still)] if still else []), *noted_now]


def _the_failing_unit_tests_gap(root: Any, failing: list[str]) -> str:
    """The gap naming the unit tests that ship failing, each with the first line of what it said."""
    from app import ci
    from app.graph.unit_test_quarantine import first_line

    said = ci.unit_failure_messages_in_the_pack_s_report(root)
    return release_with_failing_unit_tests.gap(failing, {name: first_line(said.get(name, "")) for name in failing})


#: What a release that is held back records. The handoff's own, for when no criterion fails: a README or a
#: credential is what stands in the way, and the record said a criterion was failing.
_FIX_THE_CRITERIA = "fix the failing criteria first"
_FIX_THE_HANDOFF = "fix the handoff first"
_FIX_THE_FINDINGS = "fix the open review findings of a gating severity first"
_FIX_THE_REPLAY = "make the README and the product agree where a stranger's replay fails first"
_RELEASE_OPTIONS = ["release", _FIX_THE_CRITERIA, _FIX_THE_HANDOFF, _FIX_THE_FINDINGS, _FIX_THE_REPLAY]


#: Said of an escalated sprint whose tests the release's run of the locked suite passes in full.
PASSES_AT_RELEASE = "every locked test passes at release"
#: Said instead when locked tests of deferred criteria fail, with how many.
ALL_BUT_DEFERRED_PASS = "every locked test of the criteria not deferred passes at release"


def _how_the_suite_passes(last: dict[str, Any]) -> str:
    """What the release may say of a suite it holds green: never that every test passes while one does not.

    Measured: a delivery said "every locked test passes at release" with two of 92 failing, both of a criterion the
    run had deferred, which the release's own judgement leaves out.
    """
    failed = int(last.get("failed") or 0)
    return f"{ALL_BUT_DEFERRED_PASS} ({failed} of a deferred criterion fail{'s' if failed == 1 else ''})" if failed \
        else PASSES_AT_RELEASE


_AN_UNFINISHED_SPRINT = re.compile(
    r"^Sprint '.*' was (?:re-planned \d+ times?|planned once) and still could not be accepted", re.S)


def what_the_deferred_criteria_ship_as(root: str | Path) -> list[str]:
    """The release's line for each criterion deferred during the run, read against the release's measurement.

    A criterion that only says the others hold says nothing. One whose own locked tests pass at release is proven after
    all, and one about how the product starts (`criteria.is_about_how_it_starts`) is proven where the harness's own
    start proved it (`start_output.what_proves_the_start`): notes. The rest ship deferred, unproven by the suite: cuts.
    """
    from app.acceptance import criteria as _criteria
    from app.acceptance import start_output
    from app.acceptance.interface_contract import _its_criterion_passed
    from app.graph import ruled_wrong

    deferred = suite.deferred(root)
    texts = {c.id: c.text for c in suite.criteria(root)}
    lines: list[str] = []
    for cid in sorted(deferred):
        # A criterion that only says the others hold is no cut: nothing could have proven it on its own.
        if _criteria.is_an_aggregate(texts.get(cid, "")):
            continue
        # Deferred during the run, but its own locked tests ran and passed at release: proven after all. Measured: 29
        # runs shipped "deferred, unproven" criteria on a green locked suite, and 28 of them passed every hidden test.
        if _its_criterion_passed(root, cid):
            lines.append(f"{cid} was deferred during the run; its own locked tests pass at release: {deferred[cid][:300]}")
            continue
        # How the product is started - its start script, its port - is what the harness's own start proves at every
        # green suite run: no cut where that start proved it (Fable review 2026-12-10, B4).
        started = start_output.what_proves_the_start(root) if _criteria.is_about_how_it_starts(texts.get(cid, "")) else ""
        if started:
            lines.append(f"{cid} is proven by the harness's own start: {started}. Deferred during the run: "
                         f"{deferred[cid][:300]}")
            continue
        # Its only failing tests were ruled wrong and the rest of its tests pass: a fault of the test, no cut (LF.2585).
        wrong, passing = ruled_wrong.proven_but_for_them(root, cid)
        if wrong:
            lines.append(f"{cid} passes {passing} of its locked tests at release; {len(wrong)} more cannot pass whatever is "
                         f"built, the dispute ruled, and prove{'s' if len(wrong) == 1 else ''} nothing of the product: "
                         + "; ".join(wrong[:3]))
            continue
        lines.append(f"{cid} ships deferred, unproven by the suite: {deferred[cid]}")
    return lines


def release(state: Any, config: RunnableConfig, ctx: Any) -> dict[str, Any]:
    """Every criterion that is not deferred must pass before the run completes."""
    from app.decisions import record_decision
    from app.graph.workflow import (
        APP_RUN_ID_KEY,
        _escalate_to_a_human,
        _handing_on,
        _review_enabled,
        _stop_if_cancelled,
    )

    _stop_if_cancelled(config["configurable"].get(APP_RUN_ID_KEY))
    root = _root(state)
    # A worker that died in the middle of a suite-strength probe left a
    # deliberate break in the product; the suite below must not measure it
    # (Initiative AL).
    from app.acceptance.mutation import restore_an_interrupted_probe

    restore_an_interrupted_probe(root)
    from app.graph import one_pass_when_green

    one_pass_when_green.put_back_a_fix_cut_short(root)
    # The release answers for every criterion, whatever sprint the run left from: every run of the suite from here
    # takes the whole of it, and nothing reads "not yet due" (LF.1265).
    from app.acceptance import sprint_scope

    sprint_scope.record_everything_due(root)
    # Another product's scaffold the setup brought, taken out before anything measures the product as it ships (LF.2151).
    from app.stacks import product_kind, stray_scaffold

    brief = getattr(state.get("document"), "text", "") or ""
    stray_notes = stray_scaffold.take_out(
        root, product_kind(getattr(state.get("stack_selection"), "technology_stack", None), brief), brief)
    update: dict[str, Any] = {}
    failing: list[Any] = []
    summary = "There is no acceptance suite; the milestone reviews were the gate."
    from app.acceptance.unstable import fingerprint
    from app.graph import held_releases

    # Before this release writes any file of its own.
    a_pass_of_nothing = held_releases.changed_nothing(state, fingerprint(root))
    if suite.is_locked(root):
        # A criterion deferred only because no test's name carries its id goes back to QA, before anything measures it.
        from app.graph.acceptance_nodes import naming_back_to_qa

        back_to_qa = naming_back_to_qa(state)
        if back_to_qa is not None:
            return back_to_qa
        # Written a sprint at a time, every criterion has locked tests by now or is named as a gap (LF.1266).
        from app.graph.acceptance_nodes import the_rest_written_before_the_release

        the_rest = the_rest_written_before_the_release(state)
        if the_rest is not None:
            return the_rest
        # One last try at each deferred criterion with a locked test, before the suite decides (deep review F3).
        from app.graph import last_try_on_deferred

        last_try_on_deferred.try_them(root, state)
        result = suite.run(root)
        # A criterion the harness deferred whose every locked test passes in this run is proven: no longer deferred,
        # with a decision saying so, rather than shipped as deferred beside its passing tests.
        from app.graph.acceptance_nodes import lift_what_a_measurement_disproves

        if lift_what_a_measurement_disproves(state, update, result, at="the release's run of the locked suite"):
            result = suite.judged_again(root, result)
        failing = result.failing()
        summary = result.summary()
        if not result.ran:
            failing = failing or ["the suite did not run"]
        vacuous = suite.vacuous_green(root, result)
        if vacuous:
            # A green suite that proved nothing is not a green suite: zero
            # collected tests, or a declared test the runner never collected,
            # makes every "no failures" reading vacuous - including the
            # criteria a dispute deferred from tests that no longer run.
            # Nothing here is waivable by a deferred criterion or a spent
            # budget. See `suite.vacuous_green`.
            summary = "\n".join(vacuous) + "\n" + summary
            failing = [*vacuous, *failing]
        not_starting = str(getattr(result, "problem", "") or "")
        if not_starting.startswith(suite.PRODUCT_DID_NOT_START):
            # The suite passed its own way and the product does not start its user's way: not releasable.
            summary = not_starting[:600] + "\n" + summary
            failing = [not_starting[:300], *failing]
    # The project's production build: a suite on a development server never goes through it. Ahead of the unit tests,
    # so a product that does not build is never released under their allowance below.
    from app.stacks import production_build

    build_output = "" if failing else production_build.failure(root)
    # The project's own unit tests too: they ship with the product and the CI
    # pipeline written below runs them first. Measured on one run: released
    # with every criterion passing or deferred while `npm test` failed on a
    # test a fix stage had written for a deferred criterion.
    from app.graph import unit_test_quarantine

    unit_failing = []
    if not failing and not build_output:
        # Each test failing on the product about to ship gets one fix, one set aside included (LF.2588).
        from app.graph import unit_test_one_fix

        unit_failing = unit_test_quarantine.without_those_set_aside(root, unit_test_one_fix.each_once(
            state, ctx, root, _unit_tests_failing(root), lambda: _unit_tests_failing(root)))
    unit_not_checked = [] if failing or build_output or unit_failing else _unit_tests_not_checked(root)
    if not failing and not build_output:
        unit_test_quarantine.withdraw_what_passes(root)
    project_unit_failures = list(unit_failing)
    if build_output:
        failing = unit_failing = [production_build.THE_PRODUCT_DOES_NOT_BUILD]
        summary = f"{production_build.THE_PRODUCT_DOES_NOT_BUILD} {production_build.reproduce(root)}\n{build_output}"
    elif unit_failing:
        failing = unit_failing
        summary = (
            "The project's own unit tests do not all pass: "
            + "; ".join(unit_failing[:6])
            + (f" and {len(unit_failing) - 6} more" if len(unit_failing) > 6 else "")
            + ". They ship with the product and its CI pipeline runs them first. Fix the "
            "product where it is wrong, or the test where it asks for what the product was "
            "never meant to do."
            + _what_they_say(root, unit_failing)
        )
    # Plans PN.2 and PN.1, off until measured: a handoff no one else could
    # run, or one with a credential in its code, is held back like a failing
    # criterion while attempts remain, then is a gap.
    from app.stacks import release_audits, release_docs

    handed_off = not failing
    if handed_off:
        release_docs.default_the_start_unless_a_test_breaks(root, lambda: _unit_tests_failing(root))
        release_docs.complete_the_handoff(root)
    from app.stacks import database_driver

    undocumented = [] if failing else [*release_docs.what_the_handoff_lacks(root), *release_audits.secrets_found(root),
                                       *database_driver.holds_the_release_once(state, root)]
    held_for_the_handoff = bool(undocumented) and int(state.get("release_attempts") or 0) < MAX_RELEASE_ATTEMPTS
    if undocumented and int(state.get("release_attempts") or 0) < MAX_RELEASE_ATTEMPTS:
        failing = undocumented
        summary = "The handoff is not ready for someone who did not write the product: " + " ".join(undocumented)
        unit_failing = undocumented
        undocumented = []
    shipped_failing_unit_tests: list[str] = []
    if failing and release_with_failing_unit_tests.may_ship(
        project_unit_failures, failing,
        accepted_at_an_escalation=release_with_failing_unit_tests.accepted_at_an_escalation(
            project_unit_failures, state.get("unit_failures_accepted_at_an_escalation"),
        ),
        release_attempts=int(state.get("release_attempts") or 0),
        most_release_attempts=MAX_RELEASE_ATTEMPTS,
    ):
        shipped_failing_unit_tests, failing = project_unit_failures, []
        from app import ci

        if shipped_failing_unit_tests == [ci.UNIT_TESTS_DID_NOT_RUN]:
            # Shipping a unit run that did not compile: the files the compiler names, when all are unit tests, are
            # set aside by name so the rest can run, and the release says which (OR.16).
            now = unit_test_quarantine.set_aside_what_does_not_compile(root, lambda: _unit_tests_failing(root))
            if now is not None:
                shipped_failing_unit_tests = unit_test_quarantine.without_those_set_aside(root, now)
                summary = (
                    "The project's unit test files that did not compile were set aside, named below; "
                    + ("the rest do not all pass: " + "; ".join(shipped_failing_unit_tests[:6])
                       + (f" and {len(shipped_failing_unit_tests) - 6} more" if len(shipped_failing_unit_tests) > 6
                          else "") + "."
                       if shipped_failing_unit_tests else "the rest pass.")
                )
    # A review finding of a gating severity still open holds the release once, while its attempts allow, the finding the
    # work order of the last sprint's pass (LF.2107, `GATING_FINDING_HOLDS_RELEASE`, off until measured). Never twice:
    # the release after that pass goes on and names what is still open, as before.
    from app.graph import open_findings_at_release

    held_for = [] if failing or int(state.get("release_attempts") or 0) >= MAX_RELEASE_ATTEMPTS else (
        open_findings_at_release.to_hold_for(state, root))
    # With `GREEN_PRODUCT_IN_ONE_PASS`: each such finding has one fixer, here if not at the milestone, and no hold.
    one_pass = one_pass_when_green.in_place_of_the_hold({**state, **update}, ctx) if held_for else None
    if one_pass is not None:
        update.update(one_pass)
        state, held_for = {**state, **one_pass}, []
    if held_for:
        text = open_findings_at_release.HELD_SAID + ":\n" + "\n".join(f"- {line}" for line in held_for)
        logger.warning("Release held back once for %d review finding(s) of a gating severity still open", len(held_for))
        record_decision(
            state, update, point="release",
            question="Is the product ready to release?",
            options=_RELEASE_OPTIONS,
            decision=_FIX_THE_FINDINGS,
            rationale=text,
        )
        return _handing_on(
            **update,
            stage="technical_lead",
            release_attempts=int(state.get("release_attempts") or 0) + 1,
            revision_comments=[*(state.get("revision_comments") or []), text],
            milestone_plan=None,
            specialist_outputs={},
            remediation=None,
            test_round=0,
            defect_cursor=0,
            milestone_revision_count=0,
            **{open_findings_at_release.HELD_ONCE: True},
            **held_releases.held_on(root, "; ".join(held_for)),
        )
    if failing:
        attempts = int(state.get("release_attempts") or 0) + 1
        text = (
            "The product is not ready to release - the acceptance suite says:\n"
            + summary
            if not unit_failing else
            "The product is not ready to release. " + summary
        )
        if attempts <= MAX_RELEASE_ATTEMPTS:
            logger.warning("Release held back: %s; the last sprint goes again",
                           "the handoff is not ready" if held_for_the_handoff else "acceptance criteria failing")
            record_decision(
                state, update, point="release",
                question="Is the product ready to release?",
                options=_RELEASE_OPTIONS,
                decision=_FIX_THE_HANDOFF if held_for_the_handoff else _FIX_THE_CRITERIA,
                rationale=summary,
            )
            return _handing_on(
                **update,
                stage="technical_lead",
                release_attempts=attempts,
                revision_comments=[*(state.get("revision_comments") or []), text],
                milestone_plan=None,
                specialist_outputs={},
                remediation=None,
                test_round=0,
                defect_cursor=0,
                milestone_revision_count=0,
                **held_releases.held_on(root, summary),
            )
        # Held until its attempts ran out, the product is still what someone receives: it gets its handoff too
        # (harness review HR2.PR.1 - 41 of 104 products went out with no README).
        if not handed_off:
            release_docs.complete_the_handoff(root)
        return _escalate_to_a_human(state, error=text, release_attempts=attempts, **update)

    # The run is going out: ahead of the checks below, so none of them counts one of these against the product.
    # Every product that ships gets its handoff, not only one with nothing failing (HR2.PR.1): one shipped with
    # failing unit tests had none. What it still lacks is a gap, never a hold, at this point.
    if not handed_off:
        release_docs.complete_the_handoff(root)
        undocumented = [*undocumented, *release_docs.what_the_handoff_lacks(root), *release_audits.secrets_found(root)]
    from app.tools.repository import PROJECT_MARKER, clear_the_code_of_command_lines

    clear_the_code_of_command_lines(root)
    # The pack's own template, unchanged and loaded by nothing, does not ship beside the product (HR2.PR.4).
    from app.stacks.scaffold import remove_untouched_templates_nothing_loads

    left_out = remove_untouched_templates_nothing_loads(root)
    if left_out:
        logger.info("Left out of the release the pack's untouched templates nothing loads: %s", ", ".join(left_out))
    # Source files that hold no code and that nothing names, deleted with `DELETION_PASS_AT_RELEASE` on (Fable review
    # S12); put back below if the suite, measured again, fails without them. Named in the notes either way.
    from app.graph import deletion_pass

    deleted = deletion_pass.remove(root)
    # The data the run's own tests wrote does not ship (HR2.PR.11): a declared data folder git ignores, every file in
    # it newer than the run's start (the project marker is written as the run begins).
    try:
        marker = Path(root) / PROJECT_MARKER
        if marker.is_file():
            emptied = release_audits.remove_the_run_s_own_data(
                root, marker.read_text(encoding="utf-8").strip(), marker.stat().st_mtime)
            if emptied:
                logger.info("Left out of the release the data the run's own tests wrote: %s", ", ".join(emptied))
    except OSError:
        logger.debug("Could not check the product's data folders", exc_info=True)
    # And what the run left that no ignore file names, in a product that was there before it (M2.22).
    from app.stacks import run_created

    left_by_the_run = run_created.remove(root)
    if left_by_the_run:
        logger.info("Left out of the release what the run made by running it: %s", ", ".join(left_by_the_run[:20]))
        from app.tools.version_control import commit_all

        commit_all(root, "Release: files the run made by running the product left out")
    deferred = suite.deferred(root)
    # What this release knows it did not prove, so no record of the run can
    # read as a plain success: the gaps ride the run record
    # (`completion_gaps`), the decision below, and every surface that shows
    # the completion. A criterion is deferred by a dispute or by QA; problems
    # the suite was locked with survived its rounds; a plan dispatched with
    # problems noted shipped with them; a setup that was never proven leaves
    # every later proof weaker. See Initiative J.4 in docs/improvement-plan.md.
    gaps: list[str] = []
    # The last part of a brief built in parts is released as the whole product (LF.2594); any other run as it was.
    from app.graph import whole_product

    state = whole_product.with_the_whole_brief(state)
    gaps.extend(whole_product.what_the_earlier_parts_left(state, root))
    if not suite.is_locked(root):
        gaps.append("No acceptance suite was locked; the milestone reviews were the only gate.")
    gaps.extend(what_the_deferred_criteria_ship_as(root))
    reclassified = sorted(set(state.get("suite_reclassified_tests") or []))
    if reclassified:
        gaps.append(
            f"{len(reclassified)} locked test(s) were reclassified under dispute: "
            + ", ".join(reclassified[:5])
        )
    gaps.extend(
        f"The suite was locked with this still open: {problem}"
        for problem in suite.open_problems_still_true(root, state.get("acceptance_open_problems") or [])
    )
    gaps.extend(
        f"The plan was dispatched with this noted against it: {problem}"
        for problem in state.get("work_order_problems") or []
    )
    gaps.extend(undocumented)
    gaps.extend(stray_notes)
    gaps.extend(a_pass_of_nothing)
    # The defaults the project's own start file was given at release, with the handoff (LF.2128): notes, never a hold.
    gaps.extend(release_docs.what_the_start_was_given(root))
    if shipped_failing_unit_tests:
        gaps.append(_the_failing_unit_tests_gap(root, shipped_failing_unit_tests))
    from app.graph import unit_test_one_fix

    gaps.extend(unit_test_one_fix.at_release(root))
    gaps.extend(release_audits.licence_gaps(root))
    # A withdrawn dependency or a toolchain mismatch shipped (HK.1, `app.stacks.stack_facts`).
    from app.stacks import stack_facts

    gaps.extend(stack_facts.release_gaps(root))
    # A database the brief names and the stack chose, with no driver in any dependency file (LF.2134): a note.
    gaps.extend(database_driver.release_gaps(state, root))
    # A known advisory on what ships, a runtime past its support (HK.6, `app.stacks.advisories`).
    from app.stacks import advisories

    gaps.extend(advisories.release_gaps(root))
    set_aside_noted = unit_test_quarantine.release_note(root)
    gaps.extend(set_aside_noted)
    from app.stacks import existing_project

    gaps.extend(unit_not_checked)
    unit_gap = existing_project.gap(root) or ("" if unit_not_checked else _no_unit_tests_ran(root))
    if unit_gap:
        gaps.append(unit_gap)
    not_removed = run_created.gap(root)
    if not_removed:
        gaps.append(not_removed)
    scaffolded = state.get("scaffold_result") or {}
    if scaffolded and not scaffolded.get("ok"):
        gaps.append(
            "The project setup was never proven: "
            + str(scaffolded.get("problem") or "its smoke tests did not pass")
        )
    # What the run itself set aside on the way: an escalation's open issues,
    # and review findings fast delivery recorded as risks instead of fixing.
    # They reached the record of each sprint and never the run's verdict, so a
    # run that carried them read as plain "completed" (Initiative AE).
    # A finding a decision settled is not open, and is stated as settled.
    settled, left_open = _settled_and_open([str(issue) for issue in state.get("known_issues") or []])
    # Read against the product as it ships: one said of an earlier product is printed apart (LF.2105, LF.2587).
    from app.graph import said_earlier

    shipped = said_earlier.AtRelease(root)
    gaps.extend(said for issue in left_open if (said := shipped.sentence(issue)) != issue)
    left_open = [issue for issue in left_open if shipped.sentence(issue) == issue]
    gaps.extend(settled)
    # Linked to the decision that accepted them (HR2.G.8), so the release says who accepted what.
    accepted_at = _accepted_at_an_escalation({**state, **update})
    # A sprint an escalation accepted unfinished, whose tests the locked suite now passes in full: the record of how it
    # went, not a sign the product fails (LR.21). Measured on one run: a sprint accepted after three re-plans, a later
    # sprint made all 31 locked tests pass, 10 of 10 hidden tests and 7 of 7 quality tests passed - and the run was
    # called not deliverable for the old sprint.
    green_at_release = suite.is_locked(root) and not failing and bool((suite.last_result(root) or {}).get("ran"))
    gaps.extend(
        f"An escalation left this open{f' ({accepted_at})' if accepted_at else ''}: "
        + (f"{_how_the_suite_passes(suite.last_result(root) or {})}: " if green_at_release and _AN_UNFINISHED_SPRINT.search(issue) else "") + issue
        for issue in left_open
    )
    gaps.extend(_findings_recorded_as_risks(state, shipped))
    # A review finding still open at the end that a filter moved below its severity, or that says the product destroys
    # stored data: named at the severity it was raised at (`app.graph.open_findings_at_release`).
    from app.graph import open_findings_at_release

    gaps.extend(open_findings_at_release.at_release({**state, **update}, root))
    gaps.extend(one_pass_when_green.at_release({**state, **update}))
    # A reviewer's gating finding no check confirmed, made a note at its gate (L6): named, never dropped.
    from app.graph import confirmed_findings

    gaps.extend(confirmed_findings.at_release({**state, **update}))
    # Adopted specialist advice still not built after its one send-back (SP.1), with the specialist's own line.
    gaps.extend(str(gap) for gap in state.get("advice_open_gaps") or [] if str(gap).strip())
    # What the intake assumed where the brief does not say, with `INTAKE_ASKS_FIRST` (deep review C8): notes, not gaps.
    from app.agents import assumptions

    gaps.extend(assumptions.at_release({**state, **update}))
    gaps.extend(_reviews_that_were_not_independent(config["configurable"].get(APP_RUN_ID_KEY)))
    gaps.extend(_code_no_review_read(config["configurable"].get(APP_RUN_ID_KEY), {**state, **update}))
    gaps.extend(_what_the_release_re_check_finds(state, root))
    gaps.extend(_code_the_product_does_not_run(root))
    gaps.extend(_a_development_server(root))
    gaps.extend(_the_harness_s_own_folders_named(root))
    # Plan item AF: whether the suite would notice the product breaking.
    from app.acceptance.mutation import what_the_suite_does_not_notice

    gaps.extend(what_the_suite_does_not_notice(root))
    # Plan QM.2, off until measured: the changes no unit test was made to notice.
    gaps.extend(state.get("mutation_gaps") or [])
    # Plan items C and J.3: the architect's contract, checked without a model.
    from app.acceptance import contract_example_judged
    from app.acceptance.interface_contract import what_the_contract_checks_find
    from app.graph.context import a_model_to_call

    # A call line the product fails where the suite is silent is judged against the brief, on the judgement model or,
    # with none, the run's own (`context.a_model_to_call`), built only if a line is asked about.
    judge = (contract_example_judged.judge_with(lambda: a_model_to_call(ctx))
             if contract_example_judged.enabled() else None)
    gaps.extend(what_the_contract_checks_find(root, judge=judge))
    # Each probe a test round asks, asked again: a defect it raised that no fixer closed ships named, and blocks (B2).
    from app.acceptance.probes_at_release import what_the_probes_still_find

    gaps.extend(what_the_probes_still_find(root))
    # A text the specification fixes for a named control, which the page shows without its words (LF.2471).
    from app.acceptance import fixed_page_text

    gaps.extend(fixed_page_text.at_release(root, state.get("technical_specification")))
    # With BRIEF_ONLY_EXAMPLES_AT_RELEASE: examples a reader shown only the brief wrote, run against the product; a
    # disagreement is ruled for the brief and names the locked test making the same case (combined plan item 5).
    from app.acceptance import brief_examples

    gaps.extend(brief_examples.at_release(root, lambda: a_model_to_call(ctx)))
    # What someone who did not write it needs to test and ship it, from the
    # stack pack's own verified commands. See `app.stacks.release`.
    from app.stacks import release as release_files

    # What a stage left behind that no suite runs and nothing uses is not part
    # of what is handed over. See `repository.clear_the_throwaways_left_behind`.
    from app.graph.workflow import _clear_the_throwaways

    _clear_the_throwaways(root)
    gaps.extend(_measured_again_if_it_changed(root, left_out, deleted))
    # The measure again starts the product, which may write its data again: cleared once more (HR2.PR.11).
    _clear_the_run_s_own_data(root)
    # Each cut named in the README a stranger reads too, with its criterion and why (LR.42), not only in the notes.
    # After the measure again: a README line is no change to the product to run the suite for.
    release_docs.name_the_scope_cuts(root, {
        cid: deferred[cid] for cid in deferred if f"{cid} ships deferred, unproven by the suite: {deferred[cid]}" in gaps})
    # Written before the gaps are stored: packaging that failed is a gap like
    # any other, not a line only the release decision carries (Initiative BK).
    release_outcome = release_files.write(root)
    packaged = release_outcome.describe()
    if release_outcome.a_gap:
        gaps.append(release_outcome.a_gap)
    # The locked tests a dispute ruled wrong, left out of the CI file by name or still in it (LF.2108).
    gaps.extend(release_outcome.ci_notes)
    # The product as a stranger meets it (launch plan L4): started from its README's own start line with only `PORT`
    # set, and its CI file's test command run as written; either failing is a gap (`completion_verdict`). After the CI
    # file is written, and its data cleared once more: the start may write some.
    from app.acceptance import stranger_replay

    from app.graph import specification_consistency, unit_test_against_the_brief

    with unit_test_against_the_brief.judged_by(specification_consistency.the_brief(state),
                                               unit_test_against_the_brief.ask_with(lambda: a_model_to_call(ctx))):
        replayed = stranger_replay.what_a_stranger_finds(root)
    gaps.extend(replayed)
    # What the replay found the product's own files can repair: the release is held once for it, the failing command
    # and what it printed the last sprint's work (LF.2194); the release after that pass replays again and names what
    # still fails. Never twice, and never past the release's attempts.
    from app.graph import replay_at_release

    replay_held_for = replay_at_release.gaps_to_hold_for(
        state, replayed, attempts_left=int(state.get("release_attempts") or 0) < MAX_RELEASE_ATTEMPTS)
    # With `RELEASE_HOLD_ONE_FIXER`: one fixer on the files it names first, then the replay again.
    from app.graph import hold_with_one_fixer

    left = hold_with_one_fixer.after_one_fixer(state, ctx, root, replay_held_for)
    if left is not None:
        gaps = [gap for gap in gaps if gap not in replayed] + left
        replay_held_for = replay_at_release.gaps_to_hold_for(state, left, attempts_left=True)
    if replay_held_for:
        text = replay_at_release.the_work(replay_held_for)
        logger.warning("Release held back once for %d stranger replay gap(s)", len(replay_held_for))
        record_decision(
            state, update, point="release",
            question="Is the product ready to release?",
            options=_RELEASE_OPTIONS,
            decision=_FIX_THE_REPLAY,
            rationale=text,
        )
        return _handing_on(
            **update,
            stage="technical_lead",
            release_attempts=int(state.get("release_attempts") or 0) + 1,
            revision_comments=[*(state.get("revision_comments") or []), text],
            milestone_plan=None,
            specialist_outputs={},
            remediation=None,
            test_round=0,
            defect_cursor=0,
            milestone_revision_count=0,
            **{replay_at_release.HELD_ONCE: True},
            **held_releases.held_on(root, "; ".join(replay_held_for)),
        )
    # The unit tests its CI run set aside, named as every set-aside is (LF.1954).
    gaps = unit_gaps_after_the_replay(root, gaps, set_aside_noted, shipped_failing_unit_tests)
    # What the brief itself writes out, tried on the product (launch plan L7): read from the brief alone, never the
    # specification or the criteria. Its own example contradicted blocks; a rule tried on chosen inputs is a note.
    from app.acceptance import brief_checks

    gaps.extend(brief_checks.what_the_brief_checks_find(root, str(getattr(state.get("document"), "text", "") or "")))
    # A limit the brief sets on the product's lines of code, by the harness's own count (M2.28).
    from app.analysis import size_limit_at_release

    gaps.extend(size_limit_at_release.at_release(root, str(getattr(state.get("document"), "text", "") or "")))
    # A control the brief says does something, held by the locked tests to a step the brief never names (LF.2024): their
    # pass proves nothing of the control alone, and a product that passes them asks for that step, so it blocks.
    gaps.extend(suite.HELD_TO_A_STEP_AT_RELEASE + problem for problem in suite.controls_held_to_a_step_the_brief_never_names(
        root, str(getattr(state.get("document"), "text", "") or "")))
    # Values the brief lets a thing move between freely, reached in the locked tests only by pressing one control that
    # steps through them (LF.2063): a product that passes them cannot set a value directly, so it blocks.
    gaps.extend(suite.STEPPED_AT_RELEASE + problem for problem in suite.values_reached_by_stepping_one_control(
        root, str(getattr(state.get("document"), "text", "") or "")))
    _clear_the_run_s_own_data(root)
    # A unit test that fails on the product as it ships is named first (LF.2589); the rest keep their order.
    gaps.sort(key=lambda gap: not completion_verdict.is_a_failing_unit_test(gap))
    if gaps:
        update["completion_gaps"] = gaps
    # Plan EV.2, off until measured: how the page looks, scored - never a gate.
    from app.acceptance import screenshot_rubric

    # On the run's own model when it has no judgement model (`context.a_model_to_call`); only a model that reads
    # images is asked (`screenshot_rubric.score`).
    from app.graph.context import a_model_to_call

    screenshot_rubric.score(root, a_model_to_call(ctx) if screenshot_rubric.enabled() else None,
                            config["configurable"].get(APP_RUN_ID_KEY))
    may_not_work, to_know = completion_verdict.split(gaps)
    cut = [gap for gap in to_know if completion_verdict.is_a_cut(gap)]
    known_defects = [gap for gap in to_know if completion_verdict.is_a_known_defect(gap)]
    earlier = [gap for gap in to_know if gap.startswith(completion_verdict.OF_AN_EARLIER_PRODUCT)]
    to_know = [gap for gap in to_know
               if not completion_verdict.is_a_cut(gap) and gap not in known_defects and gap not in earlier]
    record_decision(
        state, update, point="release",
        question="Is the product ready to release?",
        options=_RELEASE_OPTIONS,
        decision="release",
        rationale=(
            "Every acceptance criterion passes"
            + (f", except those deferred: {', '.join(sorted(deferred))}" if deferred else "")
            + ".\n" + (f"{packaged}\n" if packaged else "") + summary
            + ("\nShips with gaps that mean it may not work:\n" + "\n".join(f"- {gap}" for gap in may_not_work) if may_not_work else "")
            + ("\nShips with known defects, named for the reader:\n"
               + "\n".join(f"- {gap}" for gap in known_defects) if known_defects else "")
            + ("\nShips with scope cuts, criteria with no proof:\n" + "\n".join(f"- {gap}" for gap in cut) if cut else "")
            + ("\nShips with notes for the reader:\n" + "\n".join(f"- {note}" for note in to_know) if to_know else "")
            + (f"\nSaid earlier, of a product changed since (this one is {fingerprint(root)[:8]}); no part of the verdict:\n"
               + "\n".join(f"- {line}" for line in earlier) if earlier else "")
            # Notes, not gaps: what a text check suspected of a locked test that passes.
            + ("\nNoted, not a gap:\n" + "\n".join(f"- {note[:400]}" for note in notes) if (notes := suite.notes_kept(root)) else "")
        ),
    )
    goal = str(getattr(state.get("product_intake"), "product_name", "") or "the product")
    write_evidence({**state, **update}, len(getattr(state.get("sprint_plan"), "sprints", None) or []), goal, "Release")
    next_stage = "user_review_release" if _review_enabled(state, RELEASE_REVIEW) else "complete"
    return _handing_on(**update, stage=next_stage)


# --- change requests ------------------------------------------------------------

def change_request(state: Any, config: RunnableConfig, ctx: Any) -> dict[str, Any]:
    """A reviewer's requested change becomes CR-n, proven by its own acceptance test."""
    from app.decisions import record_decision
    from app.graph.workflow import _handing_on

    root = _root(state)
    comments = [str(c).strip() for c in state.get("revision_comments") or [] if str(c).strip()]
    asked = comments[0] if comments else "(no comment given)"
    update: dict[str, Any] = {}
    if suite.is_locked(root) or suite.criteria(root):
        change_id = suite.add_change_request(root, asked)
        record_decision(
            state, update, point="change_request",
            question="What does the reviewer want changed?",
            decision=f"{change_id}: {asked}",
            rationale="Recorded as a change request; QA writes its acceptance test and the sprint is planned again to make it pass.",
            decided_by="user",
            comment=asked,
            affects=[change_id],
        )
        return _handing_on(
            **update,
            stage="acceptance_author",
            acceptance_return_to="technical_lead",
            acceptance_round=0,
            acceptance_feedback=[],
            revision_comments=comments,
            milestone_plan=None,
            specialist_outputs={},
            remediation=None,
            test_round=0,
            defect_cursor=0,
            milestone_revision_count=0,
        )
    # No suite to prove it with: the lead plans it from the comment, as before.
    return _handing_on(stage="technical_lead", revision_comments=comments)


def change_request_brief(root: str) -> list[str]:
    """What the technical lead is told about open change requests after QA wrote their tests."""
    covered = suite.coverage(root)
    return [
        f"Change request {cid}: {text}. Its acceptance test"
        + (f" ({'; '.join(covered[cid])})" if covered.get(cid) else "")
        + " must pass before this sprint is accepted."
        for cid, text in suite.change_requests(root).items()
    ]



#: The decision fast delivery records when a milestone review's findings are
#: carried as risks instead of fixed; `release` finds them by it.
RECORDED_AS_RISKS = "record the findings as risks and go on"


def _settled_and_open(issues: list[str]) -> tuple[list[str], list[str]]:
    """The set-aside issues a decision settled, and the rest."""
    settled = [issue for issue in issues if issue.startswith(completion_verdict.SETTLED_DESIGN_FINDING)]
    return settled, [issue for issue in issues if issue not in settled]


def _findings_recorded_as_risks(state: Any, shipped: Any = None) -> list[str]:
    """One gap per milestone review whose findings were recorded as risks, not fixed; each finding said of an earlier
    product than `shipped` (`said_earlier.AtRelease`) a line of its own."""
    gaps = []
    for record in state.get("decisions") or []:
        if not isinstance(record, dict) or record.get("decision") != RECORDED_AS_RISKS:
            continue
        rationale = str(record.get("rationale") or "")
        findings = rationale.split("\n", 1)[1] if "\n" in rationale else rationale
        if shipped is not None:
            read = [(line, shipped.sentence(line)) for line in findings.splitlines() if line.strip()]
            gaps.extend(" ".join(said.split())[:600] for line, said in read if said != line)
            findings = "\n".join(line for line, said in read if said == line)
            if len(read) and not findings.strip():
                continue
        # The gap is cut below, and the verdict reads its severity: the worst findings go first.
        findings = "\n".join(sorted(findings.splitlines(), key=lambda line: "[blocking]" not in line.lower()))
        gaps.append(
            f"A milestone review's findings were recorded as risks, not fixed ({record.get('id')}): "
            + " ".join(findings.split())[:400]
        )
    return gaps


def _what_the_release_re_check_finds(state: Any, root: str) -> list[str]:
    """What the checks that read the files find breaking the product now, as gaps. Never raises.

    They ran at each milestone review, and later fixes can break what they
    passed; reading the files costs nothing beside a release. Not the locked
    suite's own files: it ran just now, which a static reading of it cannot
    overrule.
    """
    try:
        from app.analysis.integration_checks import problems_that_break_the_product

        locked = suite.relative_directory(root) if suite.is_locked(root) else ""
        found = problems_that_break_the_product(
            root,
            getattr(state.get("stack_selection"), "technology_stack", None),
            getattr(state.get("document"), "text", "") or "",
        )
    except Exception as error:  # noqa: BLE001 - a re-check that cannot run adds nothing
        degraded("release.recheck", error)
        return []
    found = [problem for problem in found if not (locked and locked in problem)]
    return [f"At release, reading the files still finds: {problem}"[:600] for problem in found[:8]]


def _code_the_product_does_not_run(root: str) -> list[str]:
    """A second copy nothing serves, unit tests of other code, and source files that hold no code and that nothing
    names (Fable review S12, `app.graph.deletion_pass`), as gaps. Never raises."""
    found: list[str] = []
    try:
        from app.stacks.scaffold import code_the_product_does_not_run

        found = [f"Code the product does not run: {problem}"[:600] for problem in code_the_product_does_not_run(root)]
    except Exception:  # noqa: BLE001
        pass
    from app.graph import deletion_pass

    return [*found, *deletion_pass.report(root)]


def _reviews_that_were_not_independent(run_id: str | None = None) -> list[str]:
    """The configured judgement model could not be built, so reviews ran on the build model (AH.3, AO.7).

    Whether it could not be built at any point in this run, not only in the
    segment now working: the fact is kept with the run.
    """
    try:
        from app.models.roles import downgrade_for

        downgrade = downgrade_for(run_id)
    except Exception:  # noqa: BLE001
        return []
    return [downgrade] if downgrade else []


#: The stages that read the product's code and judge it.
_CODE_REVIEWS = ("code_review", "milestone_review", "security_review")


def _server_sources() -> dict[str, str]:
    from app.stacks.languages import LANGUAGES

    return {**{suffix: row.development_server for row in LANGUAGES if isinstance(row.development_server, str)
               for suffix in row.suffixes}, ".sh": ""}


#: Source files a development-server check reads, by suffix: the languages whose row in the language table names a
#: key of `seed.DEVELOPMENT_SERVERS`; a shell script is read for every language's.
_SERVER_SOURCES = _server_sources()


#: How a release gap opens when the product changed at release and the suite, run again, did not pass.
CHANGED_AT_RELEASE = "The product changed at release, after the suite last measured it, and the suite run again"


def _measured_again_if_it_changed(root: Any, left_out: list[str] | None = None,
                                  deleted: dict[str, str] | None = None) -> list[str]:
    """The suite run again when the release's own clean-ups changed the product after its last run; a gap if it fails.

    Harness review HR2.G.9: the command lines, throwaways, untouched templates and the run's own data are cleared
    after the release's suite run, so what shipped was never measured as it shipped (one product shipped 0 of 9 on a
    measurement taken before such a change). Only when the suite recorded what it measured and that has changed;
    the run is fresh, never the reused one. Never raises.
    """
    try:
        from app.acceptance import suite
        from app.acceptance.unstable import unchanged_since_the_suite_measured

        if not suite.is_locked(root) or not (suite.last_result(root) or {}).get("fingerprint"):
            return []
        if unchanged_since_the_suite_measured(root):
            return []
        # What passed before the clean-ups: only a test that passed then and fails now was broken by them. Measured:
        # the first time this fired, the four tests it named were the deferred criteria's, failing all along.
        passed_before = {str(t.get("name")) for entry in ((suite.last_result(root) or {}).get("criteria") or {}).values()
                         for t in entry.get("tests") or [] if t.get("outcome") == "passed"}
        logger.info("The release's clean-ups changed the product after the suite measured it; running the suite again")
        again = suite.run(root)
        failed = [str(t.name) for t in getattr(getattr(again, "report", None), "tests", None) or []
                  if getattr(t, "outcome", "") == "failed" and str(t.name) in passed_before]
        if not getattr(again, "ran", False):
            return [f"{CHANGED_AT_RELEASE} could not run: {str(getattr(again, 'problem', '') or 'no report')[:400]}"]
        put_back_deleted: list[str] = []
        if failed and (left_out or deleted):
            # The release's own removal broke it: undo it and measure again. Measured on one run: an untouched
            # `__main__.py` was removed, and a product that passed 19 of 19 shipped failing every hidden test.
            from app.graph import deletion_pass
            from app.stacks.scaffold import put_back_templates

            put_back_deleted = deletion_pass.put_back(root, dict(deleted or {}))
            put = [*put_back_templates(root, list(left_out or [])), *put_back_deleted]
            if put:
                logger.warning("The release's removal broke %d test(s); put back %s and measuring again",
                               len(failed), ", ".join(put))
                again = suite.run(root)
                failed = [str(t.name) for t in getattr(getattr(again, "report", None), "tests", None) or []
                          if getattr(t, "outcome", "") == "failed" and str(t.name) in passed_before]
        from app.graph import deletion_pass

        restored = [deletion_pass.note(put_back_deleted, put_back=True)] if put_back_deleted else []
        if failed:
            return [f"{CHANGED_AT_RELEASE} failed {len(failed)} test(s): " + ", ".join(failed[:5]), *restored]
        return restored
    except Exception as error:  # noqa: BLE001 - the release is not stopped; what was not measured is said (LR.27)
        # Found in the launch review: a failure here returned no gap, so a product the clean-ups changed shipped as
        # measured although nothing measured it as it shipped.
        degraded("release.measured_again", error)
        return [f"{CHANGED_AT_RELEASE} could not run: the measurement failed ({type(error).__name__})"]


#: What a product that runs only inside the harness names: its home folder, as `repository.HARNESS_HOME_FOLDER`.
_THE_HARNESS_S_HOME = ".agent-home"

#: What a test or a start printed to a file: a log (`server.log`, `startup-test-3.log`, a rotated `app.log.1`) or a
#: shell's `nohup.out`. What the product loads is its sources, its manifests and its start lines, never these.
_A_RUN_S_OWN_OUTPUT = re.compile(r"\.log(?:\.\d+)?$|^nohup\.out$", re.I)


def _the_harness_s_own_folders_named(root: Any) -> list[str]:
    """A blocking gap for each product file that names the harness's own home folder; [] otherwise. Never raises.

    Measured on a C# run: a `nuget.config` pointing NuGet at `/workspace/.agent-home/.nuget/packages/` let the product
    pass its whole suite inside the harness and fail to restore anywhere else - 0 of 9 hidden tests, delivered.

    Read over what the product loads - its sources, manifests and start lines - and not over what a run printed to a
    file (`_A_RUN_S_OWN_OUTPUT`). Measured on a service run, 10 of 10 hidden tests: its unit tests wrote
    `startup-test-*.log` into the project folder, each log carried the sandbox's home path, and the five logs were read
    as the product depending on the harness's folder - the run's only blocking gap, a false alarm.
    """
    try:
        from app.analysis.walk import files_under
        from app.stacks.languages import NOT_THE_PRODUCT

        project = (Path(root) / ".project-directory").read_text(encoding="utf-8").strip() \
            if (Path(root) / ".project-directory").is_file() else ""
        base = Path(root) / project if project else Path(root)
        not_read = NOT_THE_PRODUCT | {".harness", "obj", "bin", "target", "test-results", _THE_HARNESS_S_HOME}
        named = []
        for path in sorted(files_under(base, not_read)):
            try:
                if path.stat().st_size > 1_000_000 or _A_RUN_S_OWN_OUTPUT.search(path.name):
                    continue
                if _THE_HARNESS_S_HOME in path.read_text(encoding="utf-8", errors="ignore"):
                    named.append(str(path.relative_to(Path(root))))
            except OSError:
                continue
        if not named:
            return []
        return [f"The product depends on the harness's own folder `{_THE_HARNESS_S_HOME}`, which exists only while the "
                f"harness runs, so it does not build or run anywhere else: {', '.join(named[:5])}"]
    except Exception:  # noqa: BLE001 - the release says nothing it cannot read
        logger.debug("Could not look for the harness's own folders in the product", exc_info=True)
        return []


def _a_development_server(root: Any) -> list[str]:
    """A note when a product no pack set up serves through a development server; [] otherwise. Never raises.

    Harness review HR2.PR.12: both products of one custom stack served through a standard-library development server while their declared
    dependencies named a production server. A pack's start is its own choice, and is not read.
    """
    try:
        from app.plugins.seed import DEVELOPMENT_SERVERS
        from app.stacks import contract
        from app.stacks.custom_setup import PROVEN_SETUP

        found = contract.the_pack(Path(root))
        if found and getattr(found[0], "name", "") != PROVEN_SETUP:
            return []
        project = (Path(root) / ".project-directory").read_text(encoding="utf-8").strip() \
            if (Path(root) / ".project-directory").is_file() else ""
        base = Path(root) / project if project else Path(root)
        every = tuple(marker for markers in DEVELOPMENT_SERVERS.values() for marker in markers)
        from app.analysis.walk import files_under
        from app.stacks.languages import NOT_THE_PRODUCT

        # Never what a tool installed: a PHP product's Composer `vendor/` carries frameworks' own `php -S` commands.
        not_read = NOT_THE_PRODUCT | {"tests", "test", "acceptance"}
        for path in sorted(files_under(base, not_read)):
            if path.suffix not in _SERVER_SOURCES or set(path.relative_to(base).parts) & not_read:
                continue
            language = _SERVER_SOURCES[path.suffix]
            markers = every if not language else DEVELOPMENT_SERVERS.get(language, ())
            text = path.read_text(encoding="utf-8", errors="replace")
            hit = next((m for m in markers if m in text), None)
            if hit:
                return [f"The product serves through a development server: `{hit.strip()}` in "
                        f"`{path.relative_to(Path(root)).as_posix()}`. It is for trying code out, not for serving others; "
                        "start it through a production server instead."]
        return []
    except Exception:  # noqa: BLE001 - the release says nothing it cannot read
        return []


def _accepted_at_an_escalation(state: Any) -> str:
    """The id of the escalation decision that accepted a sprint as it stood or deferred its criteria; "" when none."""
    for record in reversed(list((state or {}).get("decisions") or [])):
        if str(record.get("point")) == "escalation" and "stop the run" not in str(record.get("decision") or ""):
            return str(record.get("id") or "")
    return ""


def _code_no_review_read(run_id: str | None, state: Any = None) -> list[str]:
    """A gap when the run released code no review stage ever read; [] otherwise or when unknown.

    Measured on one run: the setup stage wrote the whole product, every sprint
    was then accepted without new work because its criteria already passed, and
    no code, milestone or security review ran - the release read as reviewed
    work. Passing the suite is evidence; it is not a review.
    """
    if not run_id:
        return []
    # The code review asked after a sprint was accepted at an escalation read the code (PQ.4): a direct call, recorded
    # under the escalation's own stage, so its decision is what says so.
    from app.graph.review_after_escalation import DECISION_POINT

    if any(str(record.get("point")) == DECISION_POINT for record in (state or {}).get("decisions") or []
           if isinstance(record, dict)):
        return []
    try:
        from app.observability.transcript import read_live

        stages = {str(r.get("stage") or "") for r in read_live(run_id, {"model_request"})}
    except Exception as error:  # noqa: BLE001 - the release says nothing it cannot measure
        degraded("release.code_no_review_read", error)
        return []
    if not stages or any(stage.startswith(_CODE_REVIEWS) for stage in stages):
        return []
    # A sprint accepted at an escalation skips the reviews by routing, not by a review failing (HR2.G.8: 8 of 40 runs).
    decided = _accepted_at_an_escalation(state)
    if decided:
        return [f"No review read the product's code: the sprint was accepted at an escalation ({decided}), "
                "so no code, milestone or security review ran."]
    return [
        "No review read the product's code: every sprint was accepted on its locked suite "
        "alone, so no code, milestone or security review ran."
    ]


def _no_unit_tests_ran(root: Any) -> str:
    """A gap when the product's own unit command ran no test at all; "" otherwise or when unknown.

    Measured on one run: 2,863 lines of product code, and `npm test` exited 0 -
    the page runner passes with no tests and pytest's "no tests ran" is taken
    as success - so the product shipped with no unit test and no record said so.
    """
    try:
        from pathlib import Path

        from app.acceptance import junit
        from app.stacks import contract

        found = contract.the_pack(root)
        record = contract.read(root) or {}
        pack = found[0] if found else None
        report = str(getattr(pack, "unit_report", "") or "")
        project = str(record.get("project") or "")
        if not report or not project:
            return ""
        parsed = junit.read(Path(root) / project / report)
        if not parsed.found:
            # A runner that matched no file writes no report at all. Measured on
            # one run: the only unit test sat outside the runner's directory,
            # was never run, was cleared at release as a throwaway, and the
            # product shipped with no unit test and no gap saying so.
            if _a_unit_test_file_exists(Path(root) / project, pack):
                return ""
            return (
                "The product ships no unit tests: its unit test directory holds no test file the "
                "unit runner collects, so the command ran none."
            )
        if not parsed.tests and _a_unit_test_file_exists(Path(root) / project, pack):
            # The report is whatever wrote it last. Measured on one run: a builder ran the unit command with
            # `--collect-only`, the report said no test ran, and a product with 41 passing unit tests shipped
            # "ships no unit tests". Before saying so, the harness runs the command itself.
            from app.graph.workflow import _run_unit_tests_procedurally

            _run_unit_tests_procedurally(str(root))
            parsed = junit.read(Path(root) / project / report)
    except Exception as error:  # noqa: BLE001 - the release says nothing it cannot measure
        degraded("release.no_unit_tests_ran", error)
        return ""
    if parsed.tests:
        return ""
    return "The product ships no unit tests: its unit test command ran none and exited as a pass."


def _a_unit_test_file_exists(project: Any, pack: Any) -> bool:
    """Whether the pack's unit directory holds a file its unit pattern names; True when the pack does not say."""
    unit_dir = str(getattr(pack, "unit_dir", "") or "")
    pattern = str(getattr(pack, "unit_pattern", "") or "")
    if not unit_dir or not pattern:
        return True  # nothing to look for: claim nothing
    from app.analysis.walk import files_under

    mirrors = tuple(getattr(pack, "unit_mirrors", None) or ())
    # Where the toolchain compiles tests, when it compiles only those under a root of their own: a test elsewhere in
    # the unit directory never runs (`StackPack.unit_mirrors`).
    folder = project / (str(mirrors[1]).strip("/") if len(mirrors) == 2 else unit_dir)
    # A pack whose unit tests sit beside the code (`unit_dir="."`) names the
    # whole project here, `node_modules` and all - and the acceptance suite, whose files are not unit tests.
    suite = Path(project) / (str(getattr(pack, "acceptance_dir", "") or "") or "acceptance")
    return folder.is_dir() and any(
        suite not in path.parents for path in files_under(folder, ("node_modules", ".venv", "venv"), pattern))
