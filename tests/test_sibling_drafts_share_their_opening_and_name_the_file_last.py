"""Two files of one run are drafted from requests that open the same way: what every file is given comes first, the
file's own sentence after it.

Measured on a self-hosted server: the draft request named its file at character 179 of about 17,000 tokens, before
the facts, the naming standard, the dependency notes, the pinned releases and the product's API that every file of the
run is given, so no sibling draft's opening was ever served from the prompt cache - 664 drafts computed 10.7M tokens
at 4.6% cached, though over half of each request's lines were in its sibling's.
"""
from __future__ import annotations

import os
from types import SimpleNamespace

import pytest

from app.agents.principal_architect import TechnicalSpecificationOutput
from app.agents.technical_lead import SpecialistTask
from app.graph.drafting import draft_request
from app.stacks import contract
from app.stacks.packs.rust_axum_api import PACK as RUST

ROUTES, STORE = "notes/src/routes.rs", "notes/src/store.rs"
STACK = SimpleNamespace(language="Rust", framework="axum")

#: Worked out on this example: the requests are 10,409 and 10,845 characters and open with the same 9,141 (0.88: the
#: facts, naming, dependency and API sections and the reference code); in the old order they shared
#: "Write the file `notes/src/", 26 characters (0.002).
LEAST_SHARED_OPENING = 0.8


@pytest.fixture(autouse=True)
def _shared_parts_on(monkeypatch):
    monkeypatch.setenv("SHARED_FACTS", "on")
    monkeypatch.setenv("NAMING_STANDARD", "on")


def _a_rust_service(tmp_path):
    contract.write(tmp_path, RUST, "notes", "Notes", package="notes")
    return tmp_path


def _specification() -> TechnicalSpecificationOutput:
    return TechnicalSpecificationOutput(
        file_plan=[f"{ROUTES}: the notes routes", f"{STORE}: the notes kept in a file"],
        api_and_event_contracts=["POST /notes -> 201 {id, title, body}", "GET /notes -> 200 [note]",
                                 "GET /notes/{id} -> 200 note | 404", "DELETE /notes/{id} -> 204 | 404"],
        data_contracts=["note: {id: integer, title: string 1-200, body: string}"],
        error_catalogue=["a missing title -> 400 {\"error\": \"title is required\"}",
                         "an unknown id -> 404 {\"error\": \"note not found\"}"],
        function_contracts=["routes.rs: app(state) -> Router with the four routes",
                            "store.rs: load(path) -> Vec<Note>; save(path, notes)"],
    )


def _order(description: str, *files: str) -> SpecialistTask:
    return SpecialistTask(specialist_role="backend", task_description=description,
                          acceptance_criteria=["the notes routes answer as the specification says"], files=list(files))


def _shared_opening(one: str, other: str) -> float:
    return len(os.path.commonprefix([one, other])) / min(len(one), len(other))


def test_two_files_of_different_work_orders_share_most_of_their_opening(tmp_path):
    root, specification = _a_rust_service(tmp_path), _specification()

    routes = draft_request(root, ROUTES, _order("Add the notes endpoints.", ROUTES), specification, STACK)
    store = draft_request(root, STORE, _order("Keep the notes in a file.", STORE), specification, STACK)

    assert _shared_opening(routes, store) >= LEAST_SHARED_OPENING


def test_the_file_is_named_after_what_every_file_is_given_and_its_reply_is_asked_last(tmp_path):
    request = draft_request(_a_rust_service(tmp_path), ROUTES, _order("Add the notes endpoints.", ROUTES),
                            _specification(), STACK)

    named = request.index("Write the file `notes/src/routes.rs`")
    for shared in ("--- The facts this work is built and judged under ---", "--- Naming ---",
                   "--- The product's API, as the specification decides it ---",
                   "--- Reference code for this stack", "--- The work order it belongs to ---"):
        assert request.index(shared) < named, shared
    assert named < request.index("--- The specification for your files: build exactly to it ---")
    assert request.rstrip().endswith("write the plainest code that meets the work order.")
