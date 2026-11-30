"""A script that starts a server and closes it again itself is not a server that runs until it is stopped.

Measured on one full-stack run: seventeen calls across four stages passed a few lines on the command line that started
a server on a free port, sent it one request, printed the answer and closed it. Each was refused as a server that
"runs until it is stopped", and two stage visits lost their command tool to the repeated refusals. A script whose
server is closed only when a signal comes is still a server, and still refused.
"""
from __future__ import annotations

import pytest

from app.tools.sandbox import CommandNotAllowed, validate_command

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


def _project(tmp_path, name: str, text: str):
    (tmp_path / "app").mkdir(exist_ok=True)
    (tmp_path / "app" / name).write_text(text)
    return tmp_path


@pytest.mark.parametrize("program, name, text", [
    ("node", "tmp-inline-1a2b3c4d.cjs", ASKS_ITSELF_ONCE),
    ("python3", "tmp-probe.py", PYTHON_ASKS_ITSELF),
])
def test_a_script_that_closes_its_own_server_is_let_run(tmp_path, program, name, text):
    root = _project(tmp_path, name, text)

    assert validate_command([program, f"app/{name}"], "testing_specialist", root) == [program, f"app/{name}"]


@pytest.mark.parametrize("text", [SERVES_UNTIL_TOLD, CLOSES_SOMETHING_ELSE])
def test_a_server_that_waits_to_be_stopped_is_still_refused(tmp_path, text):
    root = _project(tmp_path, "index.js", text)

    with pytest.raises(CommandNotAllowed, match="runs until it is stopped"):
        validate_command(["node", "app/index.js"], "testing_specialist", root)
