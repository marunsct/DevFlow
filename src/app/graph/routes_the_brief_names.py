"""A route the brief names, served by the specification at another path, found at the design review (plan item 30).

Measured on two runs of one service brief: the brief names its routes literally (`POST /auth/register`,
`POST /products`, `POST /orders`, ...); both specifications mounted every router under `/api` in the interface contract
and the API contracts, the product was built that way, and anything calling the brief's paths got 404 - nearly every
hidden check. The design review saw the difference, rated it minor and advised that the contract's paths "stay as they
are"; nothing compared the contract's paths with the brief's.

So the workflow reads each method and path the brief states (`GET /things/{id}`, backticked or not) and the routes each
section that gives the product's routes states (`interface_contract`, `api_and_event_contracts`). A brief route that a
section does not serve at the brief's path, but does serve with only a mount prefix added or taken away
(`/api/things/{}` for `/things/{}`), is moved. Path parameters are compared by place, not name (`{id}`, `{thing_id}`,
`:id` and `<id>` are one). A brief that names no route, or a section that names none, finds nothing; a route a section
leaves out entirely is not a move (the interface contract lists only the routes its criteria probe).

The finding is major and always raised by the workflow, whatever severity a reviewer gives the same difference: the
brief's path is the one to serve. Always on: a quality fix.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

#: The words its finding gives, which the audit's switch-firing check reads.
SAID = "a route the brief names moved to another path"
#: The most routes one finding lists.
MOST_LISTED = 12


@dataclass(frozen=True)
class MovedRoute:
    """A route the brief names that a section of the specification serves at another path."""

    method: str
    #: The path as the brief writes it.
    brief_path: str
    #: The path as the section writes it.
    contract_path: str
    #: The section of the specification that moves it.
    section: str


def _written(path: str) -> str:
    """A path as written, without a query or the punctuation that ends its sentence."""
    return path.split("?", 1)[0].rstrip(".:") or "/"


def _routes(text: str) -> dict[str, tuple[str, str]]:
    """Each route `text` names, by its key (`app.graph.specification_consistency._route_key`): (method, path as
    written), the first spelling kept."""
    from app.graph.specification_consistency import _ROUTE, _route_key

    found: dict[str, tuple[str, str]] = {}
    for match in _ROUTE.finditer(text or ""):
        found.setdefault(_route_key(match.group(1), match.group(2)), (match.group(1).upper(), _written(match.group(2))))
    return found


def _segments(key: str) -> tuple[str, list[str]]:
    method, _, path = key.partition(" ")
    return method, [segment for segment in path.split("/") if segment]


def _a_mount_prefix(longer: list[str], shorter: list[str]) -> bool:
    """`longer` is `shorter` with only literal segments (a mount point: `/api`, `/api/v1`) in front of it."""
    if not shorter or len(longer) <= len(shorter) or longer[-len(shorter):] != shorter:
        return False
    return all(segment != "{}" for segment in longer[:-len(shorter)])


def _moved_to(key: str, served: dict[str, tuple[str, str]]) -> str:
    """The key of a route `served` that is `key` under a mount prefix added or taken away; "" when none."""
    method, segments = _segments(key)
    for other in served:
        other_method, other_segments = _segments(other)
        if other_method == method and (_a_mount_prefix(other_segments, segments)
                                       or _a_mount_prefix(segments, other_segments)):
            return other
    return ""


def routes_the_specification_moves(brief: str, specification: Any) -> list[MovedRoute]:
    """The routes `brief` names that a section of `specification` giving the product's routes serves at another path
    (a mount prefix added or taken away), each once, in the brief's order. Never raises: nothing read is nothing
    found."""
    try:
        from app.graph.specification_consistency import _ROUTE_AUTHORITY, _sections

        named = _routes(brief)
        if not named:
            return []
        sections = _sections(specification)
        moved: dict[str, MovedRoute] = {}
        for name in _ROUTE_AUTHORITY:
            served: dict[str, tuple[str, str]] = {}
            for line in sections.get(name, []):
                for key, route in _routes(line).items():
                    served.setdefault(key, route)
            for key, (method, path) in named.items():
                if key in moved or key in served:
                    continue
                other = _moved_to(key, served)
                if other:
                    moved[key] = MovedRoute(method, path, served[other][1], name)
        return [moved[key] for key in named if key in moved]
    except Exception:  # noqa: BLE001 - nothing found is the old behaviour
        return []


def finding_text(moved: list[MovedRoute]) -> tuple[str, str]:
    """(the finding's description, its remediation) for `moved`."""
    listed = "; ".join(f"the brief's `{m.method} {m.brief_path}` is `{m.method} {m.contract_path}` in `{m.section}`"
                       for m in moved[:MOST_LISTED])
    more = f" (and {len(moved) - MOST_LISTED} more)" if len(moved) > MOST_LISTED else ""
    description = (
        f"The specification serves {SAID}: {listed}{more}. The brief names these paths itself, so the product is called "
        "at them: built to this specification it answers 404 at every one, and every check written from the brief "
        "fails. This is a change to the brief's interface, not a matter of style, and it is major whatever severity "
        "another finding gives it."
    )
    paths = ", ".join(f"`{m.method} {m.brief_path}`" for m in moved[:MOST_LISTED])
    remediation = (
        f"Serve each route at the brief's own path - {paths} - in every section that gives it: the interface contract, "
        "the API contracts, the criteria, the test cases and the file plan's routing. The brief's path is the one to "
        "serve, whatever prefix a framework, a convention or another finding suggests; a finding or remark that keeps "
        "the contract's paths as they are is overruled by this one. A route the brief does not name may keep any path."
    )
    return description, remediation


__all__ = ["MOST_LISTED", "MovedRoute", "SAID", "finding_text", "routes_the_specification_moves"]
