"""A product that passes its locked suite goes to release in one pass (LF.2571, behind `GREEN_PRODUCT_IN_ONE_PASS`, off).

Measured over 156 runs of one version: 141 reached a fully green locked suite, and 27% of all minutes came after that
moment. A review finding on a product that passes was answered with the machinery of a product that fails: a new plan
of the sprint, builders, a test round and every review again. The runs planned again or held did no better in their
hidden tests than the ones that went straight on, and in 15 runs the work after green broke the suite.

With the switch on, while every locked test due passes and the product starts:

- each review finding of a gating severity, and each adopted advice item found not built, goes to **one fixer**, held to
  the product files the finding names. One that names none, or is past `MOST_FIXERS`, is not fixed;
- after each fix the unit tests, the locked suite, the product's own start and its production build are measured. The
  fix is kept only when nothing that passed fails, no other test fails and all of it could be measured (stricter than
  the guard of an ordinary fix, `engineering.after_a_fix`, which weighs gains: there is nothing to gain here);
- otherwise the product is **put back** to the commit the fix began from, and measured again. So it is when a fix
  writes outside its files, or is stopped half way: the commit is kept in `UNDER_WAY` until the fix is settled, and
  `put_back_a_fix_cut_short` takes back what a killed process left;
- no review runs again. A kept fix is checked as the fix after an escalation is (`review_after_escalation`: the code the
  finding quoted is gone, or still there); what is not fixed, or not checked, is named at release.

The sprint is planned again only when a locked test fails or the product does not start: if the product is not green at
the end of the pass, or no fix could be guarded (`over` answers None), the run goes on exactly as with the switch off.

Nothing here names a language, a framework or a kind of product.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable, Iterable, Mapping, Sequence

from app.observability.degraded import degraded
from app.sprint.one_pass_marks import FIXED, GIVEN, MARK, OPEN, became, disposition
from app.switches import declare_switch, is_on

logger = logging.getLogger(__name__)

ON_BY_DEFAULT = False
#: The fix's stage name, for its measurements and its commit.
FIX_STAGE = "defect_fix_when_green"
#: Fixers of one pass, at most.
MOST_FIXERS = 6
#: The commit a fix under way began from; the file is there only while one is.
UNDER_WAY = ".harness/one-pass-fix-under-way.json"
#: What the run's log and transcript say when a pass ran; the audit's switch-firing check reads it.
SAID = "Every locked test passes, so the review findings went to one fixer each, not to a new plan"
RECORD_KIND = "one_pass_when_green"
#: How the release names a finding whose kept fix nothing checked, and the adopted advice of a pass.
GIVEN_AT_RELEASE = "A review finding had one fix while every locked test passed, and was not reviewed again"
ADVICE_GIVEN = "Adopted specialist advice found not built had one fix while every locked test passed, not checked again"
ADVICE_LEFT = "Adopted specialist advice not built, and not sent back because every locked test passes"

WHAT_IS_WANTED = ("Every locked test passes on the product as it is, and every one must still pass after the change. Make "
                  "the smallest change that answers the finding, only in the files named here, and keep everything else "
                  "these files do. The finding is a reviewer's reading of the code, not a measurement: where the code "
                  "does not have the fault, give the file back unchanged.")


def enabled() -> bool:
    return is_on("GREEN_PRODUCT_IN_ONE_PASS", ON_BY_DEFAULT)


@dataclass(frozen=True)
class Finding:
    """A finding to answer: the reviewer's words, what it asks for, and the product's files it names."""

    text: str
    wanted: str = ""
    files: tuple[str, ...] = ()
    advice: bool = False


@dataclass(frozen=True)
class Outcome:
    finding: Finding
    became: str
    why: str


class _NotGuarded(Exception):
    """A fix could not be measured against a green product, or could not be put back: the pass answers nothing."""


def _flat(text: Any) -> str:
    return " ".join(str(text or "").split())


def green(state: Any) -> bool:
    """Whether the locked suite's last run passed every criterion due, and the product started. Never raises."""
    try:
        from app.acceptance import suite
        from app.graph.acceptance_nodes import due_criteria_failing

        root = state["repository"].root_path
        saved = suite.last_result(root) or {}
        return (suite.is_locked(root) and bool(saved.get("ran")) and int(saved.get("passed") or 0) > 0
                and not str(saved.get("problem") or "") and not due_criteria_failing(state))
    except Exception as error:  # noqa: BLE001 - what cannot be told is not green
        degraded("one_pass.green", error)
        return False


# --- the fix, and its put-back ---------------------------------------------------------

def files_named(text: str, affected: Iterable[str], root: str | Path) -> tuple[str, ...]:
    """The product's own files a finding names, those it lists as affected first; never the locked suite's."""
    from app.acceptance import suite
    from app.graph.hold_with_one_fixer import MOST_FILES, files_to_rewrite

    base = Path(root)
    project = (suite.location(root) or ("", ""))[0]
    locked = [path.relative_to(base).as_posix() for path in suite.suite_files(root) if path.is_relative_to(base)]
    found: list[str] = []
    for said in [*(str(path).strip().lstrip("/") for path in affected or ()), str(text or "")]:
        found += files_to_rewrite([said], root, project, locked)
    return tuple(dict.fromkeys(path for path in found if not path.startswith("docs/")))[:MOST_FILES]


def the_defect(finding: Finding, owner: str) -> Any:
    from app.agents.specialists import ReportedDefect

    return ReportedDefect(
        description=f"{'Adopted advice' if finding.advice else 'Review finding'}: {finding.text}"[:3_000],
        severity="major",
        reproduction_steps=f"Read {', '.join(finding.files)}.",
        expected_behavior=" ".join(part for part in (finding.wanted, WHAT_IS_WANTED) if part),
        actual_behavior=finding.text[:3_000],
        affected_files=list(finding.files),
        owner=owner,
    )


def _changed_besides(root: str, files: Sequence[str]) -> list[str]:
    """The product's files that differ from the last commit and are not among `files`."""
    from app import ci

    status = ci._git(root, "status", "--porcelain", "-z", "--untracked-files=all", "--", ".", *ci.NOT_THE_PRODUCT)
    if status is None or status.returncode != 0:
        raise _NotGuarded("git could not say what the fix changed")
    changed = [entry[3:] for entry in status.stdout.split("\0") if len(entry) > 3]
    return [path for path in changed if path not in files]


def _failing(snapshot: Any) -> set[str]:
    return {f"{kind}: {name}" for kind, tests in (("unit", snapshot.unit), ("acceptance", snapshot.acceptance))
            for name, outcome in tests.items() if outcome == "failed"}


def _what_turned_red(root: str, base: str, before: Any) -> tuple[list[str], Any]:
    """(why the product is not as green as `before`, [] when it is; the measurement after the fix).

    A test ruled wrong, or seen passing and failing on one product, is counted against no fix; a few broken locked
    tests are run again first, as for every fix."""
    from app import ci
    from app.graph import broken_tests_run_again, engineering, ruled_wrong
    from app.stacks import production_build

    after = ci.take(root, f"after {FIX_STAGE}")
    for what, why in (("the harness could not measure it", after.unmeasured),
                      ("the product does not start after it", after.problem),
                      ("it could not be measured", ci.reached_no_test_and_said_no_cause(before, after)),
                      ("its dependencies", engineering.what_the_fix_did_to_the_install(root, base)
                       or engineering.manifests_the_fix_left_unreadable(root, base))):
        if why:
            return [f"{what}: {_flat(why)[:400]}"], after
    lost = broken_tests_run_again.without_the_unstable(root, ruled_wrong.still_counted(root, ci.regressions(before, after)))
    lost = broken_tests_run_again.what_it_broke(root, base, lost, after, before.product)
    new = sorted(_failing(after) - _failing(before) - set(lost))
    lost += broken_tests_run_again.without_the_unstable(root, ruled_wrong.still_counted(root, new))
    if not lost and (build := production_build.failure(root)):
        return [f"the product no longer builds: {_flat(build)[:400]}"], after
    return lost, after


def _measured_as_it_is(root: str) -> None:
    """What the suite last said is said of the product as it is now."""
    from app.acceptance import suite
    from app.acceptance.unstable import unchanged_since_the_suite_measured

    if not unchanged_since_the_suite_measured(root):
        suite.run(root)


def _put_back(root: str, base: str) -> None:
    """The product exactly as it was at `base`."""
    from app import ci

    if not (ci.revert_to(root, base) or ci.revert_to(root, base)):
        raise _NotGuarded("a fix could not be put back")
    (Path(root) / UNDER_WAY).unlink(missing_ok=True)


def put_back_a_fix_cut_short(root: str | Path) -> bool:
    """Take back a fix a killed process left half made; whether there was one. Never raises.

    Only while the last commit is still the one the fix began from: a fix is committed when it is kept, so a later
    commit is work of its own."""
    from app import ci

    note = Path(root) / UNDER_WAY
    if not note.is_file():
        return False
    try:
        base = str(json.loads(note.read_text(encoding="utf-8")).get("base") or "")
        if base and ci.head(root) == base:
            logger.warning("A fix on a green product was cut short; the product is put back as it was before it")
            if not ci.revert_to(root, base):
                return False
        note.unlink(missing_ok=True)
        return True
    except Exception as error:  # noqa: BLE001 - the next measurement judges what is there
        degraded("one_pass.cut_short", error)
        return False


def _checked(finding: Finding, changed: Sequence[str], before: Mapping[str, str], root: str) -> tuple[str, str]:
    """(what became of a finding whose fix was kept, why), by the code it quoted from its files."""
    from app.agents.data_loss_findings import says_stored_data_is_destroyed
    from app.graph import review_after_escalation as checks

    about = [SimpleNamespace(file=path, problem=finding.text) for path in finding.files]
    quoted = {id(one): checks.quoted_code(one, before) for one in about}
    about = [one for one in about if one.file in changed or quoted[id(one)]]
    found = checks.measured_after_the_pass(about, [one.file for one in about], quoted, before, root).values()
    if checks.STILL_THERE in found:
        return OPEN, "its one fix was kept, and the code it names is still there"
    if checks.CLOSED_BY_ITS_CHECK in found:
        return FIXED, f"fixed in {', '.join(changed)}; the code it quoted is gone"
    if says_stored_data_is_destroyed(f"{finding.text} {finding.wanted}"):
        return OPEN, "its one fix was kept, but nothing shows that stored data is safe now"
    return GIVEN, f"one fix in {', '.join(changed)} was kept; nothing checked it again"


def _one_fix(state: Any, root: str, finding: Finding, rewrite: Callable[[Finding], list[str]]) -> Outcome:
    from app import ci
    from app.graph import engineering

    base = engineering.before_a_fix(root, FIX_STAGE)
    before = ci.load(root, "latest")
    if not base or before is None or before.commit != base or not green(state):
        raise _NotGuarded("the product was not measured green before the fix")
    sources = {path: (Path(root) / path).read_text(encoding="utf-8", errors="replace") for path in finding.files}
    note = Path(root) / UNDER_WAY
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text(json.dumps({"base": base}), encoding="utf-8")
    try:
        changed = rewrite(finding)
        outside = _changed_besides(root, finding.files)
        red, after = ([f"it changed files the finding does not name: {', '.join(outside[:3])}"], None) if outside else (
            _what_turned_red(root, base, before) if changed else ([], None))
        if changed and not red:
            # Committed first, and the measurement saved with the commit it measured.
            commit = ci.commit(root, f"Fix: {finding.text[:60]}")
            if not commit:
                raise _NotGuarded("a kept fix could not be committed")
            after.commit = commit
            ci.save(root, after)
            note.unlink(missing_ok=True)
            return Outcome(finding, *_checked(finding, changed, sources, root))
    except BaseException:  # a stopped run too: nothing half made or unmeasured is left in the product
        _put_back(root, base)
        raise
    _put_back(root, base)
    _measured_as_it_is(root)
    if not red:
        return Outcome(finding, OPEN, "its one fixer changed nothing")
    logger.warning("A fix on a green product was put back: %s", "; ".join(red[:3]))
    return Outcome(finding, OPEN, f"its one fix was put back: {'; '.join(red[:3])}"[:600])


def _the_rewrite(state: Any, ctx: Any, root: str) -> Callable[[Finding], list[str]] | None:
    """One fixer on the run's build model, held to its finding's files; None with no model to ask."""
    from app.graph import engineering
    from app.graph.escalation import _the_fixer_s_model
    from app.graph.rewritten_fixes import fix_by_rewriting

    model = _the_fixer_s_model(state, ctx)
    if model is None:
        return None

    def rewrite(finding: Finding) -> list[str]:
        output = fix_by_rewriting(
            the_defect(finding, engineering.owner_of_the_file(state, finding.files[0])), root, model,
            specification=state.get("technical_specification"),
            stack=getattr(state.get("stack_selection"), "technology_stack", None), files=list(finding.files),
            may_write=lambda path: path in finding.files, may_name_another=False)
        return list(getattr(output, "changed_files", None) or [])

    return rewrite


def over(state: Any, ctx: Any, findings: Sequence[Finding]) -> list[Outcome] | None:
    """What became of each finding, one fixer each; None when the product is not green or a fix could not be guarded:
    then the run goes on as with the switch off. Raises only what stops the run."""
    if not enabled() or not green(state):
        return None
    root = state["repository"].root_path
    outcomes: list[Outcome] = []
    try:
        rewrite, given = None, 0
        for finding in findings:
            if not finding.files:
                outcomes.append(Outcome(finding, OPEN, "it names no file of the product"))
            elif given >= MOST_FIXERS:
                outcomes.append(Outcome(finding, OPEN, f"{MOST_FIXERS} findings before it had a fixer"))
            else:
                rewrite = rewrite or _the_rewrite(state, ctx, root)
                if rewrite is None:
                    return None
                given += 1
                outcomes.append(_one_fix(state, root, finding, rewrite))
    except Exception as error:  # noqa: BLE001 - the findings go to the lead, as before
        from app.models.call_gate import raise_if_the_run_stopped

        raise_if_the_run_stopped(error)
        degraded("one_pass", error)
        _measured_as_it_is(root)
        return None
    if not green(state):
        logger.warning("The product is not green after its one pass; the sprint goes on as before")
        return None
    if outcomes:
        message = f"{SAID}: " + ", ".join(
            f"{sum(1 for one in outcomes if one.became == kind)} {kind}" for kind in (FIXED, GIVEN, OPEN))
        logger.info(message)
        try:
            from app.observability.transcript import _run_id_from_config, record

            record(_run_id_from_config(), FIX_STAGE, RECORD_KIND, message=message,
                   sprint=state.get("current_sprint_index", 0))
        except Exception as error:  # noqa: BLE001 - the pass stands whether or not it is recorded
            degraded("record.one_pass", error)
    return outcomes


# --- the findings of a sprint, and what is recorded of them ----------------------------------

def _to_answer(state: Any, findings: Iterable[Mapping[str, Any]]) -> list[Finding]:
    """One `Finding` per thing said, with the files the reviews listed for it; what another said already is not repeated."""
    from app.agents.repeated_findings import same_finding

    affected = {_flat(getattr(one, "description", "")): getattr(one, "affected_files", None) or []
                for review in (state.get("security_review"), state.get("milestone_review"))
                for one in getattr(review, "findings", None) or []}
    root = state["repository"].root_path
    chosen: list[Finding] = []
    for finding in findings:
        text, wanted = _flat(finding.get("description")), _flat(finding.get("remediation"))
        if text and not any(same_finding(text, one.text) for one in chosen):
            chosen.append(Finding(text, wanted, files_named(f"{text} {wanted}", affected.get(text, ()), root)))
    return chosen


def with_marks(findings: Iterable[Any] | None, outcomes: Iterable[Outcome]) -> list[Any]:
    """`findings` of the Sprint Record, each that was in the pass marked with what became of it."""
    from app.agents.repeated_findings import same_finding

    answered = [one for one in outcomes if not one.finding.advice]
    out: list[Any] = []
    for finding in findings or ():
        one = next((one for one in answered if isinstance(finding, Mapping) and finding.get("gating")
                    and same_finding(_flat(finding.get("description")), one.finding.text)), None)
        out.append(finding if one is None else {**finding, MARK: {"became": one.became, "why": one.why}})
    return out


def _decided(state: Any, update: dict[str, Any], outcomes: Sequence[Outcome]) -> None:
    from app.decisions import record_decision

    if outcomes:
        record_decision(
            state, update, point="one_pass",
            question="Every locked test passes and the reviews still find this: plan the sprint again, or go on?",
            options=["plan the sprint again", "one fixer for each finding, then go on"],
            decision="one fixer for each finding, then go on",
            rationale="\n".join(f"- {one.became}: {one.finding.text[:400]} ({one.why})" for one in outcomes))


def at_the_milestone(state: Any, ctx: Any, review: Any) -> tuple[dict[str, Any], dict[str, Any]] | None:
    """(the state after the pass, what the node must record) in place of a send-back; None when there is no pass.

    `state` holds this review's findings already. A review that blocks the sprint, or asks for changes and names none,
    is the node's own to answer."""
    if not enabled() or review.status == "blocked" or (review.status == "changes_required" and not review.findings):
        return None
    from app.agents.advice_review import item_owed, owed_and_not_built
    from app.graph.workflow import _this_review_s_advice_findings
    from app.sprint.review_rounds import from_the_last_review

    recorded = list(state.get("sprint_findings") or [])
    standing = [finding for finding, stands in zip(recorded, from_the_last_review(recorded, state.get("sprint_reviews")))
                if stands and finding.get("gating") and finding.get("source") != "advice"]
    advice = _this_review_s_advice_findings(state)
    owed, _ = owed_and_not_built(advice, sent_back=state.get("advice_sent_back") or [],
                                 declined=state.get("advice_declined") or {})
    root = state["repository"].root_path
    outcomes = over(state, ctx, [
        *_to_answer({**state, "milestone_review": review}, standing),
        *(Finding(line, files=files_named(line, (), root), advice=True) for line in owed)])
    if outcomes is None:
        return None
    noted: dict[str, Any] = {}
    if outcomes:
        noted.update(sprint_findings=with_marks(recorded, outcomes), sprint_reviews=list(state.get("sprint_reviews") or []))
        _decided(state, noted, outcomes)
    if owed:
        handled = {item_owed(line) for line in owed}
        sprint = int(state.get("current_sprint_index", 0) or 0) + 1
        noted["advice_sent_back"] = [*(state.get("advice_sent_back") or []), *sorted(handled)]
        noted["advice_open_gaps"] = [*(state.get("advice_open_gaps") or []), *(
            f"{ADVICE_LEFT if one.became == OPEN else ADVICE_GIVEN} (sprint {sprint}): {one.finding.text}"
            for one in outcomes if one.finding.advice)]
        # Answered here: nothing of them is left for the node's own send-back.
        advice = {role: [line for line in lines if item_owed(line) not in handled] for role, lines in advice.items()}
    return {**state, **noted, "advice_findings": advice}, noted


def in_place_of_the_hold(state: Any, ctx: Any) -> dict[str, Any] | None:
    """What the release records when it does not hold for review findings: each has had its one fixer, now or at the
    milestone. None when there is no pass: the release holds, as before."""
    if not enabled():
        return None
    from app.agents.data_loss_findings import says_stored_data_is_destroyed
    from app.graph.open_findings_at_release import _STILL_OPEN, _the_sprint_released

    still_open = [finding for finding in (_the_sprint_released(state) or {}).get("findings") or ()
                  if finding.get("disposition") in _STILL_OPEN and finding.get("source") != "advice" and MARK not in finding
                  and (finding.get("gating") or says_stored_data_is_destroyed(_flat(finding.get("description"))))]
    outcomes = over(state, ctx, _to_answer(state, still_open))
    if not outcomes:
        return None if outcomes is None else {}
    update: dict[str, Any] = {"sprint_findings": with_marks(state.get("sprint_findings"), outcomes)}
    if state.get("sprint_attempts"):
        update["sprint_attempts"] = [
            {**attempt, "findings": [
                {**one, "disposition": disposition(one) or one.get("disposition")} if MARK in one else one
                for one in with_marks(attempt.get("findings"), outcomes)]} if attempt.get("findings") else attempt
            for attempt in state["sprint_attempts"]]
    _decided(state, update, outcomes)
    return update


def at_release(state: Mapping[str, Any]) -> list[str]:
    """One note per finding whose kept fix nothing checked again; those left open have the release's own line.
    Never raises."""
    try:
        from app.graph.open_findings_at_release import _the_sprint_released

        return [f"{GIVEN_AT_RELEASE} ({finding.get('source')} review, [{finding.get('severity')}]): "
                f"{_flat(finding.get('description'))}"[:900]
                for finding in (_the_sprint_released(state) or {}).get("findings") or ()
                if became(finding) == GIVEN]
    except Exception as error:  # noqa: BLE001 - the release goes on with the gaps it has
        degraded("one_pass.at_release", error)
        return []


__all__ = ["ADVICE_GIVEN", "ADVICE_LEFT", "FIXED", "GIVEN", "GIVEN_AT_RELEASE", "MOST_FIXERS", "OPEN", "SAID",
           "UNDER_WAY", "Finding", "Outcome", "at_release", "at_the_milestone", "enabled", "files_named",
           "green", "in_place_of_the_hold", "over", "put_back_a_fix_cut_short", "the_defect", "with_marks"]


declare_switch("GREEN_PRODUCT_IN_ONE_PASS", "Efficiency", signal=SAID, record=RECORD_KIND, review_by="2027-01-31")
