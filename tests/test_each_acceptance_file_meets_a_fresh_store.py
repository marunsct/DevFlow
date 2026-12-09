"""Each acceptance test file meets a product with an empty store of its own (review 2026-12-09 item 8).

Measured on one medium run: every acceptance file ran against one server and one store, so what one file left - its
records, its sign-ins counted against a limit - changed what the next file saw; files that sorted later failed whole
while the product was unchanged. A restart within one file still keeps that file's data.

These run the kept suite files the packs write, on a tiny stand-in product.
"""
from __future__ import annotations

import http.client
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import textwrap
import time

import pytest

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

#: A product that keeps its records in a file under DATA_DIR, the way every pack's service is told to.
PRODUCT = textwrap.dedent('''
    import json, os, pathlib
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    STORE = pathlib.Path(os.environ["DATA_DIR"]) / "records.json"
    CALLS = []

    def read():
        return json.loads(STORE.read_text()) if STORE.is_file() else []

    class Handler(BaseHTTPRequestHandler):
        def _answer(self, status, body):
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/count":
                CALLS.append(1)
                return self._answer(200, {"calls": len(CALLS)})
            self._answer(200, {"status": "ok"} if self.path == "/health" else read())

        def do_POST(self):
            records = [*read(), json.loads(self.rfile.read(int(self.headers["Content-Length"])))]
            STORE.parent.mkdir(parents=True, exist_ok=True)
            STORE.write_text(json.dumps(records))
            self._answer(201, records[-1])

        def log_message(self, *args):
            pass

    ThreadingHTTPServer(("127.0.0.1", int(os.environ["PORT"])), Handler).serve_forever()
''')

CLIENT = textwrap.dedent('''
    import json, urllib.request

    def get(url):
        with urllib.request.urlopen(url) as answer:
            return json.loads(answer.read())

    def post(url, body):
        request = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                         headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request) as answer:
            return json.loads(answer.read())
''')

#: Two files, each sure the store it meets is empty; the first also proves its data survives a restart.
FIRST = textwrap.dedent('''
    from client import get, post

    def test_ac1_the_store_starts_empty_and_keeps_a_record(base_url):
        assert get(f"{base_url}/records") == []
        post(f"{base_url}/records", {"title": "first file"})

    def test_ac2_a_record_survives_a_restart(service, base_url):
        service.restart()
        assert get(f"{base_url}/records") == [{"title": "first file"}]
''')
SECOND = textwrap.dedent('''
    from client import get, post

    def test_ac3_this_file_meets_an_empty_store(base_url):
        assert get(f"{base_url}/records") == []
        post(f"{base_url}/records", {"title": "second file"})
''')


def _a_python_service_project(tmp_path, conftest: str):
    project = tmp_path / "product"
    (project / "acceptance").mkdir(parents=True)
    (project / "pytest.ini").write_text("[pytest]\n")
    (project / "product.py").write_text(PRODUCT)
    (project / "start.sh").write_text(f'#!/bin/sh\ncd "$(dirname "$0")" || exit 1\nexec {sys.executable} product.py\n')
    (project / "acceptance" / "conftest.py").write_text(conftest.replace("{{package}}", "product"))
    (project / "acceptance" / "client.py").write_text(CLIENT)
    (project / "acceptance" / "test_a_first.py").write_text(FIRST)
    (project / "acceptance" / "test_b_second.py").write_text(SECOND)
    return project


def _run_the_suite(project) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "pytest", "acceptance", "-q", "-p", "no:cacheprovider", "-p", "no:randomly",
         "--confcutdir=acceptance", "-o", "addopts="],
        cwd=project, capture_output=True, text=True, timeout=120,
    )


def test_a_python_service_suite_gives_each_file_an_empty_store_and_keeps_it_across_a_restart(tmp_path):
    from app.stacks.packs import python_http_api

    done = _run_the_suite(_a_python_service_project(tmp_path, python_http_api.CONFTEST))

    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-2000:]
    assert "3 passed" in done.stdout


def test_the_flask_suite_starts_its_service_per_file_too(tmp_path):
    from app.stacks.packs import python_flask_api

    done = _run_the_suite(_a_python_service_project(tmp_path, python_flask_api.CONFTEST))

    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-2000:]


def test_the_python_suite_s_guide_says_each_file_starts_empty_in_allowed_words():
    from app.stacks.packs import python_http_api

    guide = python_http_api.ACCEPTANCE_GUIDE

    assert "Each test file starts its own" in guide
    assert not BANNED.search(guide)


# --- Playwright packs: the kept suite server and the configuration that names each file ---------------------------

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="needs node")

#: A Playwright pack that gives each suite file a copy of its own, and one whose start builds first and does not.
PER_FILE_PACK, SHARED_PACK = "fullstack-react-fastapi", "go-gin-api"


def _pack(name):
    from app.stacks.packs import ALL_PACKS

    return next(pack for pack in ALL_PACKS if pack.name == name)


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def _ask(port, method, path, *, file=None, body=None):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    headers = {"Content-Type": "application/json", **({"x-suite-file": file} if file else {})}
    connection.request(method, path, body=json.dumps(body) if body is not None else None, headers=headers)
    answer = json.loads(connection.getresponse().read())
    connection.close()
    return answer


@pytest.fixture
def suite_server(tmp_path):
    """The kept suite server, as the per-file pack writes it, in front of the stand-in product."""
    files = _pack(PER_FILE_PACK).render("app", "App")
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "suite-server.mjs").write_text(files["scripts/suite-server.mjs"])
    (tmp_path / "product.py").write_text(PRODUCT)
    port = _free_port()
    server = subprocess.Popen(
        ["node", "scripts/suite-server.mjs"], cwd=tmp_path, start_new_session=True,
        env={**os.environ, "PORT": str(port), "DATA_DIR": str(tmp_path / "data"),
             # Not `exec`: the shell stays the copy's parent, so stopping a copy must reach the product under it.
             "SUITE_SERVER_COMMAND": f"{sys.executable} product.py; true", "SUITE_SERVER_READY": "/health"},
    )
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            _ask(port, "GET", "/health")
            break
        except OSError:
            time.sleep(0.2)
    yield port
    os.killpg(server.pid, signal.SIGKILL)
    server.wait(timeout=10)


@needs_node
def test_each_named_suite_file_meets_a_fresh_copy_and_the_file_keeps_its_own(suite_server):
    port = suite_server
    _ask(port, "POST", "/records", file="a.spec.js", body={"title": "from a"})
    kept_by_a = _ask(port, "GET", "/records", file="a.spec.js")
    _ask(port, "GET", "/count", file="a.spec.js")

    seen_by_b = (_ask(port, "GET", "/records", file="b.spec.js"), _ask(port, "GET", "/count", file="b.spec.js"))
    # A request naming no file, and one naming a file already done, go to the copy in use.
    unnamed = _ask(port, "GET", "/count")
    back_to_a = _ask(port, "GET", "/records", file="a.spec.js")

    assert kept_by_a == [{"title": "from a"}]
    assert seen_by_b == ([], {"calls": 1})
    assert unnamed == {"calls": 2}
    assert back_to_a == []


#: Loads the configuration from the project folder and says, per project, which of the suite's files it runs.
READER = """import path from 'node:path';
import { pathToFileURL } from 'node:url';
const config = (await import(pathToFileURL(path.resolve('playwright.config.js')).href)).default;
const files = ['acceptance/a-accounts.spec.js', 'acceptance/b-items.spec.js', 'acceptance/later/a-accounts.spec.js'];
console.log(JSON.stringify({
  projects: (config.projects || []).map((p) => ({
    file: p.use.extraHTTPHeaders['x-suite-file'],
    matches: files.filter((file) => p.testMatch.test(path.resolve(file))),
  })),
  command: config.webServer.command,
  product: config.webServer.env.SUITE_SERVER_COMMAND,
}));
"""


@needs_node
def test_the_configuration_makes_each_suite_file_a_project_that_names_itself(tmp_path):
    config = _pack(PER_FILE_PACK).render("app", "App")["playwright.config.js"]
    project = tmp_path / "app"
    for name, text in {
        "package.json": '{"name": "app", "type": "module"}',
        "node_modules/@playwright/test/package.json": '{"name": "@playwright/test", "type": "module", "main": "index.js"}',
        "node_modules/@playwright/test/index.js": "export const defineConfig = (config) => config;\n",
        "playwright.config.js": config,
        "acceptance/b-items.spec.js": "",
        "acceptance/a-accounts.spec.js": "",
        "acceptance/later/a-accounts.spec.js": "",
        "acceptance/notes.md": "",
    }.items():
        (project / name).parent.mkdir(parents=True, exist_ok=True)
        (project / name).write_text(text)
    (tmp_path / "read.mjs").write_text(READER)

    done = subprocess.run(["node", str(tmp_path / "read.mjs")], cwd=project, capture_output=True, text=True, timeout=60)

    assert done.returncode == 0, done.stderr[-2000:]
    seen = json.loads(done.stdout)
    assert seen["projects"] == [
        {"file": "a-accounts.spec.js", "matches": ["acceptance/a-accounts.spec.js"]},
        {"file": "b-items.spec.js", "matches": ["acceptance/b-items.spec.js"]},
        {"file": "later/a-accounts.spec.js", "matches": ["acceptance/later/a-accounts.spec.js"]},
    ]
    assert seen["command"] == "node scripts/suite-server.mjs"
    assert seen["product"] == "node scripts/serve-acceptance.mjs"


@needs_node
def test_the_release_checks_run_their_own_files_not_the_suite_s_per_file_projects(tmp_path):
    """The release's contract checks use the suite's configuration with their own folder; a project of the suite's
    would keep only its one suite file and run none of the checks."""
    from app.acceptance import interface_contract

    (tmp_path / "package.json").write_text('{"name": "app", "type": "module"}')
    (tmp_path / "playwright.config.js").write_text(
        "export default { testDir: './acceptance', projects: [{ testMatch: /a\\.spec\\.js$/ }], "
        "webServer: { command: 'node scripts/suite-server.mjs' } };\n")
    (tmp_path / "probe.mjs").write_text(interface_contract.playwright_config("playwright.config.js"))
    (tmp_path / "read.mjs").write_text(
        "const config = (await import('./probe.mjs')).default;\n"
        "console.log(JSON.stringify({ projects: config.projects ?? null, server: config.webServer.command }));\n")

    done = subprocess.run(["node", "read.mjs"], cwd=tmp_path, capture_output=True, text=True, timeout=60)

    assert json.loads(done.stdout) == {"projects": None, "server": "node scripts/suite-server.mjs"}


def test_a_pack_whose_start_builds_first_keeps_one_product_for_the_suite():
    files = _pack(SHARED_PACK).render("app", "App")

    assert "scripts/suite-server.mjs" not in files
    assert "x-suite-file" not in files["playwright.config.js"]


def test_a_second_copy_of_a_full_stack_product_serves_the_page_the_first_built():
    serve = _pack(PER_FILE_PACK).render("app", "App")["scripts/serve-acceptance.mjs"]

    assert "if (!process.env.SUITE_PAGE_BUILT) await build(" in serve


def test_the_suite_writer_is_told_each_file_meets_its_own_copy_in_allowed_words():
    from app.stacks.packs import _javascript

    guide = _pack(PER_FILE_PACK).acceptance_guide

    assert "Each suite file meets a copy of the product of its own" in guide
    assert "a plain `fetch` does not" in guide
    assert not BANNED.search(_javascript.FRESH_STORE_PER_FILE_GUIDE)
