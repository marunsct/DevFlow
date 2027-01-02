"""A point the intake left open may not be decided by the specification with a rule the brief does not state (behind
`OPEN_POINTS_HELD_TO_THE_BRIEF`; frozen-week review 2026-12-30, section 6 item 7).

Measured over the frozen week: 86% of the intake's questions are answered "as the brief states it, nothing added",
and nothing after the intake treats such a question as unsettled. The architect then decides it, and in about eight
losing runs decided it with a rule of its own: a person who cancelled may not sign up again (the brief: "Anyone can
cancel"; the hidden test signs them up again), money split in whole cents with the odd cents handed out so balances
sum to zero (the brief: "each balance rounded to cents"). The intake had asked the very question in five of them.
Two prompt rules (`BRIEF_OVER_SPEC_ADDITIONS`, `INTAKE_ASKS_FIRST`) were on in all of them and did not stop it; the
design review called each rule "a design choice on a subject the brief does not address".

So each assumption the intake recorded where the brief does not say (`assumptions.MARK`) is an open point. At the
design review, one call a point is shown the brief, the point and the statements of the specification and of the
decisions that speak to it (picked by the words they share with the question), and quotes each statement that adds
a refusal, a rule or a limit the brief does not state, or changes a value the brief defines. The harness keeps only a
quote found word for word in those texts and not in the brief, and holds it as a major finding of the workflow's own:
the specification states its choice on the point without adding to the brief. Kept by the texts each point was read
with, so an unchanged specification is not asked about again. A model's judgement can be wrong, so a switch until its
offline replay passes and runs measure it.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

from pydantic import BaseModel, Field, field_validator

from app.switches import declare_switch, is_on

logger = logging.getLogger(__name__)

#: Off in code like every switch; the compose file says whether it is on.
ON_BY_DEFAULT = False
#: The words its finding gives, which the audit's switch-firing check reads.
SAID = "decides a point the intake left open"
#: The stage its model calls are recorded under.
STAGE = "architecture_review"
#: The most tokens a reply may take, its reasoning included.
REPLY_TOKENS = 12_000
#: The most of the brief, and of the statements on one point, the model is sent.
MOST_BRIEF_CHARS = 12_000
MOST_STATEMENTS_CHARS = 16_000
#: The most open points read for one specification, and the most quotes one finding gives.
MOST_POINTS = 8
MOST_QUOTED = 4
#: A statement shorter than this says too little to be a rule; a quote shorter than this is not kept.
SHORTEST = 20
#: Where the verdicts are kept, by the texts each point was read with.
KEPT = ".harness/open-points.json"
KINDS = ("refusal", "rule", "value")

SYSTEM = ("You hold a product's specification to the product's brief, the customer's own words. The brief is the "
          "authority; where it says nothing, the specification may choose, but it may not add a refusal or a rule "
          "the brief does not state, nor change a value the brief defines.")


def enabled() -> bool:
    return is_on("OPEN_POINTS_HELD_TO_THE_BRIEF", ON_BY_DEFAULT)


@dataclass(frozen=True)
class OpenPoint:
    """An intake question the brief does not answer, with the answer recorded."""

    id: str
    question: str
    answer: str


def open_points(decisions: Iterable[Any]) -> list[OpenPoint]:
    """Each assumption the intake recorded where the brief does not say (`assumptions.MARK`); the harness's rule on
    required values is no open point."""
    from app.agents.assumptions import MARK

    points: list[OpenPoint] = []
    seen: set[str] = set()
    for record in decisions or ():
        if not isinstance(record, dict) or record.get("point") != "product_intake":
            continue
        rationale = str(record.get("rationale") or "")
        question = " ".join(str(record.get("question") or "").split())
        if not rationale.startswith(MARK) or "the brief does not say" not in rationale or not question:
            continue
        if question in seen:
            continue
        seen.add(question)
        answer = " ".join(str(record.get("decision") or "").split())
        points.append(OpenPoint(str(record.get("id") or ""), question, answer))
    return points[:MOST_POINTS]


# --- the statements on a point ---------------------------------------------------------------------------------------

def specification_text(specification: Any) -> str:
    """The specification's own words, each of its texts on lines of its own: a structured specification's values
    (not its JSON, whose escapes no quote would match), or a written one as it is."""
    if specification is None:
        return ""
    if isinstance(specification, str):
        return specification
    if hasattr(specification, "model_dump"):
        specification = specification.model_dump()
    texts: list[str] = []

    def walk(value: Any) -> None:
        if isinstance(value, str):
            texts.append(value)
        elif isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                walk(item)

    walk(specification)
    return "\n".join(texts)


_LEAD = re.compile(r"^\s*(?:[-*+>|]+\s*|#+\s*|\d+[.)]\s+)+")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z`\"'(])")


def statements(text: str) -> list[str]:
    """The statements of `text`: each line, split at its sentences, its list marks and headings' hashes taken off."""
    found: list[str] = []
    for line in str(text or "").splitlines():
        line = _LEAD.sub("", line).strip()
        if not line:
            continue
        for sentence in _SENTENCE_END.split(line):
            sentence = " ".join(sentence.split()).strip(" |")
            if len(sentence) >= SHORTEST:
                found.append(sentence)
    return list(dict.fromkeys(found))


_COMMON = frozenset("""a an and the of to in on for with by is are be it its as at or not no from that this these those
there their them they he she his her who whom which what when where how why does do did can may might must shall
should will would could has have had was were been being if then than so such any all each every one some only also
same other into out up down about over under after before again more most less brief product given say says said
answer answered states stated nothing added owner otherwise""".split())


def _stem(word: str) -> str:
    for ending in ("ing", "ed", "es", "s"):
        if len(word) > len(ending) + 3 and word.endswith(ending):
            return word[: -len(ending)]
    return word


def _content_words(text: str) -> set[str]:
    return {_stem(word) for word in re.findall(r"[a-z][a-z'-]+", str(text).lower()) if word not in _COMMON}


def on_the_point(point: OpenPoint, texts: Sequence[str], most_chars: int = MOST_STATEMENTS_CHARS) -> list[str]:
    """The statements of `texts` that speak to `point`: those sharing at least two of its question's words (one,
    where the question has fewer than four), the most shared first, as many as `most_chars` holds, in their order."""
    asked = _content_words(point.question)
    least = 2 if len(asked) >= 4 else 1
    scored: list[tuple[int, int, str]] = []
    at = 0
    for text in texts:
        for statement in statements(text):
            shared = len(asked & _content_words(statement))
            if shared >= least:
                scored.append((shared, at, statement))
            at += 1
    picked: list[tuple[int, str]] = []
    total = 0
    for shared, place, statement in sorted(scored, key=lambda item: (-item[0], item[1])):
        if total + len(statement) + 8 > most_chars:
            continue
        picked.append((place, statement))
        total += len(statement) + 8
    return [statement for _, statement in sorted(picked)]


# --- the request and the reply ---------------------------------------------------------------------------------------

def request(brief: str, point: OpenPoint, said: Sequence[str]) -> str:
    """What the model is asked about one open point."""
    listed = "\n".join(f"{n}. {statement}" for n, statement in enumerate(said, 1))
    return (
        f"The brief:\n\n{str(brief).strip()[:MOST_BRIEF_CHARS]}\n\n"
        f"An open point. The product's intake asked: \"{point.question}\" The brief's words do not answer it, and "
        f"the intake recorded: \"{point.answer}\".\n\n"
        f"The statements of the specification and of its decisions that speak to this point, numbered:\n\n{listed}\n\n"
        "On this point the specification may state a choice, but the choice may not go beyond the brief. The intake "
        "found that the brief's words do not answer this point, so a statement that answers it by refusing, "
        "forbidding or limiting something goes beyond the brief even where a sentence of the brief can be argued to "
        "imply it. Quote each statement above that, on this point, does one of these:\n"
        "- refusal: refuses or forbids something the brief does not refuse (an input, an action, a second time, a "
        "case);\n"
        "- rule: adds a rule or a limit the brief does not state (a condition, a bound, an extra step that changes "
        "what the product answers);\n"
        "- value: changes a value or result the brief defines (how a number the brief names is worked out, rounded "
        "or shared out; an order, a count or a form the brief gives). Where the brief gives a rule that works a "
        "result out (a share it calls equal, a total, a balance, a count), work the rule out exactly on any "
        "example the statement gives: a statement whose result comes out otherwise, even by one unit through "
        "rounding or a remainder handed to some and not others, changes that value.\n"
        "Do not quote a statement that only restates the brief, nor one that settles something the brief leaves "
        "free without refusing anything or changing a result the brief gives (the wording of a message, a status "
        "code, a name, how a line of output is written or laid out, how the program is built). Copy each quote word "
        "for word from the numbered statements.\n\n"
        'Reply with one JSON object and nothing else: {"statements": [{"quote": "the statement\'s words", '
        '"kind": "refusal, rule or value", "brief": "what the brief alone gives on this point, in its own words", '
        '"why": "what the statement adds or changes"}]}. An empty list when no statement goes beyond the brief.'
    )


class Quoted(BaseModel):
    quote: str = ""
    kind: str = ""
    brief: str = ""
    why: str = ""

    @field_validator("kind", mode="before")
    @classmethod
    def _lower(cls, value: Any) -> Any:
        return str(value or "").strip().lower()

    @field_validator("quote", "brief", "why", mode="before")
    @classmethod
    def _text(cls, value: Any) -> Any:
        return "" if value is None else str(value)


class Reading(BaseModel):
    statements: list[Quoted] = Field(default_factory=list)


_QUOTE_MARKS = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"'})


def _plain(text: str) -> str:
    return " ".join(str(text or "").translate(_QUOTE_MARKS).split()).lower().strip(" .;:,")


@dataclass(frozen=True)
class Held:
    """A statement that decides an open point beyond the brief."""

    point: str
    question: str
    answer: str
    quote: str
    kind: str
    why: str

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def held_from(point: OpenPoint, reading: Reading | None, brief: str, said: Sequence[str]) -> list[Held]:
    """The quotes of `reading` kept: each of a known kind, found word for word in the statements shown (`said`), not
    the brief's own words, and each once (a reply may repeat one quote many times)."""
    if reading is None:
        return []
    shown = _plain("\n".join(said))
    in_brief = _plain(brief)
    kept: list[Held] = []
    seen: set[str] = set()
    for item in reading.statements:
        quote = _plain(item.quote)
        if item.kind not in KINDS or len(quote) < SHORTEST or quote not in shown or quote in in_brief or quote in seen:
            continue
        seen.add(quote)
        kept.append(Held(point.id, point.question, point.answer, " ".join(item.quote.split()), item.kind,
                         " ".join(item.why.split())))
    return kept


# --- asking ----------------------------------------------------------------------------------------------------------

#: Given a system text, a request and the most tokens of its reply: the reply's text, or "".
Ask = Callable[[str, str, int], str]


def read_point(point: OpenPoint, brief: str, texts: Sequence[str], ask: Ask) -> list[Held]:
    """What one call holds on `point`. Never raises."""
    said = on_the_point(point, texts)
    if not said:
        return []
    try:
        from app.agents.answered_in_parts import _read

        found = _read(ask(SYSTEM, request(brief, point, said), REPLY_TOKENS), Reading)
        return held_from(point, found if isinstance(found, Reading) else None, brief, said)
    except Exception:  # noqa: BLE001 - this point unread: nothing held on it
        logger.warning("Could not read the open point %s", point.id, exc_info=True)
        return []


def _key(*texts: Any) -> str:
    return hashlib.sha256(json.dumps([str(text) for text in texts]).encode("utf-8")).hexdigest()[:24]


def decision_texts(decisions: Iterable[Any]) -> list[str]:
    """The decisions' own statements, the intake's assumptions aside (they are the open points)."""
    texts = []
    for record in decisions or ():
        if not isinstance(record, dict) or record.get("point") == "product_intake":
            continue
        texts.append("\n".join(str(record.get(field) or "") for field in ("question", "decision", "rationale")))
    return texts


def held_points(brief: str, specification: str, decisions: Sequence[Any], ask: Ask,
                kept: dict[str, Any] | None = None) -> list[Held]:
    """Every statement held on the open points of `decisions`; `kept` ({key: held as dicts}) is read and added to."""
    kept = {} if kept is None else kept
    texts = [str(specification or ""), *decision_texts(decisions)]
    found: list[Held] = []
    for point in open_points(decisions):
        key = _key(brief, point.question, point.answer, *texts)
        if isinstance(kept.get(key), list):
            found.extend(Held(**item) for item in kept[key] if isinstance(item, dict))
            continue
        these = read_point(point, brief, texts, ask)
        kept[key] = [item.as_dict() for item in these]
        found.extend(these)
    return found


def finding_text(held: Sequence[Held]) -> tuple[str, str]:
    """(the finding's description, its remediation) for `held`."""
    named = "; ".join(f"on {item.point or 'an open point'} (\"{item.question}\") it says \"{item.quote[:300]}\", "
                      f"which adds a {item.kind} the brief does not state" for item in held[:MOST_QUOTED])
    description = (
        f"The specification {SAID} with a rule of its own: {named}. The intake recorded each of these as a point the "
        "brief's words do not answer, so the brief's plain reading stands there, and every locked test and fix will "
        "follow the specification's addition instead."
    )
    remediation = (
        "State the specification's choice on each point beside it, and keep it within the brief: no refusal the "
        "brief does not state, no added rule or limit, no change to a value the brief defines. Take each quoted "
        "statement out of every section that gives it - the data shapes, the contracts, the error catalogue, the "
        "criteria, the test cases and the decisions - and where the product must still choose, choose what refuses "
        "nothing and keeps the brief's own values."
    )
    return description, remediation


def ask_with(model_for: Callable[[], Any]) -> Ask:
    """An `Ask` of the model `model_for()` builds, built at its first question; "" when there is none."""
    built: list[Any] = []

    def ask(system: str, text: str, most_tokens: int) -> str:
        if not built:
            built.append(model_for())
        model = built[0]
        if model is None:
            return ""
        from langchain_core.messages import HumanMessage, SystemMessage

        from app.models.reply_text import reply_text
        from app.observability.direct_calls import config_for_this_run

        reply = model.invoke([SystemMessage(content=system), HumanMessage(content=text)], max_tokens=most_tokens,
                             **config_for_this_run(STAGE))
        return reply_text(reply)

    return ask


def held_at_the_review(root: str | Path | None, brief: str, specification: Any, decisions: Sequence[Any],
                       ask: Ask | None) -> list[Held]:
    """The statements held for the specification as it is now; [] when the switch is off, or there is no brief, open
    point or model. Kept under `root`, so an unchanged specification is not asked about again. Never raises."""
    if ask is None or not str(brief or "").strip() or not enabled() or not open_points(decisions):
        return []
    try:
        path = Path(root) / KEPT if root else None
        kept: dict[str, Any] = {}
        if path is not None and path.is_file():
            try:
                read = json.loads(path.read_text(encoding="utf-8"))
                kept = read if isinstance(read, dict) else {}
            except ValueError:
                kept = {}
        found = held_points(brief, specification_text(specification), decisions, ask, kept)
        if path is not None:
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(kept, indent=1) + "\n", encoding="utf-8")
            except OSError:
                logger.debug("Could not keep the open points' reading", exc_info=True)
        return found
    except Exception:  # noqa: BLE001 - nothing held is the old behaviour
        logger.debug("Could not read the open points", exc_info=True)
        return []


__all__ = ["Ask", "Held", "KINDS", "ON_BY_DEFAULT", "OpenPoint", "Quoted", "Reading", "SAID", "ask_with",
           "decision_texts", "enabled", "finding_text", "held_at_the_review", "held_from", "held_points",
           "on_the_point", "open_points", "read_point", "request", "specification_text", "statements"]


declare_switch("OPEN_POINTS_HELD_TO_THE_BRIEF", "Review gates", signal=SAID, review_by="2027-01-30")
