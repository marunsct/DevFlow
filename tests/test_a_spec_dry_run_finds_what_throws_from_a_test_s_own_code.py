"""Behind `SPEC_DRY_RUN`, a spec run with stand-ins reports what throws from its own code, and nothing on suites that passed (plan item 18)."""
from __future__ import annotations

import os
import re
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.acceptance import spec_dry_run, suite
from app.stacks import contract, pack_named

CORPUS = Path(__file__).parent / "fixtures" / "locked_suites"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")

@pytest.fixture(autouse=True)
def _run_here(monkeypatch):
    """In-container mode: these run the product's code in this process, as that mode does (container mode: E1a)."""
    monkeypatch.setenv("SANDBOX_EXECUTION_MODE", "in-container")


HEAD = "import { test, expect } from '@playwright/test';\n"


def _errors(tmp_path: Path, body: str, name: str = "a.spec.js") -> list[str]:
    (tmp_path / name).write_text(HEAD + body)
    return [f["error"] for f in spec_dry_run.run(tmp_path, limit_seconds=20)["findings"]]


@pytest.mark.parametrize("body, expected", [
    ("test('x', async ({ request }) => { await request.get('/a'); expect(notDefined).toBe(1); });", "notDefined is not defined"),
    ("test('x', async ({ request }) => { const r = await request.get('/a'); await expect(r).toHaveStatusCode(200); });", "toHaveStatusCode is not a function"),
    ("test('x', async () => { const r = await fetch('/a'); expect(r.status()).toBe(200); });", "r.status is not a function"),
    ("test('x', async ({ request }) => { const r = await request.get('/a'); expect(r.statusCode).toBe(200); expect(r.status).toBe(200); });", "compares the response's method"),
    ("test('x', async ({ request }) => { const r = request.get('/a'); await r.json(); });", "r.json is not a function"),
    # A value read from a member no response has is not there on any product.
    ("test('x', async ({ request }) => { const r = await request.get('/a'); expect(r.data.id).toBe(1); });", "Cannot read properties of undefined"),
    # Nor is one the test looked up in its own data, before the product said anything.
    ("const KEPT = { a: 1 }; test('x', async ({ request }) => { await request.get(KEPT.paths.list); });", "Cannot read properties of undefined"),
    ("test.describe('g', () => { test.beforeEach(async () => { missing(); }); test('x', async () => {}); });", "missing is not defined"),
])
def test_a_fault_of_the_test_s_own_code_is_found(tmp_path, body, expected):
    assert any(expected in error for error in _errors(tmp_path, body)), _errors(tmp_path, body)


@pytest.mark.parametrize("body", [
    # What a product would decide: every assertion passes here.
    "test('x', async ({ request }) => { const r = await request.post('/a', { data: {} }); expect(r.status()).toBe(201); const b = await r.json(); expect(b.id).toBe(1); for (const n of b.items) expect(n.t).toBe('x'); });",
    # A thrown error may come from the stand-in's answers.
    "test('x', async () => { const r = await fetch('/a'); if (r.status !== 201) throw new Error('no'); });",
    "test('x', async () => { const r = await fetch('/a'); JSON.parse(await r.text()); });",
    # A callback for the browser does not run here.
    "test('x', async ({ page }) => { await page.goto('/'); await page.evaluate(() => document.title); await expect(page.getByRole('heading')).toBeVisible(); });",
    # A fixture of its own, `import` beside `require`, the product's files absent from the copy.
    "const base = test.extend({ svc: async ({ request }, use) => { await use({ request }); } });\nbase('x', async ({ svc }) => { await svc.request.get('/a'); });",
    "const fs = require('node:fs'); const { make } = require('../src/product.js'); test('x', async () => { make(); fs.existsSync('x'); });",
])
def test_nothing_a_product_would_decide_is_a_finding(tmp_path, body):
    assert _errors(tmp_path, body) == []


@pytest.mark.parametrize("body", [
    # The one of two answers that was refused, where the stand-in refuses none.
    "test('x', async ({ request }) => { const both = await Promise.all([request.post('/a'), request.post('/a')]); const refused = both.find((r) => r.status() === 409); expect(refused).toBeTruthy(); expect((await refused.json()).code).toBe('conflict'); });",
    # A record by its place among those a filter kept, and by its name in a table made of them.
    "test('x', async ({ request }) => { const r = await request.get('/a'); const rows = [...await r.json()]; expect(rows.filter((row) => row.t === 'mine')[0].id).toBe(1); });",
    "test('x', async ({ request }) => { const r = await request.get('/a'); const by = Object.fromEntries([...await r.json()].map((row) => [row.team, row])); expect(by['Lions'].points).toBe(3); });",
    # A body the suite's own reader could not parse.
    "const read = async (r) => { try { return JSON.parse(await r.text()); } catch { return undefined; } }; test('x', async ({ request }) => { const list = await read(await request.get('/a')); expect(Array.isArray(list)).toBeTruthy(); for (const one of list) expect(one.id).toBe(1); });",
    # What a started program printed, by its line.
    "const { spawnSync } = require('node:child_process'); test('x', async () => { const out = spawnSync('tool', ['a']); expect(out.stdout.split('\\n')[1].trim()).toBe('3'); });",
    # An answer a hook kept for the tests, and a response read for a member some runners' have.
    "let rows; test.beforeAll(async ({ request }) => { rows = [...await (await request.get('/a')).json()]; }); test('x', async () => { expect(rows.find((row) => row.t === 'mine').id).toBe(1); });",
    "const code = (r) => r.statusCode ?? r.status(); test('x', async ({ request }) => { const both = [await request.post('/a')]; expect(both.find((r) => code(r) === 409).ok()).toBe(false); });",
    # A started process's output is a stream.
    "const { spawn } = require('node:child_process'); test('x', async () => { const child = spawn('tool'); child.stdout.resume(); child.stderr.pipe(process.stderr); child.kill(); for await (const part of child.stdout) expect(part).toBeTruthy(); });",
])
def test_a_value_the_product_would_have_given_is_not_the_test_s_own_fault(tmp_path, body):
    """Measured on one run: a test of two orders at once looks for the one refused; the stand-in refuses none, the test
    stopped, and the suite was sent back twice as failing "the same way on every product", 93 minutes."""
    assert _errors(tmp_path, body) == []


def test_no_signal_leaves_the_dry_run_and_no_process_starts(tmp_path):
    """A stored suite stops its service with `process.kill(-child.pid, ...)`: a stand-in pid of 1 made that kill(-1).

    Proved by the two session outages it caused, not by running it on the old code: run there, this test would signal
    every process of the user. Each assertion below throws a finding unless the call stayed inside the dry run.
    """
    body = """
    const { spawn, execSync } = require('node:child_process');
    test('x', async () => {
      const child = spawn('definitely-not-a-program', [], { detached: true });
      if (child.pid === 1 || child.pid < 4194304) notAPidTheKernelCouldGive();
      if (process.kill(-child.pid, 'SIGTERM') !== true) notIntercepted();
      if (execSync('definitely-not-a-program') !== '') notIntercepted();
    });
    """
    assert _errors(tmp_path, body) == []


def test_a_file_that_does_not_import_the_runner_is_not_run(tmp_path):
    (tmp_path / "helper.js").write_text("notDefined();")
    assert spec_dry_run.run(tmp_path) == {}


@pytest.mark.skipif(not os.environ.get("REPLAY_STORED_SUITES"), reason="asked for by name: it runs model-written code on this machine")
def test_the_stored_suites_that_passed_their_hidden_tests_give_no_finding():
    """Replay: 438 tests of 29 suites run, no finding. A finding here would be a false "cannot pass".

    Not part of the full suite: the code runs with stand-ins and limits but a real file system, on the host. Run it in
    a sandbox, with `REPLAY_STORED_SUITES=1`, before `SPEC_DRY_RUN` is turned on.
    """
    tests = 0
    for kept in sorted(p for p in CORPUS.iterdir() if p.is_dir()):
        result = spec_dry_run.run(kept / "acceptance", limit_seconds=20)
        assert result.get("findings", []) == [], kept.name
        tests += result.get("tests", 0)
    assert tests >= 400


def _workspace(tmp_path: Path, body: str) -> Path:
    contract.write(tmp_path, pack_named("node-hono-native-api"), "notes", "Notes")
    where = tmp_path / "notes" / "acceptance"
    where.mkdir(parents=True, exist_ok=True)
    (where / "a.spec.js").write_text(HEAD + body)
    return tmp_path


BROKEN = "test('[AC-1] x', async () => { expect(notDefined).toBe(1); });"


def _dry_run_findings_that_cannot_pass(root: Path) -> list[str]:
    nothing_ran = SimpleNamespace(ran=True, report=SimpleNamespace(tests=[]))
    return [item for item in suite.tests_that_cannot_pass(root, nothing_ran) if "the dry run of the suite" in item]


def test_the_finding_reaches_the_cannot_pass_list_when_on(tmp_path, monkeypatch):
    monkeypatch.setenv("SPEC_DRY_RUN", "on")

    found = _dry_run_findings_that_cannot_pass(_workspace(tmp_path, BROKEN))

    assert len(found) == 1 and "notes/acceptance/a.spec.js" in found[0]
    assert not re.search(r"\b(task|tasks|to-do|todo|button|click|checkbox)\b", found[0], re.I)


@pytest.mark.parametrize("switches, found", [
    ({"SPEC_DRY_RUN": "off"}, 0),
    ({"SPEC_DRY_RUN": "on", "SPEC_DRY_RUN_NODE_HONO_NATIVE_API": "off"}, 0),
    ({"SPEC_DRY_RUN": "off", "SPEC_DRY_RUN_NODE_HONO_NATIVE_API": "on"}, 1),
], ids=["off", "on, the pack set apart", "off, the pack set apart on"])
def test_the_switch_and_a_pack_set_apart_from_it_decide(tmp_path, monkeypatch, switches, found):
    root = _workspace(tmp_path, BROKEN)
    monkeypatch.delenv("SPEC_DRY_RUN_NODE_HONO_NATIVE_API", raising=False)
    for name, value in switches.items():
        monkeypatch.setenv(name, value)

    assert len(spec_dry_run.findings(root)) == found


SHADOWED = ("import path from 'node:path';\n"
            "test('[AC-1] x', async () => { const { fileURLToPath } = await import('node:url'); "
            "const __filename = fileURLToPath(import.meta.url); expect(path.dirname(__filename)).toBeTruthy(); });")


def test_a_spec_that_declares_the_runner_s_own_file_name_is_told_why_it_fails(tmp_path, monkeypatch):
    """Measured on a C# run: three rounds of "correct that line" moved the declaration and kept the cause."""
    monkeypatch.setenv("SPEC_DRY_RUN", "on")
    text = spec_dry_run.findings(_workspace(tmp_path, SHADOWED))[0]
    assert "before initialization" in text
    assert "The cause:" in text and "Do not declare `__filename` or `__dirname`" in text
    assert not re.search(r"\b(task|tasks|to-do|todo|button|click|checkbox)\b", text, re.I)


def test_an_error_with_no_known_cause_keeps_the_plain_finding(tmp_path, monkeypatch):
    monkeypatch.setenv("SPEC_DRY_RUN", "on")
    assert "The cause:" not in spec_dry_run.findings(_workspace(tmp_path, BROKEN))[0]
