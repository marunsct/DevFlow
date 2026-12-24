"""A route the brief names that the specification serves at another path is sent back at the design review as a major
finding (plan item 30).

Measured on two runs of one service brief: the brief named `POST /auth/register`, `POST /products`, `POST /orders` and
more; both specifications mounted every router under `/api`, the reviewer rated the difference minor and advised that
the contract's paths stay, and the product answered 404 at nearly every path the brief names. Nothing compared the
interface contract's paths with the brief's.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

from app.graph import workflow
from app.graph.routes_the_brief_names import routes_the_specification_moves
from workflow_nodes import a_design_finding, a_specification, an_architecture_review

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

BRIEF = """A service that keeps things.

- `POST /things` with `{"name"}` answers 201 with the thing.
- `GET /things/{id}` answers 200 with it, or 404.
- `POST /things/{id}/archive` answers 200. GET /health answers 200, and `GET /` serves the page.
"""

MOUNTED_UNDER_API = {
    "interface_contract": [
        "AC-1 POST /api/things -> 201",
        "AC-2 GET /api/things/{thing_id} -> 200 or 404",
        "AC-3 POST /api/things/{thing_id}/archive -> 200",
        "AC-4 GET /health -> 200",
    ],
    "api_and_event_contracts": ["POST /api/things answers 201 with the thing."],
}


def test_routes_the_brief_names_mounted_under_a_prefix_are_reported_with_both_paths():
    moved = routes_the_specification_moves(BRIEF, MOUNTED_UNDER_API)

    assert [(m.method, m.brief_path, m.contract_path) for m in moved] == [
        ("POST", "/things", "/api/things"),
        ("GET", "/things/{id}", "/api/things/{thing_id}"),
        ("POST", "/things/{id}/archive", "/api/things/{thing_id}/archive"),
    ]


def test_routes_served_at_the_brief_s_paths_with_renamed_parameters_are_not_moved():
    served = {"interface_contract": ["AC-1 POST /things -> 201", "AC-2 GET /things/:thing_id -> 200 or 404",
                                     "AC-3 POST /things/<int:pk>/archive -> 200", "AC-4 GET /api/health -> 200",
                                     "AC-5 GET /health -> 200"]}

    assert routes_the_specification_moves(BRIEF, served) == []


def test_a_brief_that_names_no_route_finds_nothing():
    brief = "A service that keeps things: people add a thing by name, read it back and archive it."

    assert routes_the_specification_moves(brief, MOUNTED_UNDER_API) == []


def _state(**more):
    return {"technical_specification": a_specification(**MOUNTED_UNDER_API), "document": SimpleNamespace(text=BRIEF),
            **more}


def test_the_design_review_sends_a_moved_route_back_as_major_over_a_minor_finding(tmp_path):
    minor = a_design_finding("minor", description="The contract mounts the routes under /api; they may stay as they are.")
    update, _ = an_architecture_review(
        tmp_path, workflow.ArchitectureReviewOutput(status="approved", findings=[minor]), state=_state(),
        patches={"app.graph.workflow._a_route_the_specification_moves": workflow._a_route_the_specification_moves})

    finding = update["architecture_review"].findings[-1]
    text = finding.description + finding.required_remediation
    assert update["stage"] == "principal_architect" and update["specification_routes_checked"] is True
    assert finding.severity == "major"
    assert "`POST /things`" in text and "`POST /api/things`" in text and "`GET /things/{id}`" in text
    assert "brief's path is the one to serve" in finding.required_remediation
    assert not BANNED.search(text + finding.evidence)
