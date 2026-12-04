"""A probe that never reached the product says so, and never blames the product's routes (LF.2071-2073).

Measured on one run: a fixer, offered "or drop the `"type"` line" by the module-type check, dropped it from a package
of ES modules. Node went on running the product, but Playwright then compiled the suite's `.js` configuration to
CommonJS, and the harness's probe configuration - which imported it - lost the suite's server and base address. Every
probe request failed with "Invalid URL" before it was sent; the edge probe said three `DELETE` routes "got no answer",
the brief check said a list "answered with nothing", the fixer found the routes right, the harness rewrote them twice and
re-planned the sprint twice, and the release refused a product that passed every hidden test.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.acceptance import brief_checks as bc
from app.acceptance import edge_probe as ep
from app.acceptance import interface_contract as ic
from app.analysis import integration_checks
from app.stacks import contract
from app.tools import page_view

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
LINES = ["AC-1 POST /notes -> 201", "AC-2 GET /notes -> 200", "AC-3 DELETE /notes/{noteId} -> 204, 404"]
BRIEF = """# Product Brief: Notes API

## Interface
- `POST /notes` with `{"title": ..., "body": ...}` creates a note and answers 201 with the note.
- `GET /notes` answers 200 with a JSON array of every note.
"""


def _a_closed_port() -> int:
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        return taken.getsockname()[1]


def _a_pytest_probed_project(tmp_path, monkeypatch, base_url: str):
    """A service on a pytest-probed pack whose probes reach the product at `base_url`, run here as the sandbox would."""
    project = tmp_path / "app"
    (project / "acceptance").mkdir(parents=True)
    (project / "acceptance" / "conftest.py").write_text(
        f"import pytest\n\n@pytest.fixture\ndef base_url():\n    return {base_url!r}\n")
    monkeypatch.setattr(contract, "the_pack", lambda root: (
        SimpleNamespace(kind="service", language="python", probe_runner="pytest"), {"project": "app"}))
    monkeypatch.setenv("EDGE_PROBE", "on")
    ic.record_at_lock(tmp_path, LINES)

    def run(argv, category, folder):
        env = {**os.environ, "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"}
        done = subprocess.run([sys.executable, *argv[1:], "-o", "addopts="], cwd=tmp_path / folder,
                              capture_output=True, text=True, env=env, timeout=300)
        return {"returncode": done.returncode, "stdout": done.stdout, "stderr": done.stderr}

    return run


def test_an_edge_probe_with_no_address_for_the_product_blames_no_route_and_records_why(tmp_path, monkeypatch):
    run = _a_pytest_probed_project(tmp_path, monkeypatch, base_url="")

    found = ep.edge_errors(tmp_path, runner=run)

    assert found == []
    kept = json.loads((tmp_path / ".harness" / "contract-probe.json").read_text())["edges"]
    assert kept["never_sent"] > 0 and "unknown url type" in kept["never_sent_because"]


def test_an_edge_request_nothing_was_listening_for_is_still_found_and_says_how_it_failed(tmp_path, monkeypatch):
    run = _a_pytest_probed_project(tmp_path, monkeypatch, base_url=f"http://127.0.0.1:{_a_closed_port()}")

    found = ep.edge_errors(tmp_path, runner=run)

    assert {case["what"] for case, _ in found} >= {"at id `not-a-number`", "at id `-1`"}
    text = ep.edge_description(found)
    assert "`DELETE /notes/{noteId}` at id `not-a-number` got no answer (the request failed: URLError:" in text
    assert "refused" in text
    assert not BANNED.search(text)


def test_brief_checks_with_no_address_for_the_product_find_nothing_and_record_why(tmp_path, monkeypatch):
    run = _a_pytest_probed_project(tmp_path, monkeypatch, base_url="")

    gaps = bc.what_the_brief_checks_find(tmp_path, BRIEF, runner=run)

    assert gaps == []
    kept = json.loads((tmp_path / ".harness" / "contract-probe.json").read_text())["brief_checks"]
    assert kept["never_sent"] > 0 and "unknown url type" in kept["never_sent_because"]


def test_a_brief_check_nothing_was_listening_for_still_blocks_and_says_how_it_failed(tmp_path, monkeypatch):
    run = _a_pytest_probed_project(tmp_path, monkeypatch, base_url=f"http://127.0.0.1:{_a_closed_port()}")

    gaps = bc.what_the_brief_checks_find(tmp_path, BRIEF, runner=run)

    listed = [gap for gap in gaps if "`GET /notes` with nothing" in gap]
    assert listed and "(the request failed: URLError:" in listed[0] and "refused" in listed[0]
    assert not any(BANNED.search(gap.replace(BRIEF, "")) for gap in gaps)


#: The suite's configuration as Playwright loads it: an ES module where the package declares one, and otherwise as
#: its loader compiles a `.js` file to CommonJS.
_SUITE = "{ testDir: './acceptance', use: { baseURL: 'http://127.0.0.1:4100' }, " \
         "webServer: { command: 'node src/index.js', url: 'http://127.0.0.1:4100/health' } }"
FORMS = {
    "an ES module": ('{"name": "app", "type": "module"}', f"export default {_SUITE};\n"),
    "compiled to CommonJS": ('{"name": "app"}', '"use strict";\n\nObject.defineProperty(exports, "__esModule", '
                             '{ value: true });\nexports.default = void 0;\n'
                             f"var _default = exports.default = {_SUITE};\n"),
}
READER = """import { pathToFileURL } from 'node:url';
const config = (await import(pathToFileURL(process.argv[2]).href)).default;
console.log(JSON.stringify({ baseURL: (config.use || {}).baseURL ?? null, server: (config.webServer || {}).url ?? null }));
"""


def _a_playwright_project(tmp_path, monkeypatch, form: str):
    """A project whose suite configuration is in `form`; the runner, standing in for the sandbox, records what each
    configuration the harness hands Playwright carries."""
    manifest, config = FORMS[form]
    project = tmp_path / "app"
    project.mkdir()
    (project / "package.json").write_text(manifest)
    (project / "playwright.config.js").write_text(config)
    (tmp_path / "read.mjs").write_text(READER)
    monkeypatch.setattr(contract, "the_pack", lambda root: (
        SimpleNamespace(kind="fullstack", language="javascript", probe_runner="playwright"), {"project": "app"}))
    seen: list[dict] = []

    def run(argv, category, folder):
        done = subprocess.run(["node", str(tmp_path / "read.mjs"), str(tmp_path / folder / argv[-1])],
                              capture_output=True, text=True, timeout=60)
        seen.append(json.loads(done.stdout) if done.returncode == 0 else {"error": done.stderr[-400:]})
        return {"returncode": done.returncode}

    return run, seen


@pytest.mark.skipif(shutil.which("node") is None, reason="no node to load the configurations")
@pytest.mark.parametrize("form", sorted(FORMS))
def test_the_probes_configuration_keeps_the_suite_s_server_and_address(tmp_path, monkeypatch, form):
    run, seen = _a_playwright_project(tmp_path, monkeypatch, form)
    monkeypatch.setenv("EDGE_PROBE", "on")
    ic.record_at_lock(tmp_path, LINES)

    ep.edge_errors(tmp_path, runner=run)

    assert seen == [{"baseURL": "http://127.0.0.1:4100", "server": "http://127.0.0.1:4100/health"}]


@pytest.mark.skipif(shutil.which("node") is None, reason="no node to load the configurations")
@pytest.mark.parametrize("form", sorted(FORMS))
def test_the_page_view_configuration_keeps_the_suite_s_server_and_address(tmp_path, monkeypatch, form):
    run, seen = _a_playwright_project(tmp_path, monkeypatch, form)

    page_view.look(tmp_path, "/", run=run)

    assert seen == [{"baseURL": "http://127.0.0.1:4100", "server": "http://127.0.0.1:4100/health"}]


def _a_package(tmp_path, datastore: str) -> Path:
    project = tmp_path / "app"
    (project / "src").mkdir(parents=True)
    (project / "package.json").write_text('{"name": "app", "type": "module"}')
    (project / "src" / "datastore.js").write_text(datastore)
    return tmp_path


def _the_module_type_finding(root: Path) -> str:
    found = [p for p in integration_checks.problems_that_break_the_product(root)
             if 'declares `"type": "module"`' in p]
    assert len(found) == 1, found
    return found[0]


def test_a_package_of_es_modules_is_never_offered_dropping_its_module_declaration(tmp_path):
    root = _a_package(tmp_path, "import { join } from 'node:path';\n\n"
                                "export function stat(dir) {\n  return require('node:fs').statSync(join(dir));\n}\n")

    text = _the_module_type_finding(root)

    assert "app/src/datastore.js" in text
    assert "drop the" not in text
    assert 'Keep the `"type"` line' in text
    assert not BANNED.search(text)


def test_a_package_of_commonjs_is_still_offered_dropping_its_module_declaration(tmp_path):
    root = _a_package(tmp_path, "const fs = require('node:fs');\n\nmodule.exports = { stat: fs.statSync };\n")

    assert 'drop the `"type"` line' in _the_module_type_finding(root)
