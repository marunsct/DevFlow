"""A finding closes on a check; a work order on a proof (plan item 3, arm C; `FINDINGS_CLOSE_ON_A_FAILING_CHECK`).

Measured over a week of runs (quality-plateau review 4.3): 1,695 defects raised, 707 fixed (42%), 934 left open
(55%), 167 fixes put back; of about 5,300 fix-stage minutes, 762 (14%) ended in a fix. A sample of the findings that
made a run "known defects" showed three kinds again and again: "work order N of the milestone was not performed" (the
planned repair never made, and nothing checked it was), a true finding nobody could close, and a finding against a
rule the specification invented (a "forbidden" route, an error wording) while the product was fine. Industry harnesses
converge on one answer (research F6): a finding is an executable failing check, closed by running it.

With the switch on:

1. A gating finding (blocking or major) of the code review or the milestone review carries a check
   (`app.agents.finding_check.FindingCheck`): a command, an HTTP request with the status and text a correct product
   answers, or a test command. The harness runs it once against the product - commands through the sandbox runner,
   requests through the pack's probe runner as the interface-contract probe sends them. A finding whose check does
   not fail now, that gives no check that runs, or whose check quotes neither the brief nor the interface contract,
   becomes a note: recorded with its reason (`.harness/finding-checks.jsonl`, the defect ledger), never a defect and
   never a send-back.
2. A defect raised from a failing check carries it in its evidence; its fixer is shown it first; each test round runs
   it again and the defect closes when it passes and the locked suite holds (no due criterion failing beyond those
   other open defects name). Fix rounds stop when two consecutive rounds change no test's or check's state.
3. Before the milestone review, each work order's stated change is looked for in the workspace: the files it names
   are there and changed this sprint, and the names its interfaces state are in them. An order not performed is sent
   back once, then recorded.

The design review is not judged here: no product exists for a check to run against before the code.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import shlex
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Sequence

from app.observability.degraded import degraded
from app.switches import declare_switch, is_on

logger = logging.getLogger(__name__)

NAME = "FINDINGS_CLOSE_ON_A_FAILING_CHECK"
#: Off in code like every switch; the compose file and each run's own setting decide.
ON_BY_DEFAULT = False
#: What the admin page says this switch does.
explanation = ("A blocking or major review finding carries a check the harness runs once on the product; one that "
               "does not fail now, cannot run or quotes neither the brief nor the interface is recorded as a note. A "
               "defect raised from a failing check closes when it passes; fix rounds stop when two change no test's "
               "or check's state; each work order's stated change is looked for before the milestone review.")
#: How each record of a judged finding begins; the switch-firing check reads it.
SAID = "A gating review finding was judged by the check it carries"

#: The transcript record of each judgement; its `message` begins with `SAID`.
RECORD_KIND = "finding_check"
#: Every judgement, closure and work-order proof of the run, one JSON object a line.
RECORD = ".harness/finding-checks.jsonl"
#: Each test round's state of every test and check, compared across rounds.
ROUNDS = ".harness/finding-check-rounds.json"
#: The work orders sent back as not performed, and those recorded after their one send-back.
ORDERS = ".harness/work-order-proofs.json"

#: Why a gating finding became a note.
NO_CHECK = "it gives no check"
CANNOT_RUN = "its check could not run"
PASSES_NOW = "its check passes now"
NOT_THE_BRIEF = "its check quotes neither the brief nor the interface"
REASONS = (NO_CHECK, CANNOT_RUN, PASSES_NOW, NOT_THE_BRIEF)

#: What ends an attempt whose fix rounds change nothing.
NOTHING_CHANGED = "two fix rounds in a row changed no test's or check's state, so the attempt ends"

#: Checks one review runs at most; one test round re-runs at most as many open defects' checks. A check that sends a
#: request starts the product, so each costs its start.
MOST_CHECKS = 6
#: A quote shorter than this many words holds no rule.
LEAST_QUOTE_WORDS = 4
#: The share of a quote's three-word runs found in one source for it to be that source's words.
QUOTE_SHARE = 0.8
#: Exit codes a shell gives a program it could not find or run: the check could not run, the product said nothing.
_NOT_RUN = (126, 127)
_NOT_FOUND = re.compile(r"command not found|no such file or directory|not recognized as|executable file not found",
                        re.I)
_GATING = frozenset({"blocking", "major"})


def enabled() -> bool:
    return is_on(NAME, ON_BY_DEFAULT)


# --- the check, run once -----------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Outcome:
    """One run of a check: whether it ran at all, whether a correct product's answer came back, and what came back."""

    ran: bool
    passed: bool = False
    said: str = ""


@dataclass(frozen=True)
class Verdict:
    """What a gating finding is, judged by its check: failing now (a defect) or a note, with why and what it showed."""

    failing: bool
    reason: str = ""
    said: str = ""
    check: dict[str, Any] | None = None


def _plain(text: Any) -> str:
    return " ".join(re.sub(r"[^0-9a-z]+", " ", str(text or "").lower()).split())


def _runs_of_three(words: Sequence[str]) -> set[tuple[str, ...]]:
    return {tuple(words[i:i + 3]) for i in range(max(0, len(words) - 2))}


def quoted_from(quote: Any, sources: Iterable[Any]) -> bool:
    """Whether `quote` is one of `sources`' own sentences: found whole, each part of an elided quote found, or most of
    its three-word runs found in one source. Pure.

    A quote of fewer than four words holds no rule and is no quote."""
    words = _plain(quote).split()
    if len(words) < LEAST_QUOTE_WORDS:
        return False
    texts = [_plain(source) for source in sources if str(source or "").strip()]
    parts = [_plain(part) for part in re.split(r"\.\.\.|…|\[\.\.\.\]", str(quote or "")) if _plain(part)]
    for text in texts:
        if all(part in text for part in parts):
            return True
        runs = _runs_of_three(words)
        if runs and len(runs & _runs_of_three(text.split())) / len(runs) >= QUOTE_SHARE:
            return True
    return False


def _project(root: Path) -> tuple[Any, str]:
    """(the run's stack pack, its project folder name) - (None, the pinned folder or "") when no pack fits."""
    from app.acceptance import interface_contract as ic
    from app.stacks import contract

    found = contract.the_pack(root)
    if found:
        return found[0], str((found[1] or {}).get("project") or "")
    return None, ic._the_folder_the_run_pinned(root)  # noqa: SLF001 - the contract's own reading of the folder


def _body(text: str) -> Any:
    """A JSON body as the value it holds; text that is not JSON as it was; None for none."""
    if not str(text or "").strip():
        return None
    try:
        return json.loads(text)
    except ValueError:
        return text


def _unsigned(check: Any) -> bool:
    """A request whose correct answer is a sign-in refusal is sent signed out, as the contract probe sends one."""
    return check.expect_status in (401, 403)


_PYTEST_TAIL = '''

FINDING_CHECKS = json.loads(%r)


@pytest.mark.parametrize("check", FINDING_CHECKS, ids=[check["id"] for check in FINDING_CHECKS])
def test_finding_check(check, base_url):
    extra = {} if check["unsigned"] else _signed_in(base_url)
    status, raw = _call(base_url, check["method"], check["path"], check["body"], extra)
    text = (raw or b"").decode("utf-8", "replace")
    said = " It said: " + " ".join(text[:300].split())
    if check["status"]:
        assert status == check["status"], f"Received: {status}." + said
    if check["output"]:
        assert check["output"] in text, f"Received: {status}." + said
'''


def _case(number: int, check: Any) -> dict[str, Any]:
    return {"id": f"finding check {number}: {check.method or 'GET'} {check.path}", "method": check.method or "GET",
            "path": check.path or "/", "body": _body(check.body), "status": check.expect_status or 0,
            "output": check.expect_output or "", "unsigned": _unsigned(check)}


def pytest_finding_checks(checks: list[Any], plan: dict[str, Any] | None = None) -> str:
    """A pytest module sending each request, held to its status and text; signed in as the contract probe signs in."""
    from app.acceptance import interface_contract as ic

    cases = [_case(n, c) for n, c in enumerate(checks, start=1)]
    return ic._pytest_module([], plan) + _PYTEST_TAIL % json.dumps(cases)  # noqa: SLF001 - its sign-in and call


def playwright_finding_checks(checks: list[Any], plan: dict[str, Any] | None = None) -> str:
    """A Playwright spec sending each request, held to its status and text; signed in as the contract probe signs in."""
    from app.acceptance import interface_contract as ic

    tests = []
    for number, check in enumerate(checks, start=1):
        case = _case(number, check)
        signed = "" if case["unsigned"] else "headers: await signedIn(request), "
        data = "" if case["body"] is None else f"data: {json.dumps(case['body'])}, "
        tests.append(
            f"test({json.dumps(case['id'])}, async ({{ request }}) => {{\n"
            f"  const answer = await request.fetch({json.dumps(case['path'])}, {{ method: {json.dumps(case['method'])}, "
            f"{data}{signed}failOnStatusCode: false }});\n"
            "  const text = await answer.text();\n"
            f"  const said = {json.dumps(ic.IT_SAID)} + text.slice(0, 300).replace(/\\s+/g, ' ');\n"
            + (f"  expect(answer.status(), said).toBe({case['status']});\n" if case["status"] else "")
            + (f"  expect(text, said).toContain({json.dumps(case['output'])});\n" if case["output"] else "")
            + "});\n"
        )
    source = "import { test, expect } from '@playwright/test';\n\n" + "\n".join(tests)
    if plan is None:
        return source.replace("headers: await signedIn(request), ", "")
    return ic._with_sign_in_js(source, plan)  # noqa: SLF001 - the contract probe's own sign-in


_GENERATORS: dict[str, Callable[..., str]] = {"pytest": pytest_finding_checks, "playwright": playwright_finding_checks}


def _a_request(check: Any, root: Path, run: Any) -> Outcome:
    from functools import partial

    from app.acceptance import interface_contract as ic

    pack, project = _project(root)
    name = str(getattr(pack, "probe_runner", "") or "")
    probe = ic.PROBE_RUNNERS.get(name)
    if probe is None or name not in _GENERATORS:
        return Outcome(False, said="no runner on this stack sends a request to the product")
    plan = ic.sign_in_plan(ic.the_locked_contract(root), ic.bodies_for_the_probes(root))
    report = ic._the_probe_s_report(  # noqa: SLF001 - the contract probe's own way of sending requests
        root / project, project, {**probe, "finding_check": partial(_GENERATORS[name], plan=plan)}, [check], run,
        "finding_check")
    test = next((t for t in (getattr(report, "tests", None) or []) if "finding check 1" in str(t.name)), None)
    if test is None or test.outcome not in ("passed", "failed"):
        return Outcome(False, said="the request's report holds no outcome")
    said = " ".join(str(test.message or "").split())[:400]
    return Outcome(True, passed=test.outcome == "passed", said=said)


def _a_command(check: Any, root: Path, run: Any) -> Outcome:
    from app.acceptance import interface_contract as ic

    try:
        argv = shlex.split(str(check.command or ""))
    except ValueError:
        return Outcome(False, said="the command does not read as a program and its arguments")
    if not argv:
        return Outcome(False, said="no command was given")
    run_as, names = ic._the_product_s_program(root)  # noqa: SLF001 - the program as the contract's commands run it
    if run_as and argv[0] in names:
        argv = [*run_as, *argv[1:]]
    _, project = _project(root)
    before = ic._what_git_sees_changed(root)  # noqa: SLF001
    try:
        outcome = run(argv, "test", project) or {}
    except Exception as error:  # noqa: BLE001 - a command the sandbox refuses could not run
        return Outcome(False, said=f"the sandbox did not run it: {' '.join(str(error).split())[:200]}")
    finally:
        ic._put_back_what_the_commands_wrote(root, before)  # noqa: SLF001 - the check leaves the product as it found it
    printed = f"{outcome.get('stdout') or ''}\n{outcome.get('stderr') or ''}"
    if "returncode" not in outcome:
        return Outcome(False, said=" ".join(str(outcome.get("error") or "no exit code").split())[:200])
    try:
        code = int(str(outcome.get("returncode")))
    except ValueError:
        return Outcome(False, said="no exit code")
    if code in _NOT_RUN or (code != 0 and _NOT_FOUND.search(printed) and argv[0] in printed):
        return Outcome(False, said=f"exit {code}: {' '.join(printed.split())[:200]}")
    wanted = check.expect_exit if check.expect_exit is not None else 0
    passed = code == wanted and (not check.expect_output or check.expect_output in printed)
    return Outcome(True, passed=passed, said=f"exit {code}: {' '.join(printed.split())[:300]}")


def run_check(check: Any, repo_root: str | Path, *, runner: Any = None) -> Outcome:
    """`check` run once against the product as it is now. Never raises: what cannot run says why."""
    try:
        from app.acceptance import suite

        root = Path(repo_root)
        run = runner or suite._sandbox_runner(root)  # noqa: SLF001 - the suite's own runner
        if check.kind == "http":
            if not str(check.path or "").startswith("/") or not (check.expect_status or check.expect_output):
                return Outcome(False, said="a request needs a path and the status or text a correct product answers")
            return _a_request(check, root, run)
        return _a_command(check, root, run)
    except Exception as error:  # noqa: BLE001 - a check that cannot run judges nothing
        degraded("findings_on_a_check.run", error)
        return Outcome(False, said="the check could not be run")


def check_key(check: Any) -> str:
    """A check's stable id: the same check in any round has the same key."""
    data = check.model_dump() if hasattr(check, "model_dump") else dict(check or {})
    data.pop("quote", None)
    return hashlib.sha1(json.dumps(data, sort_keys=True).encode()).hexdigest()[:10]


def judged(check: Any, repo_root: str | Path, brief: str, interface: Sequence[str], *, runner: Any = None) -> Verdict:
    """A gating finding's check judged: failing now, or a note and why. Runs the check at most once."""
    from app.agents.finding_check import FindingCheck

    if not isinstance(check, FindingCheck):
        return Verdict(False, NO_CHECK)
    data = check.model_dump()
    if not quoted_from(check.quote, [brief, *interface]):
        return Verdict(False, NOT_THE_BRIEF, check=data)
    outcome = run_check(check, repo_root, runner=runner)
    if not outcome.ran:
        return Verdict(False, CANNOT_RUN, outcome.said, data)
    if outcome.passed:
        return Verdict(False, PASSES_NOW, outcome.said, data)
    return Verdict(True, "", outcome.said, data)


# --- what the judgement reads, and where it is kept -------------------------------------------------------------

def the_interface(state: Any, repo_root: str | Path) -> list[str]:
    """The interface a check may quote: the locked contract's lines and the specification's interface and contracts."""
    lines: list[str] = []
    try:
        from app.acceptance import interface_contract as ic

        lines += [str(check.line) for check in ic.the_locked_contract(Path(repo_root))]
    except Exception:  # noqa: BLE001 - no contract read is none to quote
        pass
    specification = state.get("technical_specification") if hasattr(state, "get") else None
    for field in ("api_and_event_contracts", "interface_design"):
        lines += [str(entry) for entry in getattr(specification, field, None) or [] if str(entry).strip()]
    return lines


def _brief(state: Any) -> str:
    from app.graph.specification_consistency import the_brief

    return the_brief(state)


def _write(repo_root: str | Path, row: dict[str, Any]) -> None:
    try:
        path = Path(repo_root) / RECORD
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as out:
            out.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()), **row}) + "\n")
    except OSError as error:
        degraded("findings_on_a_check.record", error)


def recorded(repo_root: str | Path) -> list[dict[str, Any]]:
    """Every row of the run's record, oldest first; [] when none."""
    rows = []
    try:
        for line in (Path(repo_root) / RECORD).read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict):
                rows.append(row)
    except OSError:
        pass
    return rows


def _noted(event: str, stage: str, description: str, source: str, *, sprint: int = 0, round_: int | None = None,
           **fields: Any) -> None:
    from types import SimpleNamespace

    from app.observability import defect_ledger

    defect_ledger.note(event, stage, defect=SimpleNamespace(description=description, source=source, owner=""),
                       round_=round_, sprint=sprint, **fields)


def _judged_and_recorded(finding_text: str, check: Any, state: Any, repo_root: str | Path, source: str, stage: str,
                         review_round: int, runner: Any) -> Verdict:
    from app.observability import defect_ledger

    sprint = int(state.get("current_sprint_index", 0) or 0)
    verdict = judged(check, repo_root, _brief(state), the_interface(state, repo_root), runner=runner)
    _write(repo_root, {"said": SAID, "source": source, "sprint": sprint, "round": review_round,
                       "finding": finding_text[:400], "check": verdict.check,
                       "key": check_key(verdict.check) if verdict.check else "",
                       "verdict": "fails now" if verdict.failing else "note", "reason": verdict.reason,
                       "observed": verdict.said[:400]})
    try:
        from app.observability.transcript import _run_id_from_config, record

        record(_run_id_from_config(), stage, RECORD_KIND, source=source,
               message=f"{SAID}: " + ("it fails now" if verdict.failing else f"a note, {verdict.reason}"),
               finding=finding_text[:300], check=verdict.check, observed=verdict.said[:300])
    except Exception:  # noqa: BLE001 - a record must never fail the review it records
        pass
    if verdict.failing:
        _noted(defect_ledger.FINDING_CHECK_FAILS, stage, finding_text, source, sprint=sprint, round_=review_round,
               detail=verdict.said)
    else:
        _noted(defect_ledger.FINDING_MADE_A_NOTE, stage, finding_text, source, sprint=sprint, round_=review_round,
               detail=verdict.said, reason=verdict.reason)
    return verdict


# --- 1. the reviewers -------------------------------------------------------------------------------------------

def with_checks_asked(request: dict[str, Any]) -> dict[str, Any]:
    """A reviewer's request asking each gating finding for its check; as it was when the switch is off."""
    if not enabled():
        return request
    from app.agents.finding_check import ASKED

    messages = request.get("messages") or []
    if messages and isinstance(messages[-1].get("content"), str):
        messages[-1]["content"] += "\n\n--- Each blocking or major finding carries a check ---\n" + ASKED + "\n"
    return request


def code_review_schema(base: type) -> type:
    """The code reviewer's answer schema: with each finding's check when the switch is on, else `base`."""
    if not enabled():
        return base
    from app.agents.finding_check import CodeReviewOutput

    return CodeReviewOutput


def milestone_review_schema(base: type) -> type:
    """The milestone reviewer's answer schema: with each finding's check when the switch is on, else `base`."""
    if not enabled():
        return base
    from app.agents.finding_check import MilestoneReviewOutput

    return MilestoneReviewOutput


def code_review_shown(state: Any, shown: list[tuple[Any, str]], *, runner: Any = None,
                      stage: str = "code_review") -> tuple[list[tuple[Any, str]], dict[int, dict[str, Any]]]:
    """(`shown` with each finding nothing measured shown by its own check when that fails now; the evidence each such
    finding's defect carries, by the finding's id). As it came when the switch is off.

    A finding a test or a check already shows is a defect as before. One nothing shows is one only when its own check
    fails now; else it stays advice, its reason recorded."""
    if not enabled():
        return shown, {}
    root = state["repository"].root_path
    out: list[tuple[Any, str]] = []
    carried: dict[int, dict[str, Any]] = {}
    ran = 0
    from app.agents.finding_check import check_of, rendered

    for finding, why in shown:
        if why:
            out.append((finding, why))
            continue
        text = " ".join(str(getattr(finding, "problem", "") or "").split())
        if ran >= MOST_CHECKS:
            out.append((finding, why))
            continue
        check = check_of(finding)
        ran += check is not None
        verdict = _judged_and_recorded(text, check, state, root, "code review", stage,
                                       int(state.get("test_round", 0) or 0), runner)
        if verdict.failing:
            out.append((finding, f"Its check fails now: {rendered(verdict.check)}. {verdict.said}".strip()))
            carried[id(finding)] = {"finding_check": verdict.check, "key": check_key(verdict.check)}
        else:
            out.append((finding, ""))
    return out, carried


def carrying(defect: Any, evidence: dict[str, Any] | None) -> Any:
    """`defect` with its check in its evidence; as it was when it has none."""
    if not evidence:
        return defect
    return defect.model_copy(update={"evidence": [*(getattr(defect, "evidence", None) or []), evidence]})


def milestone_findings_judged(review: Any, state: Any, repo_root: str | Path, review_round: int, *,
                              runner: Any = None) -> Any:
    """`review`, as the workflow's own schema, with each gating finding judged by its check (switch on).

    One whose check fails now keeps its severity, and its remediation starts from the check; one whose check does not
    fail now, cannot run, quotes neither the brief nor the interface, or that gives none, is recorded as a note: made
    minor, its reason before its description. Before judging, the checks of the sprint's earlier findings that failed
    are run again, and each that passes now is recorded closed. As it came when the switch is off."""
    from app.agents.finding_check import check_of, rendered, without_checks
    from app.agents.milestone_reviewer import MilestoneReviewOutput

    if review is None:
        return review
    if not enabled():
        return without_checks(review, MilestoneReviewOutput)
    try:
        _earlier_settled(state, repo_root, review_round, runner=runner)
        findings, ran = [], 0
        for finding in getattr(review, "findings", None) or []:
            if str(getattr(finding, "severity", "")) not in _GATING or ran >= MOST_CHECKS:
                findings.append(finding)
                continue
            check = check_of(finding)
            ran += check is not None
            verdict = _judged_and_recorded(" ".join(str(finding.description or "").split()), check, state, repo_root,
                                           "milestone review", "milestone_review", review_round, runner)
            if verdict.failing:
                finding = finding.model_copy(update={"required_remediation": (
                    f"Start from this check, which fails now and passes once this is fixed: {rendered(verdict.check)}."
                    + (f" Now: {verdict.said}" if verdict.said else "") + f"\n{finding.required_remediation}")})
            else:
                finding = finding.model_copy(update={
                    "severity": "minor",
                    "description": f"Recorded as a note, not a defect ({verdict.reason}): {finding.description}"})
            findings.append(finding)
        return without_checks(review.model_copy(update={"findings": findings}), MilestoneReviewOutput)
    except Exception as error:  # noqa: BLE001 - the review as written stands
        degraded("findings_on_a_check.milestone", error)
        return without_checks(review, MilestoneReviewOutput)


def _earlier_settled(state: Any, repo_root: str | Path, review_round: int, *, runner: Any = None) -> None:
    """Each check of this sprint's earlier milestone findings that failed, run again; one passing now recorded closed."""
    from app.agents.finding_check import FindingCheck
    from app.observability import defect_ledger

    sprint = int(state.get("current_sprint_index", 0) or 0)
    rows = recorded(repo_root)
    closed = {row.get("key") for row in rows if row.get("closed")}
    open_rows = {row["key"]: row for row in rows
                 if row.get("source") == "milestone review" and row.get("sprint") == sprint
                 and row.get("verdict") == "fails now" and row.get("key") and row["key"] not in closed}
    for key, row in list(open_rows.items())[:MOST_CHECKS]:
        try:
            check = FindingCheck.model_validate(row.get("check") or {})
        except Exception:  # noqa: BLE001
            continue
        outcome = run_check(check, repo_root, runner=runner)
        if outcome.ran and outcome.passed:
            _write(repo_root, {"source": "milestone review", "sprint": sprint, "round": review_round, "key": key,
                               "closed": True, "finding": row.get("finding", "")})
            _noted(defect_ledger.CLOSED_BY_ITS_CHECK, "milestone_review", str(row.get("finding") or ""),
                   "milestone review", sprint=sprint, round_=review_round, detail=outcome.said)


# --- 2. the fix visit and the rounds ----------------------------------------------------------------------------

def check_in(defect: Any) -> Any:
    """The check a defect carries in its evidence; None when it carries none."""
    from app.agents.finding_check import FindingCheck

    for record in getattr(defect, "evidence", None) or []:
        if isinstance(record, dict) and isinstance(record.get("finding_check"), dict):
            try:
                return FindingCheck.model_validate(record["finding_check"])
            except Exception:  # noqa: BLE001
                return None
    return None


def for_a_fixer(defect: Any) -> str:
    """The section a fixer reads first: the check that shows its defect, which must pass; "" when none or off."""
    if not enabled():
        return ""
    check = check_in(defect)
    if check is None:
        return ""
    from app.agents.finding_check import rendered

    return ("--- Start here: the check that shows this defect ---\n"
            f"{rendered(check)}.\nIt fails on the product now. The defect is closed when this check passes and the "
            "locked acceptance suite still passes; run it yourself before and after your change. It holds the product "
            f"to: \"{check.quote}\"\n\n")


def closed_by_their_checks(state: Any, cycle: Any, test_round: int, failing_due: Sequence[Any] = (), *,
                           runner: Any = None) -> tuple[Any, dict[str, bool]]:
    """(`cycle` with each open defect whose check passes now marked fixed, while the locked suite holds; each check run
    and whether it passed). As it came, and {}, when the switch is off.

    The suite holds when no due criterion fails beyond those other open defects name."""
    if not enabled() or cycle is None:
        return cycle, {}
    from app.agents.finding_check import rendered
    from app.observability import defect_ledger
    from app.sprint import mark_defect_fixed

    root = state["repository"].root_path
    failing = {str(entry.get("id") if isinstance(entry, Mapping) else getattr(entry, "id", entry))
               for entry in failing_due or ()}
    states: dict[str, bool] = {}
    ran = 0
    for index, defect in enumerate(list(cycle.defects)):
        if getattr(defect, "status", "") != "open" or ran >= MOST_CHECKS:
            continue
        check = check_in(defect)
        if check is None:
            continue
        ran += 1
        outcome = run_check(check, root, runner=runner)
        if not outcome.ran:
            continue
        states[check_key(check)] = outcome.passed
        if not outcome.passed:
            continue
        others = {str(c) for j, other in enumerate(cycle.defects)
                  if j != index and getattr(other, "status", "") == "open" for c in other.failing_criteria or ()}
        if not failing <= others:
            logger.info("Defect '%s': its check passes; the locked suite does not hold yet", defect.description[:80])
            continue
        try:
            cycle = mark_defect_fixed(cycle, index, regression_test=f"Its check: {rendered(check)}",
                                      verified_by="its check, run by the harness after this round's fixes",
                                      resolution=f"Its check passes in test round {test_round}: {outcome.said}"[:500])
        except ValueError as error:
            degraded("findings_on_a_check.close", error)
            continue
        _write(root, {"source": str(getattr(defect, "source", "") or ""), "key": check_key(check), "closed": True,
                      "round": test_round, "finding": str(defect.description)[:400]})
        defect_ledger.note(defect_ledger.CLOSED_BY_ITS_CHECK, f"test_round_{test_round}", defect=defect,
                           round_=test_round, index=index, sprint=state.get("current_sprint_index", 0),
                           detail=outcome.said)
    return cycle, states


def the_tests_now(repo_root: str | Path) -> dict[str, str]:
    """Each test's outcome as last measured: the locked suite's by its criteria, and the unit run's."""
    from app import ci
    from app.acceptance import suite

    found: dict[str, str] = {}
    for criterion in ((suite.last_result(repo_root) or {}).get("criteria") or {}).values():
        for test in (criterion or {}).get("tests") or []:
            name = str((test or {}).get("name") or "").strip()
            if name:
                found[f"acceptance: {name}"] = str((test or {}).get("outcome") or "")
    latest = ci.load(repo_root, "latest")
    for name, outcome in (getattr(latest, "unit", None) or {}).items():
        found[f"unit: {name}"] = str(outcome)
    return found


def state_fingerprint(tests: Mapping[str, str], checks: Mapping[str, bool]) -> str:
    """One fingerprint of every test's and check's state; "" when nothing was measured. Pure."""
    every = {**{str(k): str(v) for k, v in tests.items()},
             **{f"check: {k}": "passed" if v else "failed" for k, v in checks.items()}}
    if not every:
        return ""
    return hashlib.sha1(json.dumps(sorted(every.items())).encode()).hexdigest()[:16]


def two_rounds_changed_nothing(history: Sequence[Mapping[str, Any]], attempt: str, test_round: int,
                               fingerprint: str) -> bool:
    """Whether the two test rounds before `test_round` of this attempt measured the same state as it. Pure."""
    if not fingerprint:
        return False
    before = {int(row.get("round", -9)): row.get("fingerprint") for row in history if row.get("attempt") == attempt}
    return before.get(test_round - 1) == fingerprint and before.get(test_round - 2) == fingerprint


def rounds_changed_nothing(repo_root: str | Path, *, attempt: str, test_round: int,
                           checks: Mapping[str, bool] | None = None) -> bool:
    """Whether this test round, about to send open defects to another fix round, ends the attempt instead. Never
    raises. False when the switch is off. Notes this round's state either way; a round entered again answers as
    it did."""
    if not enabled():
        return False
    try:
        path = Path(repo_root) / ROUNDS
        try:
            history = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            history = []
        history = [row for row in history if isinstance(row, dict)]
        again = next((row for row in history if row.get("attempt") == attempt and row.get("round") == test_round), None)
        if again is not None:
            return bool(again.get("ended"))
        fingerprint = state_fingerprint(the_tests_now(repo_root), checks or {})
        ended = two_rounds_changed_nothing(history, attempt, test_round, fingerprint)
        history = [*history, {"attempt": attempt, "round": test_round, "fingerprint": fingerprint, "ended": ended}][-30:]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(history), encoding="utf-8")
        if ended:
            from app.observability import defect_ledger

            defect_ledger.note(defect_ledger.ROUNDS_CHANGED_NOTHING, f"test_round_{test_round}", round_=test_round,
                               detail=NOTHING_CHANGED)
        return ended
    except Exception as error:  # noqa: BLE001 - another fix round, as before
        degraded("findings_on_a_check.rounds", error)
        return False


# --- 3. the work orders -----------------------------------------------------------------------------------------

#: A name an interface line states: in backticks, or called with brackets.
_A_NAME_IN_TICKS = re.compile(r"`([^`\n]{3,80})`")
_A_CALL = re.compile(r"\b([A-Za-z_][\w.]{2,60})\s*\(")
_A_ROUTE = re.compile(r"(?<![\w/])(/[A-Za-z][\w\-]*(?:/[\w\-{}:<>]+)*)")
_AN_IDENTIFIER = re.compile(r"^[A-Za-z_][\w.]*$")
#: Words that say a work order takes a file away, so a file it names may rightly be gone.
_TAKES_AWAY = re.compile(r"\b(?:delete|deletes|deleted|remove|removes|removed|rename|renames|move|moves)\b", re.I)


def names_stated(interfaces: Iterable[Any]) -> list[str]:
    """The names a work order's interface lines state: identifiers in backticks or called with brackets (the last part
    of a dotted name) and the fixed start of each route. Pure."""
    names: list[str] = []
    for line in interfaces or ():
        text = str(line or "")
        for match in _A_NAME_IN_TICKS.finditer(text):
            inner = match.group(1).strip().rstrip("()")
            route = _A_ROUTE.search(inner)
            if route:
                names.append(re.split(r"[{:<]", route.group(1))[0].rstrip("/") or route.group(1))
            elif _AN_IDENTIFIER.match(inner):
                names.append(inner.rsplit(".", 1)[-1])
        for match in _A_CALL.finditer(text):
            names.append(match.group(1).rsplit(".", 1)[-1])
        for match in _A_ROUTE.finditer(text):
            names.append(re.split(r"[{:<]", match.group(1))[0].rstrip("/") or match.group(1))
    return [name for name in dict.fromkeys(names) if len(name) >= 3]


def _the_same_file(one: str, other: str) -> bool:
    a, b = str(one).strip().lstrip("./").lstrip("/"), str(other).strip().lstrip("./").lstrip("/")
    return bool(a and b) and (a == b or a.endswith("/" + b) or b.endswith("/" + a))


def why_not_performed(order: Any, root: str | Path, project: str, changed: Iterable[str]) -> str:
    """Why a work order's stated change is not in the workspace; "" when it is, or nothing can say.

    Not performed: a file it names is not there (unless the order takes files away); none of the files it names
    changed this sprint (when what changed is known); or none of the names its interfaces state is in its files."""
    base = Path(root)
    changed = [str(path) for path in changed or ()]
    named = [str(path).strip() for path in getattr(order, "files", None) or [] if str(path).strip()]
    if not named:
        return ""
    found: list[Path] = []
    for path in named:
        where = next((p for p in (base / project / path, base / path) if p.is_file()), None)
        if where is None:
            if _TAKES_AWAY.search(str(getattr(order, "task_description", "") or "")):
                continue
            return f"`{path}`, a file it names, is not in the workspace"
        found.append(where)
    if not found:
        return ""
    if changed and not any(_the_same_file(path, c) for path in named for c in changed):
        return "none of the files it names changed in this sprint"
    stated = names_stated(getattr(order, "interfaces", None) or [])
    if stated:
        text = "\n".join(path.read_text(encoding="utf-8", errors="replace") for path in found)
        if not any(name in text for name in stated):
            return "none of the names its interfaces state (" + ", ".join(f"`{n}`" for n in stated[:5]) + \
                ") is in the files it names"
    return ""


def _order_key(order: Any) -> str:
    return " ".join(f"{getattr(order, 'specialist_role', '')} {getattr(order, 'title', '') or ''} "
                    f"{getattr(order, 'task_description', '')[:120]}".lower().split())


def _read_orders(root: str | Path) -> dict[str, Any]:
    try:
        value = json.loads((Path(root) / ORDERS).read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def orders_not_performed(state: Any, changed: Iterable[str], *, most_revisions: int) -> dict[str, Any] | None:
    """The send-back to the lead for work orders whose stated change is not in the workspace, each once; None to go on
    to the review. An order still not performed after its send-back - or with no revision left to send it in - is
    recorded. None when the switch is off."""
    if not enabled():
        return None
    try:
        from app.graph.workflow import _handing_on
        from app.observability import defect_ledger
        from app.tools.repository import pinned_project_directory

        root = state["repository"].root_path
        project = pinned_project_directory(Path(root)) or ""
        plan = state.get("milestone_plan")
        sprint = int(state.get("current_sprint_index", 0) or 0)
        changed = list(changed or ())
        missing = []
        for number, order in enumerate(getattr(plan, "delegated_tasks", None) or [], 1):
            why = why_not_performed(order, root, project, changed)
            if why:
                missing.append((number, order, why))
        if not missing:
            return None
        kept = _read_orders(root)
        sent = set(kept.get(f"sent:{sprint}") or [])
        noted = set(kept.get(f"recorded:{sprint}") or [])
        revision = int(state.get("milestone_revision_count", 0) or 0) + 1
        now = [(n, o, w) for n, o, w in missing if _order_key(o) not in sent]
        if now and revision < most_revisions:
            kept[f"sent:{sprint}"] = sorted(sent | {_order_key(o) for _, o, _ in now})
            (Path(root) / ORDERS).parent.mkdir(parents=True, exist_ok=True)
            (Path(root) / ORDERS).write_text(json.dumps(kept), encoding="utf-8")
            lines = [f"- Work order {n} ({o.specialist_role}: {o.title or o.task_description[:80]}): {w}."
                     for n, o, w in now]
            for n, o, w in now:
                _write(root, {"source": "work order", "sprint": sprint, "order": n, "verdict": "sent back",
                              "reason": w, "finding": str(o.title or o.task_description)[:200]})
                _noted(defect_ledger.ORDER_NOT_PERFORMED, "milestone_review", str(o.title or o.task_description),
                       "work order", sprint=sprint, detail=w, outcome="sent back")
            logger.warning("%d work order(s) not performed; sent back once before the milestone review", len(now))
            text = ("These work orders were not performed: what each states is not in the workspace. Each is sent "
                    "back once; carry it out as written:\n" + "\n".join(lines))
            return _handing_on(stage="technical_lead",
                               revision_comments=list(state.get("revision_comments") or []) + [text],
                               milestone_revision_count=revision)
        late = [(n, o, w) for n, o, w in missing if _order_key(o) not in noted]
        if late:
            kept[f"recorded:{sprint}"] = sorted(noted | {_order_key(o) for _, o, _ in late})
            (Path(root) / ORDERS).parent.mkdir(parents=True, exist_ok=True)
            (Path(root) / ORDERS).write_text(json.dumps(kept), encoding="utf-8")
            for n, o, w in late:
                _write(root, {"source": "work order", "sprint": sprint, "order": n, "verdict": "recorded",
                              "reason": w, "finding": str(o.title or o.task_description)[:200]})
                _noted(defect_ledger.ORDER_NOT_PERFORMED, "milestone_review", str(o.title or o.task_description),
                       "work order", sprint=sprint, detail=w, outcome="recorded")
        return None
    except Exception as error:  # noqa: BLE001 - the review goes on as before
        degraded("findings_on_a_check.orders", error)
        return None


__all__ = ["CANNOT_RUN", "MOST_CHECKS", "NAME", "NOTHING_CHANGED", "NOT_THE_BRIEF", "NO_CHECK", "ON_BY_DEFAULT",
           "ORDERS", "Outcome", "PASSES_NOW", "REASONS", "RECORD", "RECORD_KIND", "ROUNDS", "SAID", "Verdict", "carrying",
           "check_in", "check_key", "closed_by_their_checks", "code_review_schema", "code_review_shown", "enabled",
           "explanation", "for_a_fixer", "judged", "milestone_findings_judged", "milestone_review_schema",
           "names_stated", "orders_not_performed", "playwright_finding_checks", "pytest_finding_checks",
           "quoted_from", "recorded", "rounds_changed_nothing", "run_check", "state_fingerprint", "the_interface",
           "the_tests_now", "two_rounds_changed_nothing", "why_not_performed", "with_checks_asked"]


declare_switch("FINDINGS_CLOSE_ON_A_FAILING_CHECK", "Review gates", signal=SAID, record=RECORD_KIND,
               review_by="2027-01-31")
