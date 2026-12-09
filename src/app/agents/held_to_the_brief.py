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


__all__ = ["ADDED_BEHAVIOURS", "AFTER_THE_BRIEF", "held", "unasked", "what_the_brief_says",
           "with_advice_beyond_the_brief_held"]
