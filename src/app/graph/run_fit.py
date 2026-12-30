"""Whether a brief is inside the size this harness has measured delivering, and the whole run's budget (launch plan L3).

Found in the launch reviews of 2026-12-02: `support_matrix.for_the_brief` warned on the language and the model's tier
only, so the medium brief (Python or Node with a page, accounts and a database server) got no notice, and a user who
pasted it waited two days for "failed". Its sprints had a time budget each, the run none: one medium run spent 257
active minutes in its third sprint and lasted from 11-29 to 12-01.

So at the start of a run its brief is measured, without a model call: the numbered acceptance criteria (`number`, the
same numbering the run gives them), the routes its interface names, whether it has an interface section at all, the
stack's support tier, whether it needs a database server, and whether it asks for a page with its own service and
accounts. Once the sprint plan is known, the sprints it plans are measured too. The measures are compared with
`ENVELOPE`, the one table of what has been measured, and give a fit: green, amber or red, with the reasons. The fit
is kept in the run's state and shown on the run; a red one puts `NOTICE` in the run's first message and its final
report. A red brief is not stopped by itself: only with `FIT_CHECK_BLOCKS` on (off by default) does it stop before
any work.

A red brief needs the person's explicit confirmation before its run starts (owner, 2026-12-04): not a block, not only a
warning. The start API refuses a red brief without it (`start_refused`, naming the reasons and the budget), the page
asks for it in a plain confirm step, and the confirmation is kept on the run (`confirmation`). Green and amber start as
before.

A brief written as plain prose lists no criteria, so its size was not measured at all: it counted 0 criteria and could
never be red for its size. It is sized by its statements instead (`statements_of`: its sentences and list items),
against the same bands as criteria. Calibrated on the briefs in the repository: on every brief that lists its criteria,
the statements are at least the criteria (1.2 to 1.8 times as many), and the three small prose briefs measured say 12
or 13 - about one behaviour a sentence when counted by hand - so a small prose brief stays well inside green. A prose
brief of fewer than `LEAST_STATEMENTS` says too little to be sized ("a shop like the big ones" is one sentence): its
size is shown as not measured, never as small.

The fit also gives the run its budget of active minutes (the same table), read at each sprint boundary
(`past_the_budget`) and wherever a node hands on to a new plan (`held_to_the_budget`: a sprint planned again, a review's
send-back, an escalation's re-plan, a release held back): past it, the run stops before that work starts, as not
deliverable for its budget, and what the accepted sprints proved is delivered (`app.graph.partial_delivery`). A stage in
flight is never cut, and a person's resume or decision to go on overrides it. The minutes are counted as the sprint's are
(`sprint_time_budget.run_clock`): silences over half an hour, the time between a stop and its resume, and streaks of
failed model calls are not the run working.

Nor is waiting on the model (LF.2371, `app.graph.paced_clock`): in the frozen week of 2026-12-24, with ten runs on one
model server, 28-35% of every run was its calls queued or slowed, and two runs whose products passed every hidden test
were stopped past their budgets (264 active minutes against 240, 403 against 360; paced, about 171 and 300). So the
budget is held against the run's paced minutes, and a model slower than the reference pace gets the budget that many
times over. The model's pace is the one kept across runs where it is faster than the run's own
(`app.graph.pace_profile`, LF.2434), so a loaded day's slowness comes off as waiting rather than giving a slower
model more minutes.

The bands are still in the active minutes they were set from, deliberately (LF.2437). Each is a judgement on measured
runs ("above the slowest family's runs"), and the same judgement on paced minutes needs each of those runs' paced
minutes on the clock as it now is - a profile seeded from the runs before it - which only the KPI rows written from
now on carry (`waited_minutes`, `paced_minutes`). Until they do, a lower number would be a guess against the evidence
that 10 of the frozen week's 11 budget stops had passed every hidden test; the budgets read paced minutes against the
same bands, so they are already looser for a run that waited. Once the week's runs have paced rows, the green band is
set from the slowest small family's paced runs as it was from their active ones.
A run stuck behind a dead or hogged server still ends: past `BACKSTOP_FACTOR` times its budget in active minutes on the
wall clock it stops the same way, saying it waited on the model (`BACKSTOP_SAID`) rather than ran past its budget.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.observability.degraded import degraded
from app.switches import declare_switch, is_on

logger = logging.getLogger(__name__)

GREEN, AMBER, RED = "green", "amber", "red"


@dataclass(frozen=True)
class Band:
    """One band of the envelope: the most criteria and sprints it holds, and the run budget it gives."""

    verdict: str
    most_criteria: int | None
    most_sprints: int | None
    budget_minutes: int


#: The envelope, measured (the one table; launch reviews of 2026-12-02, readiness criterion 6 and quality change 6).
#: - Green: the small briefs. Every benchmark family numbers 11 to 21 criteria (tasks-api, the largest, 21) and plans
#:   one or two sprints; since the freeze they passed 26 of 28 scored runs, the slowest family (tasks-api) in 130-217
#:   active minutes. Its budget, 240, is above that slowest family's measured runs.
#: - Amber: past the small briefs, short of what failed: up to 30 criteria or a third sprint. No scored run says how
#:   these go; 1.5 times the green budget.
#: - Red: the medium brief - 17 criteria in four sprints or more, with accounts, a page, a database server and several
#:   entities - failed 5 of 5 runs, each after one to two days. Twice the green budget: tried for at most eight active
#:   hours, then what was proven is delivered.
ENVELOPE: tuple[Band, ...] = (
    Band(GREEN, 21, 2, 240),
    Band(AMBER, 30, 3, 360),
    Band(RED, None, None, 480),
)
#: The most distinct routes (a method and a path) a brief may name inside the envelope: the measured small briefs name
#: 6 (the notes and short-link services) or 7 (tasks-api); past 12, near twice that, a brief is wider than anything
#: measured (amber).
MOST_ROUTES = 12
#: How many signs of a wider brief (each amber on its own) make it red together: the medium brief had three - no
#: interface section, a database server, and a page with its own service and accounts - and none of the small briefs
#: had two.
SIGNS_FOR_RED = 2

#: What a red brief's run says first and in its final report.
NOTICE = "This brief is larger than the measured envelope; expect a partial delivery."
#: What the run says when `FIT_CHECK_BLOCKS` stops a red brief; the switch's firing signal.
BLOCKED_SAID = "stopped before any work: the brief is outside the measured envelope and FIT_CHECK_BLOCKS is on"
#: The words of a stop at the whole-run budget, in its verdict's reason and the transcript.
BUDGET_SAID = "the run ran past its whole-run budget"
#: The words of a stop at the wall-clock backstop: the run's own work was inside its budget, its waiting was not.
BACKSTOP_SAID = "the run waited on the model past its wall-clock backstop"
#: How many times its budget a run may spend on the wall clock, waits and all, before it stops anyway: a dead or hogged
#: server. Measured in the frozen week of 2026-12-24, waiting was at most about a third of a run (wall minutes about 1.5
#: times paced); 2.5 leaves room for a server twice as loaded as that.
BACKSTOP_FACTOR = 2.5
#: How the error of a run stopped at its whole-run budget begins.
STOPPED_SAID = "Not deliverable (budget)"
#: The transcript record of a fit measured or acted on.
RECORD_KIND = "run_fit"

#: `FIT_CHECK_BLOCKS` is off in code like every switch; the compose file says whether it is on.
ON_BY_DEFAULT = False

#: Fewer statements than this in a brief that lists no criteria, and its size is not measured: half the 12 of the
#: smallest prose brief measured. Below it a brief can name a product of any size in a few sentences.
LEAST_STATEMENTS = 6
#: What the fit says of a brief whose size it could not measure.
SIZE_NOT_MEASURED = ("size not measured: the brief lists no criteria and says too little in prose to size; list what "
                     "the product must do, one behaviour per line, to have it measured")
#: What the start API answers a red brief started without its confirmation, before the reasons and the budget.
CONFIRMATION_NEEDED = "This brief is larger than the measured envelope (red), so its run starts only when you confirm it"

#: Database servers a brief may name (a table of names, read only to measure the brief's size; no guidance follows).
_DATABASE_SERVER = re.compile(
    r"\b(postgres(?:ql)?|mysql|mariadb|mongo(?:db)?|redis|sql server|mssql|oracle database|cassandra|couchdb"
    r"|dynamodb|elasticsearch|neo4j|database server)\b", re.I)
#: A page a person uses, a service behind it, and accounts: each in the words a brief uses for it.
_A_PAGE = re.compile(r"\b(web (?:page|app(?:lication)?|ui)|pages?|browser|front[- ]?end|user interface|dashboard"
                     r"|screens?)\b", re.I)
_A_SERVICE = re.compile(r"\b(api|http|endpoints?|back[- ]?end|server|service)\b", re.I)
_ACCOUNTS = re.compile(r"\b(sign(?:s|ing)?[- ]?(?:up|in)|log(?:s|ging)?[- ]?in|login|register|registration"
                       r"|authenticat\w*|passwords?|accounts?)\b", re.I)
#: Words before the accounts word on its line that say the brief does not want them ("No authentication required").
_NOT_WANTED = re.compile(r"\b(?:no|not|without|never|nor)\b", re.I)
#: A route the brief names: a method and a path.
_ROUTE = re.compile(r"\b(GET|POST|PUT|PATCH|DELETE)\s+`?(/[^\s`'\"),;]*)")
#: The parts of a brief's text a statement is read from.
_A_HEADING = re.compile(r"^\s*#{1,6}\s")
_A_LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+\S")
_A_FENCE = re.compile(r"^\s*(?:```|~~~)")
#: The line the harness puts before each document of a combined brief (`app.documents.separator`): not a statement.
from app.document_separator import SEPARATOR as _A_DOCUMENT_SEPARATOR  # noqa: E402
_A_TABLE_RULE = re.compile(r"^\s*\|?\s*:?-{3,}")
#: Where one sentence ends and the next begins: a full stop, question or exclamation mark, then a capital, a digit, a
#: quote, a backtick or a bracket ("e.g. a note" goes on).
_SENTENCE_END = re.compile(r"(?<=[.!?])[\"')\]]*\s+(?=[A-Z0-9\"'`(\[])")


def statements_in(brief: str) -> list[str]:
    """The statements the brief makes, in order: each list item or table row, and each sentence of its paragraphs.
    Headings, blank lines and fenced code are not statements. Pure."""
    found: list[str] = []
    paragraph: list[str] = []
    fenced = False

    def close() -> None:
        said = " ".join(paragraph).strip()
        paragraph.clear()
        if said:
            found.extend(part.strip() for part in _SENTENCE_END.split(said) if part.strip())

    for line in (brief or "").splitlines():
        if _A_FENCE.match(line):
            close()
            fenced = not fenced
            continue
        if fenced:
            continue
        if not line.strip() or _A_HEADING.match(line) or _A_DOCUMENT_SEPARATOR.match(line.strip()):
            close()
            continue
        if _A_LIST_ITEM.match(line) or line.lstrip().startswith("|"):
            close()
            if not _A_TABLE_RULE.match(line):
                found.append(line.strip())
            continue
        paragraph.append(line.strip())
    close()
    return found


def statements_of(brief: str) -> int:
    """How many statements the brief makes (`statements_in`). Pure."""
    return len(statements_in(brief))


def enabled() -> bool:
    """Whether a red brief is stopped before any work (`FIT_CHECK_BLOCKS`)."""
    return is_on("FIT_CHECK_BLOCKS", ON_BY_DEFAULT)


def band(verdict: str) -> Band:
    return next((b for b in ENVELOPE if b.verdict == verdict), ENVELOPE[-1])


#: A red brief's whole-run budget grows with its plan: this many active minutes for each sprint the plan makes, never
#: below the band's budget (owner 2026-12-07: the limit scales with the product's size). The band's 480 is four sprints
#: of 120, the medium brief's plan; a six-sprint plan has 720. Green and amber are measured and keep their budgets.
RED_MINUTES_PER_SPRINT = 120


def budget_minutes(verdict: str, sprints: int = 0) -> int:
    """The whole run's budget of active minutes for a fit, scaled by the sprints of a red brief's plan."""
    floor = band(verdict).budget_minutes
    if verdict == RED:
        return max(floor, RED_MINUTES_PER_SPRINT * max(int(sprints or 0), 0))
    return floor


def _asks_for_accounts(text: str) -> bool:
    """Whether a line of the brief asks for accounts, not one that says it needs none."""
    for line in text.splitlines():
        found = _ACCOUNTS.search(line)
        if found is not None and not _NOT_WANTED.search(line[: found.start()]):
            return True
    return False


def measures_of(brief: str, *, tier: str = "") -> dict[str, Any]:
    """What the brief's size is measured by; no model call. Never raises (a part that cannot be read is left out)."""
    text = brief or ""
    found: dict[str, Any] = {}
    try:
        from app.acceptance.criteria import from_brief, number

        # The run numbers criteria from the brief's own lists only when it lists two or more (`number`); a brief that
        # does not is prose, sized by its statements, or - saying too little - not sized at all.
        if len(from_brief(text)) >= 2:
            found["criteria"] = len(number(text))
        else:
            found["statements"] = statements_of(text)
    except Exception as error:  # noqa: BLE001 - the fit without the count
        degraded("run_fit.criteria", error)
    try:
        from app.acceptance.ambiguity import interface_lines

        found["interface"] = bool(interface_lines(text))
    except Exception as error:  # noqa: BLE001
        degraded("run_fit.interface", error)
    found["routes"] = len({(m.group(1).upper(), m.group(2).rstrip(".:")) for m in _ROUTE.finditer(text)})
    server = _DATABASE_SERVER.search(text)
    found["database_server"] = server.group(1) if server else ""
    found["page_service_accounts"] = bool(_A_PAGE.search(text) and _A_SERVICE.search(text) and _asks_for_accounts(text))
    try:
        from app.stacks import support_matrix

        support = support_matrix.for_the_brief(text, tier)
        found["stack"] = str((support or {}).get("status") or support_matrix.SUPPORTED)
    except Exception as error:  # noqa: BLE001
        degraded("run_fit.stack", error)
    return found


#: The measures that say what a product is made of, not how large it is: a database server, a page with its own service
#: and accounts, and a stack or model that is experimental here. The others - criteria or statements, sprints, routes,
#: an interface section - say how large or how well specified it is. Cut into parts, a brief keeps its structure in
#: every part: each later part is built on the product of the one before it, its store, page and accounts and all.
STRUCTURAL = ("database_server", "page_service_accounts", "stack")
#: Each structural measure as a brief that does not have it reads.
_WITHOUT_IT: dict[str, Any] = {"database_server": "", "page_service_accounts": False, "stack": "supported"}


def _structural_signs(measures: dict[str, Any]) -> list[str]:
    signs: list[str] = []
    if measures.get("database_server"):
        signs.append(f"a database server ({measures['database_server']})")
    if measures.get("page_service_accounts"):
        signs.append("a page with its own service and accounts")
    if measures.get("stack") and measures.get("stack") != "supported":
        signs.append("a stack or model that is experimental here")
    return signs


def structure_of(fit: dict[str, Any]) -> dict[str, Any]:
    """The structural measures (`STRUCTURAL`) a fit has, each as it was measured; {} with none or no measures. Pure."""
    measures = (fit or {}).get("measures") if isinstance(fit, dict) else None
    if not isinstance(measures, dict):
        return {}
    return {name: measures[name] for name in STRUCTURAL if _structural_signs({name: measures.get(name)})}


def but_for_the_structure(fit: dict[str, Any], shared: dict[str, Any]) -> dict[str, Any]:
    """The fit again with the structure it shares with `shared` (`structure_of` another fit) left out: what its size,
    its routes and its interface give on their own, with the reasons left out named in "excused". The fit as it was
    when it shares none or has no measures. Pure."""
    found = structure_of(fit)
    excused = {name: _WITHOUT_IT[name] for name in found if name in (shared or {})}
    if not excused:
        return fit
    again = fit_of({**fit["measures"], **excused})
    return {**again, "excused": _structural_signs({name: found[name] for name in excused})}


def fit_of(measures: dict[str, Any]) -> dict[str, Any]:
    """The fit the measures give: its verdict, the reasons, the run budget and, for red, the notice. Pure."""
    green, amber = ENVELOPE[0], ENVELOPE[1]
    red_reasons: list[str] = []
    signs: list[str] = []
    criteria, statements = measures.get("criteria"), measures.get("statements")
    size = ""
    if isinstance(criteria, int):
        size = f"{criteria} numbered acceptance criteria"
    elif isinstance(statements, int) and statements >= LEAST_STATEMENTS:
        size = f"{statements} statements in prose (it lists no criteria)"
    elif isinstance(statements, int):
        size = SIZE_NOT_MEASURED
    if size and size != SIZE_NOT_MEASURED:
        count = criteria if isinstance(criteria, int) else statements
        if amber.most_criteria is not None and count > amber.most_criteria:
            red_reasons.append(f"{size}, past the {amber.most_criteria} anything measured here held")
        elif green.most_criteria is not None and count > green.most_criteria:
            signs.append(f"{size}, past the {green.most_criteria} of the largest brief measured to deliver")
    sprints = measures.get("sprints")
    if isinstance(sprints, int) and sprints > 0:
        if amber.most_sprints is not None and sprints > amber.most_sprints:
            red_reasons.append(f"{sprints} sprints planned, past the {amber.most_sprints} anything measured here held")
        elif green.most_sprints is not None and sprints > green.most_sprints:
            signs.append(f"{sprints} sprints planned, past the {green.most_sprints} the small briefs plan")
    if measures.get("interface") is False:
        signs.append("no interface section: every route, page or command is the run's guess")
    if isinstance(measures.get("routes"), int) and measures["routes"] > MOST_ROUTES:
        signs.append(f"{measures['routes']} routes named, past the {MOST_ROUTES} of any brief measured")
    structural = _structural_signs(measures)
    signs += structural
    if red_reasons or len(signs) >= SIGNS_FOR_RED:
        verdict = RED
    elif signs:
        verdict = AMBER
    else:
        verdict = GREEN
    budget = budget_minutes(verdict, sprints=int(measures.get("sprints") or 0))
    return {
        "verdict": verdict,
        "reasons": red_reasons + signs,
        "budget_minutes": budget,
        "notice": (f"{NOTICE} It is tried for at most {budget} active minutes, and what was proven by then is "
                   "delivered.") if verdict == RED else "",
        # What the brief's size was measured by, or that it was not ("" when nothing was read).
        "size": size,
        # The reasons that say what the product is made of rather than how large it is (`STRUCTURAL`).
        "structural": structural,
        "measures": dict(measures),
    }


def needs_confirmation(fit: dict[str, Any]) -> bool:
    """Whether a run of a brief with this fit starts only on its person's explicit confirmation: a red one."""
    return isinstance(fit, dict) and fit.get("verdict") == RED


def start_refused(fit: dict[str, Any], *, confirmed: bool) -> str:
    """Why a run may not start yet, or "": a red brief whose person has not confirmed it, said with its reasons and its
    budget. Green, amber and an unmeasured fit start as before. Pure."""
    if confirmed or not needs_confirmation(fit):
        return ""
    reasons = "; ".join(fit.get("reasons") or []) or "past the measured envelope"
    return (f"{CONFIRMATION_NEEDED}. Why: {reasons}. It would be tried for at most "
            f"{fit.get('budget_minutes') or budget_minutes(RED)} active minutes, and what was proven by then is "
            "delivered. To start it anyway, start it again with confirm_large_brief set to true.")


def confirmation(fit: dict[str, Any], *, by: str, at: str) -> dict[str, Any]:
    """What is kept on a run started on its person's confirmation: who, when, and the fit they confirmed."""
    return {"by": by, "at": at, "verdict": fit.get("verdict"), "reasons": list(fit.get("reasons") or []),
            "budget_minutes": fit.get("budget_minutes")}


def assess(brief: str, *, tier: str = "") -> dict[str, Any]:
    """The fit of a brief before its run starts."""
    return fit_of(measures_of(brief, tier=tier))


def at_the_start(brief: str) -> dict[str, Any]:
    """The fit of a brief on the configured model's measured tier, as a run starts. Never raises."""
    try:
        from app.stacks import support_matrix

        _, tier = support_matrix.the_model_and_its_tier()
        return assess(brief, tier=tier)
    except Exception as error:  # noqa: BLE001 - a run starts without a fit rather than not at all
        degraded("run_fit.assess", error)
        return {}


def with_the_plan(fit: dict[str, Any], sprints: int) -> dict[str, Any]:
    """The fit again, with the sprints the plan has; the fit as it was when there is no plan or no measures."""
    if not fit or not isinstance(fit.get("measures"), dict) or sprints <= 0:
        return fit
    again = fit_of({**fit["measures"], "sprints": int(sprints)})
    return {**again, "confirmed": fit["confirmed"]} if fit.get("confirmed") else again


def of_the_run(state: Any) -> dict[str, Any]:
    """The run's fit: the one measured at its start (or now, from its brief, for a run started before there was one),
    with its sprint plan's sprints once there is a plan. Never raises."""
    try:
        fit = dict(state.get("fit") or {})
        if not fit:
            fit = at_the_start(getattr(state.get("document"), "text", "") or "")
        sprints = len(list(getattr(state.get("sprint_plan"), "sprints", None) or []))
        return with_the_plan(fit, sprints)
    except Exception as error:  # noqa: BLE001
        degraded("run_fit.of_the_run", error)
        return {}


def opening_line(fit: dict[str, Any]) -> str:
    """The run's first message about its brief's size: the notice for a red brief, the verdict and budget otherwise."""
    if not fit or not fit.get("verdict"):
        return ""
    confirmed = fit.get("confirmed") if isinstance(fit.get("confirmed"), dict) else {}
    after = f" Started on the confirmation of {confirmed.get('by') or 'its starter'}." if confirmed else ""
    if fit.get("size") == SIZE_NOT_MEASURED:
        after += f" {SIZE_NOT_MEASURED[:1].upper()}{SIZE_NOT_MEASURED[1:]}."
    if fit.get("notice"):
        return f"{fit['notice']} Why: {'; '.join(fit.get('reasons') or [])}.{after}"
    said = f"Brief size: {fit['verdict']} against the measured envelope; budget {fit['budget_minutes']} active minutes"
    return said + (f" ({'; '.join(fit['reasons'])})." if fit.get("reasons") else ".") + after


def blocks(state: Any) -> str:
    """Why the run stops before any work, or "": only a red brief, only with `FIT_CHECK_BLOCKS` on. Never raises."""
    try:
        if not enabled():
            return ""
        fit = of_the_run(state)
        if fit.get("verdict") != RED:
            return ""
    except Exception as error:  # noqa: BLE001 - a run goes on when the check cannot be made
        degraded("run_fit.blocks", error)
        return ""
    why = f"Not deliverable: {BLOCKED_SAID}. {fit.get('notice') or NOTICE} Why: {'; '.join(fit.get('reasons') or [])}."
    _record(state, why, fit)
    return why


def past_the_budget(state: Any, *, run_id: str | None = None, now: datetime | None = None) -> dict[str, Any] | None:
    """Before new work starts: the run's stop for its whole-run budget, or None while it may start it.

    None when a person already resumed the run after such a stop (that resume is their choice to go on), when the
    run's minutes cannot be measured, or while they are inside the budget. Never raises.
    """
    try:
        stopped = state.get("run_budget_stop")
        # A person's resume past a stop for the budget is their choice to go on; past a stop for their confirmation,
        # the budget still holds.
        if stopped and not (isinstance(stopped, dict) and stopped.get("kind") == CONFIRMATION_KIND):
            return None
        fit = of_the_run(state)
        if not fit:
            return None
        from app.graph import sprint_time_budget
        from app.observability.transcript import _run_id_from_config, transcript_path

        path = transcript_path(run_id or _run_id_from_config() or "")
        if path is None or not path.is_file():
            return None
        clock = sprint_time_budget.run_clock(path, now)
        reference = float(fit.get("budget_minutes") or budget_minutes(str(fit.get("verdict") or RED)))
        budget = reference * clock.factor
        minutes = clock.paced
        backstop = clock.active > budget * BACKSTOP_FACTOR
        if minutes <= budget and not backstop:
            return None
    except Exception as error:  # noqa: BLE001 - a run whose minutes are not measured goes on as before
        degraded("run_fit.budget", error)
        return None
    said = clock.said()
    if minutes > budget:
        why = (f"{BUDGET_SAID}: {minutes:.0f} active minutes against {budget:.0f} for a {fit.get('verdict')} brief"
               + (f" ({said})" if said else "") + ", so no new work was started")
    else:
        why = (f"{BACKSTOP_SAID}: {clock.active:.0f} active minutes on the wall clock, {clock.waited:.0f} of them "
               f"waiting on the model, past {BACKSTOP_FACTOR:g} times its budget of {budget:.0f} for a "
               f"{fit.get('verdict')} brief; its own work took {minutes:.0f}, inside the budget. The model server was "
               "slow or not answering, so no new work was started")
    stop = {"minutes": round(minutes, 1), "budget_minutes": budget, "verdict": fit.get("verdict"), "why": why,
            "reference_budget_minutes": reference, "backstop": minutes <= budget, **clock.as_record()}
    _record(state, why, fit, minutes=round(minutes, 1), **clock.as_record())
    return stop


#: Where new work starts: the lead plans a sprint - its first plan, a plan again after an attempt, a revision a review
#: sent back, the last sprint again for a release held back, an escalation's plan for the foundation.
NEW_WORK_STAGES = frozenset({"technical_lead"})
#: The nodes whose hand-on to new work the budget does not stop: the lead itself (its own retries of one plan are the
#: stage in flight), the sprint boundary (it reads the budget itself, `nodes.closing.sprint_advance_node`), and a
#: person's decisions - a change asked for, a stuck sprint sent back to be planned again - which, like a resume after a
#: budget stop, are their choice to go on.
NOT_STOPPED_BY_THE_BUDGET = frozenset({"technical_lead", "sprint_advance", "escalation_retry", "escalation_accept",
                                       "change_request"})


def stopped_by_the_budget(node: str) -> bool:
    """Whether what `node` hands on is held to the whole-run budget."""
    return node not in NOT_STOPPED_BY_THE_BUDGET and not node.startswith("user_review_")


#: How the error of a run stopped for its person's confirmation begins: its plan made the brief red, and the start
#: never asked (Fable review 2026-12-10, B10).
CONFIRMATION_STOP_SAID = "Stopped for its person's confirmation"
#: The `kind` of a `run_budget_stop` that is this stop, not the budget's.
CONFIRMATION_KIND = "confirmation"


def unconfirmed_after_the_plan(state: Any) -> dict[str, Any] | None:
    """The fit of a run whose sprint plan makes its brief red when its start did not ask for its person's confirmation
    (the brief was green or amber at the start), or None. A run confirmed at its start, one red at its start (the start
    API asked), one with no fit, and one already stopped (for its budget or this) - a resume is its person's choice to
    go on - are never stopped here. Never raises.

    Found in the Fable review 2026-12-10 (B10): the start API asks for a confirmation only of a brief red as written;
    a brief that is amber at the start and planned in four sprints is red by the same table, and was warned about in
    its notice and then built - a run larger than anything measured, accepted with no person's yes.
    """
    try:
        if state.get("run_budget_stop"):
            return None
        start = dict(state.get("fit") or {})
        if not start or start.get("verdict") == RED or start.get("confirmed"):
            return None
        now = of_the_run(state)
        return now if now.get("verdict") == RED else None
    except Exception as error:  # noqa: BLE001 - the run goes on as before
        degraded("run_fit.unconfirmed_after_the_plan", error)
        return None


def stopped_for_confirmation(state: Any) -> bool:
    """Whether the run stands stopped for its person's confirmation (`unconfirmed_after_the_plan`), not yet resumed."""
    if not hasattr(state, "get"):
        return False
    stop = state.get("run_budget_stop")
    return (isinstance(stop, dict) and stop.get("kind") == CONFIRMATION_KIND and not stop.get("resumed")
            and str(state.get("error") or "").startswith(CONFIRMATION_STOP_SAID))


def held_to_the_budget(node: str, state: Any, update: Any) -> Any:
    """What `node` hands on, or the run's budget stop when that would start new work past the whole-run budget.

    Found on a run whose one sprint was planned again and again: the budget was read only before another sprint, which
    a sprint planned again never reaches. So it is read wherever a plan would start (`NEW_WORK_STAGES`), after the node
    has finished - no stage in flight is cut - and past it the run ends as the sprint boundary's stop ends it: failed,
    not deliverable for its budget, with what accepted sprints proved delivered (`nodes.closing.failed_node`), and a
    resume goes on to the plan that was not started. Never raises.
    """
    if not isinstance(update, dict) or update.get("stage") not in NEW_WORK_STAGES or not stopped_by_the_budget(node):
        return update
    seen = {**dict(state or {}), **update}
    # A plan that made the brief red, which nobody confirmed, waits for its person before any building (B10).
    red = unconfirmed_after_the_plan(seen)
    if red is not None:
        why = "; ".join(red.get("reasons") or []) or "past the measured envelope"
        said = (f"{CONFIRMATION_STOP_SAID}: its sprint plan makes the brief larger than the measured envelope (red), "
                f"and its start was never confirmed. Why: {why}. Resume the run to go on - it would be tried for at "
                f"most {red.get('budget_minutes') or budget_minutes(RED)} active minutes and may end in a partial "
                "delivery.")
        logger.warning("%s hands on to %s, but %s", node, update["stage"], said)
        _record(seen, said, red)
        return {**update, "stage": "failed", "error": said,
                "run_budget_stop": {"why": said, "kind": CONFIRMATION_KIND, "next_stage": update["stage"],
                                    "stopped_by": node}}
    stop = past_the_budget(seen)
    if stop is None:
        return update
    try:
        index = int(seen.get("current_sprint_index") or 0)
        planned = len(list(getattr(seen.get("sprint_plan"), "sprints", None) or []))
        tried = any(isinstance(entry, dict) and int(entry.get("sprint_index") or 0) == index
                    for entry in seen.get("sprint_attempts") or [])
    except Exception as error:  # noqa: BLE001 - the stop stands without naming the sprint
        degraded("run_fit.held", error)
        index, planned, tried = 0, 0, False
    what = (f"Sprint {index + 1} of {planned} was not {'planned again' if tried else 'started'}" if planned
            else "No sprint was planned")
    logger.warning("%s hands on to %s, but %s", node, update["stage"], stop["why"])
    return {
        **update,
        "stage": "failed",
        "error": f"{STOPPED_SAID}: {stop['why']}. {what}.",
        "run_budget_stop": {**stop, "next_stage": update["stage"], "after_sprint": index, "stopped_by": node},
    }


def the_budget_stopped_it(state: Any) -> bool:
    """Whether the run stands stopped at its whole-run budget: a stop recorded that no person has resumed past, and,
    when the run names why it failed, that reason is the stop's (a run stopped and resumed before resumes were marked
    may fail later for another reason)."""
    if not hasattr(state, "get"):
        return False
    stop = state.get("run_budget_stop")
    if not stop or (isinstance(stop, dict) and stop.get("resumed")):
        return False
    error = str(state.get("error") or "")
    return not error or error.startswith(STOPPED_SAID)


def _record(state: Any, message: str, fit: dict[str, Any], **fields: Any) -> None:
    try:
        from app.observability.transcript import _run_id_from_config, record

        record(_run_id_from_config(), str(state.get("stage") or ""), RECORD_KIND, message=message,
               verdict=fit.get("verdict"), budget=fit.get("budget_minutes"), **fields)
    except Exception as error:  # noqa: BLE001 - the decision stands without its record
        degraded("record.run_fit", error)


__all__ = ["AMBER", "BACKSTOP_FACTOR", "BACKSTOP_SAID", "BLOCKED_SAID", "BUDGET_SAID", "Band", "CONFIRMATION_NEEDED", "ENVELOPE", "GREEN",
           "LEAST_STATEMENTS", "MOST_ROUTES", "NEW_WORK_STAGES", "NOTICE", "NOT_STOPPED_BY_THE_BUDGET", "ON_BY_DEFAULT",
           "RECORD_KIND", "RED", "SIGNS_FOR_RED", "SIZE_NOT_MEASURED", "STOPPED_SAID", "assess",
           "at_the_start", "band", "blocks", "budget_minutes", "but_for_the_structure", "STRUCTURAL", "structure_of", "confirmation", "enabled", "fit_of", "held_to_the_budget",
           "measures_of", "needs_confirmation", "of_the_run", "opening_line", "past_the_budget", "start_refused",
           "stopped_for_confirmation", "unconfirmed_after_the_plan", "CONFIRMATION_KIND", "CONFIRMATION_STOP_SAID",
           "statements_in", "statements_of", "stopped_by_the_budget", "the_budget_stopped_it", "with_the_plan"]


declare_switch("FIT_CHECK_BLOCKS", "Run scope", signal=BLOCKED_SAID, record=RECORD_KIND, review_by="2027-01-15")
