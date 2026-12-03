"""Where the contract refuses invalid input to a write, a value its field cannot hold is refused, not accepted.

Measured in one release-candidate batch: a service whose brief said a write "answers 400 or 422 for invalid input"
turned a list and an object sent as its text fields into text and stored them, and another stored the 31st of a
30-day month as a date. The edge probe sent a number to each text field and judged nothing it accepted, and sent no
list, no object and no impossible date at all; the first was delivered with that loss unnamed. A value a field
cannot hold is judged only where the contract itself refuses invalid input, so a brief that refuses nothing is never
held to a refusal it does not make.
"""
from __future__ import annotations

import datetime
import json
import os
import re
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app.acceptance import edge_probe as ep
from app.acceptance import interface_contract as ic
from app.acceptance import junit

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
REFUSING = ["AC-1 POST /plants -> 201", "AC-2 POST /plants -> 400 or 422", "AC-3 GET /plants -> 200"]
SILENT = ["AC-1 POST /plants -> 201", "AC-3 GET /plants -> 200"]
BODIES = [{"name": "Fern", "planted_on": "2024-03-09", "pots": 2}]


class _Plants(BaseHTTPRequestHandler):
    """A plants service. `lenient` turns any value into text or a number and trusts a date's shape; the other checks
    each field's type and that its date exists."""

    lenient = False
    records: list = []

    def log_message(self, *args):  # noqa: D401 - quiet
        pass

    def _answer(self, status, body=None):
        raw = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):  # noqa: N802
        self._answer(200, type(self).records)

    def do_POST(self):  # noqa: N802
        raw = self.rfile.read(int(self.headers.get("content-length") or 0))
        try:
            body = json.loads(raw or b"null")
        except ValueError:
            return self._answer(400, {"error": "not JSON"})
        if not isinstance(body, dict) or body.get("name") in (None, ""):
            return self._answer(422, {"error": "name"})
        name, day, pots = body.get("name"), body.get("planted_on"), body.get("pots", 1)
        if type(self).lenient:
            name = str(name)
            if day is not None and not re.match(r"^\d{4}-\d{2}-\d{2}$", str(day)):
                return self._answer(422, {"error": "planted_on"})
            try:
                pots = float(pots[0] if isinstance(pots, list) else pots)
            except (TypeError, ValueError, KeyError):
                return self._answer(422, {"error": "pots"})
        else:
            if not isinstance(name, str) or not name.strip():
                return self._answer(422, {"error": "name"})
            if day is not None:
                try:
                    datetime.date.fromisoformat(day)
                except (TypeError, ValueError):
                    return self._answer(422, {"error": "planted_on"})
            if isinstance(pots, bool) or not isinstance(pots, (int, float)):
                return self._answer(422, {"error": "pots"})
        record = {"id": len(type(self).records) + 1, "name": name, "planted_on": day, "pots": pots}
        type(self).records.append(record)
        return self._answer(201, record)


def _found(tmp_path, lines, lenient):
    handler = type("Plants", (_Plants,), {"lenient": lenient, "records": []})
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        cases = ep.edge_cases(ic.parse(lines)[0], BODIES)
        (tmp_path / "test_probe.py").write_text(ep.pytest_edge_checks(cases, None))
        (tmp_path / "conftest.py").write_text(
            f"import pytest\n\n@pytest.fixture\ndef base_url():\n    return 'http://127.0.0.1:{server.server_port}'\n")
        env = {**os.environ, "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"}
        subprocess.run([sys.executable, "-m", "pytest", "test_probe.py", "-q", "-p", "no:cacheprovider", "-o", "addopts=",
                        "--junitxml=report.xml"], cwd=tmp_path, capture_output=True, text=True, env=env, timeout=300)
        report = junit.read(tmp_path / "report.xml")
        assert report.found
        return [(case, found) for test in report.tests if (case := ep._the_case_of(test, cases))
                and (found := ep.what_the_test_found(test)) is not None]
    finally:
        server.shutdown()


def test_a_service_that_turns_any_value_into_one_it_keeps_is_found(tmp_path):
    found = _found(tmp_path, REFUSING, lenient=True)

    judged = {case["what"] for case, f in found if f["kind"] == "accepted_invalid"}
    assert "with `name` a list holding its example value" in judged
    assert "with `name` an object holding its example value" in judged
    assert "with `pots` a list holding its example value" in judged
    assert "with `planted_on` a date that does not exist (`2024-04-31`)" in judged
    # A number sent as a text field may be read as its digits: never judged.
    assert "with `name` a number (12345)" not in judged


def test_a_service_that_checks_each_field_s_type_and_date_passes(tmp_path):
    assert _found(tmp_path, REFUSING, lenient=False) == []


def test_a_contract_that_refuses_no_invalid_input_holds_no_write_to_a_refusal(tmp_path):
    assert [f for _, f in _found(tmp_path, SILENT, lenient=True) if f["kind"] == "accepted_invalid"] == []


def test_the_defect_names_the_request_and_that_the_contract_refuses_it():
    case = {"method": "POST", "shown": "/plants", "what": "with `planted_on` a date that does not exist (`2024-04-31`)"}
    found = {"kind": "accepted_invalid", "status": 201, "said": '{"id": 3}'}

    text = ep.edge_description([(case, found)])

    assert text.startswith(ep.EDGE_CASES_FAILED)
    assert "`POST /plants` with `planted_on` a date that does not exist (`2024-04-31`) was accepted with 201" in text
    assert "refuses invalid input" in text
    assert not BANNED.search(text)


def test_only_a_real_calendar_date_gets_an_impossible_one():
    assert ep.a_date_that_does_not_exist("2023-11-02") == "2023-04-31"
    assert ep.a_date_that_does_not_exist("2023-11-02T08:15:00Z") == "2023-04-31T08:15:00Z"
    assert ep.a_date_that_does_not_exist("2023-13-02") is None
    assert ep.a_date_that_does_not_exist("Fern") is None
