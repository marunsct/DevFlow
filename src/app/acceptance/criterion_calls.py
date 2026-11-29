"""Each acceptance test held, before the lock, to the criterion whose behaviour it calls (OR.19).

A test proves the criterion whose id its name carries: the harness counts a criterion met when the tests carrying its
id pass. Measured on one library run: the writers took their ids from contract lines numbered by line, not by
criterion, and the suite was locked with `test_ac7_slugify_...` carrying AC-7 ("textkit.word_count(text) returns the
number of words ...") while it called only `textkit.slugify`, and AC-8's and AC-9's tests calling another criterion's
function; the release then said AC-7 passed, with no test of `word_count` carrying it. The model review found it only
at its last round. Over 666 stored runs with an acceptance review, reviews named such a test in 23 runs (26 reviews),
always among other findings; one suite was locked with them open. Replayed on the 494 stored suites whose criteria
name a call or a route: 41 tests in 17 suites (40 read as real), and in 7 a criterion had no test of its own.

So, at every review round, before the lock, a criterion that names a call of the product's interface
(`textkit.word_count(`) or a route (`DELETE /notes/{id}`) is compared with each test carrying its id: a test whose
code - with the suite's helpers it calls - names none of what its criterion names, and names what exactly
one other criterion names, carries the wrong id, and goes back to its writers with the criterion it does prove. A
criterion said in plain words names nothing and is never judged, nor is a test that names nothing any criterion
names (it may reach the product through a shared helper). Never raises.
"""

from __future__ import annotations

import functools
import logging
import re
from pathlib import Path
from typing import Any, Iterable, Mapping

logger = logging.getLogger(__name__)

#: A call a criterion names: a name, perhaps dotted, right before its opening bracket - `textkit.word_count(text)`.
_A_CALL = re.compile(r"(?<![\w$.])((?:[A-Za-z_$][\w$]*\.)*([A-Za-z_$][\w$]*))\(")
#: A route a criterion names: a method and a path.
_A_ROUTE = re.compile(r"\b(GET|POST|PUT|PATCH|DELETE)\s+(/[\w\-./{}:<>]*)")
#: A parameter of a route in any spelling: `{id}`, `:id`, `<id>`.
_A_PARAMETER = re.compile(r"\{[^}]*\}|<[^>]*>|(?<=/):[\w-]+")
#: Names that are no call of the product's interface, said in a criterion's words: "raises ValueError(...)",
#: "len(suffix)".
_NOT_ITS_INTERFACE = frozenset({
    "len", "str", "int", "float", "bool", "list", "dict", "set", "tuple", "print", "repr", "type", "isinstance",
    "range", "sorted", "min", "max", "sum", "abs", "round", "e.g", "i.e",
})
#: An error a criterion says is raised, not a call of the interface: `ValueError("...")`.
_AN_ERROR = re.compile(r"[A-Z]\w*(?:Error|Exception|Warning)")
_SHORTEST_NAME = 3
#: How far a route's method may stand before its path in a test's code: `request.delete(`${base}/notes/${id}`)`.
_MOST_BETWEEN_METHOD_AND_PATH = 120


def _calls_named(text: str) -> set[str]:
    found = set()
    for match in _A_CALL.finditer(text or ""):
        whole, name = match.group(1), match.group(2)
        if (len(name) >= _SHORTEST_NAME and name.lower() not in _NOT_ITS_INTERFACE
                and whole.lower() not in _NOT_ITS_INTERFACE and not _AN_ERROR.fullmatch(name)):
            found.add(f"call {name}")
    return found


def _route_key(method: str, path: str) -> str:
    path = _A_PARAMETER.sub("{}", path.split("?", 1)[0]).rstrip("/.,;:)") or "/"
    return f"route {method.upper()} {path}"


def named_by(text: str) -> set[str]:
    """The entry points a criterion names: `call word_count`, `route DELETE /notes/{}`."""
    found = _calls_named(text)
    for method, path in _A_ROUTE.findall(text or ""):
        if path.rstrip("/"):
            found.add(_route_key(method, path))
    return found


#: A route's parameter as a test writes it: `${id}`, `{note_id}`, `42`, or a quoted part joined to a name (`'/notes/' + id`).
_A_VALUE = r"(?:\$\{[^}]*\}|\{[^}]*\}|[^/\s'\"`?#),]+|['\"`]\s*\+\s*[\w$.\[\]]+)"


@functools.lru_cache(maxsize=512)
def _route_pattern(key: str) -> re.Pattern[str]:
    """A request of the route in a test's code: the method's call with the path in its first argument
    (`client.delete(f"{base}/notes/{id}")`), the method given as a value beside the path (`fetch(url, {method:
    'DELETE'})`, `client.request("DELETE", "/notes/1")`)."""
    _, method, path = key.split(" ", 2)
    parts = [re.escape(part) if part != "{}" else _A_VALUE for part in path.split("/")]
    where = "/".join(parts) + r"(?![\w-]|/[\w$\{])"
    first = rf"[^,;()]{{0,{_MOST_BETWEEN_METHOD_AND_PATH}}}?"
    return re.compile(
        rf"(?i)\.{method}\s*\(\s*{first}{where}"
        rf"|['\"]{method}['\"]\s*,\s*{first}{where}"
        rf"|{where}[^;]{{0,160}}?\bmethod\b['\"]?\s*[:=]\s*['\"]{method}\b")


#: What a test's code says without doing it: a comment's line, a Python docstring or a block comment.
_NOT_CODE = re.compile(r'^[ \t]*(?:#|//).*$|"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'|/\*[\s\S]*?\*/', re.M)


@functools.lru_cache(maxsize=512)
def _path_pattern(path: str) -> re.Pattern[str]:
    parts = [re.escape(part) if part != "{}" else _A_VALUE for part in path.split("/")]
    return re.compile(r"(?<![\w-])" + "/".join(parts) + r"(?![\w-]|/[\w$\{])")


_METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")


def _names(code: str, key: str) -> bool:
    """Whether the code makes the call or requests the route. A path written where no method is shown for it is
    taken as any method's: a shared helper may send it (`fetchJSON(request, `${base}/notes/${id}`)`)."""
    if key.startswith("call "):
        return re.search(rf"(?<![\w$]){re.escape(key[5:])}\s*\(", code) is not None
    if _route_pattern(key).search(code):
        return True
    path = key.split(" ", 2)[2]
    shown = [match.span() for method in _METHODS for match in _route_pattern(f"route {method} {path}").finditer(code)]
    return any(not any(start <= found.start() and found.end() <= end for start, end in shown)
               for found in _path_pattern(path).finditer(code))


def _with_its_helpers(block: str, helpers: Mapping[str, str]) -> str:
    """A test's code with the code of the suite's helpers it calls, one level down; comments and docstrings out."""
    block = _NOT_CODE.sub("", block)
    called = [_NOT_CODE.sub("", text) for name, text in helpers.items()
              if re.search(rf"(?<![\w$.]){re.escape(name)}\s*\(", block)]
    return "\n".join([block, *called])


def misattributed(criteria: Mapping[str, str], files: Mapping[str, str]) -> list[tuple[str, bool]]:
    """(finding, alone) per test carrying the id of a criterion whose named calls or routes it never makes, while it
    makes what exactly one other criterion names; `alone` when no test carrying that id makes them, so the criterion
    has no test of its own. `criteria` is {id: text}, `files` {shown path: text}."""
    from app.acceptance import junit, suite

    named = {ident: keys for ident, text in criteria.items() if (keys := named_by(text))}
    if not named:
        return []
    every = set().union(*named.values())
    read = {shown: suite._the_tests_of(text) for shown, text in files.items()}
    # The suite's helpers wherever they are written (a shared `helpers.py` or `conftest.py`), its own file's first.
    shared: dict[str, str] = {}
    for head, _ in read.values():
        for name, code in suite._helpers_of(head).items():
            shared.setdefault(name, code)
    held: set[str] = set()
    wrong: list[tuple[str, str, str, str, list[str]]] = []
    for shown, (head, tests) in read.items():
        helpers = {**shared, **suite._helpers_of(head)}
        for title, block in tests.items():
            code = _with_its_helpers(block, helpers)
            made = {key for key in every if _names(code, key)}
            for carried in junit.tags_in(title):
                own = named.get(carried)
                if not own or not made:
                    continue
                if own & made:
                    held.add(carried)
                    continue
                proves = sorted(ident for ident, keys in named.items() if ident != carried and keys & made)
                if len(proves) == 1:
                    wrong.append((shown, title, carried, proves[0], sorted(made & named[proves[0]])))
    return [(_finding(shown, title, carried, criteria.get(carried, ""), named[carried], proves, made,
                      alone=carried not in held), carried not in held)
            for shown, title, carried, proves, made in wrong]


def held_to_another(criteria: Mapping[str, str], files: Mapping[str, str]) -> list[str]:
    """Every finding of `misattributed`."""
    return [finding for finding, _ in misattributed(criteria, files)]


def _shown(keys: Iterable[str]) -> str:
    return ", ".join(f"`{key[5:]}(...)`" if key.startswith("call ") else f"`{key[6:]}`" for key in sorted(keys))


def _finding(shown: str, title: str, carried: str, text: str, own: set[str], proves: str, made: list[str], *,
             alone: bool) -> str:
    return (
        f"`{title}` in `{shown}` carries {carried} (\"{text[:120]}\"), but it never calls {_shown(own)}, what "
        f"{carried} is about: it calls {_shown(made)}, which {proves} names. A test proves the criterion its name "
        f"carries, so as written {carried} is counted met by a test of something else"
        + (f", and no test carrying {carried} calls {_shown(own)} at all" if alone else "")
        + f". Give this test the id of the criterion whose behaviour it checks ({proves} names what it calls) in place "
        f"of {carried}'s, and keep (or write) a test carrying {carried} that calls {_shown(own)}. This is about the "
        "test's name, not the product."
    )


def tests_held_to_another_criterion(repo_root: str | Path) -> tuple[list[str], list[str]]:
    """`misattributed` for the suite in the workspace, against its criteria not deferred: (the findings whose
    criterion has a test of its own elsewhere, the findings whose criterion has none). Never raises."""
    try:
        from app.acceptance import suite

        deferred = set(suite.deferred(repo_root))
        criteria = {c.id: c.text for c in suite.criteria(repo_root) if c.id not in deferred}
        if not criteria:
            return [], []
        root = Path(repo_root)
        files = {}
        for path in suite.suite_files(repo_root):
            try:
                files[path.relative_to(root).as_posix()] = path.read_text(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                continue
        found = misattributed(criteria, files)
        return [f for f, alone in found if not alone], [f for f, alone in found if alone]
    except Exception:  # noqa: BLE001 - a check that cannot read the suite finds nothing, as without it
        logger.debug("Could not hold the tests to their criteria", exc_info=True)
        return [], []


__all__ = ["held_to_another", "misattributed", "named_by", "tests_held_to_another_criterion"]
