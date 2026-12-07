"""A failure a stack pack knows reaches the fixer with its cause, read from the defect's own words.

Measured, one case each:
- Flask: "Working outside of application context" failed the product and its unit tests 92 times over three rounds;
  each fix rewrote the entry file or the tests and none was told the context rule.
- Go: `server_test.go` said `package server` and `store.go` `package store` beside `main.go`'s `package main`; the
  product did not start and the first fix left the package lines as they were.
- Go: `go.mod` said `module notes-api` and the files imported `notes_api/store` ("is not in std"); three test rounds
  and two rewrites left the import as it was. Every Go pack carries the cause.
- A full-stack pack (a page and a Python service) carried no Python known error, so every fix was reverted for three
  rounds on `(sqlite3.OperationalError) index ix_... already exists`.
"""
from __future__ import annotations

import re

import pytest

from app.agents.specialists import ReportedDefect
from app.stacks import contract, pack_named
from app.stacks.known_errors import KNOWN_CAUSE, with_known_causes
from app.stacks.packs import _python

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
GO_IMPORT = "main.go:14:2: package notes_api/store is not in std (/usr/local/go/src/notes_api/store)"


def _fixed_by(root, pack: str, said: str) -> str:
    contract.write(root, pack_named(pack), "notes-api", "Notes")
    (defect,) = with_known_causes(root, [ReportedDefect(
        description="The product does not start for the acceptance suite.", severity="major",
        reproduction_steps="sh start.sh", expected_behavior="it starts", actual_behavior=said, affected_files=[],
        owner="backend")])
    return defect.actual_behavior


@pytest.mark.parametrize("pack, said, cause", [
    ("python-flask-api", "RuntimeError: Working outside of application context.\n This typically means that you "
                         "attempted to use functionality that needed the current application.", "app.app_context()"),
    ("go-http-api", "[WebServer] found packages main (main.go) and server (server.go) in /workspace/notes-api",
     "one package"),
    *[(go, GO_IMPORT, "`module` line of `go.mod`") for go in ("go-http-api", "go-gin-api", "go-cli", "go-library")],
    ("fullstack-react-fastapi", "[WebServer] sqlalchemy.exc.OperationalError: (sqlite3.OperationalError) index "
                                "ix_records_owner already exists [WebServer] [SQL: CREATE INDEX ix_records_owner ON "
                                "records (owner)]", "Declare each index once"),
], ids=["flask-context", "go-two-packages", "go-http-import", "go-gin-import", "go-cli-import", "go-library-import",
        "fullstack-index-twice"])
def test_the_known_failure_carries_its_cause(tmp_path, pack, said, cause):
    told = _fixed_by(tmp_path, pack, said)

    assert KNOWN_CAUSE in told and cause in told
    assert not BANNED.search(told.split(KNOWN_CAUSE, 1)[1])


def test_the_python_full_stack_pack_has_the_python_known_errors():
    assert set(_python.PYTHON_KNOWN_ERRORS) <= set(pack_named("fullstack-react-fastapi").known_errors)


def test_an_answer_that_says_a_record_already_exists_is_not_taken_for_a_doubled_index(tmp_path):
    told = _fixed_by(tmp_path, "fullstack-react-fastapi", "answered 409: a record with that name already exists")

    assert "Declare each index once" not in told
