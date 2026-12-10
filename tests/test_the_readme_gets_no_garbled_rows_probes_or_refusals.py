"""What the release writes into a README is whole: no cut or garbled cell, no probe as a route, no refusal as an example.

Measured on the fifteen releases of one frozen version: configuration cells began with ", " or ". " ("| `PORT` | . Must
be set to a positive integer port number | , required, no |"), were cut mid-word ("uvicorn exi") or spoke of the run's
own machinery ("per the harness script"); one README got a second Configuration section; the route table listed
method, path and status alone, a route once per status and the probes' own paths (`/notes/999999`, `/unknown`); and the
"Using it" block of two command-line tools listed only refusals.
"""
from __future__ import annotations

import json
import os
import re
from unittest import mock

import pytest

from app.acceptance import interface_contract, suite
from app.stacks import release_docs

ON = {"RELEASE_DOCS_REQUIRED": "on"}
_SUITE = "python3 -m pytest acceptance --junitxml=report.xml"
_SPEC = """# Technical specification

## Configuration
- PORT — environment variable, required, no default. Must be set to a positive integer port number. The service binds 127.0.0.1 at this port. If unset or not a positive integer, src/index.js exits with code 1 and a FATAL message on stderr. Read only in src/index.js.
- DATA_DIR — environment variable, required, no default. The path on disk to the directory that holds notes.json. The directory is created recursively at startup if it does not exist (fs.mkdirSync with recursive:true). If unset, src/index.js exits with code 1 and a FATAL message on stderr naming the variable. Read only in src/index.js.
- HOST — environment variable. Default: 127.0.0.1 when unset, per the harness script. Read by the harness's start.sh only.
- variable: SECRET_KEY; type: Environment Variable; default: none - the application raises a RuntimeError and uvicorn exits before serving any request, so the service never starts without it; description: The key the service signs its tokens with, read once at start.
"""
_CELL = re.compile(r"^\|(.*)\|\s*$", re.M)


def _project(tmp_path, readme: str = ""):
    (tmp_path / ".project-directory").write_text("app")
    (tmp_path / "app" / "acceptance").mkdir(parents=True)
    (tmp_path / "app" / "src").mkdir()
    (tmp_path / "app" / "src" / "index.js").write_text(
        "const port = process.env.PORT;\nconst dir = process.env.DATA_DIR;\nconst host = process.env.HOST;\n"
        "const key = process.env.SECRET_KEY;\n")
    (tmp_path / "app" / "acceptance" / "run.json").write_text(json.dumps({"command": _SUITE.split(), "report": "r.xml"}))
    if readme:
        (tmp_path / "app" / "README.md").write_text(readme)
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "technical_specification.md").write_text(_SPEC)
    return tmp_path


def _readme(root) -> str:
    with mock.patch.dict(os.environ, ON):
        release_docs.complete_the_handoff(root)
    return (root / "app" / "README.md").read_text()


def _cells(text: str) -> list[str]:
    return [cell.strip() for row in _CELL.findall(text) for cell in row.split("|")]


def test_no_configuration_cell_is_cut_garbled_or_about_the_run_s_own_machinery(tmp_path):
    text = _readme(_project(tmp_path))

    cells = _cells(text)
    assert cells, "the table is written"
    assert not [cell for cell in cells if cell.startswith((",", ".", ";"))]
    assert "harness" not in text.lower()
    assert "uvicorn exi |" not in text and "exi |" not in text
    assert all(cell.count("`") % 2 == 0 and cell.count("(") == cell.count(")") for cell in cells)


def test_a_readme_with_its_own_configuration_section_gets_no_second(tmp_path):
    text = _readme(_project(tmp_path, "# Notes\n\nA notes service.\n\n## Configuration\n\nSet `PORT`.\n"))

    assert text.count("Configuration") == 1


def test_the_route_table_lists_each_route_once_with_what_it_does_and_no_probe(tmp_path):
    root = _project(tmp_path)
    suite.save_criteria(root, [suite.Criterion(id="AC-1", text="GET /notes answers 200 with every note.", source="brief"),
                               suite.Criterion(id="AC-2", text="GET /notes/:id answers 200 with the note.", source="brief"),
                               suite.Criterion(id="AC-3", text="An unknown note answers 404.", source="brief")])
    interface_contract.record_at_lock(root, ["AC-1 GET /notes -> 200", "AC-2 GET /notes/:id -> 200",
                                             "AC-3 GET /notes/999999 -> 404", "AC-3 GET /unknown -> 404",
                                             "AC-2 GET /notes/:id -> 200 or 404"])

    text = _readme(root)

    table = text.split("## What it serves", 1)[1]
    assert "| GET | `/notes` | GET /notes answers 200 with every note |" in table
    assert table.count("`/notes/:id`") == 1
    assert "999999" not in table and "/unknown" not in table


def test_using_it_shows_no_refusal(tmp_path):
    (tmp_path / ".project-directory").write_text("cli")
    (tmp_path / "cli" / "acceptance").mkdir(parents=True)
    (tmp_path / "cli" / "acceptance" / "run.json").write_text(json.dumps({"command": _SUITE.split(), "report": "r.xml"}))
    interface_contract.record_at_lock(tmp_path, ["AC-1 command python -m csvsum shop.csv -> exit 0",
                                                 "AC-6 command python -m csvsum missing.csv -> exit 1",
                                                 "AC-7 command python -m csvsum a_directory -> exit 1"])

    with mock.patch.dict(os.environ, ON):
        release_docs.complete_the_handoff(tmp_path)
    text = (tmp_path / "cli" / "README.md").read_text()

    assert "missing.csv" not in text and "a_directory" not in text


@pytest.mark.parametrize("gives", ["exit 2", "raises ValueError"])
def test_a_specified_refusal_is_no_example_either(tmp_path, gives):
    (tmp_path / ".project-directory").write_text("lib")
    (tmp_path / "lib" / "acceptance").mkdir(parents=True)
    (tmp_path / "lib" / "acceptance" / "run.json").write_text(json.dumps({"command": _SUITE.split(), "report": "r.xml"}))
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "technical_specification.md").write_text(
        f"## Interface Contract\n- AC-1 textkit.slugify('A b') -> 'a-b'\n- AC-2 textkit.truncate('x', -1) -> {gives}\n")

    with mock.patch.dict(os.environ, ON):
        release_docs.complete_the_handoff(tmp_path)
    text = (tmp_path / "lib" / "README.md").read_text()

    assert "slugify" in text and "truncate" not in text
