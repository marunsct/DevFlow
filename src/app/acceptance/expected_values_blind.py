"""The suite's expected values worked out again from the brief alone, before the lock (behind
`EXPECTED_VALUES_WORKED_OUT_BLIND`; frozen-week review 2026-12-30, section 6 item 3, the model part).

Measured over the frozen week: three locked suites held a wrong expected value copied from the specification or the
plan - a case-insensitive numeral written `mMcMxCiV` expected to read 1994 (it reads 2994), a payment of 90 shared by
two people expected to cost each 30 (the brief gives 45), and a freed place expected to go to a person who already had
one. Each time a fixer then bent a right product to the wrong test. The reader that judges the suite against the brief
(`suite_against_the_brief`) read each test with its expected value in view and missed two of the three. The reader
shown only the brief (`brief_examples`, LF.2350) raised false alarms on about half of the clean runs it was replayed
on, from an interface or a format it invented.

So, for each test file of the suite as it would be locked:

1. one call reads the file and names each expected result it writes (an assertion's value, a case table's result, a
   comment stating what a result is) by its line; the harness keeps only those it finds on that line, and replaces each
   with a numbered blank;
2. one call shown only the brief and that blanked file - the test's own calls, inputs and steps, never its values -
   fills in each blank the brief's words decide, with its working and the brief's sentence;
3. the harness compares the two, as values. A difference is kept only when the brief holds the quoted sentence word
   for word, the value worked out uses no word that neither the brief nor the test file has (so it cannot invent a
   message, a field or a format), and the two differ in a number,
   or in a text the test or the brief already writes;
4. a second reading, shown the brief, the blanked file and both values in an order of the texts' own (neither said to
   be the test's), must pick the value worked out; "neither" drops it. Replayed on stored suites, the first reading
   guessed status codes the brief never gives, and a reading of its own between two values settles those as neither.

Before the second call the file's whole-line comments and stand-alone blocks of prose are left out: they hold the
author's own working ("cara 90, anna -30, ben -30" above the call, in the stored suite), which the reading copied.

What is kept goes back to the suite's writers before the lock, with both workings, the way the reading against the
brief does (`MOST_SEND_BACKS`), and a test still in difference at the lock is locked contested (LF.2430): its line
says the result is one the brief never gives. Kept by the texts each file was read with, so an unchanged file is not
asked about twice. A model's judgement can be wrong, so a switch until its offline replay passes and runs measure it.
"""
from __future__ import annotations

import ast
import hashlib
import json
import logging
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Sequence

from pydantic import BaseModel, Field, field_validator

from app.switches import declare_switch, is_on

logger = logging.getLogger(__name__)

#: Off in code like every switch; the compose file says whether it is on.
ON_BY_DEFAULT = False

#: The opening of each line sent back, which the audit's switch-firing check reads.
SAID = "Worked out again from the brief alone"
#: Said first, with the lines sent back.
HEADING = (
    "Before the suite is locked each expected value was worked out again from the brief alone, without the test's "
    "own value. Each line below names a value that came out different. Read both workings; where the brief's words "
    "give the other value for the test's own input, correct only that expectation. Keep every other test as it is."
)
#: The stage its model calls are recorded under.
STAGE = "acceptance"
#: The most tokens a reply may take, its reasoning included.
MARK_REPLY_TOKENS = 6_000
DERIVE_REPLY_TOKENS = 16_000
#: The most of the brief, and of one test file, the model is sent; briefs are short, these are ceilings.
MOST_BRIEF_CHARS = 12_000
MOST_FILE_CHARS = 40_000
#: The most lines one suite may send back; any past them are left out.
MOST_LINES = 6
#: The most test files read for one suite.
MOST_FILES = 24
#: Where the verdicts are kept, by the texts each file was read with.
KEPT = ".harness/expected-values-blind.json"
#: How a blank is written into the file the second call reads.
BLANK = "⟦{n}⟧"

SYSTEM_MARK = ("You read a product's acceptance tests and point at the results they expect. You judge nothing; you "
               "only say where each expected result is written.")
SYSTEM_DERIVE = ("You work out what a product must answer from the product's brief, the customer's own words. The "
                 "brief is the authority. The tests you are shown were written from it by someone else and may be "
                 "wrong; their expected results have been taken out.")


def enabled() -> bool:
    return is_on("EXPECTED_VALUES_WORKED_OUT_BLIND", ON_BY_DEFAULT)


# --- the two requests ------------------------------------------------------------------------------------------------

def numbered(text: str) -> str:
    """`text` with each line numbered from 1, as the first call reads it."""
    return "\n".join(f"{at:>4}| {line}" for at, line in enumerate(str(text).splitlines(), 1))


def mark_request(name: str, text: str) -> str:
    """What the first call is asked about one test file: where its expected results are written."""
    return (
        f"One file of a product's acceptance tests, `{name}`, its lines numbered:\n\n{numbered(text[:MOST_FILE_CHARS])}"
        "\n\nList every expected result this file writes: each literal value a test compares the product's answer "
        "with - an expected number, text, list, record, status, exit code or count - wherever it is written: in an "
        "assertion, in a table or list of cases, in a variable or constant an assertion reads, and in a comment or "
        "docstring that states what a result is. Do not list inputs: the values a test sends, the arguments it calls "
        "with, the file contents it writes, the names and amounts it makes up. In a row or pair that holds an input "
        "and its result, list the result alone. An expected record or list counts value by value: list each field's "
        "value and each item it expects, on whichever line each is written, also when the record runs over several "
        "lines. Never list a statement, a call or a name: only a value. For each, give its line number and its text "
        "exactly as the file writes it on that line: a whole literal with its quotes when it has them, or the number "
        "of a comment that states the result.\n\n"
        'Reply with one JSON object and nothing else: {"expected": [{"line": 12, "text": "the literal as written", '
        '"test": "the name of the test it belongs to"}]}. An empty list when the file writes no expected result, as '
        "a file of helpers or set-up does."
    )


def derive_request(brief: str, name: str, blanked_text: str, blanks: Sequence[int]) -> str:
    """What the second call is asked: the brief and one test file with its expected results blanked, nothing else."""
    listed = ", ".join(BLANK.format(n=n) for n in blanks)
    return (
        f"The brief:\n\n{str(brief).strip()[:MOST_BRIEF_CHARS]}\n\n"
        f"One file of the acceptance tests written from it, `{name}`. Each expected result in it was replaced by a "
        f"numbered blank ({listed}); everything else - the calls, the inputs, the steps - is as written:\n\n"
        f"{blanked_text[:MOST_FILE_CHARS]}\n\n"
        "For each blank, work out from the brief's own words, applied to this test's own inputs and steps, what the "
        "result there must be, written as the test would write it. Work each blank out on its own, from the input "
        "it is the result of, going through each step the test takes, in its order: never take it from another line "
        "of the file, its comments or its names, which were written by the same author, and never assume two inputs "
        "give one result because the test groups them or says so. Read each input exactly as written, one character "
        "at a time: an input that looks like one the brief gives may differ from it in a single character. Where the "
        "brief's rule reads an input after changing its form (its case, its spacing), write the changed form out and "
        "check it keeps every character of the input. Give a "
        "value only when the brief's words decide it: a rule or a worked example of the brief applied "
        "to these inputs, a value the brief writes, or a sum, count, order or state its rules give. Where the brief "
        "leaves the value open - the wording of a message, a status or exit code the brief does not give, a name, "
        "an id or anything the product chooses, anything only a specification could say - the value is null. Write "
        "each value in the form the test itself uses around the blank (its quotes, its list, the words beside a "
        "number), copied exactly, with only the value changed: that form is the test's and is not in question, only "
        "the value is. A blank inside a comment holds "
        "what the comment's author worked out; work it out the same way. Quote, word for word, the sentence of the "
        "brief that decides each value.\n\n"
        'Reply with one JSON object and nothing else: {"blanks": [{"blank": 1, "input": "the test\'s own input '
        'this is the result of", "working": "how the brief\'s words give the result for that input, step by step", '
        '"value": "the result as the test would write it, or null", "brief_rule": "the brief\'s words"}]}, one '
        'entry for each blank.'
    )


# --- the replies -----------------------------------------------------------------------------------------------------

class Expected(BaseModel):
    line: int = 0
    text: str = ""
    test: str = ""

    @field_validator("line", mode="before")
    @classmethod
    def _number(cls, value: Any) -> Any:
        try:
            return int(value)
        except (TypeError, ValueError):
            return 0

    @field_validator("text", "test", mode="before")
    @classmethod
    def _text(cls, value: Any) -> Any:
        return "" if value is None else value if isinstance(value, str) else json.dumps(value)


class Marked(BaseModel):
    expected: list[Expected] = Field(default_factory=list)


class Worked(BaseModel):
    blank: int = 0
    input: str = ""
    value: str | None = None
    working: str = ""
    brief_rule: str = ""

    @field_validator("blank", mode="before")
    @classmethod
    def _number(cls, value: Any) -> Any:
        try:
            return int(str(value).strip("⟦⟧[] "))
        except (TypeError, ValueError):
            return 0

    @field_validator("value", mode="before")
    @classmethod
    def _value(cls, value: Any) -> Any:
        if value is None:
            return None
        return value if isinstance(value, str) else json.dumps(value)

    @field_validator("input", "working", "brief_rule", mode="before")
    @classmethod
    def _text(cls, value: Any) -> Any:
        return "" if value is None else str(value)


class Derived(BaseModel):
    blanks: list[Worked] = Field(default_factory=list)


def read_reply(reply: str, model: type[BaseModel]) -> Any:
    """The reply's JSON object read as `model`, or None."""
    from app.agents.answered_in_parts import _read

    try:
        found = _read(str(reply or ""), model)
    except Exception:  # noqa: BLE001 - nothing read
        return None
    return found if isinstance(found, model) else None


# --- blanking --------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Slot:
    """One expected result taken out of the file."""

    n: int
    line: int
    original: str
    test: str
    #: The line as the test's author wrote it: the author's working.
    written: str


def _bounded(text: str) -> re.Pattern[str]:
    """`text` found whole: not inside a longer word or number."""
    left = r"(?<![\w.])" if re.match(r"[\w-]", text) else ""
    right = r"(?![\w])" if re.search(r"\w$", text) else ""
    return re.compile(left + re.escape(text) + right)


_QUOTED = re.compile(r'"(?:[^"\\\n]|\\.)*"|\'(?:[^\'\\\n]|\\.)*\'|`[^`\n]*`')
_BARE_VALUES = re.compile(r"(?i)\b(?:true|false|null|none|nil|undefined)\b")


def is_a_value(text: str) -> bool:
    """Whether `text` is a value as a test writes one - text in quotes, a number, or a list or record of them - and
    not a statement, a call or a name: outside its quotes it holds no word but true, false and the words for none."""
    rest = _BARE_VALUES.sub(" ", _QUOTED.sub(" ", str(text or "")))
    return bool(str(text or "").strip()) and re.fullmatch(r"[\s\d.,:;+\-()\[\]{}%]*", rest) is not None


#: A number, true, false or none, outside any quotes.
_BARE_VALUE = re.compile(r"(?<![\w.])-?\d+(?:\.\d+)?(?![\w.])|\b(?:true|false|True|False|null|None|nil)\b")


def _inner_values(literal: str) -> list[tuple[int, int]]:
    """Where the values written inside `literal` are, a record or list that also holds code
    (`{"id": bo["id"], "name": "Bo"}`): each quoted text that is neither a key nor the subscript of a name, and each
    number, true, false or none outside quotes; as (start, end), left to right."""
    found: list[tuple[int, int]] = []
    masked = list(literal)
    for quoted in _QUOTED.finditer(literal):
        start, end = quoted.span()
        masked[start:end] = " " * (end - start)
        a_key = re.match(r"\s*:", literal[end:]) is not None
        a_subscript = (start >= 2 and literal[start - 1] == "[" and re.match(r"[\w)\]]", literal[start - 2])
                       and literal[end:end + 1] == "]")
        if not a_key and not a_subscript:
            found.append((start, end))
    found.extend(bare.span() for bare in _BARE_VALUE.finditer("".join(masked)))
    return sorted(found)


#: The text before a list that is the answers a check accepts (`status in (200, 201)`, `assertIn(x, [...])`), and
#: after one (`expect([204, 404]).toContain(status)`, `[...].includes(x)`).
_AMONG_BEFORE = re.compile(r"(?i)(?:\bin|\bassert(?:not)?in\s*\(.*,|\bone_?of\s*\(|\bisin\s*\()\s*$")
_AMONG_AFTER = re.compile(r"(?i)^\s*(?:,[^()]*)?\)?\s*\.\s*(?:to(?:contain|be_?one_?of)|includes?\??|contains?)\b")
#: A line that checks a value is absent: no value on it is a result the product gives.
_ABSENT = re.compile(r"(?i)\bnot\s+in\b|\bnot\s*\.\s*to(?:contain|match)\b|!\s*[\w.$()\[\]]*\.includes?\b|"
                     r"\bassertnotin\b|\bdoesnotmatch\b|\bnot_?contains?\b")


def is_a_membership_value(literal: str, before: str, after: str, next_line: str = "") -> bool:
    """Whether `literal`, written between `before` and `after` on its line, is the list of answers a check accepts
    (`expect([204, 404]).toContain(status)`, a loop over names) or a value a check wants absent (on its line, or the
    next line of a loop over it), rather than a result the test expects. Replayed on stored suites, such a list read
    as one answer was "worked out" as the single answer it allows, and names asserted absent were read as output."""
    line = f"{before}{literal}{after}"
    if _ABSENT.search(line) or (re.search(r"(?i)\bfor\b", before) and _ABSENT.search(next_line)):
        return True
    return literal.lstrip()[:1] in "[(" and bool(_AMONG_BEFORE.search(before) or _AMONG_AFTER.match(after))


#: A key written before its value (`"status": "waiting"`): a mark that is such a piece of a record, not the whole
#: record, has its values blanked, never the key.
_A_KEY = re.compile(r'(?:"(?:[^"\\\n]|\\.)*"|\'(?:[^\'\\\n]|\\.)*\')\s*:(?!:)')


def blanked(text: str, marks: Iterable[Expected]) -> tuple[str, list[Slot]]:
    """`text` with each marked expected result replaced by a numbered blank, and the blanks. A mark is kept only where
    its text is found on its line, or on a line next to it; the last place on that line not yet blanked is taken, an
    expected value being written after the call it is compared with. A record or list marked whole that also holds
    code has each value inside it blanked instead (replayed on a stored suite, `{"id": bo["id"], "name": "Bo AC9"}`
    was left whole, and its name led the reading to the test's own wrong answer); so has a key and its value marked
    together (`"status": "waiting",` blanked whole was read as the line's name)."""
    lines = str(text).splitlines()
    slots: list[Slot] = []
    original_lines = list(lines)
    for mark in marks:
        literal = mark.text.strip()
        if not literal or len(literal) > 400 or mark.line <= 0:
            continue
        keyed = literal[:1] not in "{[(" and _A_KEY.search(literal) is not None
        whole = is_a_value(literal) and not keyed
        if not whole and not ((literal[:1] in "{[(" or keyed) and _inner_values(literal)):
            continue
        pattern = _bounded(literal) if whole else re.compile(re.escape(literal))
        for at in (mark.line, mark.line - 1, mark.line + 1, mark.line - 2, mark.line + 2):
            if not 1 <= at <= len(lines):
                continue
            places = [found for found in pattern.finditer(lines[at - 1])]
            if not places:
                continue
            last = places[-1]
            written = lines[at - 1]
            if is_a_membership_value(literal, written[:last.start()], written[last.end():],
                                     lines[at] if at < len(lines) else ""):
                break
            if whole:
                n = len(slots) + 1
                lines[at - 1] = lines[at - 1][:last.start()] + BLANK.format(n=n) + lines[at - 1][last.end():]
                slots.append(Slot(n, at, literal, mark.test.strip(), original_lines[at - 1].strip()))
                break
            inside = literal
            for start, end in reversed(_inner_values(literal)):
                n = len(slots) + 1
                inside = inside[:start] + BLANK.format(n=n) + inside[end:]
                slots.append(Slot(n, at, literal[start:end], mark.test.strip(), original_lines[at - 1].strip()))
            lines[at - 1] = lines[at - 1][:last.start()] + inside + lines[at - 1][last.end():]
            break
    return "\n".join(lines), slots


_A_COMMENT = re.compile(r"^\s*(?:#|//|/\*|\*|--)")
_PROSE_OPENS = re.compile(r"^\s*[rRbBuU]?(\"\"\"|\'\'\')")


def without_the_author_s_notes(text: str) -> str:
    """`text` with each line that is only a comment, and each block of prose standing alone in triple quotes, left
    empty: they hold the author's own working out, which the second reading must not copy (replayed on a stored suite,
    it copied "cara 90, anna -30, ben -30" from the comment above the call). Code, and comments after code, stay."""
    kept: list[str] = []
    closing = ""
    for line in str(text).splitlines():
        if closing:
            if closing in line:
                closing = ""
            kept.append("")
            continue
        opened = _PROSE_OPENS.match(line)
        if opened:
            rest = line[opened.end():]
            if opened.group(1) not in rest:
                closing = opened.group(1)
            kept.append("")
            continue
        kept.append("" if _A_COMMENT.match(line) else line)
    return "\n".join(kept)


# --- comparing -------------------------------------------------------------------------------------------------------

_QUOTES = "'\"`"


def _unquoted(text: str) -> str:
    text = str(text or "").strip()
    while len(text) >= 2 and text[0] == text[-1] and text[0] in _QUOTES:
        text = text[1:-1].strip()
    return text


_OPERATIONS = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b, ast.Mult: lambda a, b: a * b,
               ast.Div: lambda a, b: a / b}


def _worked(node: ast.AST) -> Any:
    """The value of an expression of plain values alone (`2 + 3`, `"X" + "IV"`, `-4.5`); ValueError otherwise."""
    if isinstance(node, ast.Expression):
        return _worked(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float, str)) and not isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        value = _worked(node.operand)
        if isinstance(value, (int, float)):
            return -value if isinstance(node.op, ast.USub) else value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPERATIONS:
        left, right = _worked(node.left), _worked(node.right)
        numbers = isinstance(left, (int, float)) and isinstance(right, (int, float))
        texts = isinstance(left, str) and isinstance(right, str) and isinstance(node.op, ast.Add)
        if numbers or texts:
            return _OPERATIONS[type(node.op)](left, right)
    raise ValueError("not an expression of plain values")


def _expression(raw: str) -> Any:
    if len(raw) > 200:
        raise ValueError("too long")
    return _worked(ast.parse(raw, mode="eval"))


def _as_value(text: str) -> Any:
    """`text` read as a value: JSON, else a literal the way most languages write one, else an expression of plain
    values worked out (a test wrote `2 + 3` and `"X" + "IV"` for 5 and "XIV"), else the text unquoted."""
    raw = str(text or "").strip()
    for read in (json.loads, ast.literal_eval, _expression):
        try:
            return read(raw)
        except Exception:  # noqa: BLE001 - not that form
            continue
    return _unquoted(raw)


def _canon(value: Any) -> Any:
    """`value` as compared: numbers as floats, text lower case with its spacing collapsed (a number written as text
    read as the number), containers item by item."""
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, (int, float)):
        return round(float(value), 9)
    if isinstance(value, Mapping):
        return {str(_canon(k)): _canon(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_canon(item) for item in value]
    text = " ".join(_unquoted(str(value)).split()).lower()
    try:
        return round(float(text), 9)
    except ValueError:
        return text


_TOKEN = re.compile(r"-?\d+(?:\.\d+)?|[^\W\d_]+")


def _tokens(text: str) -> list[Any]:
    found = []
    for token in _TOKEN.findall(str(text).lower()):
        try:
            found.append(round(float(token), 9))
        except ValueError:
            found.append(token)
    return found


def same(original: str, derived: str) -> bool:
    """Whether the test's value and the one worked out are the same value, however each is spelled."""
    if _canon(_as_value(original)) == _canon(_as_value(derived)):
        return True
    return _tokens(_unquoted(original)) == _tokens(_unquoted(derived))


def _numbers(text: str) -> list[float]:
    return [token for token in _tokens(_unquoted(text)) if isinstance(token, float)]


def _texts_in(value: str) -> list[str]:
    """The texts a value holds: each quoted string in it, or the value itself unquoted when it has none."""
    quoted = [_unquoted(found) for found in _QUOTED.findall(str(value))]
    return quoted or [_unquoted(value)]


def _comparable(original: str, derived: str, brief: str, blanked_text: str) -> bool:
    """Whether a difference between the test's value and the one worked out is a difference of value, not of form:
    where either holds a number, both do, and differing numbers are a difference; otherwise each text the value worked
    out holds is one the test file or the brief already writes in quotes (a name the test made up, a value the brief
    gives) - so a message or a form of words only the reader would write is never a difference."""
    numbers, worked = _numbers(original), _numbers(derived)
    if bool(numbers) != bool(worked):
        return False
    if numbers != worked:
        return True
    if _canon(_as_value(derived)) in (True, False, None) or _canon(_as_value(original)) in (True, False, None):
        return True
    written = {" ".join(_unquoted(found).split()).lower() for found in _QUOTED.findall(f"{blanked_text}\n{brief}")}
    return all(" ".join(text.split()).lower() in written for text in _texts_in(derived) if text.strip())


def _words(text: str) -> set[str]:
    return {word for word in re.findall(r"[^\W\d_]{2,}", str(text).lower())}


@dataclass(frozen=True)
class Difference:
    """A test's expected value the brief alone gives otherwise."""

    file: str
    test: str
    line: int
    original: str
    derived: str
    working: str
    brief_rule: str
    written: str

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def differences(name: str, slots: Sequence[Slot], derived: Derived | None, brief: str,
                blanked_text: str) -> list[Difference]:
    """The blanks whose value worked out from the brief differs from the test's own, kept only when the texts confirm
    it: the brief holds the quoted rule, the value worked out uses no word that neither the brief nor the blanked file
    has, and the two differ as values (`_comparable`). A test value the brief writes is still questioned: replayed on a
    stored suite, the wrong value was the brief's own example's (1994), expected for another input."""
    if derived is None or not str(brief or "").strip():
        return []
    from app.acceptance.suite_against_the_brief import the_brief_s_words

    known = _words(brief) | _words(blanked_text)
    by_n = {slot.n: slot for slot in slots}
    found: list[Difference] = []
    for item in derived.blanks:
        slot = by_n.get(item.blank)
        value = (item.value or "").strip()
        if slot is None or not value or value.lower() in ("null", "none"):
            continue
        rule = the_brief_s_words(item.brief_rule, brief)
        if not rule or not _words(value) <= known:
            continue
        if same(slot.original, value) or not _comparable(slot.original, value, brief, blanked_text):
            continue
        found.append(Difference(name, slot.test, slot.line, slot.original, value, " ".join(item.working.split()),
                                rule, slot.written))
    return found


def line_for(difference: Difference) -> str:
    """The line sent back for one difference: both workings. It says the test's result is one the brief never gives,
    so a test locked with it still open is locked contested (LF.2430)."""
    from app.acceptance.suite_against_the_brief import NEVER_GIVES

    test = f"the test {difference.test} " if difference.test else "a test "
    working = f" ({difference.working[:600]})" if difference.working else ""
    return (f"{SAID}: {test}in {difference.file} expects {difference.original} at line {difference.line}, "
            f"{NEVER_GIVES} as worked out without the test's value: the brief says \"{difference.brief_rule}\", "
            f"which gives {difference.derived} for the test's own input{working}. The test's own working: "
            f"`{difference.written[:300]}`. Work the expected value out again from the brief's words for the test's "
            "own input, never from an example of the specification or the plan, and change only that expectation "
            "when the brief gives the other value.")


# --- the second reading ----------------------------------------------------------------------------------------------

SYSTEM_CONFIRM = ("You settle what a product's brief, the customer's own words, gives for a test's input. Two values "
                  "are proposed for each result; either may be wrong, and the brief may decide neither.")


def _order(difference: "Difference") -> tuple[str, str, bool]:
    """(the first value shown, the second, whether the first is the one worked out): an order fixed by the texts, so
    neither value is always shown first."""
    worked_first = int(hashlib.sha256(f"{difference.file}:{difference.line}".encode()).hexdigest(), 16) % 2 == 0
    return ((difference.derived, difference.original, True) if worked_first
            else (difference.original, difference.derived, False))


def confirm_request(brief: str, name: str, blanked_text: str, found: Sequence["Difference"],
                    blank_of: Mapping[int, int]) -> str:
    """What the second reading is asked: for each blank in difference, which of the two values the brief gives."""
    asked = []
    for at, difference in enumerate(found, 1):
        first, second, worked_first = _order(difference)
        working = " ".join(difference.working.split())[:1200]
        shown = (f" A working given for {'A' if worked_first else 'B'}: {working}" if working else "")
        asked.append(f"{at}. The blank {BLANK.format(n=blank_of[at])}: A is {first}; B is {second}.{shown}")
    return (
        f"The brief:\n\n{str(brief).strip()[:MOST_BRIEF_CHARS]}\n\n"
        f"One file of the acceptance tests written from it, `{name}`, with its expected results replaced by numbered "
        f"blanks:\n\n{blanked_text[:MOST_FILE_CHARS]}\n\n"
        "For each blank below two values are proposed. Work the result out yourself from the brief's own words, for "
        "this test's own input and steps, reading each input one character at a time, and say which of the two it "
        "is. Where a working is given for one of them, check each of its steps against the brief and the input "
        "rather than trusting it or your first impression; where the brief's rule reads an input after changing its "
        "form, write the changed form out and check it keeps every character of the input. The two may be written "
        "in different forms (spacing, punctuation, quotes, the words beside a number): the "
        "form is the test's and is not in question, only the value is, so judge the values alone. Answer "
        "\"neither\" when the brief's words do not decide the value (a message's wording, a status or exit code the "
        "brief does not give, anything the product chooses), or when the result is neither value.\n\n"
        + "\n".join(asked)
        + '\n\nReply with one JSON object and nothing else: {"answers": [{"item": 1, "working": "how the brief\'s '
        'words give the result", "answer": "A, B or neither"}]}, one entry for each item.'
    )


class Answer(BaseModel):
    item: int = 0
    working: str = ""
    answer: str = ""

    @field_validator("item", mode="before")
    @classmethod
    def _number(cls, value: Any) -> Any:
        try:
            return int(value)
        except (TypeError, ValueError):
            return 0

    @field_validator("working", "answer", mode="before")
    @classmethod
    def _text(cls, value: Any) -> Any:
        return "" if value is None else str(value)


class Confirmed(BaseModel):
    answers: list[Answer] = Field(default_factory=list)


def confirmed(found: Sequence["Difference"], reply: Confirmed | None) -> list["Difference"]:
    """The differences whose value worked out the second reading also gives: it picked that value, not the test's,
    and not neither."""
    if reply is None:
        return []
    picked = {answer.item: answer.answer.strip().strip(".\"'").lower() for answer in reply.answers}
    kept = []
    for at, difference in enumerate(found, 1):
        _, _, worked_first = _order(difference)
        if picked.get(at) == ("a" if worked_first else "b"):
            kept.append(difference)
    return kept


# --- asking ----------------------------------------------------------------------------------------------------------

#: Given a system text, a request and the most tokens of its reply: the reply's text, or "".
Ask = Callable[[str, str, int], str]


def file_differences(name: str, text: str, brief: str, ask: Ask) -> tuple[list[Difference], dict[str, Any]]:
    """The differences of one test file, and what was asked and answered (for the record). Never raises."""
    record: dict[str, Any] = {"file": name, "marked": 0, "blanks": 0, "derived": 0}
    try:
        marked = read_reply(ask(SYSTEM_MARK, mark_request(name, text), MARK_REPLY_TOKENS), Marked)
        if marked is None or not marked.expected:
            return [], record
        record["marked"] = len(marked.expected)
        blank_text, slots = blanked(text, marked.expected)
        blank_text = without_the_author_s_notes(blank_text)
        # A blank in a note left out is not asked about.
        slots = [slot for slot in slots if BLANK.format(n=slot.n) in blank_text]
        record["blanks"] = len(slots)
        if not slots:
            return [], record
        derived = read_reply(ask(SYSTEM_DERIVE, derive_request(brief, name, blank_text, [s.n for s in slots]),
                                 DERIVE_REPLY_TOKENS), Derived)
        record["derived"] = len(derived.blanks) if derived else 0
        record["slots"] = [asdict(slot) for slot in slots]
        record["worked"] = [item.model_dump() for item in (derived.blanks if derived else [])]
        found = differences(name, slots, derived, brief, blank_text)
        record["differences_before_the_second_reading"] = [item.as_dict() for item in found]
        if not found:
            return [], record
        # A second reading, shown both values in an order of the texts' own, must give the one worked out.
        blank_of = {at: next(s.n for s in slots if s.line == d.line and s.original == d.original)
                    for at, d in enumerate(found, 1)}
        answer = read_reply(ask(SYSTEM_CONFIRM, confirm_request(brief, name, blank_text, found, blank_of),
                                DERIVE_REPLY_TOKENS), Confirmed)
        record["second_reading"] = [item.model_dump() for item in (answer.answers if answer else [])]
        return confirmed(found, answer), record
    except Exception:  # noqa: BLE001 - this file unread: nothing sent back for it
        logger.warning("Could not work out the expected values of %s", name, exc_info=True)
        return [], record


def _key(*texts: Any) -> str:
    return hashlib.sha256(json.dumps([str(text) for text in texts]).encode("utf-8")).hexdigest()[:24]


def _kept(root: Path) -> dict[str, Any]:
    try:
        data = json.loads((root / KEPT).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def suite_differences(files: Mapping[str, str], brief: str, ask: Ask,
                      kept: dict[str, Any] | None = None) -> list[Difference]:
    """The differences of every file of `files` ({name: text}); `kept` ({key: differences as dicts}) is read and
    added to, so a file read with the same brief is not asked about twice."""
    kept = {} if kept is None else kept
    found: list[Difference] = []
    for name, text in list(files.items())[:MOST_FILES]:
        key = _key(brief, name, text)
        if isinstance(kept.get(key), list):
            found.extend(Difference(**item) for item in kept[key] if isinstance(item, dict))
            continue
        these, _ = file_differences(name, text, brief, ask)
        kept[key] = [item.as_dict() for item in these]
        found.extend(these)
    return found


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

        from app.agents.thinking import answering_without_reasoning
        from app.models.reply_text import reply_text
        from app.observability.direct_calls import config_for_this_run

        # Saying where each value is written needs no working out; the values themselves are reasoned.
        quiet = answering_without_reasoning(model) if system == SYSTEM_MARK else {}
        reply = model.invoke([SystemMessage(content=system), HumanMessage(content=text)], max_tokens=most_tokens,
                             **quiet, **config_for_this_run(STAGE))
        return reply_text(reply)

    return ask


def worked_out_blind(root: str | Path, brief: str, ask: Ask | None) -> list[str]:
    """The lines to send back for the suite at `root` as it would be locked; [] when the switch is off, there is no
    brief or model, or nothing is confirmed. Never raises."""
    if ask is None or not str(brief or "").strip() or not enabled():
        return []
    try:
        from app.acceptance import suite

        root = Path(root)
        files: dict[str, str] = {}
        for path in suite.suite_files(root):
            try:
                files[path.relative_to(root).as_posix()] = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
        kept = _kept(root)
        found = suite_differences(files, str(brief), ask, kept)
        try:
            (root / KEPT).parent.mkdir(parents=True, exist_ok=True)
            (root / KEPT).write_text(json.dumps(kept, indent=1) + "\n", encoding="utf-8")
        except OSError:
            logger.debug("Could not keep the expected values worked out blind", exc_info=True)
        return list(dict.fromkeys(line_for(item) for item in found))[:MOST_LINES]
    except Exception:  # noqa: BLE001 - nothing read: the suite is locked as before
        logger.debug("Could not work out the suite's expected values blind", exc_info=True)
        return []


__all__ = ["Answer", "Ask", "BLANK", "Confirmed", "Derived", "Difference", "Expected", "HEADING", "Marked",
           "ON_BY_DEFAULT", "SAID", "SYSTEM_CONFIRM", "SYSTEM_DERIVE", "SYSTEM_MARK", "Slot", "Worked", "ask_with",
           "blanked", "confirm_request", "confirmed", "derive_request", "differences", "enabled", "file_differences",
           "is_a_value", "line_for", "mark_request", "read_reply", "same", "suite_differences",
           "without_the_author_s_notes", "worked_out_blind"]


declare_switch("EXPECTED_VALUES_WORKED_OUT_BLIND", "Acceptance criteria", signal=SAID, review_by="2027-01-30")
