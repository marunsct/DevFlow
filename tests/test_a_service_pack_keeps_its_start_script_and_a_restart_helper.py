"""A service pack writes and keeps its own `start.sh`, and a helper that starts it on a chosen data folder.

Measured:
- On a small-model run the team wrote `start.sh` running the module that defines the application (it exports
  `createApp` and listens on nothing). The suite runs the project's `start.sh` when there is one, so the web server
  timed out and no test ran, for five QA rounds.
- Over five runs QA marked every criterion about data surviving a restart as one it "cannot verify, the server runs
  once per suite" and shipped it deferred. In one run the product lost its notes on a restart and the hidden test
  caught it.
"""
from __future__ import annotations

import re
import shutil
import subprocess

import pytest

from app.stacks import contract, pack_named

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


@pytest.mark.parametrize("name,command", [
    ("node-hono-api", "exec node dist/main.js"),
    ("node-hono-native-api", "exec node src/main.ts"),
    ("go-http-api", "exec ./bin/server"),
    ("node-http-api", ""),
])
def test_the_pack_writes_a_start_script_from_its_own_start_command(name, command):
    pack = pack_named(name)
    assert "start.sh" in pack.kept_files
    script = pack.files["start.sh"]
    assert script.startswith("#!/bin/sh\n") and command in script


def test_a_start_script_that_runs_the_wrong_module_is_put_back(tmp_path):
    pack = pack_named("node-hono-native-api")
    contract.write(tmp_path, pack, "notes", "Notes")
    project = tmp_path / "notes"
    project.mkdir()
    (project / "start.sh").write_text("#!/usr/bin/env bash\nnode src/app.ts\n")

    repairs = contract.enforce(tmp_path)

    assert "exec node src/main.ts" in (project / "start.sh").read_text()
    assert any("start.sh" in line for line in repairs)


@pytest.mark.parametrize("name", ["node-hono-api", "node-hono-native-api", "node-http-api", "go-http-api", "php-slim-api"])
def test_the_pack_writes_and_keeps_the_helper(name):
    pack = pack_named(name)
    assert "acceptance/service.cjs" in pack.kept_files
    assert "startService" in pack.files["acceptance/service.cjs"]
    assert "acceptance/service.cjs" in pack.acceptance_guide and "startService" in pack.acceptance_guide


def test_the_restart_guide_is_free_of_banned_words():
    assert not BANNED.search(pack_named("node-hono-native-api").acceptance_guide.split("A criterion about the data")[-1])


def test_a_helper_a_stage_changed_is_put_back(tmp_path):
    pack = pack_named("node-hono-native-api")
    contract.write(tmp_path, pack, "notes", "Notes")
    project = tmp_path / "notes"
    (project / "acceptance").mkdir(parents=True)
    (project / "acceptance" / "service.cjs").write_text("module.exports = {};\n")

    contract.enforce(tmp_path)

    assert "startService" in (project / "acceptance" / "service.cjs").read_text()


@pytest.mark.skipif(shutil.which("node") is None, reason="no Node here")
def test_the_helper_starts_stops_and_restarts_on_the_same_data(tmp_path):
    (tmp_path / "acceptance").mkdir()
    (tmp_path / "acceptance" / "service.cjs").write_text(pack_named("node-hono-native-api").files["acceptance/service.cjs"])
    (tmp_path / "start.sh").write_text('#!/bin/sh\ncd "$(dirname "$0")" && exec node server.cjs\n')
    (tmp_path / "server.cjs").write_text(
        "const http = require('http'), fs = require('fs'), path = require('path');\n"
        "const file = path.join(process.env.DATA_DIR, 'n.txt');\n"
        "http.createServer((req, res) => {\n"
        "  if (req.method === 'POST') { fs.writeFileSync(file, 'kept'); res.end('ok'); }\n"
        "  else res.end(fs.existsSync(file) ? fs.readFileSync(file, 'utf8') : 'none');\n"
        "}).listen(Number(process.env.PORT), process.env.HOST);\n"
    )
    (tmp_path / "check.cjs").write_text(
        "const { startService } = require('./acceptance/service.cjs');\n"
        "(async () => {\n"
        "  const first = await startService();\n"
        "  await fetch(first.baseURL + '/', { method: 'POST' });\n"
        "  await first.stop();\n"
        "  const second = await startService({ dataDir: first.dataDir });\n"
        "  const text = await (await fetch(second.baseURL + '/')).text();\n"
        "  await second.stop();\n"
        "  const third = await startService();\n"
        "  const fresh = await (await fetch(third.baseURL + '/')).text();\n"
        "  await third.stop();\n"
        "  console.log(text + ',' + fresh);\n"
        "})().catch((e) => { console.error(e); process.exit(1); });\n"
    )

    done = subprocess.run(["node", "check.cjs"], cwd=tmp_path, capture_output=True, text=True, timeout=90)

    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "kept,none"
