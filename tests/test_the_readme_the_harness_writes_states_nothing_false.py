"""What the harness writes into a README at release is true of the product it ships (LF.2104).

Measured on the five products of one review: the Configuration table listed `TOML`, `CFG` and `URL`, read from a
specification's sentences about what the product does not read; "Using it" ran the tool on files only its tests make,
and a library's examples ran on into the sentence after the call; and for a criterion deferred because its locked test
was judged faulty, the README told the customer not to rely on a feature that works.
"""
from __future__ import annotations

import json
import re
from unittest import mock

from app.acceptance import suite
from app.stacks import release_docs

BANNED = ("task", "tasks", "to-do", "todo", "button", "click", "checkbox")

SPECIFICATION = """# Spec

## Configuration
- variable: `PORT`; type: int; default: 8000; description: the port it listens on
- The product reads no configuration file. There is no TOML or YAML setting file, and no environment variable for it.
- No other environment variables, command-line flags or service addresses (database URL, cache URL) are read.

## Interface Contract
- AC-1 command python -m tool export.csv -> exit 0
- AC-2 command python -m tool samples/shipped.csv -> exit 0
- AC-3 command python -m tool --help -> exit 0
- AC-5 command python -m tool missing.csv -> exit 1
- AC-4 call `tool.parse("a,b")` -> `["a", "b"]`; call `tool.parse("")` -> `[]`
"""


def _a_workspace(tmp_path):
    (tmp_path / ".project-directory").write_text("app")
    app = tmp_path / "app"
    (app / "samples").mkdir(parents=True)
    (app / "samples" / "shipped.csv").write_text("a,b\n1,2\n")
    (app / "server.js").write_text(
        "const port = Number(process.env.PORT || 8000);\nconst target = new URL(request.url);\n")
    (app / "README.md").write_text("# App\n\nRun `npm start`.\n")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "technical_specification.md").write_text(SPECIFICATION)
    return app / "README.md"


def _completed(tmp_path) -> str:
    readme = _a_workspace(tmp_path)
    with mock.patch.object(release_docs, "enabled", return_value=True), \
         mock.patch.object(release_docs, "_ways_to_run", return_value=["npm start"]):
        release_docs.complete_the_handoff(tmp_path)
    return readme.read_text()


def test_the_configuration_names_only_what_the_product_reads(tmp_path):
    text = _completed(tmp_path)
    table = text.split("## Configuration", 1)[1].split("\n## ", 1)[0]
    assert "| `PORT` | 8000 |" in table
    assert "`TOML`" not in table and "`URL`" not in table


def test_using_it_runs_a_command_said_to_succeed_only_on_files_the_product_ships_and_shows_calls_as_code(tmp_path):
    text = _completed(tmp_path)
    using = text.split("## Using it", 1)[1].split("\n## ", 1)[0]
    assert "python -m tool samples/shipped.csv" in using and "python -m tool --help" in using
    assert "export.csv" not in using
    assert "python -m tool missing.csv  # -> exit 1" in using, "a run said to fail on a missing file is true as written"
    assert "`" not in using.replace("```", ""), "no example runs on into the sentence after it"


def _locked(root, criteria, results):
    (root / suite.STATE_FILE).parent.mkdir(parents=True, exist_ok=True)
    (root / suite.STATE_FILE).write_text(json.dumps(
        {"criteria": [{"id": cid, "text": text, "source": "brief"} for cid, text in criteria]}))
    (root / suite.RESULT_FILE).write_text(json.dumps({"ran": True, "criteria": {
        cid: {"id": cid, "tests": [{"name": name, "outcome": outcome} for name, outcome in tests]}
        for cid, tests in results.items()}}))


def test_a_criterion_whose_locked_test_is_faulty_is_named_built_not_cut(tmp_path):
    (tmp_path / "README.md").write_text("# Notes\n\nA notes service.\n")
    _locked(tmp_path, [("AC-4", "Each word of a text starts with a capital."), ("AC-7", "Notes can be exported.")],
            {"AC-4": [("test_ac4_examples", "passed"), ("test_ac4_tabs", "failed"), ("test_ac4_empty", "passed")],
             "AC-7": [("test_ac7_export", "failed")]})
    faulty = ("its locked test cannot pass whatever is built, and the dispute judged it wrong: `test_ac4_tabs` "
              "expects a newline to come back as a tab")

    release_docs.name_the_scope_cuts(tmp_path, {"AC-4": faulty, "AC-7": "could not be made to pass"})

    text = (tmp_path / "README.md").read_text()
    cuts = text.split("## Scope cuts", 1)[1].split("\n## ", 1)[0]
    faults = text.split("## Faulty tests", 1)[1].split("\n## ", 1)[0]
    assert "AC-7" in cuts and "do not rely" in cuts and "AC-4" not in cuts
    assert "**AC-4** (Each word of a text starts with a capital.): built" in faults
    assert "`test_ac4_tabs`" in faults and "other 2 locked test(s) pass" in faults
    assert "newline to come back as a tab" in faults and "do not rely" not in faults
    for word in BANNED:
        assert not re.search(rf"\b{re.escape(word)}\b", cuts + faults, re.IGNORECASE), word


def test_the_faulty_tests_section_is_rewritten_not_added_again_and_goes_when_nothing_is_deferred(tmp_path):
    (tmp_path / "README.md").write_text("# Notes\n\nA notes service.\n")
    _locked(tmp_path, [("AC-4", "Each word of a text starts with a capital.")], {"AC-4": [("test_ac4_tabs", "failed")]})
    faulty = {"AC-4": "its locked test cannot pass whatever is built, and it may not be repaired again in this run"}

    release_docs.name_the_scope_cuts(tmp_path, faulty)
    release_docs.name_the_scope_cuts(tmp_path, faulty)
    assert (tmp_path / "README.md").read_text().count("## Faulty tests") == 1

    release_docs.name_the_scope_cuts(tmp_path, {})
    assert (tmp_path / "README.md").read_text() == "# Notes\n\nA notes service.\n"
