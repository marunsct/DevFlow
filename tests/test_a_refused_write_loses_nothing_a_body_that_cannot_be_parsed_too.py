"""A refused write stores, changes and loses nothing - a body that cannot be parsed too - and that body is a 4xx.

Measured: a notes service passed every hidden acceptance test and its locked suite and was delivered, yet after a
refused POST whose body was not JSON it listed fewer notes than before; a hidden quality test caught it, no harness
probe named it. The edge probe sent field forms only (never a body that cannot be parsed) and compared a refused
create's list by its count alone. Now each write is also sent such a body after its example made a record, and the
list is compared by content as well as count (LF.1906, LF.1907).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import pytest

from app import completion_verdict
from app.acceptance import edge_probe as ep
from app.acceptance import interface_contract as ic
from app.acceptance import junit, probes_at_release
from app.stacks import contract

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
LINES = ["AC-1 POST /notes -> 201", "AC-2 GET /notes -> 200", "AC-3 GET /notes/{noteId} -> 200, 404",
         "AC-4 POST /auth/login -> 200", "AC-5 PUT /notes/{noteId} -> 200, 404"]
BODIES = [{"title": "milk", "body": "two litres"}, {"username": "a", "password": "b"}]


class _Notes(BaseHTTPRequestHandler):
    """A notes service kept in memory; each flag is one way a refused or unreadable write goes wrong."""

    loses_on_bad_json = False  # a body that is not JSON is refused with 400, and the last note is dropped
    overwrites_on_refusal = False  # a refused create writes its title over the last note's, then answers 400
    takes_bad_json = False  # a body that is not JSON is stored as an untitled note and answered 201
    records: dict = {}

    def log_message(self, *args):  # noqa: D401 - quiet
        pass

    def _answer(self, status, body=None):
        raw = json.dumps(body).encode() if body is not None else b""
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _body(self):
        raw = self.rfile.read(int(self.headers.get("content-length") or 0))
        try:
            return True, json.loads(raw or b"null")
        except ValueError:
            return False, None

    def _id(self):
        part = self.path.rstrip("/").split("/")[-1]
        return int(part) if part.isdigit() else None

    def do_GET(self):  # noqa: N802
        records = type(self).records
        if self.path.rstrip("/") == "/notes":
            return self._answer(200, {"notes": [{"id": k, **v} for k, v in sorted(records.items())]})
        found = records.get(self._id())
        return self._answer(200, {"id": self._id(), **found}) if found else self._answer(404, {"error": "no such note"})

    def do_POST(self):  # noqa: N802
        cls = type(self)
        readable, body = self._body()
        if not readable:
            if cls.takes_bad_json:
                cls.records[max(cls.records, default=0) + 1] = {"title": "", "body": ""}
                return self._answer(201, {"id": max(cls.records)})
            if cls.loses_on_bad_json and cls.records:
                del cls.records[max(cls.records)]
            return self._answer(400, {"error": "not JSON"})
        title = body.get("title") if isinstance(body, dict) else None
        if not isinstance(title, str) or not title.strip():
            if cls.overwrites_on_refusal and cls.records:
                cls.records[max(cls.records)]["title"] = str(title)
            return self._answer(400, {"error": "title"})
        new = max(cls.records, default=0) + 1
        cls.records[new] = {"title": title, "body": str(body.get("body", ""))}
        return self._answer(201, {"id": new, **cls.records[new]})

    def do_PUT(self):  # noqa: N802
        cls, found = type(self), self._id()
        readable, body = self._body()
        if found not in cls.records:
            return self._answer(404, {"error": "no such note"})
        if not readable or not isinstance(body, dict) or not str(body.get("title") or "").strip():
            return self._answer(400, {"error": "title"})
        cls.records[found] = {"title": body["title"], "body": str(body.get("body", ""))}
        return self._answer(200, {"id": found, **cls.records[found]})


def _probe(tmp_path, **faults):
    """The edge probe's pytest module run against a notes service with `faults`: what each failed test found."""
    handler = type("Notes", (_Notes,), {"records": {}, **faults})
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        cases = ep.edge_cases(ic.parse(LINES)[0], BODIES)
        (tmp_path / "test_probe.py").write_text(ep.pytest_edge_checks(cases, None))
        (tmp_path / "conftest.py").write_text(
            f"import pytest\n\n@pytest.fixture\ndef base_url():\n    return 'http://127.0.0.1:{server.server_port}'\n")
        env = {**os.environ, "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"}
        subprocess.run([sys.executable, "-m", "pytest", "test_probe.py", "-q", "-p", "no:cacheprovider", "-o", "addopts=",
                        "--junitxml=report.xml"], cwd=tmp_path, capture_output=True, text=True, env=env, timeout=300)
        report = junit.read(tmp_path / "report.xml")
        return report, [(case, found) for test in report.tests if (case := ep._the_case_of(test, cases))  # noqa: SLF001
                        and (found := ep.what_the_test_found(test)) is not None]
    finally:
        server.shutdown()


def test_each_write_is_sent_a_body_that_cannot_be_parsed_and_the_sign_in_is_not():
    ids = [case["id"] for case in ep.edge_cases(ic.parse(LINES)[0], BODIES)]

    assert [i.split(": ", 1)[1] for i in ids if i.endswith("with a body that cannot be parsed")] == [
        "POST /notes with a body that cannot be parsed", "PUT /notes/{noteId} with a body that cannot be parsed"]


def test_a_refusal_of_a_body_that_cannot_be_parsed_that_loses_a_record_is_found(tmp_path):
    _, found = _probe(tmp_path, loses_on_bad_json=True)

    text = ep.edge_description(found)

    assert [(case["what"], f["kind"]) for case, f in found] == [("with a body that cannot be parsed", "stored_on_refusal")]
    assert found[0][1]["after"] == found[0][1]["before"] - 1
    assert "`POST /notes` with a body that cannot be parsed was refused with 400, yet `GET /notes` then listed" in text
    assert not BANNED.search(text)


def test_a_refused_create_that_changes_a_record_it_did_not_add_is_found_by_content(tmp_path):
    _, found = _probe(tmp_path, overwrites_on_refusal=True)

    text = ep.edge_description(found)

    assert {f["kind"] for _, f in found} == {"changed_on_refusal"}
    assert all(case["method"] == "POST" and f["before"] == f["after"] for case, f in found)
    assert "with different content" in text and not BANNED.search(text)


def test_a_body_that_cannot_be_parsed_taken_with_a_success_is_found(tmp_path):
    _, found = _probe(tmp_path, takes_bad_json=True)

    text = ep.edge_description(found)

    assert [(case["shown"], f["kind"]) for case, f in found] == [("/notes", "accepted_unparsable")]
    assert "`POST /notes` with a body that cannot be parsed was accepted with 201" in text
    assert "refused with a 4xx" in text and not BANNED.search(text)


def test_a_service_refusing_such_bodies_and_keeping_its_records_passes(tmp_path):
    report, found = _probe(tmp_path)

    assert report.found and found == []
    assert not [t for t in report.tests if t.outcome == "failed"]


def test_what_the_edge_probe_still_finds_at_release_is_a_blocking_gap_naming_the_request(tmp_path, monkeypatch):
    monkeypatch.setattr(contract, "the_pack", lambda root: (SimpleNamespace(probe_runner="pytest"), {"project": "app"}))
    (tmp_path / "app").mkdir()
    ic.record_at_lock(tmp_path, LINES)
    monkeypatch.setenv("EDGE_PROBE", "on")

    def report(project, name, probe, web, run, compiled_by="checks", bodies=None):
        probe[compiled_by](web)
        found = json.dumps({"kind": "stored_on_refusal", "status": 400, "said": "", "before": 3, "after": 2,
                            "listed": True})
        number = next(n for n, case in enumerate(web, start=1)
                      if case["method"] == "POST" and case["what"] == "with a body that cannot be parsed")
        test = SimpleNamespace(name=f"test_edge[edge {number}: POST /notes with a body that cannot be parsed]",
                               outcome="failed", message=f"AssertionError: {ep.MARKER} {found}")
        return SimpleNamespace(found=True, tests=[test])

    monkeypatch.setattr(ic, "_the_probe_s_report", report)

    gaps = [g for g in probes_at_release.what_the_probes_still_find(tmp_path, runner=lambda *a: {})
            if ep.EDGE_CASES_FAILED in g]

    assert len(gaps) == 1 and completion_verdict.is_blocking(gaps[0])
    assert "`POST /notes` with a body that cannot be parsed was refused with 400" in gaps[0]
    assert "listed 2 records where it listed 3" in gaps[0]


@pytest.mark.skipif(__import__("shutil").which("node") is None, reason="no node to read the spec")
def test_the_playwright_spec_with_such_bodies_is_javascript_node_can_read(tmp_path):
    lines = ic.parse(LINES)[0]
    spec = ep.playwright_edge_checks(ep.edge_cases(lines, BODIES), ic.sign_in_plan(lines, BODIES))
    (tmp_path / "edge.spec.mjs").write_text(spec)

    done = subprocess.run(["node", "--check", str(tmp_path / "edge.spec.mjs")], capture_output=True, text=True)

    assert done.returncode == 0, done.stderr
