"""The suite's own server script is not a test (LF.2479), and a finding that outlived one repair reopens nothing again.

Measured on one run: the check that no test reads the port, which only the server is given, read the script the runner's
configuration starts. A locked suite went back to its writers twice for it, an hour, before anyone saw the product's
real failures.
"""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.acceptance import junit, suite
from app.graph import acceptance_nodes

SERVER = "import { createServer } from 'node:http';\nexport const ROOT = '/';\ncreateServer().listen(Number(process.env.PORT) || 4173);\n"
CONFIG = "export default { testDir: 'e2e', webServer: { command: 'node e2e/serve.mjs', url: 'http://localhost:4173' } };\n"
SPEC = "import { test, expect } from '@playwright/test';\n%s\ntest('[AC-1] it lists', async ({ page }) => {\n  await page.goto('/');\n  %s\n});\n"


@pytest.fixture(autouse=True)
def _no_dry_run(monkeypatch):
    monkeypatch.setenv("SPEC_DRY_RUN", "off")


def _workspace(root: Path, spec: str, **files: str) -> Path:
    for name, text in {
        ".harness/stack-pack.json": json.dumps({"pack": "browser-javascript", "project": "app", "acceptance_dir": "e2e"}),
        "app/playwright.config.js": CONFIG, "app/e2e/serve.mjs": SERVER, "app/e2e/list.spec.js": spec, **files,
    }.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return root


@pytest.mark.parametrize("imported", ["", "import { ROOT } from './serve.mjs';"], ids=["not imported", "imported too"])
def test_the_server_script_may_read_the_port_it_is_given(tmp_path, imported):
    root = _workspace(tmp_path, SPEC % (imported, ""))

    assert suite.reads_of_what_the_test_does_not_have(root) == []


def test_a_test_that_reads_the_port_is_still_named(tmp_path):
    root = _workspace(tmp_path, SPEC % ("", "expect(page.url()).toContain(process.env.PORT);"))

    found = suite.reads_of_what_the_test_does_not_have(root)

    assert len(found) == 1 and found[0].startswith("`app/e2e/list.spec.js` line(s) 5")


def test_a_helper_a_test_imports_that_reads_the_port_is_still_named(tmp_path):
    root = _workspace(tmp_path, SPEC % ("import { at } from './where.js';", "await page.goto(at());"),
                      **{"app/e2e/where.js": "export const at = () => `http://localhost:${process.env.PORT}/`;\n"})

    found = suite.reads_of_what_the_test_does_not_have(root)

    assert len(found) == 1 and "`app/e2e/where.js`" in found[0]


def _state(root: Path) -> dict:
    return {"repository": SimpleNamespace(root_path=str(root)), "decisions": []}


def _measured(name: str):
    return suite.AcceptanceResult(ran=True, exit_code=1, command="", report=junit.Report(
        tests=[junit.TestResult(name=name, outcome="failed", message="m")]))


def test_a_finding_that_stands_after_its_repair_does_not_reopen_the_suite_again(tmp_path):
    """The repair moved the line and left the finding: the test that still fails is for a dispute, not a second repair."""
    reading = "expect(page.url()).toContain(process.env.PORT);"
    root = _workspace(tmp_path, SPEC % ("", reading))
    suite.lock(root)
    result = _measured("[AC-1] it lists")
    first = suite.findings_that_reopen(root, result, suite.tests_that_cannot_pass(root, result))
    acceptance_nodes.reopen_the_suite_for(_state(root), first)
    _workspace(root, SPEC % ("// repaired\n", reading))
    suite.lock(root)

    again = suite.findings_that_reopen(root, result, suite.tests_that_cannot_pass(root, result))

    assert [f for f in first if "process.env.PORT" in f]
    assert not [f for f in again if "process.env.PORT" in f]
    assert [note for note in suite.notes_kept(root) if "process.env.PORT" in note]


def test_the_same_fault_in_another_file_still_reopens(tmp_path):
    reading = "expect(page.url()).toContain(process.env.PORT);"
    root = _workspace(tmp_path, SPEC % ("", reading))
    suite.lock(root)
    result = _measured("[AC-1] it lists")
    acceptance_nodes.reopen_the_suite_for(_state(root), suite.reads_of_what_the_test_does_not_have(root))
    _workspace(root, SPEC % ("", ""), **{"app/e2e/other.spec.js": SPEC % ("", reading)})
    suite.lock(root)

    again = suite.findings_that_reopen(root, result, suite.tests_that_cannot_pass(root, result))

    assert [f for f in again if "other.spec.js" in f]
