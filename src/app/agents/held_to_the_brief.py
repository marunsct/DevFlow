"""A red or amber brief is held to the brief: advice that adds behaviour it does not name waits (LF.2113).

Measured on a medium run (red): the brief asked for no rate limit, the security adviser's limit (20 sign-ins in 15
minutes) was adopted into sprint 1, the QA lead's finding that no test proved the 429 held the suite for a person,
and the person answered "implement rate limiting as requested in the brief" - the gate's text never said the brief did
not ask for it. The locked test that needed the limit and 72 tests that sign in 78 times could not pass together, and
the run failed. Its plan also carried a version header, a lead role and soft delete the brief never named.

So, past the measured envelope (a red or amber fit, `app.graph.run_fit`):

- an adopted advice item that names a behaviour of `ADDED_BEHAVIOURS` the brief does not name is recorded as declined
  "after the brief's criteria" (`with_advice_beyond_the_brief_held`). Declined, no sprint owes it, no specialist checks
  it and no lead is given it - so no test is written for it;
- a gate a person answers quotes, for each behaviour its findings name, whether the brief names it
  (`what_the_brief_says`).

"The brief names it" is read mechanically: the brief's text holds one of the behaviour's words or their obvious stems.
Conservative on purpose: only the behaviours in the table are judged, and an item that names none, or one the brief's
words touch at all, is kept as before. A green brief is not changed.
"""
from __future__ import annotations

import logging
import re
from typing import Any

logger = logging.getLogger(__name__)

#: Behaviour advisers add that a brief may not ask for: (what it is called, how an item names it, how a brief names
#: it). A brief's pattern is the wider of the two, so a brief that touches the subject at all keeps the item.
ADDED_BEHAVIOURS: tuple[tuple[str, re.Pattern[str], re.Pattern[str]], ...] = (
    ("a rate limit",
     re.compile(r"\brate[- ]?limit\w*|\bthrottl\w*|\btoo many requests\b|\b429\b", re.I),
     re.compile(r"\brate[- ]?limit\w*|\bthrottl\w*|\btoo many requests\b|\b429\b|\brequests? per\b|\bbrute[- ]?force\b"
                r"|\blimit\w*\b[^.\n]{0,30}\b(?:requests|calls|attempts)\b"
                r"|\b(?:requests|calls|attempts)\b[^.\n]{0,30}\blimit", re.I)),
    # Roles of people, never a page element's accessible role ("role=button" is the interface, not a permission).
    ("user roles",
     re.compile(r"\brole[- ]based\b|\brbac\b|\b(?:user|account|member|admin\w*|team[_ -]?\w+|`?\w+_\w+`?)\s+roles?\b"
                r"|\broles?\s+(?:field|column|claim)\b|\badmin(?:istrator)?[- ]only\b", re.I),
     re.compile(r"\broles?\b|\brbac\b|\badmin\w*|\bpermission\w*|\bprivileg\w*|\bmanagers?\b|\bleads?\b", re.I)),
    ("soft delete",
     re.compile(r"\bsoft[- ]?delet\w*|\bdeleted_at\b|\btrash\w*|\brecycle bin\b", re.I),
     re.compile(r"\bsoft[- ]?delet\w*|\bdeleted_at\b|\btrash\w*|\brecycle bin\b|\brestor\w*|\bundo\w*|\bundelet\w*"
                r"|\barchiv\w*|\brecover\w*", re.I)),
    ("a version check on updates",
     re.compile(r"\boptimistic (?:lock\w*|concurrency)|\bversion header\b|\bx-[\w-]*version\b|\betags?\b|\bif-match\b"
                r"|\bversion (?:field|column|number) (?:on|for|to)\b", re.I),
     re.compile(r"\boptimistic\b|\bconcurren\w*|\bversion\w*|\betags?\b|\bif-match\b|\bconflict\w*"
                r"|\bsimultaneous\w*|\bat the same time\b", re.I)),
    ("an account lockout",
     re.compile(r"\block[- ]?out\b|\block(?:s|ed)? (?:the )?account\b", re.I),
     re.compile(r"\block[- ]?out\b|\block\w* (?:the )?accounts?\b|\bfailed (?:sign[- ]?in|log[- ]?in) attempts?\b",
                re.I)),
    ("two-factor sign-in",
     re.compile(r"\b(?:two|2|multi)[- ]?factor\b|\b2fa\b|\bmfa\b|\btotp\b|\bone[- ]time (?:code|password)\b", re.I),
     re.compile(r"\b(?:two|2|multi)[- ]?factor\b|\b2fa\b|\bmfa\b|\btotp\b|\bone[- ]time (?:code|password)\b", re.I)),
    ("an audit log",
     re.compile(r"\baudit(?:ing)? (?:log|trail)\w*", re.I),
     re.compile(r"\baudit\w*|\bhistory\b|\bactivity (?:log|feed)\b", re.I)),
)

#: Why an item held to the brief is recorded as it is; the advisers' checks and the plan read "declined".
AFTER_THE_BRIEF = "declined - after the brief's criteria: the brief does not name {what}"


def unasked(text: str, brief: str) -> list[str]:
    """The behaviours `text` names that the brief does not name, in table order. Pure."""
    return [what for what, said, named in ADDED_BEHAVIOURS
            if said.search(str(text or "")) and not named.search(str(brief or ""))]


def _the_brief_line(brief: str, named: re.Pattern[str]) -> str:
    for line in str(brief or "").splitlines():
        if named.search(line):
            return " ".join(line.split())[:200]
    return ""


def what_the_brief_says(texts: list[str], brief: str) -> list[str]:
    """For each behaviour of the table `texts` name, whether the brief asks for it, quoting the brief where it does.

    One line per behaviour, in table order; [] when the texts name none of them or there is no brief to read. Pure.
    """
    if not str(brief or "").strip():
        return []
    joined = "\n".join(str(text) for text in texts or [])
    lines = []
    for what, said, named in ADDED_BEHAVIOURS:
        if not said.search(joined):
            continue
        line = _the_brief_line(brief, named)
        lines.append(f"{what}: the brief says \"{line}\"" if line
                     else f"{what}: the brief does not name it - it came from a specialist's advice or a review, "
                          "not from what was asked for")
    return lines


def held(state: Any) -> bool:
    """Whether the run's brief is past the measured envelope (red or amber), so advice beyond it waits. Never raises.

    The fit measured at the run's start, with the sprints planned once there is a plan; a run with no fit kept is not
    held."""
    try:
        from app.graph import run_fit

        if not (state.get("fit") if hasattr(state, "get") else None):
            return False
        return run_fit.of_the_run(state).get("verdict") in (run_fit.RED, run_fit.AMBER)
    except Exception:  # noqa: BLE001 - a fit that cannot be read changes nothing
        logger.debug("Could not read the run's fit", exc_info=True)
        return False


_DECISION = re.compile(r"\s*\[?([A-Z]{2,3}-\d+)\]?\s*[:\-–—]\s*(.*)$")


def with_advice_beyond_the_brief_held(specification: Any, advice: dict[str, list[str]] | None, brief: str) -> Any:
    """`specification` with each adopted item that names a behaviour the brief does not name recorded as declined,
    after the brief's criteria. An item with no decision line yet is given one. Unchanged when nothing is to change.
    Never raises. The caller decides whether the brief is held (`held`).
    """
    if not advice or not str(brief or "").strip() or not hasattr(specification, "model_copy"):
        return specification
    try:
        from app.agents.specialist_advice import _numbered

        texts = {ident: text for _, ident, text in _numbered(advice)}
        lines = [str(line) for line in getattr(specification, "specialist_advice_decisions", None) or []]
        answered: set[str] = set()
        out: list[str] = []
        changed: list[str] = []
        for line in lines:
            found = _DECISION.match(line)
            ident = found.group(1) if found else ""
            if ident:
                answered.add(ident)
            beyond = unasked(texts.get(ident, ""), brief) if ident else []
            if beyond and not re.search(r"\bdeclin", found.group(2), re.I):
                out.append(f"{ident}: " + AFTER_THE_BRIEF.format(what=", ".join(beyond)))
                changed.append(ident)
            else:
                out.append(line)
        for ident, text in texts.items():
            beyond = unasked(text, brief)
            if ident not in answered and beyond:
                out.append(f"{ident}: " + AFTER_THE_BRIEF.format(what=", ".join(beyond)))
                changed.append(ident)
        if not changed:
            return specification
        logger.info("Advice beyond a brief past the envelope, recorded as after the brief's criteria: %s",
                    ", ".join(changed))
        return specification.model_copy(update={"specialist_advice_decisions": out})
    except Exception:  # noqa: BLE001 - the decisions stand as written
        logger.warning("The advice decisions could not be held to the brief", exc_info=True)
        return specification


#: The decision recorded for a review finding that asks for a behaviour the brief does not name (LF.2131).
DECLINED = "declined - the brief does not name it"

#: Words just before a behaviour that ask for it to be added, tested or enforced: "No test verifies rate limiting",
#: "has no rate limiting", "Add a rate limit". A finding that only mentions it ("its tests sign in again and are
#: answered 429; sign in once") asks the suite to spend less, not for the limit.
_ASKS_FOR_IT = re.compile(
    r"\bno (?:acceptance |automated |\w+ )?(?:tests?|checks?)\b|\bnot (?:tested|verified|checked|enforced|covered"
    r"|implemented|proved?n?)\b|\buntested\b|\bmissing\b|\black(?:s|ing)?\b|\bhas no\b|\bthere is no\b|\bwithout\b"
    r"|\b(?:add|implement|introduce|enforce)\b"
    r"|\bdoes(?: not|n't) (?:test|verify|check|prove|enforce|cover|exercise|implement|assert|apply|have)\b"
    r"|\bnever (?:tests?|verif\w+|checks?|prov\w+|exercis\w+|enforc\w+|assert\w*)\b", re.I)
#: How far before a behaviour the words asking for it are read, within its sentence.
_ASKED_WITHIN = 80


def asks_for_beyond_the_brief(finding: Any, brief: str) -> list[str]:
    """The behaviours of the table a review finding asks to be added, tested or enforced that the brief does not name:
    asked in the words just before it, in its sentence. [] for one that only mentions them, names none, or with no
    brief to read. Pure."""
    text = " ".join(str(finding or "").split())
    if not str(brief or "").strip():
        return []
    asked: list[str] = []
    for sentence in re.split(r"(?<=[.;!?])\s+", text):
        for what, said, named in ADDED_BEHAVIOURS:
            if what in asked or named.search(brief):
                continue
            if any(_ASKS_FOR_IT.search(sentence[max(0, m.start() - _ASKED_WITHIN):m.start()])
                   for m in said.finditer(sentence)):
                asked.append(what)
    return [what for what, _, _ in ADDED_BEHAVIOURS if what in asked]


def findings_held_to_the_brief(state: Any, update: dict[str, Any], findings: list[Any], *, point: str,
                               raised_by: str) -> list[Any]:
    """`findings` without those asking for a behaviour of the table the brief does not name, on a run past the
    measured envelope (`held`); each left out is recorded as a decision, `DECLINED`, by the harness (LF.2131).

    Measured on a medium run (red): the QA lead's finding that no test proved a 429 for a limit the brief never asked
    for held the suite for a person, the answer locked a test of it, and the suite could not be green as a whole. A
    green run, or a finding that names none of the table's behaviours, is left as it was. Never raises.
    """
    try:
        if not findings or not held(state):
            return list(findings or [])
        brief = str(getattr(state.get("document"), "text", "") or "")
        from app.decisions import record_decision

        kept: list[Any] = []
        for finding in findings:
            beyond = asks_for_beyond_the_brief(finding, brief)
            if not beyond:
                kept.append(finding)
                continue
            what = ", ".join(beyond)
            record_decision(
                state, update, point=point,
                question=f"{raised_by.capitalize()} asks for {what}, which the brief does not name: is it built and "
                         "tested?",
                options=[DECLINED, "built and tested as the finding asks"],
                decision=DECLINED,
                rationale=(f"The brief is past the measured envelope, so it is held to the brief (LF.2113), and the "
                           f"brief does not name {what}. The finding: {' '.join(str(finding).split())}")[:1500],
                decided_by="auto",
            )
            logger.info("A finding of %s asks for %s, which the brief does not name: declined", raised_by, what)
        return kept
    except Exception:  # noqa: BLE001 - every finding stands as written
        logger.warning("Findings could not be held to the brief", exc_info=True)
        return list(findings or [])


def review_held_to_the_brief(state: Any, update: dict[str, Any], review: Any) -> Any:
    """`review` (the architecture review) with each finding that asks for a behaviour of the table the brief does not
    name made a note that asks for no revision, on a run past the measured envelope; each recorded as `DECLINED`
    (LF.2131). Unchanged otherwise. Never raises."""
    try:
        findings = list(getattr(review, "findings", None) or [])
        if not findings or not held(state):
            return review

        def text(finding: Any) -> str:
            return " ".join(str(getattr(finding, name, "") or "")
                            for name in ("description", "required_remediation")) or str(finding)

        asking = [finding for finding in findings if getattr(finding, "severity", "") not in ("minor", "informational")
                  and asks_for_beyond_the_brief(text(finding), str(getattr(state.get("document"), "text", "") or ""))]
        if not asking:
            return review
        findings_held_to_the_brief(state, update, [text(finding) for finding in asking],
                                   point="technical_specification", raised_by="the architecture reviewer")
        return as_notes(review, asking, DECLINED)
    except Exception:  # noqa: BLE001 - the review stands as written
        logger.warning("The architecture review could not be held to the brief", exc_info=True)
        return review


def as_notes(review: Any, asking: list[Any], said: str) -> Any:
    """`review` with each finding of `asking` made a note that asks for no revision, `said` before its description:
    how the harness declines a review finding it has decided (also `specification_consistency`, LF.2136)."""
    notes = {id(finding) for finding in asking}
    return review.model_copy(update={"findings": [
        finding.model_copy(update={"severity": "minor", "description": f"({said}) {finding.description}"})
        if id(finding) in notes else finding for finding in list(getattr(review, "findings", None) or [])]})


#: The specification's sections that hold its own text, not a record of advice or a question left open.
_NOT_ITS_OWN_TEXT = frozenset({"specialist_advice_decisions", "open_questions"})
#: A sentence that keeps a behaviour out, defers it, or answers that it is not built.
_KEPT_OUT = re.compile(
    r"\b(?:no|not|without|never|none|out of scope|defer\w*|later release|exclud\w*|declin\w*|future)\b", re.I)
_KEPT_OUT_AFTER = re.compile(
    r"[\s,:()`'\"]*(?:(?:is|are|will be|stays?)\s+)?(?:not\b|deferred|out of scope|excluded|declined|left out)", re.I)


#: An item of a list: up to three words, never one that opens a new statement.
_ITEM = r"(?:(?!(?:and|but|so)\b)[\w`'-]+)(?:\s+(?!(?:and|but|so)\b)[\w`'-]+){0,2}"
#: Text ending inside a list a "no" heads: "no tags, authorship or <here>", "no tags, authorship, <here>". The words
#: around the mention are read by `_KEPT_OUT`; a long list puts its "no" further off than they reach.
_IN_A_RULED_OUT_LIST = re.compile(
    rf"(?i)\b(?:no|without|never|nor)\s+{_ITEM}(?:(?:,\s*{_ITEM})*,?\s+(?:or|nor)|(?:,\s*{_ITEM})+,)\s+$")


#: A sentence that opens a list of what is not built (M2.35): "Defers: ...", "Explicitly deferred, because the brief does
#: not ask for them: ...", "Also out of scope by the brief's silence, and not added: ...". Every item to the sentence's
#: end is left out, whatever separates them.
_OPENS_WHAT_IS_LEFT_OUT = re.compile(
    r"(?i)^[\s\-*`_(]*(?:(?:also|explicitly|deliberately|intentionally|everything|this release|the product)\s+)*"
    r"(?:defers?|deferred|out of scope|not (?:built|included|added|in scope)|excluded|excludes|left out|leaves out)\b"
    r"[^:]{0,120}:")
#: Words anywhere in a sentence that turn what it names down: "its rate-limit clause is declined because ...", "No test
#: asserts a duration, a rate limit ..., because the product has none of them".
_TURNED_DOWN = re.compile(r"(?i)\bdeclined\b|\b(?:product|service|specification|release)\s+(?:has|adds|sets)\s+none\b|"
                          r"\bnone\s+(?:is|are)\s+added\b")


def _stated_sentences(line: str) -> list[str]:
    """The sentences of a line that may state something built: a list of what is left out is dropped whole, its items
    after a semicolon too. Measured on one batch of runs: 16 of the 18 findings read held a specification for an item
    of such a list ("rate limiting or spam filtering;" after "Defers: accounts; ...") or for an option it turned down."""
    return [sentence for whole in re.split(r"(?<=[.!?])\s+", line) if not _OPENS_WHAT_IS_LEFT_OUT.match(whole)
            for sentence in re.split(r"(?<=;)\s+", whole) if not _TURNED_DOWN.search(sentence)]


def in_the_specification_s_prose(specification: Any, brief: str) -> list[tuple[str, str]]:
    """(behaviour, sentence) for each behaviour of the table the specification's own sections state and the brief
    does not name, first sentence each; [] for none, or with no brief to read (LF.2131). A sentence that keeps the
    behaviour out ("no rate limit", "soft delete is deferred") states nothing. Pure."""
    if not str(brief or "").strip() or specification is None:
        return []
    if hasattr(specification, "model_dump"):
        specification = specification.model_dump()
    values = ([value for key, value in specification.items() if key not in _NOT_ITS_OWN_TEXT]
              if isinstance(specification, dict) else [specification])
    lines: list[str] = []
    from app.graph.design_revision_cross_checked import _under_their_heading, claims

    def walk(value: Any) -> None:
        if isinstance(value, dict) and "decision" in value:
            # A decision's record states what was decided, not the alternatives it weighed.
            lines.extend(claims(value))
        elif isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                walk(item)
        elif value not in (None, ""):
            # The items of a list headed as leaving things out ("WHAT IS EXPLICITLY DEFERRED") state nothing built.
            lines.extend(_under_their_heading(str(value)))

    walk(values)
    found: dict[str, str] = {}
    for line in lines:
        for sentence in _stated_sentences(line.strip(" -*\t")):
            sentence = " ".join(sentence.split())
            for what, said, named in ADDED_BEHAVIOURS:
                stated = said.search(sentence)
                if stated is None or what in found or named.search(brief):
                    continue
                # Kept out when the words just around it say so: "no rate limit", "soft delete is deferred".
                if (_KEPT_OUT.search(sentence[max(0, stated.start() - 40):stated.start()])
                        or _IN_A_RULED_OUT_LIST.search(sentence[:stated.start()])
                        or _KEPT_OUT_AFTER.match(sentence[stated.end():])):
                    continue
                found[what] = sentence[:240]
    return [(what, found[what]) for what, _, _ in ADDED_BEHAVIOURS if what in found]


__all__ = ["ADDED_BEHAVIOURS", "AFTER_THE_BRIEF", "DECLINED", "as_notes", "asks_for_beyond_the_brief", "review_held_to_the_brief",
           "findings_held_to_the_brief", "held", "in_the_specification_s_prose", "unasked", "what_the_brief_says",
           "with_advice_beyond_the_brief_held"]
