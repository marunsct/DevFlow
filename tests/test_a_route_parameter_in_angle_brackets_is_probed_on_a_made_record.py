"""A contract line whose route parameter is written in angle brackets is probed on a made record, not sent as written.

Measured on one run: a Flask service passed every hidden test and its locked suite, and was "not deliverable" for
`AC-05 DELETE /expenses/<int:expense_id> -> 204`. The release sent the path as written; a product whose route takes a
whole number answered 404 to `<int:expense_id>`, as it must. Every probe reads a parameter written `{id}` or `:id` and
makes the record first; the bracket form, with or without a converter, was read as a literal path. And the gap said
only the test's name: not the request sent, nor the 404 that came back.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import pytest

from app.acceptance import interface_contract as ic
from app.stacks import contract

LINES = ["AC-01 POST /expenses -> 201", "AC-02 GET /expenses -> 200",
         "AC-04 GET /expenses/<int:expense_id> -> 200 or 404", "AC-05 DELETE /expenses/<int:expense_id> -> 204"]
SPECIFICATION = SimpleNamespace(data_contracts=['Create request: {"amount": 12.5, "category": "food"}'],
                                api_and_event_contracts=[])
BROKEN = "does not keep its interface contract"


class _Expenses(BaseHTTPRequestHandler):
    """An expenses service routed as Flask routes `/expenses/<int:expense_id>`: a segment that is no whole number is
    no route at all, and answers 404."""

    deleted_status = 204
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

    def _the_record(self):
        parts = self.path.rstrip("/").split("/")
        return int(parts[2]) if len(parts) == 3 and parts[1] == "expenses" and parts[2].isdigit() else None

    def do_GET(self):  # noqa: N802
        cls = type(self)
        if self.path.rstrip("/") == "/expenses":
            return self._answer(200, [{"id": k, **v} for k, v in sorted(cls.records.items())])
        found = self._the_record()
        if found in cls.records:
            return self._answer(200, {"id": found, **cls.records[found]})
        return self._answer(404, {"error": "Not Found"})

    def do_POST(self):  # noqa: N802
        cls = type(self)
        body = json.loads(self.rfile.read(int(self.headers.get("content-length") or 0)) or b"null")
        if self.path.rstrip("/") != "/expenses" or not isinstance(body, dict) or "amount" not in body:
            return self._answer(400, {"error": "amount is required"})
        new = len(cls.records) + 1
        cls.records[new] = body
        return self._answer(201, {"id": new, **body})

    def do_DELETE(self):  # noqa: N802
        cls, found = type(self), self._the_record()
        if found in cls.records:
            del cls.records[found]
            return self._answer(cls.deleted_status, {"deleted": found} if cls.deleted_status == 200 else None)
        return self._answer(404, {"error": "Not Found"})


def _released(tmp_path, monkeypatch, **behaviour) -> list[str]:
    """The release's contract gaps for LINES, its pytest probe run for real against the expenses service."""
    monkeypatch.setenv("CONTRACT_PROBE_WITH_A_RECORD", "on")  # built in: on as the product ships
    monkeypatch.setattr(contract, "the_pack", lambda root: (SimpleNamespace(probe_runner="pytest"), {"project": "app"}))
    (tmp_path / "app" / "acceptance").mkdir(parents=True)
    ic.record_at_lock(tmp_path, LINES, specification=SPECIFICATION)
    server = ThreadingHTTPServer(("127.0.0.1", 0), type("Expenses", (_Expenses,), {"records": {}, **behaviour}))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    (tmp_path / "app" / "acceptance" / "conftest.py").write_text(
        f"import pytest\n\n@pytest.fixture\ndef base_url():\n    return 'http://127.0.0.1:{server.server_port}'\n")

    def run(argv, category, where):
        if "pytest" not in argv:
            return {"returncode": "0"}
        argv = [sys.executable if part == ".venv/bin/python" else part for part in argv]
        env = {**os.environ, "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"}
        done = subprocess.run([*argv, "-o", "addopts="], cwd=tmp_path / where, capture_output=True, text=True,
                              env=env, timeout=300)
        return {"returncode": str(done.returncode), "stdout": done.stdout, "stderr": done.stderr}

    try:
        return ic.what_the_contract_checks_find(tmp_path, runner=run)
    finally:
        server.shutdown()


def test_a_working_product_keeps_a_delete_line_whose_parameter_has_a_converter(tmp_path, monkeypatch):
    gaps = _released(tmp_path, monkeypatch)

    assert not [g for g in gaps if BROKEN in g]
    assert not [g for g in gaps if "AC-05 DELETE" in g], "the line was asked on a made record, not left unchecked"


def test_a_delete_that_answers_otherwise_is_still_a_broken_contract_saying_what_was_asked_and_what_came_back(
        tmp_path, monkeypatch):
    gaps = [g for g in _released(tmp_path, monkeypatch, deleted_status=200) if BROKEN in g]

    assert len(gaps) == 1 and "AC-05 DELETE" in gaps[0]
    assert "`DELETE /expenses/{expense_id} on a record made through POST /expenses`" in gaps[0]
    assert "answered 200" in gaps[0] and "allows 204" in gaps[0]
    assert '"deleted": 1' in gaps[0], "what the product said is quoted"


@pytest.mark.parametrize(("written", "read"), [
    ("/expenses/<int:expense_id>", "/expenses/{expense_id}"),
    ("/notes/<id>", "/notes/{id}"),
    ("/files/<path:name>/meta", "/files/{name}/meta"),
    ("/notes/{id}", "/notes/{id}"),
    ("/notes/:id", "/notes/:id"),
])
def test_a_route_parameter_in_any_bracket_form_is_read_as_a_parameter(written, read):
    checks, unread = ic.parse([f"AC-1 GET {written} -> 200"])

    assert unread == [] and [c.path for c in checks] == [read]
    assert checks[0].line == f"AC-1 GET {written} -> 200", "the line is named as the specification wrote it"
