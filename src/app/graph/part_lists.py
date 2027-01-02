"""A cut that stores records in one part and lists them only in a later one (M2.11).

Measured on two cuts of one brief: the first part had `POST /tasks` and the routes of one record, and the plain list,
`GET /tasks`, went to a later part because one line of the brief held the list and its filters. The part delivered
records it could not list: every check that a stored record is there, or gone, was answered 405.
"""
from __future__ import annotations

import re
from collections.abc import Sequence

_METHOD = r"(?:GET|POST|PUT|PATCH|DELETE|HEAD)"
#: One or several methods and the path they share: `POST /notes`, `GET/PATCH/DELETE /notes/{id}`, "`GET` `/notes`".
_A_ROUTE = re.compile(rf"\b({_METHOD}(?:\s*(?:/|,|\||and|or)\s*{_METHOD})*)[`*]*\s+[`*]*(/[A-Za-z0-9_\-./]*[A-Za-z0-9_])(?![\w{{:/])")


def _routes(text: str) -> set[tuple[str, str]]:
    return {(method, path.lower()) for methods, path in _A_ROUTE.findall(text or "")
            for method in re.findall(_METHOD, methods)}


def created_but_listed_later(texts: Sequence[str]) -> list[tuple[int, str, int]]:
    """(part, path, later part), parts counted from 1, for each path whose create is in a part and whose plain list is
    in no part up to it but in a later one. Pure."""
    routes = [_routes(text) for text in texts]
    found = []
    for index, here in enumerate(routes):
        for method, path in sorted(here):
            if method != "POST" or any(("GET", path) in earlier for earlier in routes[:index + 1]):
                continue
            later = next((n for n in range(index + 1, len(routes)) if ("GET", path) in routes[n]), None)
            if later is not None:
                found.append((index + 1, path, later + 1))
    return found


def refusal(texts: Sequence[str]) -> str:
    """Why such a cut is sent back, or ""."""
    return "; ".join(f"part {part} creates records at `{path}` and the line that lists them (`GET {path}`) is in part "
                     f"{later}: that whole line belongs in part {part}"
                     for part, path, later in created_but_listed_later(texts))


__all__ = ["created_but_listed_later", "refusal"]
