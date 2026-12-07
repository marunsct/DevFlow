"""A command that starts a server and waits to be stopped is refused; one that finishes runs.

Measured, one failure per group below:
- One run's QA stage ran `node scripts/serve.mjs` - a stack pack's static server, which the pack's acceptance
  configuration starts itself - and the call sat until its timeout.
- `_SERVER_SUBCOMMANDS` says `rails` is a server with `server` or `s`, `ng` with `serve`, `flask` with `run`, and the
  word list caught each by its name alone: the Rails pack's own unit test command, `bundle exec rails test`, was
  refused twice and the scaffold could not be proven.
- On one full-stack run seventeen calls across four stages passed a few lines that started a server on a free port,
  sent it one request, printed the answer and closed it; each was refused, and two stage visits lost their command
  tool to the repeated refusals. A script whose server is closed only when a signal comes is still a server.
"""

from __future__ import annotations

import json

import pytest

from app.tools.sandbox import CommandNotAllowed, _starts_a_server, validate_command

ROLE = "testing_specialist"


@pytest.fixture
def project(tmp_path):
    app = tmp_path / "app"
    (app / "scripts").mkdir(parents=True)
    (app / "scripts" / "serve.mjs").write_text("import { createServer } from 'node:http';\ncreateServer(() => {}).listen(port);\n")
    (app / "scripts" / "build.mjs").write_text("console.log('built');\n")
    (app / "tests").mkdir()
    (app / "tests" / "server.test.js").write_text("const s = createServer(); s.listen(0); s.close();\n")
    (app / "main.py").write_text("from http.server import HTTPServer\nHTTPServer(('', 8000), H).serve_forever()\n")
    return tmp_path


@pytest.mark.parametrize("argv", [["node", "scripts/serve.mjs"], ["python3", "main.py"]])
def test_a_serving_script_is_refused_before_it_can_hang(project, argv) -> None:
    with pytest.raises(CommandNotAllowed, match="runs until it is stopped"):
        validate_command(argv, ROLE, project)


@pytest.mark.parametrize("argv", [
    ["node", "scripts/build.mjs"],
    ["node", "tests/server.test.js"],
    ["node", "--test", "scripts/serve.mjs"],
    ["python", "-m", "pytest"],
])
def test_other_scripts_and_tests_run(project, argv) -> None:
    assert validate_command(argv, ROLE, project) == argv


def test_a_scaffolded_project_is_told_its_own_command(tmp_path) -> None:
    """One run's stages tried to start the pack's server 101 times: the refusal
    told them to write a webServer configuration the harness already keeps."""
    from app.tools.sandbox import _how_to_serve_the_page_instead

    (tmp_path / ".harness").mkdir()
    (tmp_path / ".harness" / "stack-pack.json").write_text(json.dumps({
        "pack": "browser-javascript", "project": "notes",
        "acceptance_test": ["npm", "run", "test:acceptance"], "evidence_dir": "test-results/evidence",
    }))
    advice = _how_to_serve_the_page_instead(str(tmp_path))
    assert "`npm run test:acceptance` in `notes/`" in advice
    assert '-g \\"AC-3\\"' in advice or '-g "AC-3"' in advice
    assert "notes/test-results/evidence/" in advice
    assert "webServer" not in advice


@pytest.mark.parametrize("argv", [
    ["bundle", "exec", "rails", "test"],
    ["bundle", "exec", "rails", "db:migrate"],
    ["bundle", "exec", "rails", "generate", "model", "Item", "title:string"],
    ["rails"],
    ["ng", "test"],
    ["ng", "build"],
    ["flask", "--app", "shop.app", "routes"],
    ["python", "manage.py", "migrate"],
])
def test_a_program_that_serves_only_with_one_subcommand_runs_its_others(argv):
    assert _starts_a_server(argv) is None


@pytest.mark.parametrize("argv, server", [
    (["bundle", "exec", "rails", "server"], "rails server"),
    (["rails", "s"], "rails s"),
    (["ng", "serve"], "ng serve"),
    (["flask", "run"], "flask run"),
    (["python", "manage.py", "runserver"], "manage.py runserver"),
    (["npx", "vite"], "vite"),
    (["npm", "start"], "npm start"),
])
def test_its_serving_subcommand_is_still_refused(argv, server):
    assert _starts_a_server(argv) == server


#: Started on a free port, asked once, closed when the answer is in.
ASKS_ITSELF_ONCE = """const express = require('express');
const http = require('http');
const app = express();
app.use(express.json());
app.post('/t', (req, res) => res.json({ ok: true }));
const server = app.listen(0, () => {
  const r = http.request({ port: server.address().port, method: 'POST', path: '/t' }, (res) => {
    res.on('data', () => {}).on('end', () => { console.log(res.statusCode); server.close(); });
  });
  r.end('{}');
});
"""

#: A Python script serving in a thread, asked once, then shut down.
PYTHON_ASKS_ITSELF = """import threading, urllib.request
from http.server import HTTPServer, BaseHTTPRequestHandler
httpd = HTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
threading.Thread(target=httpd.serve_forever).start()
print(urllib.request.urlopen(f"http://127.0.0.1:{httpd.server_port}/").status)
httpd.shutdown()
"""

#: The product's own entry point: it closes its server only when told to stop.
SERVES_UNTIL_TOLD = """import { createApp } from './app.js';
const server = createApp().listen(process.env.PORT);
process.on('SIGTERM', () => server.close());
"""

#: A server that closes something else, never itself.
CLOSES_SOMETHING_ELSE = """const http = require('http');
const db = open('data.db');
http.createServer((req, res) => { res.end('ok'); }).listen(port);
process.stdin.on('end', () => db.close());
"""


def _written(tmp_path, name: str, text: str):
    (tmp_path / "app").mkdir(exist_ok=True)
    (tmp_path / "app" / name).write_text(text)
    return tmp_path


@pytest.mark.parametrize("program, name, text", [
    ("node", "tmp-inline-1a2b3c4d.cjs", ASKS_ITSELF_ONCE),
    ("python3", "tmp-probe.py", PYTHON_ASKS_ITSELF),
])
def test_a_script_that_closes_its_own_server_is_let_run(tmp_path, program, name, text):
    root = _written(tmp_path, name, text)

    assert validate_command([program, f"app/{name}"], ROLE, root) == [program, f"app/{name}"]


@pytest.mark.parametrize("text", [SERVES_UNTIL_TOLD, CLOSES_SOMETHING_ELSE])
def test_a_server_that_waits_to_be_stopped_is_still_refused(tmp_path, text):
    root = _written(tmp_path, "index.js", text)

    with pytest.raises(CommandNotAllowed, match="runs until it is stopped"):
        validate_command(["node", "app/index.js"], ROLE, root)
