"""A contradiction the design review leaves open is settled once, before anything is built on it (behind `SETTLE_SPEC_CONTRADICTIONS`).

Measured on one run: the review said the specification contradicted itself about one route's reply, the revision limit
passed, and the finding was recorded as a known risk. A unit test then took one side and a locked acceptance test the
other, at least six fixes were reverted, and the run took about 2.5 times as long. Each later stage had read the same
two statements and chosen for itself.

So one call, when a design review ends with findings open, is given those findings, the specification and the brief.
For each contradiction it quotes both statements and says which stands. The harness keeps a ruling only if both
quotes are in the specification word for word, records each as a decision, and every later stage reads the rulings
with the shared facts. The specification document is left as written: a decision record says what was settled and why,
and the document stays what the review read. Any failure leaves the run as it would have been without this.
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from app.switches import BUILT, declare_switch, is_on

logger = logging.getLogger(__name__)

#: `SETTLE_SPEC_CONTRADICTIONS` set to on or off overrides this; off until measured.
ON_BY_DEFAULT = False
#: What the admin page says this switch does.
explanation = (
    "When the design review ends with findings open, one model call settles any contradiction inside the specification: "
    "both statements quoted word for word, which stands and why. Each ruling is a decision record, and later stages "
    "read it with the shared facts."
)

MOST_RULINGS = 5
MOST_OUTPUT_TOKENS = 2_000
#: Kept beside the decision log: a fact for later stages, and the proof the one call was made.
RULINGS_FILE = ".harness/specification_rulings.json"
_MOST_SPECIFICATION_CHARS = 80_000
_MOST_BRIEF_CHARS = 8_000
_MOST_FINDING_CHARS = 1_000
#: A quote shorter than this could be found by chance anywhere in a specification.
_LEAST_QUOTE_CHARS = 8
#: A longer one is no single statement, and every later request carries it.
_MOST_QUOTE_CHARS = 500
_MOST_WHY_CHARS = 400

HEADING = "--- What the specification left contradictory or apart from the brief, and which side stands ---"


class Ruling(BaseModel):
    finding: int = Field(default=0, description="The number of the open finding this settles.")
    first_statement: str = Field(default="", description="One of the two conflicting statements, copied word for word from the specification.")
    second_statement: str = Field(default="", description="The other statement, copied word for word from the specification.")
    stands: str = Field(default="", description="`first` or `second`: the statement that holds.")
    why: str = Field(default="", description="One sentence: why that one holds.")
    #: Set by the harness, never asked for: the second statement is the brief's own words, so it stands.
    from_the_brief: bool = Field(default=False, exclude=True)


class Rulings(BaseModel):
    rulings: list[Ruling] = Field(default_factory=list)


def enabled() -> bool:
    return is_on("SETTLE_SPEC_CONTRADICTIONS", ON_BY_DEFAULT)


def _plain(text: str) -> str:
    """`text` with each run of white space one space: a quote keeps its words, not the document's line breaks."""
    return " ".join(str(text or "").split())


def _flattened(value: Any) -> list[str]:
    """Every piece of text in a specification's fields, without the escaping its JSON form would put in a quote."""
    if isinstance(value, dict):
        lines: list[str] = []
        for key, item in value.items():
            inner = _flattened(item)
            if inner:
                lines += [f"[{key}]", *inner]
        return lines
    if isinstance(value, (list, tuple)):
        return [line for item in value for line in _flattened(item)]
    return [str(value)] if value not in (None, "") else []


def _the_specification(specification: Any, root: str | Path) -> str:
    """The specification as text, its fields if it has them and else the document; "" when neither is there."""
    if hasattr(specification, "model_dump"):
        text = "\n".join(_flattened(specification.model_dump()))
    elif isinstance(specification, dict):
        text = "\n".join(_flattened(specification))
    else:
        path = Path(root) / "docs" / "technical_specification.md"
        text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
    return text[:_MOST_SPECIFICATION_CHARS]


def _askable(findings: list[str]) -> dict[int, str]:
    """The open findings the call can rule on, by their number among all of them.

    Not the harness's own finding that contract lines follow none of the forms (LF.2030): measured on one run, the call
    spent all five of its rulings on it, one per line, all rejected, and the two contradictions after it got none.
    """
    from app.acceptance.interface_contract import is_a_form_finding

    return {n: finding for n, finding in enumerate(findings, start=1) if not is_a_form_finding(finding)}


def _the_harness_s_rule() -> str:
    from app.graph.specification_consistency import HARNESS_RULE

    return HARNESS_RULE


#: Told to the call (LF.2136): measured on one run, it ruled the brief's "missing or empty" over the specification's
#: refusal of a value of only whitespace, and every later stage built the product to accept one.
_THE_HARNESS_S_RULE_HOLDS = (
    f"The harness's rule holds over every reading of the brief: {_the_harness_s_rule()}. A statement refusing a value "
    "of only whitespace so is that rule, not a departure from a brief that refuses a missing or empty value, and no "
    "ruling has it give way.\n"
)

#: The question of the decision the harness records instead of a ruling that would accept such a value.
HARNESS_RULE_QUESTION = "A ruling would have the product accept a value of only whitespace: which statement stands?"
#: What such a ruling would have had stand, as the rulings section names it.
_THE_PLAIN_READING = "a value of only whitespace accepted as neither missing nor empty"


def _the_brief_gives_blank_results(brief: str) -> bool:
    from app.graph.specification_consistency import blank_results_the_brief_gives

    return bool(blank_results_the_brief_gives(brief))


def against_the_harness_s_rule(stands: str, gives_way: str, brief: str = "") -> bool:
    """Whether a ruling has a statement refusing a value of only whitespace give way to one that does not refuse it,
    or has one accepting such a value stand: the product would accept what the harness's rule refuses (LF.2136). Never
    where `brief` gives a result for a blank input: the brief is the standard, and its line stands (LF.2295). Pure.
    """
    from app.graph.specification_consistency import accepts_a_blank_required_value, refuses_a_blank_value

    if _the_brief_gives_blank_results(brief):
        return False
    return ((refuses_a_blank_value(gives_way) and not refuses_a_blank_value(stands))
            or bool(accepts_a_blank_required_value(stands)))


def _held_to_the_harness_s_rule(state: Any, update: dict[str, Any], ruling: Ruling, stands: str,
                                 gives_way: str) -> dict[str, Any]:
    """The decision recorded instead of a ruling against the harness's rule: the brief's or the specification's words
    with the rule stated after them, recorded as the harness's ruling. What is kept in the rulings file."""
    from app.decisions import record_decision
    from app.graph.specification_consistency import accepts_a_blank_required_value, rule_stated_for

    # The statement that does not accept the value: the brief's words, or the specification's refusal.
    kept = gives_way if accepts_a_blank_required_value(stands) else stands
    decision = f"{kept.rstrip()} {rule_stated_for('')}"
    why = (f"The harness's rule: {_the_harness_s_rule()}. A value of only whitespace is empty once trimmed, so a "
           "brief that refuses a missing or empty value refuses it too, and a statement refusing it holds.")
    record = record_decision(
        state, update, point="technical_specification", question=HARNESS_RULE_QUESTION,
        options=[decision, f"{stands} - read as {_THE_PLAIN_READING}"], decision=decision, rationale=why,
        decided_by="auto",
    )
    return {"decision": record["id"], "finding": ruling.finding, "stands": decision, "gives_way": _THE_PLAIN_READING,
            "why": why, "from_the_harness": True}


def _the_form_the_brief_names() -> str:
    from app.agents.normal_form import THE_FORM_THE_BRIEF_S_RULE_NAMES

    return THE_FORM_THE_BRIEF_S_RULE_NAMES


#: Told to the call (LF.2147): such a rule decides it, so "the one that allows more" is not reached.
_THE_FORM_THE_BRIEF_NAMES_DECIDES = (
    _the_form_the_brief_names()
    + "So a statement showing values in the form the brief's rule names stands over one showing them as they were "
    "read; that is the brief deciding, not a choice left open.\n"
)

#: The question of the decision the harness records instead of a ruling keeping values in a form the brief never names.
A_FORM_THE_BRIEF_NEVER_NAMES_QUESTION = (
    "A ruling would show values as they were read where the brief's rule names their form: which statement stands?")


def _held_to_the_form_the_brief_names(state: Any, update: dict[str, Any], ruling: Ruling, stands: str,
                                      gives_way: str, form: str) -> dict[str, Any]:
    """The decision recorded instead of a ruling that keeps values as read over the form the brief's rule names
    (LF.2147): the statement in that form stands, recorded as the harness's ruling. What is kept in the rulings file."""
    from app.decisions import record_decision

    why = (f"The brief's rule puts values in one form ({form}) and nowhere says a value is shown as it was read: the "
           "brief's words decide it, so values are shown in the form its rule names, and keeping the form they were "
           "read in is a requirement the brief never states.")
    record = record_decision(
        state, update, point="technical_specification", question=A_FORM_THE_BRIEF_NEVER_NAMES_QUESTION,
        options=[gives_way, stands], decision=gives_way, rationale=why, decided_by="auto",
    )
    return {"decision": record["id"], "finding": ruling.finding, "stands": gives_way, "gives_way": stands,
            "why": why, "from_the_harness": True}


def the_request(findings: list[str], specification: str, brief: str, setup: Sequence[str] = ()) -> str:
    """What the one call is asked."""
    numbered = "\n".join(f"{n}. {finding[:_MOST_FINDING_CHARS]}" for n, finding in _askable(findings).items())
    # Measured on one run: the review called the setup's own start command impossible, and the call, told nothing of
    # the setup, ruled for another tool. Only its quotes, taken from the finding, stopped the ruling.
    the_setup = (
        "--- What the setup decides (the harness's; what the setup decides is not open) ---\n"
        + "\n".join(setup)
        + "\nNo ruling goes against these lines: a statement that disagrees with them does not stand, whatever a "
        "finding says of them.\n\n"
    ) if setup else ""
    return (
        f"The design review of this specification ended with these findings open:\n{numbered}\n\n"
        f"--- The brief the specification was written from ---\n{brief[:_MOST_BRIEF_CHARS]}\n\n"
        f"{the_setup}"
        f"--- The specification ---\n{specification}\n\n"
        "Some open findings may say that two parts of the specification contradict each other: following one makes "
        "following the other impossible. Settle only those; say nothing of any other finding. For each one, copy the "
        "two conflicting statements exactly as the specification writes them, from the specification and not from the "
        "findings, each a short single statement, and say "
        "which stands: the one the brief's own words support, and where the brief does not decide it, the one that "
        "allows more.\n"
        # LF.2147: measured on one run, a ruling had values shown as first read over the brief's "compared in lower case".
        + _THE_FORM_THE_BRIEF_NAMES_DECIDES +
        # Measured: the one open major finding at an escalation was a statement departing from the brief's stated
        # output, it was not a contradiction inside the specification, so nothing settled it, and the hidden test of
        # that output was lost.
        "Other open findings may say the specification departs from something the brief states: an output, a form, "
        "a format, a limit or a rule. Settle those too: copy the specification's statement as the first statement and "
        "the brief's own words, copied from the brief, as the second. The brief's words stand.\n"
        # Not where the brief gives a result for a blank input: the brief is the standard there (LF.2295).
        + ("" if _the_brief_gives_blank_results(brief) else _THE_HARNESS_S_RULE_HOLDS) +
        f"At most {MOST_RULINGS} rulings.\n"
        "Answer with one JSON object and nothing else: {\"rulings\": [{\"finding\": <the finding's number>, "
        "\"first_statement\": \"...\", \"second_statement\": \"...\", \"stands\": \"first\" or \"second\", "
        "\"why\": \"one sentence\"}]}. With no contradiction among them, answer {\"rulings\": []}."
    )


#: What a model puts before a statement it quotes: its section's name, then a "...".
_A_LABEL_BEFORE_A_QUOTE = re.compile(r"^(?:[^:.]{1,60}:\s*)?(?:\.\.\.|…)?\s*")


#: A pointer to a place with the words quoted inside it: `Section (line 17: 'the words')`, `line 17: "the words"`.
_QUOTED_INSIDE_A_POINTER = re.compile(
    r"""^[^'"\u2018\u201c]{0,80}\bline\s+\d+\s*[:,-]?\s*['"\u2018\u201c](?P<quote>.+)['"\u2019\u201d]\s*\)?\s*\.?$""",
    re.IGNORECASE)


def _as_quoted(statement: str, text: str) -> str:
    """`statement` in plain form, without the section's name or "..." before or after it when only that keeps it out of `text`.

    Measured on one run: a real contradiction, both statements real, each with its section's name before it, and the
    ruling was rejected. What is left must still be in the specification word for word.
    """
    plain = _plain(statement)
    if plain in text:
        return plain
    bare = _A_LABEL_BEFORE_A_QUOTE.sub("", plain, count=1).removesuffix("...").removesuffix("…").strip()
    if bare in text:
        return bare
    # Or the words quoted inside a pointer to where they are: `File Plan (line 138: 'Exports: generateId(): string')`.
    # Measured on one run: three right rulings each quoted so, all three were rejected, the contradiction stayed open.
    inside = _QUOTED_INSIDE_A_POINTER.search(plain)
    return inside.group("quote") if inside and inside.group("quote") in text else plain


def _in_the_specification(quote: str, text: str, specification: str) -> bool:
    """Whether a quote is the specification's, word for word or by the sentence matcher the suite dispute uses.

    Measured on one run: a right ruling quoted a function's signature without the specification's backticks, the
    word-for-word check rejected it, and the contradiction stayed open; the same fault was fixed for the dispute (LF.543).
    """
    if quote in text:
        return True
    from app.agents.suite_dispute import _the_standard_holds

    return _the_standard_holds(quote, specification)


_PAIRS = {")": "(", "]": "[", "}": "{"}


def _cut_through(quote: str) -> bool:
    """Whether a quote opens or closes a bracket, a brace, a parenthesis, a double quote or a backtick it does not
    also close or open: a fragment of a longer statement, not a statement.

    Measured on one run: a ruling stood on `[{"word": w, "count": c}, ...]}` - one closing brace too many, cut from the
    specification's `{"top": [...]}` - and the suite built to the fragment lost the hidden test of the JSON shape.
    """
    open_: list[str] = []
    for character in quote:
        if character in "([{":
            open_.append(character)
        elif character in _PAIRS:
            if not open_ or open_[-1] != _PAIRS[character]:
                return True
            open_.pop()
    return bool(open_) or quote.count('"') % 2 == 1 or quote.count("`") % 2 == 1


def verified(answer: Rulings, specification: str, findings: list[str], brief: str = "",
             rejected: list[str] | None = None) -> list[Ruling]:
    """The rulings whose quotes are word for word and that settle an open finding, at most `MOST_RULINGS`.

    Both quotes in the specification: a contradiction, settled as the ruling says. The first in the specification and
    the second in the brief: a departure from the brief, and the brief's words stand whatever the ruling says.
    """
    text, said = _plain(specification), _plain(brief)
    open_ = _askable(findings)
    kept: list[Ruling] = []
    seen: set[frozenset[str]] = set()
    for ruling in answer.rulings[:MOST_RULINGS]:
        first, second = _as_quoted(ruling.first_statement, text), _as_quoted(ruling.second_statement, text)
        from_the_brief = bool(said) and not _in_the_specification(second, text, specification)
        if from_the_brief:
            second = _as_quoted(ruling.second_statement, said)
        ruling = ruling.model_copy(update={"first_statement": first, "second_statement": second})
        if from_the_brief:
            ruling = ruling.model_copy(update={"stands": "second", "from_the_brief": True})
        problem = (
            "it names no open finding" if ruling.finding not in open_
            else "it does not say which statement stands" if ruling.stands.strip().lower() not in ("first", "second")
            else "it gives no reason" if not ruling.why.strip()
            else "a quote is too short or too long to be one statement"
            if not all(_LEAST_QUOTE_CHARS <= len(q) <= _MOST_QUOTE_CHARS for q in (first, second))
            else "one quote is inside the other" if first in second or second in first
            else "a quote is cut from a longer statement" if _cut_through(first) or _cut_through(second)
            else "a quote is not in the specification word for word"
            if not _in_the_specification(first, text, specification)
            or (not from_the_brief and not _in_the_specification(second, text, specification))
            else "the second quote is in neither the specification nor the brief word for word"
            if from_the_brief and not _in_the_specification(second, said, brief)
            else "it repeats a ruling" if frozenset((first, second)) in seen
            else ""
        )
        if problem:
            logger.warning("A ruling on the specification was rejected: %s", problem)
            if rejected is not None:
                # The quotes too: a rejection for a quote "not word for word" cannot be judged without them.
                rejected.append(f"finding {ruling.finding}: {problem} - first: {first[:200]!r}; second: {second[:200]!r}")
            continue
        seen.add(frozenset((first, second)))
        kept.append(ruling)
    return kept


#: A statement that opens with a criterion's id: `AC-7: Character count includes newlines ...`.
_OPENS_WITH_A_CRITERION = re.compile(r"^\W*(?:AC|CR)-\d+\b")
#: A route in a statement: `/notes/{id}`, `/health`.
_A_ROUTE = re.compile(r"(?<![\w.])/[A-Za-z][\w\-/{}:<>]*")
#: Words too common in a specification to show two statements are about one thing.
_COMMON = frozenset({
    "that", "this", "with", "from", "when", "each", "have", "will", "must", "should", "which", "their", "there",
    "only", "into", "than", "then", "also", "does", "more", "been", "were", "they", "them", "what", "where", "while",
    "other", "every", "same", "such", "some", "used", "uses", "using", "returns", "return", "given", "after",
    "before", "without", "within", "between", "about", "these", "those", "here", "being", "both", "either",
    "neither", "never", "always", "because", "statement", "specification", "brief",
})
#: The shortest a criterion's text is to be recognised inside a statement.
_LEAST_CRITERION_CHARS = 20


def _route_set(text: str) -> set[str]:
    return {re.sub(r"\{[^}]*\}|<[^>]*>|:[\w-]+", "{}", route).rstrip("/.,;)") for route in _A_ROUTE.findall(text)}


def _content_words(text: str) -> set[str]:
    return {word for word in re.findall(r"[a-z][a-z0-9_.\-]*[a-z0-9]", str(text or "").lower())
            if len(word) >= 4 and word not in _COMMON} | set(re.findall(r"\b\d{3}\b", str(text or "")))


def why_it_cannot_apply(stands: str, gives_way: str, criteria: Sequence[str] = ()) -> str:
    """Why a ruling is not shown to a builder, or "" when it is (deep review 2026-11-25, item 2).

    Measured over 13 runs carrying rulings: in 5, a ruling had an acceptance criterion give way to a specification
    sentence it had nothing to do with - "'Returns the string ... Compact JSON string' stands, over 'AC-7: Character
    count includes newlines ...'" - and a fixer, told to build to the statement that stands, broke the line count
    against AC-7; the fix was reverted. A criterion is what the acceptance suite proves: it never gives way to a
    specification sentence here, and a quarrel with it is a suite or specification dispute. And two statements that
    share no route and no word are not about one thing, so neither can stand over the other.
    """
    plain = " ".join(str(gives_way or "").split())
    if _OPENS_WITH_A_CRITERION.match(plain):
        return "the statement that gives way is an acceptance criterion: a suite or specification dispute, not a ruling"
    for criterion in criteria or ():
        text = " ".join(str(criterion or "").split())
        if len(text) >= _LEAST_CRITERION_CHARS and (text in plain or (len(plain) >= _LEAST_CRITERION_CHARS and plain in text)):
            return "the statement that gives way is an acceptance criterion: a suite or specification dispute, not a ruling"
    first, second = _route_set(stands), _route_set(gives_way)
    if first and second and not first & second:
        return "the two statements are about different routes"
    if not _content_words(stands) & _content_words(gives_way):
        return "the two statements share no route, name or word"
    return ""


def _could_not_apply(why: str, gives_way: str) -> None:
    from app.observability.rule_coverage import RULING_PAIRS, could_not_apply

    could_not_apply(RULING_PAIRS, f"{why}: {gives_way[:160]}")


def _the_criteria_texts(root: str | Path | None) -> list[str]:
    try:
        from app.acceptance import suite

        return [c.text for c in suite.criteria(root)] if root else []
    except Exception:  # noqa: BLE001 - judged without them
        return []


def _asked(root: str | Path) -> bool:
    return (Path(root) / RULINGS_FILE).is_file()


def _save(root: str | Path, rulings: list[dict[str, Any]], rejected: list[str] | None = None,
          answered: int | None = None) -> None:
    """The rulings kept, and - beside them - how many the call gave and why each other was dropped.

    Measured: a run whose call kept none could not be diagnosed, because the reasons were only in the worker's log and
    a deploy recreated the worker before anyone read it.
    """
    path = Path(root) / RULINGS_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    record: dict[str, Any] = {"rulings": rulings}
    if answered is not None:
        record["answered"] = answered
    if rejected:
        record["rejected"] = rejected[:MOST_RULINGS]
    path.write_text(json.dumps(record, indent=2), encoding="utf-8")


def _the_call(model: Any, request: str) -> Rulings | None:
    from langchain_core.messages import HumanMessage, SystemMessage

    from app.agents.answered_in_parts import _read
    from app.agents.thinking import without_reasoning
    from app.observability.direct_calls import config_for_this_run

    reply = without_reasoning(model).invoke([
        SystemMessage(content="You settle contradictions inside a software specification. You answer with one JSON object."),
        HumanMessage(content=request),
    ], max_tokens=MOST_OUTPUT_TOKENS, **config_for_this_run("escalation"))
    from app.models.reply_text import reply_text

    return _read(reply_text(reply), Rulings)


def settle(state: Any, update: dict[str, Any], model: Any, findings: list[str]) -> list[dict[str, Any]]:
    """Rule on the contradictions among the open `findings`, once in a run, recording each ruling; what was kept. Never raises."""
    if not enabled() or model is None or not findings:
        return []
    try:
        from app.agents.normal_form import a_form_the_brief_never_names
        from app.decisions import record_decision

        if not _askable(findings):
            return []
        root = state["repository"].root_path
        if _asked(root):
            return []
        specification = _the_specification(state.get("technical_specification"), root)
        if not specification.strip():
            return []
        # Written before the call, so a restart in the middle of it cannot make it a second call.
        _save(root, [])
        brief = str(getattr(state.get("document"), "text", "") or "")
        from app.graph.workflow import _the_scaffold_s_facts

        facts = _the_scaffold_s_facts(state)
        answer = _the_call(model, the_request(findings, specification, brief, facts))
        kept: list[dict[str, Any]] = []
        rejected: list[str] = [] if answer is not None else ["the call gave no readable answer"]
        # What the setup already does stands as the brief does: measured on one run, a right ruling quoted the setup's
        # fact (`start.sh` runs `node src/main.ts`) against the specification's `npx tsx`, and was rejected because
        # the quote was in neither the specification nor the brief.
        standing = "\n".join([brief, *map(str, facts or [])])
        criteria = _the_criteria_texts(root)
        for ruling in verified(answer, specification, findings, standing, rejected) if answer is not None else []:
            first_stands = ruling.stands.strip().lower() == "first"
            stands = _plain(ruling.first_statement if first_stands else ruling.second_statement)
            gives_way = _plain(ruling.second_statement if first_stands else ruling.first_statement)
            why = _plain(ruling.why)[:_MOST_WHY_CHARS]
            if against_the_harness_s_rule(stands, gives_way, brief):
                kept.append(_held_to_the_harness_s_rule(state, update, ruling, stands, gives_way))
                continue
            cannot = why_it_cannot_apply(stands, gives_way, criteria)
            if cannot:
                rejected.append(f"finding {ruling.finding}: {cannot} - stands: {stands[:200]!r}; gives way: {gives_way[:200]!r}")
                _could_not_apply(cannot, gives_way)
                continue
            # A ruling keeping values as read over the form the brief's own rule names: the brief decides (LF.2147).
            form = a_form_the_brief_never_names(stands, gives_way, brief)
            if form and not why_it_cannot_apply(gives_way, stands, criteria):
                kept.append(_held_to_the_form_the_brief_names(state, update, ruling, stands, gives_way, form))
                continue
            record = record_decision(
                state, update, point="technical_specification",
                question=("The specification departs from what the brief states, or the setup already does: which statement stands?"
                          if ruling.from_the_brief else "The specification contradicts itself: which statement stands?"),
                options=[stands, gives_way], decision=stands, rationale=why, decided_by="auto",
            )
            kept.append({"decision": record["id"], "finding": ruling.finding, "stands": stands,
                         "gives_way": gives_way, "why": why, **({"from_the_brief": True} if ruling.from_the_brief else {})})
        _save(root, kept, rejected, len(answer.rulings) if answer is not None else 0)
        logger.info("The specification's contradictions: %d ruling(s) kept", len(kept))
        return kept
    except Exception:  # noqa: BLE001 - the run goes on with its findings open, as it would have
        logger.warning("Could not settle the specification's contradictions", exc_info=True)
        return []


def the_setup_s_declarations_stand(state: Any, update: dict[str, Any], found: Sequence[tuple[str, str, str]]) -> list[dict[str, Any]]:
    """A ruling for each sentence of the specification that calls a declaration the setup keeps with arguments: the
    setup's declaration stands, the sentence gives way. Added to the rulings the builders are shown; what was added.

    No model is asked: the setup's start file and tests call the declaration as it is, so there is nothing to weigh.
    Measured on one Rust run: the review raised it, the architect's revision fixed one sentence and kept
    `pub fn app(state: AppState) -> Router` in another, the run built from that specification, and the model's rulings
    on the open findings did not take it up. Never raises.
    """
    try:
        if not found:
            return []
        from app.decisions import record_decision

        root = state["repository"].root_path
        kept = _kept(root)
        added: list[dict[str, Any]] = []
        for relative, written, sentence in found:
            stands = f"`{relative}` declares `{written}`, as the stack's setup keeps it; every caller calls it so."
            if any(r.get("stands") == stands and r.get("gives_way") == sentence for r in kept + added):
                continue
            why = ("The setup's start file and tests call it with no arguments; whatever the sentence passes it, the "
                   "function builds for itself inside.")
            record = record_decision(
                state, update, point="technical_specification",
                question="The specification calls a declaration the setup keeps in another form: which stands?",
                options=[stands, sentence], decision=stands, rationale=why, decided_by="auto",
            )
            added.append({"decision": record["id"], "finding": 0, "stands": stands, "gives_way": sentence, "why": why,
                          "from_the_setup": True})
        if added:
            path = Path(root) / RULINGS_FILE
            record_now = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"rulings": []}
            record_now["rulings"] = [*(record_now.get("rulings") or []), *added]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(record_now, indent=2), encoding="utf-8")
        return added
    except Exception:  # noqa: BLE001 - the run goes on with the finding open, as it would have
        logger.warning("Could not record the setup's declarations as rulings", exc_info=True)
        return []


def the_harness_rules(state: Any, update: dict[str, Any], *, question: str, stands: str, gives_way: str,
                      why: str) -> dict[str, Any] | None:
    """A ruling the harness makes from what it measured, with no model asked: recorded as a decision and added to the
    rulings every later stage is shown, whatever `SETTLE_SPEC_CONTRADICTIONS` says. It replaces an earlier ruling of
    the harness on the same statements; the ruling added, or None when the same one stands already. Never raises.

    Measured on one run: the specification set a limit on calling that the locked suite called past on every run, and
    nothing told the builders which of the two gave way (`app.acceptance.client_limits`).
    """
    try:
        from app.decisions import record_decision

        root = state["repository"].root_path
        path = Path(root) / RULINGS_FILE
        record_now = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"rulings": []}
        rulings = [r for r in record_now.get("rulings") or [] if isinstance(r, dict)]
        if any(r.get("from_the_harness") and r.get("stands") == stands and r.get("gives_way") == gives_way
               for r in rulings):
            return None
        record = record_decision(
            state, update, point="technical_specification", question=question,
            options=[stands, gives_way], decision=stands, rationale=why, decided_by="auto",
        )
        added = {"decision": record["id"], "finding": 0, "stands": stands, "gives_way": gives_way, "why": why,
                 "from_the_harness": True}
        record_now["rulings"] = [*(r for r in rulings if not (r.get("from_the_harness") and r.get("gives_way") == gives_way)),
                                 added]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(record_now, indent=2), encoding="utf-8")
        return added
    except Exception:  # noqa: BLE001 - the run goes on without the ruling, as it would have
        logger.warning("Could not record the harness's ruling on the specification", exc_info=True)
        return None


def forget(root: str | Path) -> None:
    """The rulings no longer hold: the architect is revising the specification they quote. The call stays spent. Never raises."""
    try:
        if _asked(root):
            _save(root, [])
    except Exception:  # noqa: BLE001 - as above
        logger.debug("Could not clear the specification's rulings", exc_info=True)


def _kept(root: str | Path | None) -> list[dict[str, Any]]:
    """The rulings kept: the model's while `SETTLE_SPEC_CONTRADICTIONS` is on, the setup's and the harness's always."""
    if not root:
        return []
    try:
        path = Path(root) / RULINGS_FILE
        if not path.is_file():
            return []
        rulings = [r for r in json.loads(path.read_text(encoding="utf-8")).get("rulings") or [] if isinstance(r, dict)]
        if not enabled():
            return [r for r in rulings if r.get("from_the_setup") or r.get("from_the_harness")]
        # A model's ruling is shown only when it can apply (`why_it_cannot_apply`): also those recorded before the
        # check, which a resumed run still shows. The setup's and the harness's are measured, not judged.
        criteria = _the_criteria_texts(root)
        shown = []
        for ruling in rulings:
            cannot = "" if ruling.get("from_the_setup") or ruling.get("from_the_harness") else why_it_cannot_apply(
                str(ruling.get("stands") or ""), str(ruling.get("gives_way") or ""), criteria)
            if cannot:
                _could_not_apply(cannot, str(ruling.get("gives_way") or ""))
                continue
            shown.append(ruling)
        return shown
    except Exception:  # noqa: BLE001 - a request without the rulings is the request as it was
        logger.debug("Could not read the specification's rulings", exc_info=True)
        return []


def the_rulings_section(root: str | Path | None) -> str:
    """The block a request carries the rulings in; "" when there are none or it is off. Never raises.

    Preceded, with no switch, by the design findings resolved on a claim about a library, a tool or the test setup,
    each a claim to verify, not a fact (`design_gate.the_claims_section`, LF.1440).
    """
    from app.graph.design_gate import the_claims_section

    claims = the_claims_section(root)
    rulings = _kept(root)
    if not rulings:
        return claims
    return claims + f"\n\n{HEADING}\n" + "\n".join(
        (f"- {r.get('decision')}: the brief's \"{r.get('stands')}\" stands, over the specification's "
         f"\"{r.get('gives_way')}\". {r.get('why')} Build and test to the brief's words."
         if r.get("from_the_brief") else
         f"- {r.get('decision')}: \"{r.get('stands')}\" stands, over \"{r.get('gives_way')}\". {r.get('why')} "
         "Build and test to the statement that stands.")
        for r in rulings
    ) + "\n"


def with_the_rulings(request: dict[str, Any], root: str | Path | None) -> dict[str, Any]:
    """`request` with the rulings appended to its last message, for a stage the shared facts do not reach. Never raises."""
    try:
        section = the_rulings_section(root)
        if section and request.get("messages"):
            last = request["messages"][-1]
            if isinstance(last, dict) and isinstance(last.get("content"), str):
                last["content"] += section
    except Exception:  # noqa: BLE001 - as above
        logger.debug("Could not add the rulings to a request", exc_info=True)
    return request


__all__ = [
    "A_FORM_THE_BRIEF_NEVER_NAMES_QUESTION", "HARNESS_RULE_QUESTION", "MOST_RULINGS", "against_the_harness_s_rule", "ON_BY_DEFAULT", "RULINGS_FILE", "Ruling", "Rulings", "enabled", "explanation", "forget", "settle",
    "the_request", "the_rulings_section", "verified", "with_the_rulings",
]


#: Measured and kept: it changes what a run proves or how it repairs, so it is quality, not an option (owner,
#: 2026-11-05: bug fixes and changes that affect quality are always on, with no switch).
declare_switch(
    "SETTLE_SPEC_CONTRADICTIONS", BUILT,
    signal="The design review of this specification ended with these findings open",
)
