"""An answer that ends the connection it was sent on without saying so is found, and the fixer is told the cause.

Measured: a service answered a delete with 204, `Content-Length: 0` and a body of `{}`; its server sent the 204,
refused the body and closed the connection unannounced. The locked suite, one connection per request, passed whole;
every client that kept its connection open failed on its next request, and the product lost two hidden tests.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
from types import SimpleNamespace

import pytest

from app import completion_verdict
from app.acceptance import interface_contract as ic
from app.acceptance import probe_coverage, probes_at_release
from app.acceptance import kept_connection_probe as kp
from app.agents.specialists import SpecialistOutput
from app.graph import acceptance_nodes, workflow
from app.stacks import contract, probe_modules

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
LINES = ["AC-1 POST /notes -> 201", "AC-2 GET /notes/{noteId} -> 200, 404", "AC-3 DELETE /notes/{noteId} -> 204, 404"]
BODIES = [{"title": "milk"}]
#: What the measured server sends before it gives up on the answer.
A_204 = b"HTTP/1.1 204 No Content\r\nContent-Type: application/json\r\nContent-Length: 0\r\n\r\n"


@pytest.fixture(autouse=True)
def _a_short_watch(monkeypatch):
    monkeypatch.setattr(probe_modules, "QUIET_SECONDS", 0.2)


class _Service:
    """A notes service over plain sockets that keeps connections open; `on_delete(connection, service)` answers each
    delete and returns whether the connection stays open."""

    def __init__(self, on_delete):
        self.on_delete, self.deletes, self.made = on_delete, 0, 0
        self.listener = socket.create_server(("127.0.0.1", 0))
        self.address = f"http://127.0.0.1:{self.listener.getsockname()[1]}"
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        while True:
            try:
                connection, _ = self.listener.accept()
            except OSError:
                return
            threading.Thread(target=self._serve, args=(connection,), daemon=True).start()

    def stop(self):
        # A blocked accept holds the listener open past its close on some systems: shut down first.
        try:
            self.listener.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.listener.close()

    def _serve(self, connection):
        with connection, connection.makefile("rb") as asked:
            while line := asked.readline():
                length = 0
                while (header := asked.readline()) not in (b"\r\n", b""):
                    name, _, value = header.decode().partition(":")
                    length = int(value) if name.lower() == "content-length" else length
                asked.read(length)
                method = line.split()[0]
                if method == b"DELETE":
                    self.deletes += 1
                    if not self.on_delete(connection, self):
                        connection.shutdown(socket.SHUT_RDWR)
                        return
                    continue
                self.made += method == b"POST"
                body = json.dumps({"id": self.made, "title": "milk"}).encode()
                status = b"201 Created" if method == b"POST" else b"200 OK"
                connection.sendall(b"HTTP/1.1 %s\r\nContent-Length: %d\r\n\r\n%s" % (status, len(body), body))


def _sends(answer: bytes, *, stays_open: bool = False, after: float = 0.0):
    def on_delete(connection, service):
        connection.sendall(answer)
        time.sleep(after)
        return stays_open
    return on_delete


def _stops_for_good(connection, service):
    connection.sendall(A_204)
    service.stop()
    return False


#: The parts of the Playwright runner the spec uses, so it runs as written with no browser installed.
_RUNNER = """
const all = [];
class Skipped extends Error {}
export const test = (name, body) => all.push([name, body]);
test.skip = (when, why) => { if (when) throw new Skipped(why); };
export const expect = () => { throw new Error('not used'); };
setImmediate(async () => {
  const said = [];
  for (const [name, body] of all) {
    try { await body({ request: null, baseURL: process.env.BASE_URL }); said.push({ name, outcome: 'passed', message: '' }); }
    catch (e) { said.push({ name, outcome: e instanceof Skipped ? 'skipped' : 'failed', message: String(e.message) }); }
  }
  console.log(JSON.stringify(said));
});
"""


def _run_the_pytest_module(folder, module, address):
    """The module's own test called for each case, in this process; the last test here runs it as the pack does."""
    names: dict = {}
    exec(compile(module, "the probe", "exec"), names)  # noqa: S102 - the harness's own module
    said = []
    for case in names["KEPT"]:
        outcome, message = "passed", ""
        try:
            names["test_kept_connection"](case, address)
        except AssertionError as error:
            outcome, message = "failed", str(error)
        except pytest.skip.Exception as skipped:
            outcome, message = "skipped", str(skipped)
        said.append(SimpleNamespace(name=case["id"], outcome=outcome, message=message))
    return said


def _run_the_playwright_spec(folder, module, address):
    if shutil.which("node") is None:
        pytest.skip("no node to run the spec")
    runner = folder / "node_modules" / "@playwright" / "test"
    runner.mkdir(parents=True)
    (runner / "package.json").write_text('{"name": "@playwright/test", "type": "module", "exports": "./index.js"}')
    (runner / "index.js").write_text(_RUNNER)
    (folder / "probe.spec.mjs").write_text(module)
    done = subprocess.run(["node", "probe.spec.mjs"], cwd=folder, capture_output=True, text=True, timeout=120,
                          env={**os.environ, "BASE_URL": address})
    assert done.returncode == 0, done.stderr
    return [SimpleNamespace(**test) for test in json.loads(done.stdout)]


RUNNERS = {"pytest": _run_the_pytest_module, "playwright": _run_the_playwright_spec}


def _probe(folder, runner, on_delete, lines=LINES):
    """The probe's module for `runner`, run against a service answering deletes so: (each test, what was found)."""
    service = _Service(on_delete)
    try:
        cases, _ = kp.kept_connection_cases(ic.parse(lines)[0], BODIES)
        tests = RUNNERS[runner](folder, kp.checks_for(runner, cases), service.address)
        assert len(tests) == len(cases)
        return tests, [(cases[kp.the_number_of(t)], found) for t in tests if (found := kp.what_the_test_found(t))]
    finally:
        service.stop()


@pytest.mark.parametrize("runner", RUNNERS)
@pytest.mark.parametrize("close_after", [0.0, 0.05], ids=["closed at once", "closed a moment later"])
def test_a_204_the_server_breaks_off_is_found_with_its_request_and_its_cause(tmp_path, runner, close_after):
    _, found = _probe(tmp_path, runner, _sends(A_204, after=close_after))

    text = kp.kept_connection_description(found)

    assert [(case["method"], f["kind"]) for case, f in found] == [("DELETE", "closed")]
    assert text.startswith(kp.CONNECTION_BROKEN)
    assert "`DELETE /notes/{noteId}` answered 204 with `Content-Length: 0`, and the server then closed the connection " \
           "without saying so" in text
    assert "a body, or a wrong `Content-Length`, on an answer that must have none" in text
    assert not BANNED.search(text)


@pytest.mark.parametrize("runner", RUNNERS)
@pytest.mark.parametrize(("answer", "stays_open", "said"), [
    (A_204 + b"{}", True, 'an answer that has no body, and then sent 2 more bytes ("{}")'),
    (b"HTTP/1.1 304 Not Modified\r\n\r\nnull", True, 'an answer that has no body, and then sent 4 more bytes ("null")'),
    (b'HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\n{"ok":1}', True,
     "answered 200 with `Content-Length: 2` and then sent 6 more bytes"),
    (b"HTTP/1.1 200 OK\r\nContent-Length: 20\r\n\r\n{}", False,
     "answered 200 with `Content-Length: 20`, sent 2 bytes of it and closed the connection"),
    (b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n2\r\n{}\r\n", False,
     "answered 200 in chunks and closed the connection before the last one"),
], ids=["body on a 204", "body on a 304", "longer than declared", "shorter than declared", "chunks cut short"])
def test_an_answer_not_as_long_as_it_declares_is_found(tmp_path, runner, answer, stays_open, said):
    _, found = _probe(tmp_path, runner, _sends(answer, stays_open=stays_open))

    assert [case["method"] for case, _ in found] == ["DELETE"]
    assert said in kp.kept_connection_description(found)


@pytest.mark.parametrize("runner", RUNNERS)
@pytest.mark.parametrize("on_delete", [
    _sends(A_204, stays_open=True),
    _sends(b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n2\r\n{}\r\n0\r\n\r\n", stays_open=True),
    _sends(A_204.replace(b"\r\n\r\n", b"\r\nConnection: close\r\n\r\n")),
    _sends(A_204.replace(b"HTTP/1.1", b"HTTP/1.0")),
    _sends(b"HTTP/1.1 200 OK\r\n\r\n{}"),
    _sends(A_204, after=0.8),
    _sends(b"HTTP/1.1 500 Internal Server Error\r\nContent-Length: 0\r\n\r\n"),
    _sends(b""),
    lambda connection, service: _sends(A_204, stays_open=service.deletes > 1)(connection, service),
    _stops_for_good,
], ids=["kept open", "chunks kept open", "says close", "HTTP/1.0", "ends with its connection", "closed when idle",
        "a server error", "no answer", "one drop", "the product stopped"])
def test_an_answer_that_breaks_no_client_or_a_product_that_is_down_is_not_found(tmp_path, runner, on_delete):
    tests, found = _probe(tmp_path, runner, on_delete)

    assert found == []
    assert not [t.message for t in tests if t.outcome == "failed"]


def test_each_route_is_asked_once_on_a_record_where_one_can_be_made_and_signing_in_or_out_is_not():
    lines = ic.parse([*LINES, "AC-4 DELETE /notes/{noteId} -> 404", "AC-5 DELETE /sessions -> 204",
                      "AC-6 DELETE /tags/{tagId} -> 204"])[0]

    cases, asked = kp.kept_connection_cases(lines, [*BODIES, {"username": "a", "password": "b"}])

    assert [(c["method"], c["shown"], c["made_through"]) for c in cases] == [
        ("DELETE", "/notes/{noteId}", "/notes"), ("DELETE", "/tags/{tagId}", ""), ("POST", "/notes", ""),
        ("GET", "/notes/{noteId}", "/notes")]
    assert len(asked) == 4 and cases[1]["path"] == f"/tags/{ic.A_RECORD_THAT_DOES_NOT_EXIST}"
    assert all("password" not in body for case in cases for body in case["bodies"])


@pytest.mark.skipif(shutil.which("node") is None, reason="no node to read the spec")
def test_a_signed_in_spec_is_javascript_node_can_read(tmp_path):
    lines = ic.parse([*LINES, "AC-6 POST /auth/login -> 200"])[0]
    bodies = [*BODIES, {"username": "a", "password": "b"}]
    spec = kp.checks_for("playwright", kp.kept_connection_cases(lines, bodies)[0], ic.sign_in_plan(lines, bodies))
    assert "async function signedIn(request)" in spec
    (tmp_path / "probe.spec.mjs").write_text(spec)
    done = subprocess.run(["node", "--check", str(tmp_path / "probe.spec.mjs")], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr


@pytest.fixture
def a_project(tmp_path, monkeypatch):
    """A locked contract on a pytest-probed pack; the "sandbox" runs each probe against the service `serve` starts,
    which prints why it broke off the answer, as the measured server did."""
    monkeypatch.setattr(contract, "the_pack", lambda root: (SimpleNamespace(probe_runner="pytest"), {"project": "app"}))
    monkeypatch.setattr(acceptance_nodes.suite, "is_locked", lambda root: True)
    monkeypatch.setenv("CONTRACT_SERVER_ERRORS_AT_A_ROUND", "on")
    for switch in ("WRONG_SHAPE_BODY_PROBE", "CONCURRENT_WRITE_PROBE", "EDGE_PROBE"):
        monkeypatch.setenv(switch, "off")
    (tmp_path / "app").mkdir()
    ic.record_at_lock(tmp_path, LINES)
    running = []

    def serve(on_delete):
        for service in running:
            service.stop()
        running[:] = [_Service(on_delete)]

    def run(command, *_):
        folder = tmp_path / "app"
        (folder / "acceptance" / "conftest.py").write_text(
            f"import pytest\n\n@pytest.fixture\ndef base_url():\n    return {running[0].address!r}\n")
        subprocess.run([sys.executable, *command[1:], "-o", "addopts="], cwd=folder, capture_output=True, timeout=120)
        return {"stdout": "[WebServer] RuntimeError: Response content longer than Content-Length"}

    monkeypatch.setattr(acceptance_nodes.suite, "_sandbox_runner", lambda root: run)
    yield tmp_path, serve, run
    for service in running:
        service.stop()


def test_a_green_round_raises_it_the_probe_settles_it_and_the_release_blocks_on_it(a_project):
    root, serve, run = a_project
    serve(_sends(A_204))
    state = {"repository": SimpleNamespace(root_path=str(root))}
    green = SpecialistOutput(changed_files=[], defects=[], decisions=[])

    raised = [d for d in workflow._with_the_contract_s_server_errors(
        state, green, SimpleNamespace(delegated_tasks=[], milestone_scope=[])).defects
        if d.description.startswith(kp.CONNECTION_BROKEN)]

    assert len(raised) == 1 and "`DELETE /notes/{noteId}` answered 204" in raised[0].description
    assert "Response content longer than Content-Length" in raised[0].description
    assert probes_at_release.carries_a_finding(raised[0])
    assert not BANNED.search(" ".join([raised[0].description, raised[0].reproduction_steps,
                                       raised[0].expected_behavior, raised[0].actual_behavior]))
    recorded = json.loads((root / probe_coverage.COVERAGE_FILE).read_text())["kept_connection"]
    assert (recorded["asked"], recorded["probed"], recorded["skipped"]) == (3, 3, [])
    gaps = [g for g in probes_at_release.what_the_probes_still_find(root, runner=run) if kp.CONNECTION_BROKEN in g]
    assert len(gaps) == 1 and completion_verdict.is_blocking(gaps[0])
    assert ic.still_raised(root, raised[0].description, runner=run) is True
    serve(_sends(A_204, stays_open=True))
    assert ic.still_raised(root, raised[0].description, runner=run) is False
