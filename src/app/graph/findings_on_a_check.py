"""A finding closes on a check; a work order on a proof (plan item 3, arm C). Two switches, both off in code:
`REVIEW_FINDINGS_JUDGED_BY_THEIR_CHECKS` (1 and 2 below) and `WORK_ORDERS_PROVED_BEFORE_THE_REVIEW` (3). The old
name, `FINDINGS_CLOSE_ON_A_FAILING_CHECK`, still turns both on, so recorded runs and queue lines that name it read as
before (frozen-week review 2026-12-30, section 6 item 10: one switch held three mechanisms that pull different ways).

Measured over a week of runs (quality-plateau review 4.3): 1,695 defects raised, 707 fixed (42%), 934 left open
(55%), 167 fixes put back; of about 5,300 fix-stage minutes, 762 (14%) ended in a fix. A sample of the findings that
made a run "known defects" showed three kinds again and again: "work order N of the milestone was not performed" (the
planned repair never made, and nothing checked it was), a true finding nobody could close, and a finding against a
rule the specification invented (a "forbidden" route, an error wording) while the product was fine. Industry harnesses
converge on one answer (research F6): a finding is an executable failing check, closed by running it.

With the switches on:

1. A gating finding (blocking or major) of the code review or the milestone review carries a check
   (`app.agents.finding_check.FindingCheck`): a command, an HTTP request with the status and text a correct product
   answers, or a test command. The harness runs it once against the product - commands through the sandbox runner,
   requests through the pack's probe runner as the interface-contract probe sends them - before its quote is judged.
   A finding whose check does not fail now, that gives no check that runs, or whose failing check quotes none of the
   brief, the numbered acceptance criteria and the interface contract, becomes a note: recorded with its reason and
   what the check showed (`.harness/finding-checks.jsonl`, the defect ledger), never a defect and never a send-back.
   Measured over the frozen week: 23 of 51 judged findings were made notes on the quote alone, their check never
   run; one, a numerals library's blocking finding, quoted a numbered criterion and named a crash its check showed.
   So a blocking finding that quotes the product's code and names or quotes a numbered criterion is never made a
   note: it stands as the review wrote it unless its check fails, when it is a defect carrying it.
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
from typing import Any, Iterable, Mapping, Sequence

from app.observability.degraded import degraded
from app.switches import declare_switch, is_on

logger = logging.getLogger(__name__)

#: The finding checks: each gating finding judged by the check it carries, closed by it, and fix rounds stopped when
#: two change no test's or check's state.
NAME = "REVIEW_FINDINGS_JUDGED_BY_THEIR_CHECKS"
#: The work-order proofs: each order's stated change looked for before the milestone review.
ORDERS_NAME = "WORK_ORDERS_PROVED_BEFORE_THE_REVIEW"
#: The one switch both were, kept as a name that turns both on.
OLD_NAME = "FINDINGS_CLOSE_ON_A_FAILING_CHECK"
#: Off in code like every switch; the compose file and each run's own setting decide.
ON_BY_DEFAULT = False
#: How each record of a judged finding begins; the switch-firing check reads it.
SAID = "A gating review finding was judged by the check it carries"
#: How the send-back of work orders not performed begins; the switch-firing check reads it in the lead's request.
ORDERS_SAID = "These work orders were not performed"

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
NOT_THE_BRIEF = "its check fails but quotes none of the brief, the numbered criteria and the interface"
REASONS = (NO_CHECK, CANNOT_RUN, PASSES_NOW, NOT_THE_BRIEF)
#: Why a blocking finding whose check did not show it stands as the review wrote it.
KEPT = "it is blocking and quotes the product's code and a numbered criterion, so it stands as written"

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


class _FindingChecks:
    """`REVIEW_FINDINGS_JUDGED_BY_THEIR_CHECKS` as the switch registry reads one; on too when the old name is on."""

    ON_BY_DEFAULT = False
    #: What the admin page says this switch does.
    explanation = ("A blocking or major code or milestone review finding carries a check the harness runs once on the "
                   "product, before its quote is judged. One whose check passes now or cannot run, or whose failing "
                   "check quotes none of the brief, the numbered criteria and the interface, is recorded as a note "
                   "with what the check showed; a blocking finding that quotes the product's code and a numbered "
                   "criterion is never made a note. A defect raised from a failing check closes when it passes; fix "
                   "rounds stop when two change no test's or check's state. Also on when "
                   "FINDINGS_CLOSE_ON_A_FAILING_CHECK is on.")

    @staticmethod
    def enabled() -> bool:
        return is_on(NAME, ON_BY_DEFAULT) or is_on(OLD_NAME, ON_BY_DEFAULT)


class _WorkOrderProofs:
    """`WORK_ORDERS_PROVED_BEFORE_THE_REVIEW` as the switch registry reads one; on too when the old name is on."""

    ON_BY_DEFAULT = False
    #: What the admin page says this switch does.
    explanation = ("Before the milestone review, each work order's stated change is looked for in the workspace: the "
                   "files it names are there and changed this sprint, and the names its interfaces state are in them. "
                   "An order not performed is sent back to the lead once, then recorded. Measured in the frozen week: "
                   "65 of 90 such events were for files that did not change, and a send-back cost a fix round. Also "
                   "on when FINDINGS_CLOSE_ON_A_FAILING_CHECK is on.")

    @staticmethod
    def enabled() -> bool:
        return is_on(ORDERS_NAME, ON_BY_DEFAULT) or is_on(OLD_NAME, ON_BY_DEFAULT)


class _BothByTheOldName:
    """`FINDINGS_CLOSE_ON_A_FAILING_CHECK`, the old name of the two switches above: on, it turns both on."""

    ON_BY_DEFAULT = False
    #: What the admin page says this switch does.
    explanation = ("The old name of two switches, kept so recorded runs and queue lines that name it read as before: "
                   "on, it turns on both REVIEW_FINDINGS_JUDGED_BY_THEIR_CHECKS (a gating review finding judged by "
                   "the check it carries) and WORK_ORDERS_PROVED_BEFORE_THE_REVIEW (each work order's stated change "
                   "looked for before the milestone review). Off since the frozen week: no measure moved in its "
                   "favour. Set the two new switches instead.")

    @staticmethod
    def enabled() -> bool:
        return is_on(OLD_NAME, ON_BY_DEFAULT)


finding_checks_switch = _FindingChecks()
work_order_proofs_switch = _WorkOrderProofs()
both_by_the_old_name = _BothByTheOldName()


def enabled() -> bool:
    """Whether the finding checks are on (their switch, or the old name)."""
    return finding_checks_switch.enabled()


def orders_enabled() -> bool:
    """Whether the work-order proofs are on (their switch, or the old name)."""
    return work_order_proofs_switch.enabled()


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
    #: A finding that stands as the review wrote it: neither a defect carrying its check nor a note (`KEPT`).
    kept: bool = False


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


def _case(number: int, check: Any) -> dict[str, Any]:
    return {"id": f"finding check {number}: {check.method or 'GET'} {check.path}", "method": check.method or "GET",
            "path": check.path or "/", "body": _body(check.body), "status": check.expect_status or 0,
            "output": check.expect_output or "", "unsigned": _unsigned(check)}


def finding_checks_module(runner: str, checks: list[Any], plan: dict[str, Any] | None = None) -> str:
    """The runner's module sending each check's request, held to its status and text, signed in as the contract probe
    signs in; what each runner's module holds is the stack layer's (`app.stacks.probe_modules`)."""
    from app.stacks import probe_modules

    return probe_modules.finding_checks(runner, [_case(n, c) for n, c in enumerate(checks, start=1)], plan)


def _a_request(check: Any, root: Path, run: Any) -> Outcome:
    from functools import partial

    from app.acceptance import interface_contract as ic
    from app.stacks import probe_modules

    pack, project = _project(root)
    name = str(getattr(pack, "probe_runner", "") or "")
    probe = ic.PROBE_RUNNERS.get(name)
    if probe is None or not probe_modules.sends_finding_checks(name):
        return Outcome(False, said="no runner on this stack sends a request to the product")
    plan = ic.sign_in_plan(ic.the_locked_contract(root), ic.bodies_for_the_probes(root))
    report = ic._the_probe_s_report(  # noqa: SLF001 - the contract probe's own way of sending requests
        root / project, project, {**probe, "finding_check": partial(finding_checks_module, name, plan=plan)}, [check],
        run, "finding_check")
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


#: A span of code a finding quotes: in backticks, or a line of a fenced block.
_A_CODE_SPAN = re.compile(r"`([^`\n]{8,400})`")
_A_FENCED_BLOCK = re.compile(r"```[^\n]*\n(.*?)```", re.S)
#: A span a finding quotes in double quotes, which may be a criterion's words.
_A_QUOTED_SPAN = re.compile(r"[\"\u201c]([^\"\u201d\n]{12,400})[\"\u201d]")
#: Files that are not the product's code, by suffix: prose, logs and records.
_NOT_CODE = frozenset({".md", ".rst", ".txt", ".log", ".lock", ".jsonl", ".csv", ".xml", ".svg", ".map"})
#: The most files and bytes a file the product's code is looked for in.
_MOST_FILES = 3000
_MOST_BYTES = 256_000


def code_spans(text: Any) -> list[str]:
    """The spans of code a finding's text quotes: each backtick span or fenced line of three words or more with a
    space in it - a line of code, not a name or a path - with its spacing made single. Pure."""
    found = [*_A_CODE_SPAN.findall(str(text or ""))]
    for block in _A_FENCED_BLOCK.findall(str(text or "")):
        found += block.splitlines()
    spans = [" ".join(span.split()) for span in found]
    return [span for span in dict.fromkeys(spans) if " " in span and len(re.findall(r"\w+", span)) >= 3]


def quotes_the_code(text: Any, repo_root: str | Path) -> bool:
    """Whether a finding's text quotes a line of the product's own code, found as written (spacing aside) in a file
    of the workspace that is the product's: not documentation, the harness's records, the locked acceptance suite, or
    what a tool installed or built."""
    spans = code_spans(text)
    if not spans:
        return False
    import os

    from app.acceptance import suite
    from app.stacks.languages import BUILT_BY_NAME, NOT_THE_PRODUCT

    root = Path(repo_root)
    skipped = NOT_THE_PRODUCT | BUILT_BY_NAME | {".harness", "docs", "test-results"}
    locked = suite.relative_directory(root).strip("/")
    seen = 0
    for folder, folders, files in os.walk(root):
        here = Path(folder).relative_to(root).as_posix()
        folders[:] = [name for name in folders if name not in skipped
                      and (name if here == "." else f"{here}/{name}") != locked]
        for name in files:
            path = Path(folder) / name
            if path.suffix.lower() in _NOT_CODE:
                continue
            seen += 1
            if seen > _MOST_FILES:
                return False
            try:
                if path.stat().st_size > _MOST_BYTES:
                    continue
                code = " ".join(path.read_text(encoding="utf-8", errors="replace").split())
            except OSError:
                continue
            if any(span in code for span in spans):
                return True
    return False


def names_a_criterion(text: Any, quote: Any, criteria: Sequence[Any]) -> bool:
    """Whether a finding names a numbered criterion by its id, or it or its check quotes one's own words. Pure."""
    said = str(text or "")
    for criterion in criteria or ():
        number = str(getattr(criterion, "id", "") or "").strip()
        if number and re.search(r"(?<![\w-])" + re.escape(number).replace(r"\-", "-?") + r"(?![\w-])", said, re.I):
            return True
    texts = [str(getattr(criterion, "text", "") or "") for criterion in criteria or ()]
    return any(quoted_from(span, texts) for span in [quote, *_A_QUOTED_SPAN.findall(said)] if span)


def grounded(severity: Any, text: Any, check: Any, repo_root: str | Path, criteria: Sequence[Any]) -> bool:
    """Whether a finding is blocking, quotes the product's code, and names or quotes a numbered criterion: one never
    made a note, whatever its check shows."""
    if str(severity or "") != "blocking":
        return False
    if not names_a_criterion(text, getattr(check, "quote", ""), criteria):
        return False
    return quotes_the_code(text, repo_root)


def judged(check: Any, repo_root: str | Path, brief: str, interface: Sequence[str], *, criteria: Sequence[str] = (),
           kept_unless_shown: bool = False, runner: Any = None) -> Verdict:
    """A gating finding's check judged: failing now, or a note and why. Runs the check at most once, before its quote
    is judged, so what it showed is kept either way.

    A failing check is a defect when its quote is the brief's, a numbered criterion's (`criteria`, their texts) or the
    interface's own words. With `kept_unless_shown` (a blocking finding that quotes the product's code and a
    criterion), a failing check is a defect whatever it quotes, and any other outcome leaves the finding as written."""
    from app.agents.finding_check import FindingCheck

    if not isinstance(check, FindingCheck):
        return Verdict(False, KEPT, kept=True) if kept_unless_shown else Verdict(False, NO_CHECK)
    data = check.model_dump()
    outcome = run_check(check, repo_root, runner=runner)
    if not outcome.ran or outcome.passed:
        if kept_unless_shown:
            return Verdict(False, KEPT, outcome.said, data, kept=True)
        return Verdict(False, PASSES_NOW if outcome.ran else CANNOT_RUN, outcome.said, data)
    if kept_unless_shown or quoted_from(check.quote, [brief, *criteria, *interface]):
        return Verdict(True, "", outcome.said, data)
    return Verdict(False, NOT_THE_BRIEF, outcome.said, data)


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


def _the_criteria(repo_root: str | Path) -> list[Any]:
    try:
        from app.acceptance import suite

        return list(suite.criteria(repo_root))
    except Exception:  # noqa: BLE001 - no criteria read is none to quote
        return []


def _judged_and_recorded(finding_text: str, check: Any, state: Any, repo_root: str | Path, source: str, stage: str,
                         review_round: int, runner: Any, severity: str = "") -> Verdict:
    from app.observability import defect_ledger

    sprint = int(state.get("current_sprint_index", 0) or 0)
    criteria = _the_criteria(repo_root)
    verdict = judged(check, repo_root, _brief(state), the_interface(state, repo_root),
                     criteria=[str(c.text) for c in criteria],
                     kept_unless_shown=grounded(severity, finding_text, check, repo_root, criteria), runner=runner)
    said = "fails now" if verdict.failing else "kept" if verdict.kept else "note"
    _write(repo_root, {"said": SAID, "source": source, "sprint": sprint, "round": review_round,
                       "finding": finding_text[:400], "check": verdict.check,
                       "key": check_key(verdict.check) if verdict.check else "",
                       "verdict": said, "reason": verdict.reason, "observed": verdict.said[:400]})
    try:
        from app.observability.transcript import _run_id_from_config, record

        outcome = "it fails now" if verdict.failing else f"{'kept' if verdict.kept else 'a note'}, {verdict.reason}"
        record(_run_id_from_config(), stage, RECORD_KIND, source=source, message=f"{SAID}: {outcome}",
               finding=finding_text[:300], check=verdict.check, observed=verdict.said[:300])
    except Exception:  # noqa: BLE001 - a record must never fail the review it records
        pass
    if verdict.failing:
        _noted(defect_ledger.FINDING_CHECK_FAILS, stage, finding_text, source, sprint=sprint, round_=review_round,
               detail=verdict.said)
    elif not verdict.kept:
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
                                       int(state.get("test_round", 0) or 0), runner,
                                       str(getattr(finding, "severity", "") or ""))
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
    fail now or cannot run, whose failing check quotes none of the brief, the numbered criteria and the interface, or
    that gives none, is recorded as a note: made minor, its reason before its description. A blocking one that quotes
    the product's code and a numbered criterion is never a note: it stands as written unless its check fails. Before
    judging, the checks of the sprint's earlier findings that failed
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
                                           "milestone review", "milestone_review", review_round, runner,
                                           str(finding.severity))
            if verdict.failing:
                finding = finding.model_copy(update={"required_remediation": (
                    f"Start from this check, which fails now and passes once this is fixed: {rendered(verdict.check)}."
                    + (f" Now: {verdict.said}" if verdict.said else "") + f"\n{finding.required_remediation}")})
            elif not verdict.kept:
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
    recorded. None when the work-order proofs are off."""
    if not orders_enabled():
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
            text = (f"{ORDERS_SAID}: what each states is not in the workspace. Each is sent back once; carry it out "
                    "as written:\n" + "\n".join(lines))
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


__all__ = ["CANNOT_RUN", "KEPT", "MOST_CHECKS", "NAME", "NOTHING_CHANGED", "NOT_THE_BRIEF", "NO_CHECK", "OLD_NAME",
           "ON_BY_DEFAULT", "ORDERS", "ORDERS_NAME", "ORDERS_SAID", "Outcome", "PASSES_NOW", "REASONS", "RECORD",
           "RECORD_KIND", "ROUNDS", "SAID", "Verdict", "both_by_the_old_name", "carrying", "check_in", "check_key",
           "closed_by_their_checks", "code_review_schema", "code_review_shown", "code_spans", "enabled",
           "finding_checks_module", "finding_checks_switch", "for_a_fixer", "grounded", "judged",
           "milestone_findings_judged", "milestone_review_schema", "names_a_criterion", "names_stated",
           "orders_enabled", "orders_not_performed", "quoted_from", "quotes_the_code", "recorded",
           "rounds_changed_nothing", "run_check", "state_fingerprint", "the_interface", "the_tests_now",
           "two_rounds_changed_nothing", "why_not_performed", "with_checks_asked", "work_order_proofs_switch"]


declare_switch("REVIEW_FINDINGS_JUDGED_BY_THEIR_CHECKS", "Review gates", reader="finding_checks_switch", signal=SAID,
               record=RECORD_KIND, review_by="2027-01-31")
declare_switch("WORK_ORDERS_PROVED_BEFORE_THE_REVIEW", "Review gates", reader="work_order_proofs_switch",
               signal=ORDERS_SAID, review_by="2027-01-31")
# The old name: its signal is the finding checks' own, so a recorded run's transcript reads as it did.
declare_switch("FINDINGS_CLOSE_ON_A_FAILING_CHECK", "Review gates", reader="both_by_the_old_name", signal=SAID,
               record=RECORD_KIND, review_by="2027-01-31")
