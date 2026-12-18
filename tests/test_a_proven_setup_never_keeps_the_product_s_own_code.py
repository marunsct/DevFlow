"""A proven setup keeps its runner configuration, never the product's own code (LF.2139).

Measured on a service no pack covers: its setup declared, beside its runner configuration, the product's entry and a
server stub answering only its health route as `kept_files`. Every builder and fixer of the sprint was then refused
the product's own entry as "test configuration the harness set up and keeps"; 17 acceptance tests answered 404 for an
hour and a half and the run was cancelled. A declaration that names the product's code as kept is read with that
code as the setup's starting code, and a contract or library entry written before the fix is read the same way.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.stacks import contract
from app.stacks.custom_setup import (
    DECLARATION_FILE, PROVEN_SETUP, _the_setup_s_own_code, pack_from, read_declaration, the_product_s_own_code,
)
from app.tools.repository import _the_harness_s_own_or_the_locked_suite

PACKAGE = json.dumps({
    "name": "notes-api", "type": "module",
    "scripts": {
        "start": "./start.sh",
        "test": "mkdir -p reports && node --test --test-reporter=junit "
                "--test-reporter-destination=reports/unit-junit.xml \"tests/**/*.test.js\"",
        "test:e2e": "mkdir -p reports && npx playwright test",
    },
    "devDependencies": {"@playwright/test": "1.64.0"},
}, indent=2) + "\n"
PLAYWRIGHT = ("import { defineConfig } from '@playwright/test';\n\nexport default defineConfig({\n  testDir: 'e2e',\n"
              "  reporter: [['list'], ['junit', { outputFile: 'reports/e2e-junit.xml' }]],\n  workers: 1,\n});\n")
START = "#!/bin/sh\nset -e\ncd \"$(dirname \"$0\")\"\nexec node src/index.js\n"
INDEX = ("import { startServer } from './server.js';\n\n"
         "const port = process.env.PORT;\nconst dataDir = process.env.DATA_DIR;\n"
         "if (!port || !dataDir) {\n  console.error('Missing environment variable');\n  process.exit(1);\n}\n"
         "await startServer({ port: Number(port), dataDir });\n")
SERVER = ("// Minimal HTTP module for the setup stage: only GET /health is wired here.\n"
          "import { createServer } from 'node:http';\n\nexport function startServer({ port }) {\n"
          "  const server = createServer((req, res) => {\n"
          "    if (req.method === 'GET' && req.url === '/health') {\n"
          "      res.writeHead(200, { 'Content-Type': 'application/json' });\n"
          "      res.end(JSON.stringify({ status: 'ok' }));\n      return;\n    }\n"
          "    res.writeHead(404, { 'Content-Type': 'application/json' });\n"
          "    res.end(JSON.stringify({ error: 'not found' }));\n  });\n"
          "  return new Promise((resolve) => server.listen(port, '127.0.0.1', () => resolve({ server })));\n}\n")
HELPERS = ("import { spawn } from 'node:child_process';\n\nexport function startService(port, dataDir) {\n"
           "  return spawn('./start.sh', { env: { ...process.env, PORT: String(port), DATA_DIR: dataDir } });\n}\n")
FILES = {
    "package.json": PACKAGE, "playwright.config.js": PLAYWRIGHT, "start.sh": START, "src/server.js": SERVER,
    "src/index.js": INDEX, "e2e/helpers.js": HELPERS,
    "tests/smoke.test.js": "import { startServer } from '../src/server.js';\nimport { test } from 'node:test';\n"
                           "test('starts', async () => { const { server } = await startServer({ port: 0 }); "
                           "server.close(); });\n",
    "e2e/smoke.spec.js": "import { test } from '@playwright/test';\nimport { startService } from './helpers.js';\n"
                         "test('health', async () => { startService(0, '/tmp').kill(); });\n",
}
#: The declaration as the setup measured wrote it.
DECLARATION = {
    "kind": "http_api", "install": [["npm", "install", "--no-audit", "--no-fund"]],
    "unit_test": ["npm", "test"], "unit_report": "reports/unit-junit.xml", "unit_dir": "tests",
    "unit_pattern": "*.test.js", "acceptance_test": ["npm", "run", "test:e2e"],
    "acceptance_report": "reports/e2e-junit.xml", "acceptance_dir": "e2e", "acceptance_pattern": "*.spec.js",
    "kept_files": ["package.json", "playwright.config.js", "start.sh", "src/server.js", "src/index.js",
                   "e2e/helpers.js"],
    "smoke_files": ["tests/smoke.test.js", "e2e/smoke.spec.js"],
}
RUNNER_FILES = ["package.json", "playwright.config.js", "start.sh", "e2e/helpers.js"]
#: The contract the measured run recorded, before the fix: the product's code among what is kept.
SETUP = {
    **{key: DECLARATION[key] for key in ("kind", "install", "unit_test", "acceptance_test", "unit_report",
                                          "acceptance_report", "unit_dir", "acceptance_dir", "unit_pattern",
                                          "acceptance_pattern")},
    "language": "javascript", "build": [], "layer": "", "proven_code": {},
    "kept": {name: FILES[name] for name in DECLARATION["kept_files"]},
    "kept_scripts": {name: json.loads(PACKAGE)["scripts"][name] for name in ("test", "test:e2e")},
}


def _project(root: Path) -> Path:
    project = root / "notes-api"
    for name, text in FILES.items():
        (project / name).parent.mkdir(parents=True, exist_ok=True)
        (project / name).write_text(text)
    return project


def _workspace_from_the_old_contract(tmp_path: Path) -> Path:
    _project(tmp_path)
    pack = pack_from({"pack": PROVEN_SETUP, "setup": SETUP})
    contract.write(tmp_path, pack, "notes-api", "Notes", extra={"setup": json.loads(json.dumps(SETUP))})
    return tmp_path


def test_a_contract_that_kept_the_product_s_entry_lets_the_builders_change_it(tmp_path):
    root = _workspace_from_the_old_contract(tmp_path)

    kept = contract.kept_paths(root)
    assert "notes-api/src/server.js" not in kept and "notes-api/src/index.js" not in kept
    assert contract.owned_by_the_harness(root, "notes-api/src/server.js") == ""
    assert _the_harness_s_own_or_the_locked_suite(root, root / "notes-api" / "src" / "server.js") is None
    assert _the_harness_s_own_or_the_locked_suite(root, root / "notes-api" / "src" / "index.js") is None
    routed = SERVER.replace("res.writeHead(404", "if (req.url === '/notes') { res.writeHead(200); res.end('[]'); "
                                                 "return; }\n    res.writeHead(404")
    (root / "notes-api" / "src" / "server.js").write_text(routed)
    contract.enforce(root)
    assert (root / "notes-api" / "src" / "server.js").read_text() == routed, "the product's code was put back"


def test_the_runner_configuration_start_script_and_test_helper_stay_kept(tmp_path):
    root = _workspace_from_the_old_contract(tmp_path)

    assert contract.kept_paths(root) == frozenset(f"notes-api/{name}" for name in RUNNER_FILES)
    for name in RUNNER_FILES:
        assert contract.owned_by_the_harness(root, f"notes-api/{name}") == contract.KEPT_SETUP
        assert "harness set up and keeps" in _the_harness_s_own_or_the_locked_suite(root, root / "notes-api" / name)


def test_the_kept_product_code_is_shown_as_the_setup_s_proven_code():
    pack = pack_from({"pack": PROVEN_SETUP, "setup": SETUP})

    assert set(pack.proven_code) == {"src/server.js", "src/index.js"}
    assert "src/server.js" not in pack.files


def test_a_declaration_that_keeps_the_product_s_code_is_read_with_it_as_starting_code(tmp_path):
    project = _project(tmp_path)
    (project / DECLARATION_FILE).write_text(json.dumps(DECLARATION))

    declared, problem = read_declaration(project)

    assert problem == ""
    assert list(declared.kept_files) == RUNNER_FILES
    assert set(declared.product_files) == {"src/server.js", "src/index.js"}
    assert set(_the_setup_s_own_code(project, declared)) == {"src/index.js", "src/server.js"}


def test_a_runner_script_the_test_command_runs_and_a_configuration_by_its_name_stay_kept():
    setup = {**SETUP, "kept_scripts": {"test": "node scripts/run-units.mjs"}, "unit_dir": "tests",
             "unit_pattern": "*.test.js", "acceptance_dir": "acceptance"}
    names = ["scripts/run-units.mjs", "vitest.config.ts", "gunicorn.conf.py", "tests/http.js",
             "acceptance/service.cjs", "tsconfig.json", "start.sh", ".mocharc.js", "src/app.js", "main.py"]

    assert the_product_s_own_code(names, setup) == ["src/app.js", "main.py"]


def test_beside_the_code_only_the_unit_pattern_is_the_runner_s():
    setup = {**SETUP, "unit_dir": ".", "unit_pattern": "*.spec.mjs", "acceptance_dir": "acceptance"}

    assert the_product_s_own_code(["src/server.mjs", "src/server.spec.mjs"], setup) == ["src/server.mjs"]


def test_a_layer_s_runner_files_stay_kept_and_the_start_script_left_to_the_stage_does_not():
    setup = {**SETUP, "layer": "python-http-api", "unit_dir": "tests", "acceptance_dir": "acceptance",
             "kept_scripts": {}}

    assert the_product_s_own_code(["pytest.ini", "acceptance/conftest.py", "start.sh"], setup) == ["start.sh"]
