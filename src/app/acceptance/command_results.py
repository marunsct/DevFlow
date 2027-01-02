"""Whether two results a specification gives for one command differ, read only where both are literal (M2.50).

`interface_contract.commands_that_differ_only_in_order` compared the words of two results. Measured: "the same one line
as `<the other form>` - the order of the options does not change the result" was held, twice in one run, as a second
result of the command, and a result with a remark after its output differed from the same output without one. Pure.
"""
from __future__ import annotations

import re

#: A result that says it is the other form's, or that the order changes nothing.
_SAYS_IT_IS_THE_SAME = re.compile(
    r"\b(?:the\s+same|same\s+(?:\S+\s+){0,4}as|identical|as\s+(?:for|with|above)\b|either\s+(?:way|order|position)"
    r"|(?:any|whatever\s+the)\s+(?:order|position)|before\s+or\s+after)", re.I)
_EXIT = re.compile(r"\bexit(?:\s+(?:code|status))?\s+(\d+)", re.I)
#: A value left out or named, not given: `[...]`, `<count>`.
_LEFT_OPEN = re.compile(r"\.\.\.|…|<[^<>]+>")


def _structure(text: str) -> str:
    """The first whole `{...}` or `[...]` of the result; "" when it holds none."""
    opened = re.search(r"[{\[]", text)
    if not opened:
        return ""
    depth = 0
    for index in range(opened.start(), len(text)):
        depth += (text[index] in "{[") - (text[index] in "}]")
        if depth == 0:
            return text[opened.start():index + 1]
    return ""


def _outer_keys(structure: str) -> list[str]:
    """The names an object holds itself, not those of what it holds."""
    inner = structure[1:-1]
    while (flatter := re.sub(r"\{[^{}]*\}|\[[^\[\]]*\]", "0", inner)) != inner:
        inner = flatter
    return sorted(re.findall(r"[\"']?([\w-]+)[\"']?\s*:", inner))


def differ(one: str, other: str) -> bool:
    """Whether the two results cannot both be what one command gives."""
    one, other = (" ".join(result.replace("\\", "").replace("`", "").split()).rstrip(".") for result in (one, other))
    exits = [_EXIT.findall(result) for result in (one, other)]
    if all(exits) and exits[0] != exits[1]:
        return True
    if any(_SAYS_IT_IS_THE_SAME.search(result) for result in (one, other)):
        return False
    shapes = [_structure(result) for result in (one, other)]
    if not any(shapes):
        return one != other
    if not all(shapes):
        return False  # one gives its output and the other describes it
    if any(_LEFT_OPEN.search(shape) for shape in shapes):
        return _outer_keys(shapes[0]) != _outer_keys(shapes[1])
    return "".join(shapes[0].split()) != "".join(shapes[1].split())


__all__ = ["differ"]
