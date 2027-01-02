"""What the specification itself says a write does with a value its field cannot hold (M2.30, M2.48).

Measured on one batch of runs: the edge probe asked a product to refuse a list sent as a text field wherever the contract
refuses invalid input at all, while in most of the runs it held for this the specification said in words that such a
value "is stored as an empty text, never refused", or that a field the server sets "is ignored" when a client sends it.
Fixers followed the probe, reviews and unit tests followed the specification, and the product changed sides up to three
times; one run was planned again twice over it. Whoever is right, a check that contradicts a stated criterion cannot be
settled by changing the product. So the probe reads the statement first and follows it.

A statement is read for one field at a time: a line is cut where it turns to another field, so "`title` is refused when
it is not a string and `body` becomes an empty text" says each thing of its own field. Where the specification both
accepts and refuses such a value, it settles nothing and the finding stands. Pure; no product or language is named.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Sequence

#: A value of another type than the field's: "non-string", "not a string", "of another type".
_WRONG_TYPE = re.compile(
    r"(?i)\bnon-(?:string|text|textual|number|numeric|integer|boolean|date)\b|"
    r"\b(?:not|isn't)\s+(?:a\s+|an\s+)?(?:json\s+)?(?:string|text|textual|number|integer|boolean)\b|"
    r"\b(?:another|other|any other|a different|the wrong|wrong)\s+(?:json\s+)?type\b|"
    r"\banything\s+other\s+than\s+(?:a\s+|an\s+)?(?:json\s+)?(?:string|text|number|integer)\b")
#: What a statement says of a value it takes: kept as something, or not refused.
_TAKEN = re.compile(
    r"(?i)\b(?:stored|kept|saved|written|returned|answered|read|treated|taken)\s+(?:and\s+\w+\s+|exactly\s+)?as\b|"
    r"\b(?:becomes?|coerced?|converted|defaults?\s+to|replaced\s+(?:by|with)|accepted|ignored|dropped)\b|"
    r"(?:->|\u2192)\s*20\d\b|\banswers?\s+20\d\b")
#: A refusal denied: "is not refused", "never rejected", "rather than refused", "no refusal".
_NOT_REFUSED = re.compile(
    r"(?i)\b(?:not|never|nor|no|without|rather\s+than|instead\s+of)\s+(?:(?:be|being|a|an|any)\s+)?(?:refus|reject|error)\w*")
_REFUSED = re.compile(r"(?i)\b(?:refus|reject)\w*|\b4\d\d\b|\braises?\b|\bthrows?\b|\bmust\s+be\b|\ban?\s+error\b")
#: The field is not read from a request: a client's value is ignored, or the server gives it.
_NOT_READ = re.compile(
    r"(?i)^[`'\"]?\s*(?:\w+\s+){0,8}?(?:is|are)\s+(?:always\s+|simply\s+|silently\s+)?(?:ignored|never\s+read|not\s+read|"
    r"discarded|(?:set|assigned|given|generated)\s+(?:only\s+)?by\s+the\s+(?:server|service|store))\b|"
    r"^[`'\"]?\s*\(?\s*(?:server|service)[- ](?:set|assigned|given|generated)\b")
#: A condition under which alone a value is ignored is no statement about every value.
_ONLY_WHEN = re.compile(r"(?i)\b(?:when|if|unless|where)\b")
#: The words just before a field's name that belong to it: "an absent, `null` or non-string `body`".
_BEFORE_ITS_NAME = re.compile(
    r"(?i)(?:\b(?:an?|the|any|or|and|with|present|supplied|sent|given|absent|omitted|missing|empty|null)\b[\s,`'\"]*)*"
    r"\bnon-[a-z]+[\s`'\"]*$")
#: Where a statement ends inside a line.
_ENDS = re.compile(r"(?<=[.;])\s+|\n")
#: The reason given for a statement, which speaks of other things: "since the brief's only refusal rule is ...".
_ITS_REASON = re.compile(r"(?i),?\s+(?:since|because)\s")
#: How near the start of a later part of a line its value of the wrong type must stand to be still about the field:
#: "`body` (string, optional; absent or non-string becomes ...)".
_STILL_ABOUT_IT = 40
#: Sections of a specification that state no fact: roads not taken, and questions.
_NOT_A_STATEMENT = re.compile(r"(?i)\b(?:decision|alternative|question|advice|assumption)")


def statements_of(specification: str) -> list[str]:
    """The lines of a specification document that state what the product does: decisions' records and questions aside."""
    lines, states = [], True
    for line in str(specification or "").splitlines():
        if re.match(r"^#{1,3}\s", line):
            states = not _NOT_A_STATEMENT.search(line)
        elif states and line.strip():
            lines.append(line.strip())
    return lines


def _spans(field: str, line: str, fields: Sequence[str]) -> list[tuple[str, str]]:
    """The parts of `line` about `field`, each as (the words before its name that belong to it, what follows the name up
    to the next mention of another field)."""
    names = sorted({*fields, field}, key=len, reverse=True)
    # Where the line marks the field as a name, so are the others: "a `sent_at` key in the request body".
    marked = f"`{field}`" in line
    left, right = (r"(?<=`)", r"(?=`)") if marked else (r"(?<![\w.-])", r"(?![\w-])")
    mentions = []
    for match in re.finditer(left + "(?:" + "|".join(map(re.escape, names)) + ")" + right, line):
        before = _BEFORE_ITS_NAME.search(line[:match.start()])
        mentions.append((before.start() if before else match.start(), match.end(), match.group()))
    spans = []
    for number, (start, end, name) in enumerate(mentions):
        if name != field:
            continue
        stop = next((s for s, _, other in mentions[number + 1:] if other != field), len(line))
        spans.append((line[start:end], line[end:max(stop, end)]))
    return spans


def _piece_says(piece: str, later: bool = False) -> str:
    """"taken", "refused" or "" - what one statement says of a value of the wrong type; `later`: one that follows
    another about the field in the same line."""
    piece = _ITS_REASON.split(piece, maxsplit=1)[0]
    wrong = _WRONG_TYPE.search(piece)
    if not wrong or (later and wrong.start() > _STILL_ABOUT_IT):
        return ""
    denied = bool(_NOT_REFUSED.search(piece))
    rest = _NOT_REFUSED.sub(" ", piece)
    if _REFUSED.search(rest):
        return "refused"
    return "taken" if denied or _TAKEN.search(rest) else ""


def what_is_stated(field: str, wrong_type: bool, lines: Iterable[str], fields: Sequence[str] = ()) -> str:
    """The specification's line saying that a write takes, or never reads, a value `field` cannot hold; "" when none
    does, or when another line refuses one. `wrong_type`: the value is of another type, not merely an impossible date;
    only a statement that the field is never read speaks for the rest. `fields`: the write's other fields."""
    found = ""
    lines = list(lines)
    # Where the specification marks the field as a name anywhere, an unmarked word is prose: "the parsed body is ignored".
    marked = any(f"`{field}`" in str(line) for line in lines)
    for line in lines:
        line = " ".join(str(line or "").split())
        if (f"`{field}`" if marked else field) not in line:
            continue
        for before, after in _spans(field, line, fields):
            pieces = _ENDS.split(after) or [""]
            if _NOT_READ.search(pieces[0]) and not _ONLY_WHEN.search(pieces[0]):
                found = found or line
                continue
            for number, piece in enumerate((f"{before} {pieces[0]}", *pieces[1:])):
                says = _piece_says(piece, later=number > 0)
                if says == "refused":
                    return ""
                if says == "taken" and wrong_type:
                    found = found or line
    return found


__all__ = ["statements_of", "what_is_stated"]
