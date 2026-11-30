"""An example object written in a script's notation - `{ title: 'My Bookmark', url: 'https://example.com' }` - read
as the JSON value it stands for.

Measured on one full-stack run: the specification gave every example request body with unquoted names and
single-quoted strings, the way the product's own language writes an object. JSON could read none of them, the
contract was kept with no example body, and four body probes went unasked at release - among them the one sending
creates at once, so a store that lost records written at the same moment was delivered. The notation is read, not
guessed at: names, quoted strings, numbers, `true`, `false`, `null`, arrays and nested objects, with a trailing
comma allowed. A shape that names a value's type (`{ id: string, tag: string | null }`) is no example and is not read.
"""
from __future__ import annotations

import json
import re
from typing import Any

_A_NAME = re.compile(r"[A-Za-z_$][\w$]*")
_A_NUMBER = re.compile(r"-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?")
_WORDS = {"true": "true", "false": "false", "null": "null"}
#: The longest object read: an example body is short, and a scan of a whole document must stay cheap.
MOST_CHARACTERS = 4000


def _a_quoted_string(text: str, at: int) -> tuple[str, int]:
    """The string quoted at `text[at]` (either quote) as JSON, and where it ends; ValueError when it never closes."""
    quote = text[at]
    out: list[str] = []
    index = at + 1
    while index < len(text):
        char = text[index]
        if char == "\\" and index + 1 < len(text):
            following = text[index + 1]
            if following in ("'", '"'):
                out.append(following)
            else:
                # Any other escape is JSON's own (`\n`, `é`): decoded as JSON decodes it.
                out.append(json.loads(f'"\\{following}"') if following in 'bfnrt/\\' else following)
            index += 2
            continue
        if char == quote:
            return json.dumps("".join(out)), index + 1
        if char == "\n":
            break
        out.append(char)
        index += 1
    raise ValueError("a string that never closes")


def read_at(text: str) -> tuple[Any, int]:
    """The object or array that opens at `text[0]`, in JSON or a script's notation, and how many characters it took.

    ValueError when `text` opens with no such value: a word that is no value (a type's name), a `|`, a call.
    """
    try:
        return json.JSONDecoder().raw_decode(text)
    except ValueError:
        pass
    if not text or text[0] not in "{[":
        raise ValueError("no object opens here")
    out: list[str] = []
    depth = 0
    index = 0
    limit = min(len(text), MOST_CHARACTERS)
    while index < limit:
        char = text[index]
        if char.isspace():
            index += 1
            continue
        if char in "{[":
            depth += 1
            out.append(char)
            index += 1
            continue
        if char in "}]":
            if out and out[-1] == ",":
                out.pop()  # a trailing comma, which a script allows and JSON does not
            out.append(char)
            depth -= 1
            index += 1
            if depth == 0:
                return json.loads("".join(out)), index
            continue
        if char in ":,":
            out.append(char)
            index += 1
            continue
        if char in "'\"":
            quoted, index = _a_quoted_string(text, index)
            out.append(quoted)
            continue
        if number := _A_NUMBER.match(text, index):
            out.append(number.group())
            index = number.end()
            continue
        if name := _A_NAME.match(text, index):
            word = name.group()
            after = text[name.end():].lstrip()
            if after.startswith(":"):
                out.append(json.dumps(word))
            elif word in _WORDS:
                out.append(_WORDS[word])
            else:
                raise ValueError(f"`{word}` is no value")
            index = name.end()
            continue
        raise ValueError(f"`{char}` is no part of an example")
    raise ValueError("an object that never closes")


__all__ = ["MOST_CHARACTERS", "read_at"]
