"""Statements of a first draft that contradict each other in different words, found by one call (plan PA.7, the rest).

The consistency pass (`specification_consistency`) compares what sections repeat - a route's status codes, a file's
name, a limit, an advice decision - and finds a disagreement only where the two lines share the value they disagree
on. Measured over the stored architecture reviews: a blocking finding on one small run was `data_flows` "If the file
contains malformed JSON, it logs an error and exits" against `reliability_and_observability` "corrupted files result
in starting with an empty store rather than crashing" - one behaviour, said two ways, no shared word for the
mechanical pass to match; others were a data layer that "reads the file on each call" against "loaded once at
startup and kept in memory", and a directory the service "refuses to start" without against one it "creates if it
does not exist". Each came back from the review as blocking or major and cost the design a second pass.

So before the first review, one call is shown the draft's statements numbered and names the pairs that cannot both
be true (`contradictions`); each becomes a disagreement of kind "meaning" beside the mechanical ones, and the same
settle call rewrites only those lines (`specification_consistency.settled`). A pair the mechanical pass already
holds is not raised twice. A draft shorter than `FEWEST_CHARACTERS` is read whole by its reviewer and is not sent; a
call that fails or answers nothing usable finds nothing. Always on: a quality fix, one call a design.

A second call (`accepting_blank_values`, LF.2092 follow-up 3) reads the statements for the harness's rule on required
values - first draft and revision alike - and names those accepting a required value of only whitespace, which no
pattern found in every wording; it is made only when some statement speaks of whitespace, blanks, spaces or trimming.
"""
from __future__ import annotations

import logging
import re
from typing import Any

logger = logging.getLogger(__name__)

#: A draft whose statements are shorter than this is not sent: its reviewer reads it whole.
FEWEST_CHARACTERS = 8_000
#: The statements shown at most, in characters; the rest of a longer draft is left out.
MOST_CHARACTERS = 60_000
#: Characters of one statement shown.
STATEMENT_LIMIT = 500
#: Contradictions taken at most from one answer.
MOST_FOUND = 10


def statements(specification: Any) -> list[tuple[str, str]]:
    """The draft's statements as (section, line), in section order, within `MOST_CHARACTERS`."""
    from app.graph.specification_consistency import _sections

    shown: list[tuple[str, str]] = []
    total = 0
    for section, lines in _sections(specification).items():
        for line in lines:
            total += min(len(line), STATEMENT_LIMIT) + len(section) + 8
            if total > MOST_CHARACTERS:
                return shown
            shown.append((section, line))
    return shown


def find_request(numbered: list[tuple[str, str]], context: str = "") -> str:
    """What the one call is asked: the statements numbered, and how to answer."""
    listed = "\n".join(f"[{number}] `{section}`: {line[:STATEMENT_LIMIT]}"
                       for number, (section, line) in enumerate(numbered, start=1))
    return "\n\n".join(part for part in (
        "These are the statements of a software product's technical specification, numbered, each with the section "
        "it is in. The sections were written in separate parts. Find the pairs of statements that cannot both be true "
        "of the product built from it: two statements about the same behaviour, value or file that say different "
        "things, even in different words - one says a malformed data file stops the service and another that the "
        "service then starts empty; one says data is read from disk on each request and another that it is loaded "
        "once and kept in memory. A statement that adds detail to another, or one about a different part of the "
        "product, is not a contradiction. Name only pairs you are sure of.",
        (context or "").strip()[:8_000],
        "--- The statements ---\n" + listed,
        'Reply with one JSON object and nothing else: {"contradictions": [{"statements": [<number>, <number>], '
        '"about": "<what they disagree about, in a few words>"}]} - {"contradictions": []} when there are none.',
    ) if part)


def _pairs(reply: Any) -> list[tuple[list[int], str]]:
    from app.graph.specification_parts import _the_object_in

    found = _the_object_in(reply) or {}
    pairs = []
    for item in found.get("contradictions") or []:
        if not isinstance(item, dict):
            continue
        numbers = [n for n in item.get("statements") or item.get("lines") or [] if isinstance(n, int)]
        if len(numbers) >= 2:
            pairs.append((numbers, " ".join(str(item.get("about") or "").split())))
    return pairs


def contradictions(specification: Any, model: Any, context: str = "", known: Any = ()) -> list[Any]:
    """The statement pairs one call names as contradicting each other, as disagreements of kind "meaning"; [] when the
    draft is short, there is no model, or the call fails. Pairs whose lines `known` (the mechanical disagreements)
    already hold are left out. Never raises."""
    from app.graph.specification_consistency import Disagreement

    try:
        numbered = statements(specification)
        if model is None or sum(len(line) for _, line in numbered) < FEWEST_CHARACTERS:
            return []
        from langchain_core.messages import HumanMessage, SystemMessage

        from app.agents.thinking import without_reasoning
        from app.observability.direct_calls import config_for_this_run

        reply = without_reasoning(model).invoke([
            SystemMessage(content="You find the statements of a software technical specification that contradict "
                                  "each other."),
            HumanMessage(content=find_request(numbered, context)),
        ], **config_for_this_run("principal_architect"))
        held = {(section, " ".join(line.split())) for entry in known or () for section, line in entry.lines}
        found: list[Any] = []
        for numbers, about in _pairs(reply):
            lines = [numbered[n - 1] for n in dict.fromkeys(numbers) if 0 < n <= len(numbered)]
            if len(lines) < 2 or all((section, " ".join(line.split())) in held for section, line in lines):
                continue
            found.append(Disagreement(
                "meaning", about[:80] or "one behaviour",
                f"these statements cannot both be true{': ' + about if about else ''}", lines,
            ))
        logger.info("Specification consistency pass: %d contradiction(s) in meaning", len(found))
        return found[:MOST_FOUND]
    except Exception as error:  # noqa: BLE001 - nothing found is the draft as it was
        logger.info("Specification consistency pass: the contradictions could not be found: %s", str(error)[:200])
        return []


# --- the harness's rule on required values, read by the model -------------------------------------------------------
#
# The mechanical check (`specification_consistency.accepts_a_blank_required_value`) matches phrasings, and each new
# phrasing escaped it. Measured: a final specification said in a dozen lines, in words no pattern held, that a title
# of only spaces "is not missing and not empty, so it is accepted and stored exactly as given", that a title is
# "refused only when it is absent, null, not a string, or a zero-length string", and that "tests assert that a
# whitespace-only title is stored and returned unchanged" - and the check found none of them; the build, the locked
# criteria and the unit tests copied them, and the product lost the hidden edge. So one call reads the statements
# and names those that break the rule (`accepting_blank_values`); they go to the same settle call as the lines the
# mechanical check finds, which stays as the cheap first filter. No call when no statement speaks of whitespace.

#: Words of a statement about a value of only whitespace. A draft with none of them is not read for the rule.
_BLANK_WORDS = re.compile(
    r"white[- ]?space|\bblank|\bspaces\b|\bspace[- ](?:only|characters?)\b|\btrim|\buntrimmed\b|['\"`] +['\"`]", re.I)
#: Words of a statement about which values are required or empty: shown beside those above when the draft is long.
_REQUIRED_WORDS = re.compile(
    r"\brequired\b|\boptional\b|\bmissing\b|\babsent\b|\bempty\b|\bnon-empty\b|zero[- ]length|\blength\s+(?:of\s+)?0\b",
    re.I)
#: A draft whose statements fit in this many characters is shown whole; a longer one, only the statements above.
AUDIT_WHOLE_CHARACTERS = 16_000
#: The statements shown at most to that call, in characters, and the characters of one statement.
AUDIT_MOST_CHARACTERS = 30_000
AUDIT_STATEMENT_LIMIT = 3_000


def _every_statement(specification: Any) -> list[tuple[str, str]]:
    """The sections' lines and the decided lines of each decision record (never its alternatives)."""
    from app.graph.specification_consistency import _record_lines, _sections

    return [*((section, line) for section, lines in _sections(specification).items() for line in lines),
            *_record_lines(specification)]


def speaks_of_blank_values(specification: Any) -> bool:
    """Whether any statement speaks of a value of only whitespace, blank, spaces or trimming. Never raises."""
    try:
        return any(_BLANK_WORDS.search(line) for _, line in _every_statement(specification))
    except Exception:  # noqa: BLE001 - nothing read is nothing to audit
        return False


def blank_audit_statements(specification: Any) -> list[tuple[str, str]]:
    """The statements the one call is shown: all of a short draft; of a longer one, those speaking of whitespace first,
    then those about which values are required or empty, in the draft's order, within `AUDIT_MOST_CHARACTERS`."""
    every = _every_statement(specification)
    size = sum(min(len(line), AUDIT_STATEMENT_LIMIT) + len(section) + 8 for section, line in every)
    if size <= AUDIT_WHOLE_CHARACTERS:
        return every
    chosen: set[int] = set()
    total = 0
    for words in (_BLANK_WORDS, _REQUIRED_WORDS):
        for index, (section, line) in enumerate(every):
            if index in chosen or not words.search(line):
                continue
            cost = min(len(line), AUDIT_STATEMENT_LIMIT) + len(section) + 8
            if total + cost > AUDIT_MOST_CHARACTERS:
                continue
            chosen.add(index)
            total += cost
    return [every[index] for index in sorted(chosen)]


def blank_audit_batches(specification: Any) -> list[list[tuple[str, str]]]:
    """Every statement speaking of whitespace, read: the statements `blank_audit_statements` chooses, then each one
    speaking of whitespace that the budget left out, in further lists within `AUDIT_MOST_CHARACTERS` each.

    Measured (LF.2096): on a long final specification the budget was spent on the lines already refusing the value,
    and the decision record whose decision and rationale accepted it, read last, was never shown."""
    first = blank_audit_statements(specification)
    shown = set(first)
    batches, batch, total = [first], [], 0
    for section, line in _every_statement(specification):
        if (section, line) in shown or not _BLANK_WORDS.search(line):
            continue
        shown.add((section, line))
        cost = min(len(line), AUDIT_STATEMENT_LIMIT) + len(section) + 8
        if batch and total + cost > AUDIT_MOST_CHARACTERS:
            batches.append(batch)
            batch, total = [], 0
        batch.append((section, line))
        total += cost
    return [part for part in (*batches, batch) if part]


def blank_audit_request(numbered: list[tuple[str, str]]) -> str:
    """What the one call is asked: the statements numbered, the rule, and how to answer."""
    from app.graph.specification_consistency import HARNESS_RULE

    listed = "\n".join(f"[{number}] `{section}`: {line[:AUDIT_STATEMENT_LIMIT]}"
                       for number, (section, line) in enumerate(numbered, start=1))
    return "\n\n".join((
        "These are statements of a software product's technical specification, numbered, each with the section it is "
        f"in. The product must keep one rule: {HARNESS_RULE}. Read each statement and name every one that breaks the "
        "rule for a field the product requires: one that says a value of only whitespace (such as \"   \") is "
        "accepted, stored, kept or returned as given, is valid, is not trimmed before it is checked, or is not "
        "refused; one that says a value is refused only when it is absent, null or of length zero, so a value of "
        "spaces passes; and one that says a test asserts such a value is accepted, stored or returned unchanged. Do "
        "not name a statement that refuses such a value, one about a field the specification marks optional or "
        "allowed empty, one about text the product reads or splits rather than a field it requires (the lines or "
        "words of an input, a separator), or an alternative recorded as not chosen.",
        "--- The statements ---\n" + listed,
        'Reply with one JSON object and nothing else: {"accepting": [<number>, ...]} - {"accepting": []} when no '
        "statement breaks the rule.",
    ))


def _numbers(reply: Any) -> list[int]:
    from app.graph.specification_parts import _the_object_in

    found = _the_object_in(reply) or {}
    named = found.get("accepting")
    numbers: list[int] = []
    for item in named if isinstance(named, list) else []:
        if isinstance(item, dict):
            item = item.get("statement", item.get("number"))
        if isinstance(item, str) and item.strip().strip("[]").isdigit():
            item = int(item.strip().strip("[]"))
        if isinstance(item, int) and not isinstance(item, bool):
            numbers.append(item)
    return list(dict.fromkeys(numbers))


def accepting_blank_values(specification: Any, model: Any, known: Any = ()) -> list[Any]:
    """The statements one call names as accepting a required value of only whitespace, as one disagreement of kind
    "harness rule" for the settle call; [] when no statement speaks of whitespace, there is no model, or the call
    fails or names nothing usable. Lines `known` already holds, and lines about a field marked optional, are left out.
    Never raises."""
    from app.graph.specification_consistency import (
        HARNESS_RULE, MOST_HARNESS_RULE_LINES, Disagreement, _blank_fields, optional_fields,
    )

    try:
        if model is None or not speaks_of_blank_values(specification):
            return []
        from langchain_core.messages import HumanMessage, SystemMessage

        from app.agents.thinking import without_reasoning
        from app.observability.direct_calls import config_for_this_run

        held = {(section, " ".join(line.split())) for entry in known or () for section, line in entry.lines}
        optional = optional_fields(line for _, line in _every_statement(specification))
        lines = []
        read = 0
        # Every statement speaking of whitespace is read, in as many calls as it takes (LF.2096).
        for numbered in blank_audit_batches(specification):
            read += len(numbered)
            reply = without_reasoning(model).invoke([
                SystemMessage(content="You check a software technical specification against one rule on required "
                                      "values."),
                HumanMessage(content=blank_audit_request(numbered)),
            ], **config_for_this_run("principal_architect", "blank_values"))
            for number in _numbers(reply):
                if not 0 < number <= len(numbered):
                    continue
                section, line = numbered[number - 1]
                fields = _blank_fields(line)
                if (section, " ".join(line.split())) in held or (fields and all(name in optional for name in fields)):
                    continue
                lines.append((section, line))
        logger.info("Specification consistency pass: %d statement(s) of %d read accept a required value of only "
                    "whitespace", len(lines), read)
        lines = list(dict.fromkeys(lines))
        # Every line named is shown to the settle call: in parts of `MOST_HARNESS_RULE_LINES`, none cut off (LF.2096:
        # 21 were named and the 16 first shown, and the five left out - the build order's steps, a test row, a
        # decision record's lines - were never asked for again).
        return [Disagreement(
            "harness rule", "a required value",
            f"the harness's rule is that {HARNESS_RULE}; each line below accepts a required value of only whitespace "
            "(or keeps it as given, refuses it only when absent or of length zero, or has a test assert it is "
            "stored) - rewrite it so that value is refused, exactly as a missing or empty one is, and nothing is "
            "stored", lines[start:start + MOST_HARNESS_RULE_LINES])
            for start in range(0, len(lines), MOST_HARNESS_RULE_LINES)]
    except Exception as error:  # noqa: BLE001 - nothing found is the draft as it was
        logger.info("Specification consistency pass: the statements could not be read for the rule on required "
                    "values: %s", str(error)[:200])
        return []


__all__ = ["AUDIT_MOST_CHARACTERS", "AUDIT_WHOLE_CHARACTERS", "FEWEST_CHARACTERS", "MOST_CHARACTERS",
           "accepting_blank_values", "blank_audit_batches", "blank_audit_request", "blank_audit_statements",
           "contradictions", "find_request", "speaks_of_blank_values", "statements"]
