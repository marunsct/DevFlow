"""What the specification fixes in words that a test can be held to: a control's whole text, and a write's fields.

Measured on one run: the specification said a region named "Finished count" has the text `Finished: N`, nine
assertions of the suite wanted its whole text to be the number alone, and the suite was locked so; the repair came
after a build, an accepted sprint and a stop. On another, a page test filled five of the six fields a create refuses to
go without, and was locked as a test no product could pass. Both were written down before the suite was. Each reading
gives nothing where the specification is not plain.
"""
from __future__ import annotations

import re

#: A name or text in quotes, the opening quote after no word (an apostrophe is not one).
_QUOTED = r"""(?<![\w])(?:"([^"\n]{1,80})"|'([^'\n]{1,80})'|`([^`\n]{1,80})`)"""
#: What may stand between a control's name and the text it is said to have: a remark in brackets, then a verb of showing.
_SHOWS = (r"""(?:\s*\([^()\n]{0,160}\))?[\s,:;\u2013\u2014-]*(?:(?:that|which|and|it)\s+)?"""
          r"""(?:whose\s+(?:whole\s+|full\s+|exact\s+|visible\s+)?text\s+(?:is|reads)|reads?|reading|shows?|showing|displays?|"""
          r"""displaying|with\s+the\s+text)\s+(?:exactly\s+|the\s+text\s+)?""")
#: What may stand between a text and the name of the control it is written into.
_INTO = r"""\s+(?:in|into|inside)\s+(?:the\s+|a\s+)?(?:[\w-]+\s+){0,2}(?:(?:named|called|labelled|labeled)\s+)?"""
_A_PLACE_FOR_A_VALUE = re.compile(r"""\$?\{[^{}]*\}|<[^<>]*>|\b[NnXxKkMm]\b|\d+""")
_THE_NUMBER_ALONE = re.compile(r"""\b(?:only|just|nothing but)\s+(?:the|a)\s+(?:bare\s+)?(?:number|count|digits?)\b|\b(?:bare|plain)\s+(?:number|integer)\b"""
                               r"""|\b(?:number|digits?|count)\s+(?:alone|only)\b""", re.I)


def _shape(text: str) -> str:
    return _A_PLACE_FOR_A_VALUE.sub("#", text).strip()


def labelled_number(specification: str, control: str) -> str:
    """The text the specification fixes for `control`, as written there, when it is words around a value (`Finished:
    N`); "" when it gives none, gives two, or says the control shows a number alone."""
    named = rf"""(?<![\w])(?:"{re.escape(control)}"|'{re.escape(control)}'|`{re.escape(control)}`)"""
    texts: list[str] = []
    for line in specification.splitlines():
        if control not in line:
            continue
        if _THE_NUMBER_ALONE.search(line):
            return ""
        for pattern in (named + _SHOWS + _QUOTED, _QUOTED + _INTO + named):
            texts += [next(group for group in found.groups() if group) for found in re.finditer(pattern, line)]
    valued = [text for text in texts if "#" in _shape(text)]
    # Two ways of writing it, or the value alone in one place, fix nothing.
    if len({_shape(text).lower() for text in valued}) != 1 or not re.search(r"[^\W\d_]{2,}", _shape(valued[0])):
        return ""
    return valued[0]


_A_CREATE = re.compile(r"""\bPOST\s+(/[\w/{}:.-]*)""")
_ITS_BODY = re.compile(r"""\b(?:body|with)\s*:?\s*`?\{([^{}]*)\}""")
_A_FIELD = re.compile(r"""\s*["']?([A-Za-z_]\w*)["']?\s*(?::[^?]*)?\s*""")
_REFUSED_WITHOUT = re.compile(r"""\b(?:missing|required|blank)\b""", re.I)
_MAY_BE_LEFT = re.compile(
    r"""\b(?:optional|optionally|defaults?|defaulting|preselected|dropdown|select|combobox|listbox|radio|"""
    r"""hidden|generated|assigned|derived)\b""", re.I)


def _words(text: str) -> set[str]:
    """The words of a field's or a label's name, `price_cents`, `priceCents` and `Price (cents)` alike."""
    return {word.lower() for word in re.findall(r"[A-Z]?[a-z]+|[A-Z]+|\d+", text)}


def field_never_given(specification: str, labels: tuple[str, ...]) -> tuple[str, str]:
    """(the field, the create) where `labels`, the fields a page test gave a value before it sent a form, are all but
    one of the fields a create of the specification refuses to go without; ("", "") otherwise.

    The create is one whose body is written out flat on the line that names it and says what a missing field does.
    Nothing is said when the specification gives the field left out a default, a choice made for the person, or a value
    of the service's own, or when two creates' bodies fit."""
    given = [_words(label) for label in labels]
    fits: list[tuple[str, str]] = []
    lines = specification.splitlines()
    for line in lines:
        create = _A_CREATE.search(line)
        body = _ITS_BODY.search(line, create.end()) if create else None
        if create is None or body is None or not _REFUSED_WITHOUT.search(line):
            continue
        parts = [_A_FIELD.fullmatch(part) for part in body.group(1).split(",") if part.strip()]
        if len(parts) < 4 or not all(parts):
            continue
        fields = [part.group(1) for part in parts if part]
        left = [name for name in fields if not any(_words(name) <= label for label in given)]
        # Every label is one of the create's own fields: a form that asks for something else is another form.
        if len(left) != 1 or len(given) != len(fields) - 1 or not all(
                any(_words(name) <= label for name in fields) for label in given):
            continue
        about = [other for other in lines if re.search(rf"\b{re.escape(left[0])}\b", other, re.I)
                 and not re.search(r"\bGET\s+/", other)]
        if any(_MAY_BE_LEFT.search(near) for other in about
               for near in re.findall(rf"(?i).{{0,60}}\b{re.escape(left[0])}\b.{{0,60}}", other)):
            continue
        fits.append((left[0], f"POST {create.group(1)}"))
    return fits[0] if len(set(fits)) == 1 else ("", "")
