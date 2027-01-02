"""The specification revised by edits, and only for the findings held as product-breaking (LF.2603 to LF.2606, behind
`SPECIFICATION_REVISED_BY_EDITS`).

Measured over 156 runs: after the design review the architect wrote a median of 61,000 tokens more, 1,814 call-minutes
in all, against 47,000 for the first draft. In 92 of those runs the review held nothing - every gating finding was about
the document, not the product (`app.graph.fast_design_gate`) - and the revision still took 924 call-minutes. Each
section a finding touched was written again whole (`app.graph.specification_parts.revised_in_place`), whatever the size
of the change.

With the switch on, in fast delivery:

- A review that holds no finding as product-breaking sends nothing back. The specification is approved, and its findings
  are kept as notes for those who plan and build (`after_a_review`, `notes_section`).
- A review that holds some sends back those alone; the others are kept as the same notes (`what_is_sent_back`).
- The architect answers with SEARCH/REPLACE edits of the specification's text (`revised_by_edits`), in the form and
  with the matching the fixes of a long file use (`app.graph.anchored_edits`). Edits that cannot be made are told back
  once. Then, or when an edit loses or renumbers a criterion of the brief, None: the sections are written again as
  before. The edited specification gets the cross-check a rewritten one gets.

The findings not held rest on the gate's own sorting, so the switch does nothing where that gate does not apply. A
change that could cost quality - a revision also settled contradictions that were not held - so a switch, off until
measured.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any, Iterable

from app.switches import declare_switch, is_on

logger = logging.getLogger(__name__)

#: Off in code like every switch; the compose file says whether it is on.
ON_BY_DEFAULT = False

#: The state key of the findings kept for those who plan and build: one line each, the whole finding.
KEY = "design_review_notes"

#: The words every decision it takes gives, which the audit's switch-firing check reads.
SAID = "revised only for what the review held"
BY_EDITS = "by edits"
WRITTEN_AGAIN = "its sections written again"
KEPT = "finding(s) kept as notes for the builders"


def enabled() -> bool:
    return is_on("SPECIFICATION_REVISED_BY_EDITS", ON_BY_DEFAULT)


def applies() -> bool:
    """Whether a review's findings are sorted into those sent back and those kept as notes: on, and the gate that
    holds the product-breaking ones applies."""
    from app.graph import fast_design_gate

    return enabled() and fast_design_gate.applies()


# --- What goes back, and what is kept as a note ------------------------------------------------------------------------


def what_is_sent_back(state: Any) -> list[str]:
    """The findings held as product-breaking, as the architect is asked to settle them; [] when the switch is off or
    none is held, and the caller sends every finding as before."""
    if not applies():
        return []
    from app.graph import fast_design_gate

    return [str(entry.get("text")) for entry in fast_design_gate.open_held(state) if entry.get("text")]


def after_a_review(state: Any, update: dict[str, Any], review: Any, blocking: list[Any]) -> bool:
    """Whether the specification is built from as it is, its findings kept as notes: none of them is held.

    Called after the gate has sorted the review's findings (`update` holds its ledger). Keeps the findings not held as
    notes either way, drops the notes this review finds resolved, and leaves of the workflow's own checks that
    overturned an approval only those whose finding is sent back. Never raises; False, as before, when it cannot tell.
    """
    try:
        return _after_a_review(state, update, review, blocking) if applies() else False
    except Exception as error:  # noqa: BLE001 - the review goes back to the architect as before
        from app.observability.degraded import degraded

        degraded("specification_edits.after_a_review", error)
        return False


def _after_a_review(state: Any, update: dict[str, Any], review: Any, blocking: list[Any]) -> bool:
    from app.decisions import record_decision
    from app.graph import fast_design_gate
    from app.graph.design_gate import _answers, _numbered, _text, _the_same

    if fast_design_gate.KEY not in update:
        return False  # the gate could not sort this review
    held = fast_design_gate.open_held(update)
    answers, numbers = _answers(review), _numbered(state.get("architecture_review"))
    earlier = list(state.get(KEY) or [])
    notes = [note for note in earlier if not answers.get(numbers.get(note, -1), (False, ""))[0]]
    kept: list[str] = []
    if blocking:
        gating = {id(finding) for finding in blocking}
        # The gating ones first, so a note cut for room is the least of them.
        for finding in sorted(review.findings, key=lambda found: id(found) not in gating):
            text = _text(finding)
            if any(text == entry.get("text") for entry in held):
                continue
            if not any(text == note or _the_same(text, note) for note in [*notes, *kept]):
                kept.append(text)
    if notes != earlier or kept:
        update[KEY] = [*notes, *kept]
    if held:
        sources = {str(entry.get("source")) for entry in held}
        update["approved_but_for_the_harness"] = [name for name in update.get("approved_but_for_the_harness") or []
                                                  if name in sources]
    if kept:
        record_decision(
            state, update, point="technical_specification",
            question="Which of the design review's findings is the specification revised for?",
            options=["every finding", "the findings held as product-breaking"],
            decision=f"{SAID}: {len(held)} finding(s) sent back, {len(kept)} {KEPT}",
            rationale=("A finding that does not say the product cannot work changes the document, not the product. "
                       "Those who plan and build are given: " + "; ".join(kept))[:1500],
        )
    return bool(blocking) and not held


NOTES_HEADING = "--- Notes of the design review, not settled in the specification ---"
#: Characters of notes put into one planning or build request.
MOST_NOTE_CHARACTERS = 4_000


def notes_section(state: Any) -> str:
    """The findings kept as notes, for a planning or build request; "" when there are none. Each is there: when they
    do not all fit, each is cut to its share of the room."""
    notes = [" ".join(str(note).split()) for note in (state.get(KEY) if isinstance(state, dict) else None) or []]
    notes = [note for note in notes if note]
    if not notes:
        return ""
    if sum(map(len, notes)) > MOST_NOTE_CHARACTERS:
        share = MOST_NOTE_CHARACTERS // len(notes)
        notes = [note if len(note) <= share else note[: share - 1] + "…" for note in notes]
    return (f"\n\n{NOTES_HEADING}\n" + "\n".join(f"- {note}" for note in notes)
            + "\nThe review found these in the specification, and it was not changed for them. Where one concerns what "
              "you plan or write, take the reading that keeps the brief and the interface contract true; where a note "
              "disagrees with either of them, they decide. Add nothing the brief does not ask for.\n")


# --- The specification as text that can be edited ---------------------------------------------------------------------

_MARKER = re.compile(r"^\[\[([a-z_]+) (\d+|new)\]\][ \t]*$", re.M)


def _fields(specification: Any) -> dict[str, Any]:
    return specification.model_dump(mode="json")


def as_text(specification: Any) -> str:
    """The specification as plain text: each entry after a line naming its section and number."""
    parts = []
    for name, value in _fields(specification).items():
        for number, entry in enumerate(value if isinstance(value, list) else [value] if value else [], start=1):
            written = entry if isinstance(entry, str) else json.dumps(entry, indent=1, ensure_ascii=False)
            parts.append(f"[[{name} {number}]]\n{written}\n")
    return "\n".join(parts)


def from_text(specification: Any, text: str) -> Any:
    """The specification `text` holds, in the form of `specification`. Raises ValueError saying what cannot be read."""
    fields = type(specification).model_fields
    current = _fields(specification)
    pieces = _MARKER.split(text)
    if pieces[0].strip():
        raise ValueError("there is text before the first line naming a section and an entry")
    read: dict[str, list[Any]] = {name: [] for name in current}
    for name, number, body in zip(pieces[1::3], pieces[2::3], pieces[3::3]):
        if name not in fields:
            raise ValueError(f"the specification has no section `{name}`")
        body = body.strip("\n")
        if not body.strip():
            continue
        if any(isinstance(entry, dict) for entry in current[name] or []):
            try:
                read[name].append(json.loads(body, strict=False))
            except ValueError as error:
                raise ValueError(f"entry {number} of `{name}` is no longer a JSON object: {error}") from error
        else:
            read[name].append(body)
    return type(specification).model_validate({
        name: read[name] if isinstance(value, list) else "\n\n".join(read[name]) for name, value in current.items()})


# --- No criterion lost --------------------------------------------------------------------------------------------------

#: The sections that carry the criteria, each by id.
_CRITERIA_SECTIONS = ("acceptance_criteria", "test_cases", "interface_contract")
_AN_ID = re.compile(r"(?<![A-Za-z])(AC|CR)[-_](\d+)(?!\d)")
_OPENS_WITH_ITS_ID = re.compile(r"^[\s*`\"'-]*((?:AC|CR)-\d+)\b[\s*:.)–—-]*")
#: The share of words two wordings of one criterion have in common.
_ONE_CRITERION = 0.5


def _ids(entries: Iterable[Any]) -> set[str]:
    return {f"{kind}-{number}" for entry in entries or [] for kind, number in _AN_ID.findall(str(entry))}


def _alike(one: str, other: str) -> float:
    mine, theirs = (set(re.findall(r"\w+", text.lower())) for text in (one, other))
    return len(mine & theirs) / len(mine | theirs) if mine | theirs else 1.0


def criteria_harmed(before: Any, after: Any, of_the_brief: Iterable[str] = ()) -> str:
    """What the edits did to a criterion of the brief - lost it or gave it another's number - or "" for nothing.

    `of_the_brief` holds the ids of the brief's criteria; with none known, every criterion counts as one.
    """
    brief = set(of_the_brief)
    for section in _CRITERIA_SECTIONS:
        lost = _ids(getattr(before, section, None)) - _ids(getattr(after, section, None))
        lost = lost & brief if brief else lost
        if lost:
            return f"`{section}` no longer holds {', '.join(sorted(lost))}"
    was: dict[str, str] = {}
    unnumbered: list[str] = []
    for entry in getattr(before, "acceptance_criteria", None) or []:
        found = _OPENS_WITH_ITS_ID.match(entry)
        if found:
            was.setdefault(found.group(1), entry[found.end():])
        else:
            unnumbered.append(entry)
    now = list(getattr(after, "acceptance_criteria", None) or [])
    for entry in now:
        found = _OPENS_WITH_ITS_ID.match(entry)
        if not found or found.group(1) not in was:
            continue
        number, text = found.group(1), entry[found.end():]
        own = _alike(text, was[number])
        for other, its in was.items():
            if other != number and _alike(text, its) > max(own, _ONE_CRITERION):
                return f"{number} now says what {other} said"
    for entry in unnumbered:
        if not any(_alike(entry, other) >= _ONE_CRITERION for other in now):
            return f"`acceptance_criteria` no longer holds: {entry[:120]}"
    return ""


# --- The revision -----------------------------------------------------------------------------------------------------

SYSTEM = (
    "You revise a software product's technical specification by SEARCH/REPLACE edits; you reply with those edits and "
    "nothing else."
)


def instruction() -> str:
    """How the architect is asked to reply."""
    from app.graph.anchored_edits import FORM

    return (
        "Settle every required change with edits to the specification above, each in exactly this form:\n\n"
        + FORM.format(source="specification")
        + "\n\nEach SEARCH must match the specification exactly once: copy a few whole lines, and include the line "
        "above, such as `[[data_flows 2]]`, if the lines alone could match elsewhere. Keep SEARCH and REPLACE short: "
        "only the lines that change.\n"
        "- A finding can be about several sections. Edit every place that says the same thing, so that no two "
        "sections disagree after your edits.\n"
        "- Keep every acceptance criterion and its number. Change the words of one only where a required change says "
        "so.\n"
        "- To add an entry, put it after an existing one, under a line of its own such as `[[data_flows new]]`. To "
        "remove one, replace its lines, its `[[...]]` line included, with nothing.\n"
        "- Change nothing the required changes do not ask for."
    )


def revision_request(text: str, required_changes: str, context: str) -> str:
    return "\n\n".join(part for part in (
        "A software product's technical specification was reviewed. It is right but for the required changes below.",
        context.strip(),
        "--- The specification, as it stands: each entry under a line naming its section and number ---\n" + text,
        f"--- Required changes ---\n{required_changes.strip()}",
        instruction(),
    ) if part)


def _fits(request: str) -> bool:
    """Whether the request fits what the model server holds beside a reply."""
    from app.agents.context_budget import context_window
    from app.models.request_fit import chars_per_token, room_tokens

    room = room_tokens(window=context_window())
    return room is None or len(request) / chars_per_token() <= room


#: Where an edit begins: one begun and not ended, as in a reply cut at its cap, would be left out unsaid.
_AN_EDIT_BEGINS = re.compile(r"^<{5,9}[ \t]*SEARCH", re.M)


def _edited(specification: Any, text: str, reply: str) -> Any:
    """`specification` with the reply's edits made. Raises ValueError or RepositoryToolError saying why it cannot be."""
    from app.graph import anchored_edits

    edits = anchored_edits.edits_in(reply)
    if not edits:
        raise ValueError("The reply held no edit in the form asked for.")
    if len(_AN_EDIT_BEGINS.findall(reply)) > len(edits):
        raise ValueError("An edit in the reply is not complete: each ends with its `>>>>>>> REPLACE` line.")
    try:
        edited = from_text(specification, anchored_edits.applied("the specification", text, reply))
    except ValueError as error:
        raise ValueError(f"After the edits the specification cannot be read: {error}") from error
    if edited == specification:
        raise ValueError("The edits changed nothing.")
    return edited


def revised_by_edits(specification: Any, required_changes: str, model: Any, context: str,
                     of_the_brief: Iterable[str] = ()) -> tuple[Any | None, str]:
    """(`specification` with the required changes made by edits, what was done), or (None, why not): the sections are
    then written again as before. Never raises."""
    try:
        return _revised_by_edits(specification, required_changes, model, context, set(of_the_brief))
    except Exception as error:  # noqa: BLE001 - the sections are written again as before
        logger.warning("The specification could not be revised by edits", exc_info=True)
        return None, f"the edits could not be asked for: {str(error)[:200]}"


def _revised_by_edits(specification: Any, required_changes: str, model: Any, context: str,
                      brief: set[str]) -> tuple[Any | None, str]:
    from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

    from app.graph import design_revision_cross_checked as cross
    from app.graph.anchored_edits import edits_in
    from app.models.reply_text import reply_text
    from app.observability.direct_calls import config_for_this_run
    from app.tools.repository import RepositoryToolError

    text = as_text(specification)
    if from_text(specification, text) != specification:
        return None, "the specification's text does not read back as it is"
    request = revision_request(text, required_changes, context)
    if not _fits(request):
        return None, "the specification is too long to be shown whole beside a reply"
    messages: list[Any] = [SystemMessage(content=SYSTEM), HumanMessage(content=request)]
    refused = ""
    edited, reply = None, ""
    for _attempt in range(2):
        reply = reply_text(model.invoke(messages, **config_for_this_run("principal_architect", "specification_edits")))
        try:
            edited = _edited(specification, text, reply)
            break
        except (RepositoryToolError, ValueError) as error:
            refused = str(error)
            logger.info("The edits of the specification were refused: %s", refused[:300])
            messages += [
                AIMessage(content=reply or "(an empty reply)"),
                HumanMessage(content=f"{refused}\n\nNo edit was made: the specification is as it was shown. Reply with "
                                     "all the edits again, in the form asked for, with this one put right."),
            ]
    if edited is None:
        return None, f"the edits were refused twice: {refused[:300]}"
    harmed = criteria_harmed(specification, edited, brief)
    if harmed:
        return None, f"the edits harmed a criterion: {harmed}"
    before, after = _fields(specification), _fields(edited)
    changed = [name for name in after if after[name] != before[name]]
    if cross.enabled():
        in_line = cross.brought_into_line(specification, edited, changed, required_changes, model, context)
        if not criteria_harmed(specification, in_line, brief):
            edited = in_line
    return edited, f"{len(edits_in(reply))} edit(s) to {', '.join(changed)}"


def record_the_revision(state: Any, update: dict[str, Any], by_edits: bool, how: str) -> None:
    """The decision log's line for how the specification was revised."""
    from app.decisions import record_decision

    record_decision(
        state, update, point="technical_specification",
        question="How is the specification revised after its review?",
        options=["by edits to the parts concerned", "its sections written again"],
        decision=f"{SAID}: {BY_EDITS if by_edits else WRITTEN_AGAIN}",
        rationale=(how if by_edits else f"Edits were asked for first; {how}")[:1500],
    )


# --- What it did, for `loop.sh effects` -------------------------------------------------------------------------------

_KEPT_COUNT = re.compile(rf"{re.escape(SAID)}: (\d+) finding\(s\) sent back, (\d+) {re.escape(KEPT)}")


def effects_lines(decisions: str) -> list[str]:
    """The effects report's lines for this run's decision log; [] when the switch did nothing."""
    text = str(decisions or "")
    if SAID not in text:
        return []
    counts = [(int(back), int(kept)) for back, kept in _KEPT_COUNT.findall(text)]
    return [
        f"{sum(kept for _, kept in counts)} design finding(s) kept as notes, "
        f"{sum(1 for back, _ in counts if not back)} review(s) after which nothing was revised",
        f"{text.count(f'{SAID}: {BY_EDITS}')} revision(s) made by edits, "
        f"{text.count(f'{SAID}: {WRITTEN_AGAIN}')} written again after the edits failed",
    ]


__all__ = [
    "KEY", "NOTES_HEADING", "ON_BY_DEFAULT", "SAID", "SYSTEM", "after_a_review", "applies", "as_text",
    "criteria_harmed", "effects_lines", "enabled", "from_text", "instruction", "notes_section", "record_the_revision",
    "revised_by_edits", "revision_request", "what_is_sent_back",
]


declare_switch("SPECIFICATION_REVISED_BY_EDITS", "Efficiency", signal=SAID, review_by="2027-01-31")
