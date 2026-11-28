"""An Express unit test reaches the service through a request helper the pack ships and keeps.

Measured over 23 Express runs: Express ships no in-process request (Hono has `app.request`, the Nest template
`supertest`), so each unit test wrote its own HTTP plumbing, and 6 runs' unit tests failed on that plumbing alone -
`http.request({ port: 0 })` (ECONNREFUSED on port 80), `app.handle({ method, url })` with plain objects ("reading
'setHeader'"), `app.request(...)` ("is not a function"), an uninstalled `supertest`. Five of the six were the
browser-and-service pack, whose guide gave no way to reach the service at all; two shipped with every unit test set
aside. The fixers, shown only the message, rewrote the plumbing into another broken form.
"""
from __future__ import annotations

import re
import shutil
import subprocess

import pytest

from app.agents.specialists import ReportedDefect
from app.stacks import contract, pack_named
from app.stacks.known_errors import KNOWN_CAUSE, with_known_causes

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
EXPRESS = ["node-http-api", "fullstack-node"]


def _defect(text):
    return ReportedDefect(description=f"The unit tests fail. It says: {text}", severity="major",
                          reproduction_steps="npm test", expected_behavior="they pass", actual_behavior=text,
                          affected_files=[], owner="backend")


@pytest.mark.parametrize("name", EXPRESS)
def test_the_pack_writes_and_keeps_the_helper_and_its_guide_names_it(name):
    pack = pack_named(name)
    assert "tests/http.js" in pack.kept_files
    assert "export async function call(" in pack.files["tests/http.js"]
    assert "`tests/http.js`" in pack.guide and "await call(createApp(), 'POST'" in pack.guide
    assert "tests/http.js" in pack.files["src/app.js"]
    assert not BANNED.search(pack.guide)


@pytest.mark.parametrize("name", EXPRESS)
def test_the_scaffold_s_own_unit_test_goes_through_the_helper(name):
    smoke = pack_named(name).smoke_files["tests/scaffold-smoke.test.js"]
    assert "from './http.js'" in smoke and "await call(createApp()" in smoke


def test_a_helper_a_stage_changed_is_put_back(tmp_path):
    contract.write(tmp_path, pack_named("fullstack-node"), "bookmarks", "Bookmarks")
    helper = tmp_path / "bookmarks" / "tests" / "http.js"
    helper.parent.mkdir(parents=True)
    helper.write_text("export function call() {}\n")

    contract.enforce(tmp_path)

    assert "server.address()" in helper.read_text()


@pytest.mark.parametrize("text, said", [
    ("[Error [ERR_TEST_FAILURE]: Cannot read properties of undefined (reading 'setHeader')]", "plain objects"),
    ("[Error [ERR_TEST_FAILURE]: app.request is not a function]", "request prototype"),
    ("Error [ERR_TEST_FAILURE]: connect ECONNREFUSED 127.0.0.1:80 - 4 failing", "port 80"),
])
@pytest.mark.parametrize("name", EXPRESS)
def test_an_express_unit_test_s_own_plumbing_error_is_given_its_cause(tmp_path, name, text, said):
    contract.write(tmp_path, pack_named(name), "notes", "Notes")

    (found,) = with_known_causes(tmp_path, [_defect(text)])

    assert KNOWN_CAUSE in found.actual_behavior and said in found.actual_behavior
    assert "`tests/http.js`" in found.actual_behavior
    assert not BANNED.search(found.actual_behavior)


def test_a_hono_project_s_app_request_is_not_called_an_express_mistake(tmp_path):
    contract.write(tmp_path, pack_named("node-hono-native-api"), "notes", "Notes")
    (found,) = with_known_causes(tmp_path, [_defect("TypeError: Cannot read properties of undefined (reading 'setHeader')")])
    assert "tests/http.js" not in found.actual_behavior


@pytest.mark.skipif(shutil.which("node") is None, reason="no Node here")
def test_the_helper_sends_a_body_reads_the_answer_and_lets_the_run_end(tmp_path):
    """Against a handler with Express's `listen`, as an Express app has: the body arrives as JSON, a string goes as
    written, headers reach the handler, state is shared across calls on one app, and nothing keeps Node running."""
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "http.js").write_text(pack_named("node-http-api").files["tests/http.js"])
    (tmp_path / "package.json").write_text('{"type": "module"}\n')
    (tmp_path / "check.js").write_text(
        "import http from 'node:http';\n"
        "import { call } from './tests/http.js';\n"
        "const seen = [];\n"
        "function handler(request, response) {\n"
        "  let raw = '';\n"
        "  request.on('data', (chunk) => { raw += chunk; });\n"
        "  request.on('end', () => {\n"
        "    seen.push([request.method, request.headers['content-type'], request.headers.authorization, raw]);\n"
        "    response.writeHead(seen.length === 3 ? 404 : 201, { 'content-type': 'application/json', 'x-n': String(seen.length) });\n"
        "    response.end(seen.length === 3 ? 'Cannot GET' : JSON.stringify({ n: seen.length }));\n"
        "  });\n"
        "}\n"
        "const app = Object.assign(handler, { listen: (...args) => http.createServer(handler).listen(...args) });\n"
        "const a = await call(app, 'POST', '/items', { body: { title: 'A' } });\n"
        "const b = await call(app, 'PUT', '/items/1', { body: '{\"title\": ', headers: { Authorization: 'Bearer z' } });\n"
        "const c = await call(app, 'GET', '/nope');\n"
        "console.log(JSON.stringify({ a: [a.status, a.body, a.headers['x-n']], b: b.body, c: [c.status, c.body, c.text], seen }));\n"
    )

    done = subprocess.run(["node", "check.js"], cwd=tmp_path, capture_output=True, text=True, timeout=30)

    assert done.returncode == 0, done.stderr
    import json

    result = json.loads(done.stdout)
    assert result["a"] == [201, {"n": 1}, "1"]
    assert result["b"] == {"n": 2}
    assert result["c"] == [404, None, "Cannot GET"]
    assert result["seen"] == [
        ["POST", "application/json", None, '{"title":"A"}'],
        ["PUT", "application/json", "Bearer z", '{"title": '],
        ["GET", None, None, ""],
    ]
