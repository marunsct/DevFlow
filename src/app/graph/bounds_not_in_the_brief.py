"""A lossy numeric bound the specification sets and the brief never states, found at the design review (LF.2253,
behind `SPEC_BOUNDS_NOT_IN_THE_BRIEF`).

Measured on two runs, each losing a need the brief states while every locked test passed:

- A command-line tool's brief asks for "the same numbers as JSON for my spreadsheet scripts" and states no precision.
  The specification rounded hours to one decimal place everywhere, the JSON included ("the JSON renders the same value
  as a number"); 1.75 hours came out as 1.8, and 3 of 9 hidden tests reading the JSON hours failed.
- A library's brief allows "no next opening" only for a shop that is closed every day ("return None rather than search
  forever"). The specification walked "at most `SEARCH_DAY_LIMIT = 8` calendar days", holiday days counting against
  it, so with the next week's opening day a holiday it returned None for an ordinary shop.

The design review let both stand: the number looked like a sensible engineering choice, and nothing compared it with
the brief. So the workflow reads the specification's statements (its records and open questions aside) for three kinds
of bound, each only where it loses something a program or the brief reads:

- `precision`: a rounding or precision rule ("one decimal place", "rounded to 2 places", "toFixed(1)"), on a statement
  about output a program reads (JSON, CSV, an API's answer, a value returned, stored or exported) - never one about
  what a person is shown alone, nor one that keeps a full-precision value beside it;
- `window`: a search or look-ahead window ("at most 8 calendar days", "an 8-day window", "within 3 attempts") on a
  statement whose answer at the bound is none (None, null, nothing, not found);
- `cut`: a most length or count an output is cut to ("truncated to 80 characters", "only the first 10 results") on a
  statement about output a program reads. A most length that refuses input is `_a_limit_the_brief_never_sets`'s.

A bound is the brief's own when the brief speaks to it: for precision, any word of rounding or precision or a decimal
number written to that many places; for a window or a cut, the bound's number anywhere in the brief (as a figure or a
word; a time or a date's digits aside). A bound denied in its own sentence ("never rounded to one decimal") is none.

A finding asks the architect to make the value lossless (full precision, no window, no cut) or, where a bound is truly
needed, to record it as an assumption the owner sees. A text guard can be wrong, so a switch until measured.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from app.switches import BUILT_SWITCHES_GO_ON, declare_switch, is_on

#: Off in code like every switch; the compose file says whether it is on.
ON_BY_DEFAULT = False
#: The words its finding gives, which the audit's switch-firing check reads.
SAID = "a bound the brief never states"
#: The most bounds one finding quotes, and the characters of each quote.
MOST_QUOTED = 4
QUOTE_LIMIT = 220

#: Sections that state no fact about the product: the records of what was decided and why (their alternatives are
#: rejected bounds), the questions asked, and advice taken or turned down.
_NOT_STATEMENTS = ("decision", "open_question", "specialist_advice")

_NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
                 "ten": 10, "eleven": 11, "twelve": 12}
_N = r"(?P<n>\d{1,6}|" + "|".join(_NUMBER_WORDS) + r")"

#: A rounding or precision rule, by the number of places it keeps.
_PRECISION = (
    re.compile(rf"(?i)\b{_N}[ -]decimal(?:s|[ -](?:places?|digits?|points?))?\b"),
    re.compile(rf"(?i)\b(?:round(?:s|ed|ing)?|truncat(?:e|es|ed|ing))\b[^.;\n]{{0,30}}?\bto\s+{_N}\s+"
               r"(?:significant\s+)?(?:places?|digits?|figures?)\b"),
    re.compile(rf"(?i)\b{_N}\s+significant\s+(?:figures?|digits?)\b"),
    re.compile(r"(?i)\bto\s+the\s+nearest\s+(?P<n>tenth|hundredth|thousandth|0\.1|0\.01|0\.001)\b"),
    re.compile(r"toFixed\(\s*(?P<n>\d)\s*\)|\bround\(\s*[^(),\n]+,\s*(?P<m>\d)\s*\)|%\.(?P<k>\d)f\b|:\.(?P<j>\d)f\b"),
)
_PLACES = {"tenth": 1, "hundredth": 2, "thousandth": 3, "0.1": 1, "0.01": 2, "0.001": 3}

_WINDOW_UNIT = r"(?P<unit>days?|dates?|weeks?|months?|years?|attempts?|tries|retries|iterations?|steps?|occurrences?)"
#: A search or look-ahead window, by its count and unit.
_WINDOW = (
    re.compile(rf"(?i)\b(?:at\s+most|up\s+to|within(?:\s+the\s+next)?|no\s+more\s+than|a\s+maximum\s+of|"
               rf"max(?:imum)?\s+of|limit(?:ed)?\s+(?:of|to)|bounded\s+(?:at|to|by)|capped\s+at)\s+"
               rf"`?(?:[A-Z][A-Z0-9_]*\s*=\s*)?{_N}`?\s+(?:calendar\s+|consecutive\s+|future\s+|following\s+)?"
               rf"{_WINDOW_UNIT}\b"),
    re.compile(rf"(?i)\b{_N}[- ](?P<unit>day|date|week|month|year|step|attempt|iteration)s?[- ]"
               r"(?:window|horizon|limit|look-?ahead|search|cap|bound)\b"),
)
#: What a window's statement says the answer is past it: none ("returns None", "None is returned", "-> null").
_NONE = r"`?(?:None|null|nil|undefined)`?"
_NO_ANSWER = re.compile(
    rf"(?:\b(?:[Rr]eturns?|[Rr]eturned|[Gg]ives?|[Yy]ields?|[Aa]nswers?)|->|\u2192|=>)\s+(?:{_NONE}|"
    r"(?i:nothing|an?\s+empty\b|empty\b|no\s+\w+))|"
    rf"{_NONE}\s+(?:is|are)\s+returned\b|(?i:\bnot\s+found\b|\bgives?\s+up\b)")

_CUT_UNIT = (r"(?P<unit>characters?|chars|bytes|items?|entries|results?|rows?|records?|lines?|words?|elements?|"
             r"values?|matches)")
#: A most length or count an output is cut to.
_CUT = (
    re.compile(rf"(?i)\b(?:at\s+most|up\s+to|no\s+more\s+than|a\s+maximum\s+of|max(?:imum)?(?:\s+(?:length|size))?\s+"
               rf"of|limited\s+to|capped\s+at|truncated\s+(?:to|at)|cut\s+(?:to|at)|only\s+the\s+first)\s+"
               rf"`?(?:[A-Z][A-Z0-9_]*\s*=\s*)?{_N}`?\s+{_CUT_UNIT}\b"),
)
#: What says an output is cut.
_CUT_OFF = re.compile(r"(?i)\btruncat\w*|\bcut\s+off\b|\bellipsis\b|\u2026|\b(?:dropped|omitted|discarded)\b|"
                      r"\bthe\s+rest\s+(?:is|are)\b")

#: A statement about output a program reads: a format, an interface's answer, a value returned, stored or exported.
_FOR_A_PROGRAM = re.compile(
    r"(?i)\b(?:json|csv|tsv|xml|ndjson|machine[- ]readable|api|responses?|payloads?|spreadsheets?|exports?|exported|"
    r"serial[iz]\w*|stored|stores|persist(?:s|ed)?)\b")
#: A value a call gives back: a program's when nothing in its statement says a person reads it.
_GIVEN_BACK = re.compile(r"(?i)\b(?:returns?|returned|return\s+value)\b")
#: What a person is shown: a rounding rule in a sentence of its own about it is display only.
#: Matched as words of a name too (`render_text`, `format_human`).
_FOR_A_PERSON = re.compile(
    r"(?i)(?<![A-Za-z0-9])(?:display\w*|shown|shows?|human|readable|screen|labels?|terminal|text\s+"
    r"(?:report|output|form|mode|summary|block)|render_text)(?![A-Za-z0-9])")
#: A statement keeping the whole value beside a rounded one; one that names a program's output so says the
#: specification keeps every such value whole, and its rounding rules are a person's view.
_LOSSLESS = re.compile(r"(?i)\bfull[- ]precision\b|\bunrounded\b|\b(?:not|never|without|no)\s+rounding\b|"
                       r"\b(?:not|never)\s+rounded\b|\braw\s+(?:value|number|float)s?\b|\bas\s+computed\b|"
                       r"\b(?:carries|carry|keeps|keep|emits|emit|holds|hold)\s+(?:the\s+|only\s+)?exact\b|"
                       r"\bexact\s+\(unrounded\)|\bexact\s+in\b|\bdisplay\s+(?:only|approximation)\b")
#: A statement about a form only people read (M2.62): "Display-only helper", "the two-decimal form exists only in the
#: human report". Measured on two runs: a text formatter the specification calls display-only was held, and held again after
#: the revision said so.
_FOR_PEOPLE_ONLY = re.compile(
    r"(?i)\bdisplay[- ]only\b|\bfor\s+(?:people|a\s+person|humans?)\s+(?:only|alone)\b|"
    r"\bonly\s+in\s+the\s+(?:human|text|readable|human-readable|terminal)\b")
#: What says no program is given the rounded form: none reads it, or the value a program reads is exact.
_A_PROGRAM_IS_GIVEN_THE_VALUE = re.compile(
    r"(?i)\b(?:never|not)\s+(?:parsed|read|consumed)\s+by\s+(?:a\s+|any\s+)?(?:program|script|machine|code)s?\b|"
    r"\b(?:figures?|values?|numbers?|integers?|bytes?|counts?)\b[^.;\n]{0,40}\b(?:is|are|stays?)\s+(?:always\s+)?"
    r"(?:the\s+)?exact\b|\b(?:json|csv|api|payload|response)\b[^.;\n]{0,40}\b(?:carries|carry|holds?|keeps?|emits?)\s+"
    r"the\s+(?:exact|number|value|integer|raw)\b")
#: One digit, not one place: "returns one decimal digit character", "a check digit, as one decimal digit".
_A_DIGIT = re.compile(r"(?i)(?:1|one)[ -]decimal[ -]digit")
#: A rounding rule a check applies to compare two values, not one an output is given in: "compared after rounding to
#: 2 decimals" before it, or a tolerance anywhere in its sentence.
_A_COMPARISON = re.compile(r"(?i)\bcompar\w*\b[^.;\n]{0,30}$")
_NEAR_ENOUGH = re.compile(r"(?i)\bapprox\w*|\btolerance\b|\bisclose\b|\bclose\s+to\b")
#: Words before a bound, in its own sentence, that deny it.
_DENIED = re.compile(r"(?i)\b(?:no|not|never|without|nor)\b[^.;:\n]{0,24}$")
_SENTENCE_START = re.compile(r"[.;!?]\s|\n")

#: The brief speaking to precision: a word of rounding or precision.
_PRECISION_WORDS = re.compile(r"(?i)\bdecimals?\b|\bround(?:s|ed|ing)?\b|\bprecis\w*|\bsignificant\b|\bnearest\b|"
                              r"\bcents?\b|\bpenn(?:y|ies)\b")
#: A decimal number the brief writes (a version or a time aside), by its places.
_A_DECIMAL = re.compile(r"(?<![\w.:/-])\d+\.(\d+)(?![\w.:/-])")
#: A number the brief writes as a figure; a time's or a date's digits are not one.
_A_FIGURE = re.compile(r"(?<![\w.:/-])\d+(?![\w:/-]|\.\d)")


@dataclass(frozen=True)
class Bound:
    """One bound the specification sets: its kind (`precision`, `window`, `cut`), its number, and where it says it."""

    kind: str
    number: int
    section: str
    quote: str


def enabled() -> bool:
    return is_on("SPEC_BOUNDS_NOT_IN_THE_BRIEF", ON_BY_DEFAULT)


def _number(text: str) -> int:
    word = text.strip().lower()
    if word in _PLACES:
        return _PLACES[word]
    if word in _NUMBER_WORDS:
        return _NUMBER_WORDS[word]
    try:
        return int(word)
    except ValueError:
        return -1


def _markdown_sections(text: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {}
    name = "document"
    for line in text.splitlines():
        heading = re.match(r"^##\s+(.+?)\s*$", line)
        if heading and not line.startswith("###"):
            name = re.sub(r"[^a-z0-9]+", "_", heading.group(1).lower()).strip("_")
            continue
        if line.strip():
            sections.setdefault(name, []).append(line.strip())
    return sections


def _sections(specification: Any) -> dict[str, list[str]]:
    """Each section of the specification - a model, a dict, its JSON text or its document - as its statements."""
    if isinstance(specification, str):
        try:
            specification = json.loads(specification)
        except ValueError:
            return _markdown_sections(specification)
    if hasattr(specification, "model_dump"):
        specification = specification.model_dump(mode="json")
    if not isinstance(specification, dict):
        return {}
    from app.graph.design_revision_cross_checked import statements

    return {str(name): [" ".join(s.split()) for s in statements(value)] for name, value in specification.items()}


def _denied(statement: str, start: int) -> bool:
    before = statement[:start]
    cut = max((m.end() for m in _SENTENCE_START.finditer(before)), default=0)
    return bool(_DENIED.search(before[cut:]))


def _quote(statement: str, start: int, end: int) -> str:
    at = max(0, start - 80)
    quoted = statement[at:max(end, at + QUOTE_LIMIT)][:QUOTE_LIMIT].strip()
    return ("..." if at else "") + quoted


def _sentence(statement: str, start: int, end: int) -> tuple[int, int]:
    """Where the sentence holding `statement[start:end]` begins and ends."""
    begin = max((m.end() for m in _SENTENCE_START.finditer(statement[:start])), default=0)
    after = _SENTENCE_START.search(statement, end)
    return begin, after.start() if after else len(statement)


def _for_a_program(statement: str, start: int, end: int) -> bool:
    """A rounding rule reaches what a program reads: its sentence names such output; or it names a value given back
    and nothing in the statement says a person reads it; or the statement names such output and the sentence is not
    about what a person is shown. One a check applies to compare two values reaches none."""
    begin, finish = _sentence(statement, start, end)
    sentence = statement[begin:finish]
    if _A_COMPARISON.search(statement[begin:start]) or _NEAR_ENOUGH.search(sentence) or _LOSSLESS.search(sentence):
        return False
    if _FOR_A_PROGRAM.search(sentence):
        return True
    if _GIVEN_BACK.search(sentence) and not _FOR_A_PERSON.search(statement):
        return True
    return bool(_FOR_A_PROGRAM.search(statement)) and not _FOR_A_PERSON.search(sentence)


def _sentences_keeping_values_whole(statement: str) -> list[str]:
    """The sentences of `statement` that say values are kept whole and round none themselves."""
    found = []
    for said in _LOSSLESS.finditer(statement):
        sentence = statement[slice(*_sentence(statement, said.start(), said.end()))]
        if not any(pattern.search(sentence) for pattern in _PRECISION):
            found.append(sentence)
    return found


def _shown_to_people_only(statement: str, exact_elsewhere: bool) -> bool:
    """The statement is about a form only people read, and the specification - there or elsewhere - gives a program the
    exact value. One that rounds a program's output in a sentence of its own is not such a statement."""
    if not _FOR_PEOPLE_ONLY.search(statement):
        return False
    return exact_elsewhere or bool(_A_PROGRAM_IS_GIVEN_THE_VALUE.search(statement))


def _a_program_s_sentence(statement: str, start: int, end: int) -> bool:
    """The rounding rule's own sentence gives it to a program's output, and not as what only people are shown."""
    sentence = statement[slice(*_sentence(statement, start, end))]
    return bool(_FOR_A_PROGRAM.search(sentence)) and not _FOR_PEOPLE_ONLY.search(sentence)


def _bounds_in(statement: str, section: str, exact_elsewhere: bool = False) -> list[Bound]:
    found: list[Bound] = []
    people_only = _shown_to_people_only(statement, exact_elsewhere)
    for_a_program = bool(_FOR_A_PROGRAM.search(statement) or _GIVEN_BACK.search(statement))
    if for_a_program and not _sentences_keeping_values_whole(statement):
        for pattern in _PRECISION:
            for match in pattern.finditer(statement):
                n = _number(next(g for g in match.groups() if g))
                if _A_DIGIT.fullmatch(match.group()) and not re.search(r"(?i)\b(?:to|with|at)\s*$",
                                                                       statement[:match.start()]):
                    continue
                if people_only and not _a_program_s_sentence(statement, match.start(), match.end()):
                    continue
                if (n >= 0 and not _denied(statement, match.start())
                        and _for_a_program(statement, match.start(), match.end())):
                    found.append(Bound("precision", n, section, _quote(statement, match.start(), match.end())))
    if _NO_ANSWER.search(statement):
        for pattern in _WINDOW:
            for match in pattern.finditer(statement):
                if not _denied(statement, match.start()):
                    found.append(Bound("window", _number(match.group("n")), section,
                                       _quote(statement, match.start(), match.end())))
    if for_a_program and _CUT_OFF.search(statement):
        for pattern in _CUT:
            for match in pattern.finditer(statement):
                if not _denied(statement, match.start()):
                    found.append(Bound("cut", _number(match.group("n")), section,
                                       _quote(statement, match.start(), match.end())))
    return found


def _a_program_is_given_the_value(statements: Any) -> bool:
    """Whether some sentence naming a program's output says the value there is the exact one, or whole."""
    return any(_FOR_A_PROGRAM.search(sentence)
               and (_A_PROGRAM_IS_GIVEN_THE_VALUE.search(sentence) or _LOSSLESS.search(sentence))
               for statement in statements for sentence in _SENTENCE_START.split(statement))


def _numbers_the_brief_writes(brief: str) -> set[int]:
    figures = {int(m.group()) for m in _A_FIGURE.finditer(brief)}
    words = {n for word, n in _NUMBER_WORDS.items() if re.search(rf"(?i)\b{word}\b", brief)}
    return figures | words


def _the_brief_s(bound: Bound, brief: str) -> bool:
    if bound.kind == "precision":
        return bool(_PRECISION_WORDS.search(brief)) or any(
            len(m.group(1)) == bound.number for m in _A_DECIMAL.finditer(brief))
    return bound.number in _numbers_the_brief_writes(brief)


def bounds_only_the_specification_sets(specification: Any, brief: str) -> list[Bound]:
    """Each lossy bound of the specification the brief never states, one per kind and number; [] with no brief."""
    text = str(brief or "")
    if not text.strip():
        return []
    sections = [(section, lines) for section, lines in _sections(specification).items()
                if not any(section.lower().startswith(skipped) for skipped in _NOT_STATEMENTS)]
    # A specification saying a program's output keeps its values whole, in a sentence rounding none of them, rounds
    # only what a person is shown.
    kept_whole = any(_FOR_A_PROGRAM.search(sentence) for _, lines in sections for s in lines
                     for sentence in _sentences_keeping_values_whole(s))
    exact = _a_program_is_given_the_value(s for _, lines in sections for s in lines)
    found: dict[tuple[str, int], Bound] = {}
    for section, lines in sections:
        for statement in lines:
            for bound in _bounds_in(statement, section, exact):
                if bound.kind == "precision" and kept_whole:
                    continue
                if bound.number >= 0 and not _the_brief_s(bound, text):
                    found.setdefault((bound.kind, bound.number), bound)
    return list(found.values())


_WHAT_IT_IS = {
    "precision": "a rounding rule ({n} decimal place(s)) on output a program reads",
    "window": "a search window ({n}) past which the answer is none",
    "cut": "a cut ({n}) on output a program reads",
}


def finding_text(bounds: list[Bound]) -> tuple[str, str]:
    """(the finding's description, its remediation) for `bounds`."""
    named = "; ".join(f"{_WHAT_IT_IS[b.kind].format(n=b.number)} in `{b.section}` - \"{b.quote}\""
                      for b in bounds[:MOST_QUOTED])
    description = (
        f"The specification sets {SAID}: {named}. The brief gives no such number, so this bound is the "
        "specification's own invention, and it loses what the brief asks for: a value read by a program comes back "
        "changed, or an answer the brief expects is none at the bound. Every locked test follows the specification, so "
        "nothing after this review will see the loss."
    )
    remediation = (
        "Make each value lossless in every section that states it - the data shapes, the contracts, the criteria and "
        "the test cases: a number a program reads keeps its full precision (a person's view may still show it "
        "rounded, said as display only); a search goes on until the answer is found or provably cannot exist (the case "
        "the brief itself names for no answer), never to a count the brief does not give; an output a program reads "
        "is never cut. Where a bound is truly needed, state it as an assumption the owner must see, naming the brief's "
        "silence. A bound the brief states stays as the brief states it."
    )
    return description, remediation


# --- what is left of a bound once held (LF.2432) ------------------------------------------------------------------------

#: A finding's own words for each bound it held, as `_WHAT_IT_IS` writes them: (kind, the pattern of its number).
_HELD = (("precision", re.compile(r"a rounding rule \((\d+) decimal place\(s\)\)")),
         ("window", re.compile(r"a search window \((\d+)\)")),
         ("cut", re.compile(r"a cut \((\d+)\)")))
#: Sections a statement of the product is read in once a bound is held: the decisions too, which the builders read.
_NOT_READ_BY_THE_BUILDERS = ("open_question", "specialist_advice")
#: A decision's fields that name roads not taken: a bound rejected there is not one the builders are told to set.
_NOT_TAKEN = ("alternatives",)
#: A window in other words: its number a word or two before its unit ("scan at most the 7 consecutive days"), in a
#: sentence that bounds a search.
_A_COUNT_OF_UNITS = re.compile(rf"(?i)\b{_N}\s+(?:[a-z]+\s+)?{_WINDOW_UNIT}\b")
#: A statement recording a bound as an assumption the owner sees, which the finding allows where one is truly needed.
_AN_ASSUMPTION = re.compile(r"(?i)\bassum\w*")
_BOUNDING = re.compile(r"(?i)\b(?:bound\w*|at\s+most|up\s+to|within|limit\w*|cap(?:s|ped)?|max\w*|no\s+more\s+than|"
                       r"scan\w*|search\w*|look(?:s|ing)?[- ]?ahead|horizon|window|walk\w*|stops?)\b")


def held_in(text: str) -> list[tuple[str, int]]:
    """(kind, number) of each bound a finding of this check names."""
    return [(kind, int(match.group(1))) for kind, pattern in _HELD for match in pattern.finditer(str(text or ""))]


def _what_the_builders_read(specification: Any) -> list[tuple[str, str]]:
    """(section, statement) of every section the builders read: the decisions' records too, their alternatives aside."""
    found = []
    for section, lines in _sections(specification).items():
        if any(section.lower().startswith(skipped) for skipped in _NOT_READ_BY_THE_BUILDERS):
            continue
        for statement in lines:
            if statement.startswith("{"):
                try:
                    record = json.loads(statement)
                except ValueError:
                    record = None
                if isinstance(record, dict):
                    statement = " ".join(" ".join(str(v) for v in value) if isinstance(value, list) else str(value)
                                         for key, value in record.items() if key not in _NOT_TAKEN)
            found.append((section, " ".join(statement.split())))
    return found


def _states(kind: str, number: int, statement: str, section: str, exact: bool = False) -> tuple[int, int] | None:
    """Where `statement` states the bound (kind, number) - in the check's own words or, for a window, in others - or
    None."""
    if kind == "window":
        for pattern in (*_WINDOW, _A_COUNT_OF_UNITS):
            for match in pattern.finditer(statement):
                if _number(match.group("n")) != number or _denied(statement, match.start()):
                    continue
                begin, end = _sentence(statement, match.start(), match.end())
                if pattern is not _A_COUNT_OF_UNITS or _BOUNDING.search(statement[begin:end]):
                    return match.start(), match.end()
        return None
    if kind == "precision":
        return next(((0, 0) for bound in _bounds_in(statement, section, exact)
                     if (bound.kind, bound.number) == (kind, number)),
                    None)
    for pattern in _CUT:
        for match in pattern.finditer(statement):
            if (_number(match.group("n")) == number and not _denied(statement, match.start())
                    and (_FOR_A_PROGRAM.search(statement) or _GIVEN_BACK.search(statement))):
                return match.start(), match.end()
    return None


def statements_left(finding: Any, specification: Any) -> list[Bound]:
    """Each statement still stating a bound the finding `finding` (its text) held, anywhere the builders read - the
    decisions included, in the check's words or, for a window, in others; [] when none is left. Never raises.

    Measured on a library's run: a held search window was "resolved" when the check no longer found it, while three
    statements still set it - one reworded ("scan at most the 7 consecutive days"), one in a sentence naming no empty
    answer, and one in a decision's record, a section the check never reads."""
    try:
        held = held_in(str(finding or ""))
        if not held:
            return []
        left: list[Bound] = []
        read = _what_the_builders_read(specification)
        exact = _a_program_is_given_the_value(statement for _, statement in read)
        for section, statement in read:
            if _AN_ASSUMPTION.search(statement):
                continue  # the bound kept as an assumption the owner sees, as the finding allows
            for kind, number in held:
                at = _states(kind, number, statement, section, exact)
                if at is not None:
                    left.append(Bound(kind, number, section, _quote(statement, *at) if at != (0, 0) else
                                      statement[:QUOTE_LIMIT]))
                    break
        return left
    except Exception:  # noqa: BLE001 - nothing left is the old behaviour
        return []


def left_finding_text(left: list[Bound]) -> tuple[str, str]:
    """(the finding's description, its remediation) for the statements `left` of a bound already held."""
    named = "; ".join(f"{_WHAT_IT_IS[b.kind].format(n=b.number)} in `{b.section}` - \"{b.quote}\""
                      for b in left[:MOST_QUOTED])
    description = (
        f"The specification still states {SAID}, which this review held and the revision was to take out: {named}. "
        "The builders read every section, the decisions' records included, so a statement left anywhere is the rule "
        "they build."
    )
    remediation = (
        "Take the bound out of each statement named, in the words it is written in, the decisions' records included: "
        "say the value is lossless there as it is elsewhere, or record the bound as an assumption the owner must see. "
        "A bound the brief states stays as the brief states it."
    )
    return description, remediation


__all__ = ["Bound", "ON_BY_DEFAULT", "SAID", "bounds_only_the_specification_sets", "enabled", "finding_text",
           "held_in", "left_finding_text", "statements_left"]


declare_switch("SPEC_BOUNDS_NOT_IN_THE_BRIEF", "Review gates", on=BUILT_SWITCHES_GO_ON, signal=SAID,
               review_by="2027-01-15")
