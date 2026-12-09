"""The edge probe sends awkward data where a criterion computes or parses (LF.2132, review 2026-12-09 small item 9).

Measured on a summary brief: the product's bugs - a decimal that was not round, a separator inside a text value, a value
at a limit, a malformed record - all sat outside the brief's tidy examples, and the suite passed it. With awkward data
asked of the suite (`AWKWARD_DATA_IN_THE_SUITE`) and a criterion that computes or parses, the edge probe also sends each
text field a value holding separators (read back as sent) and each number a decimal that is not round, zero and a
negative number (never a 5xx). A malformed record is the unparsable body the probe already sends. Off, or with no such
criterion, the probe's requests are as before.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.acceptance import edge_probe as ep
from app.acceptance import interface_contract as ic
from app.acceptance import junit, suite
from app.acceptance.criteria import Criterion

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
LINES = ["AC-1 POST /items -> 201, 400", "AC-2 GET /items -> 200", "AC-3 GET /items/{itemId} -> 200, 404"]
BODIES = [{"name": "milk", "quantity": 2, "total": 3.5}]


class _Items(BaseHTTPRequestHandler):
    """An items service; `broken` cuts a name at its first comma and divides the total by the quantity unchecked."""

    broken = False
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

    def handle_one_request(self):  # an exception answers 500, as a framework does
        try:
            super().handle_one_request()
        except Exception:  # noqa: BLE001
            self._answer(500, {"error": "boom"})

    def do_GET(self):  # noqa: N802
        records = type(self).records
        if self.path.rstrip("/") == "/items":
            return self._answer(200, [{"id": k, **v} for k, v in sorted(records.items())])
        part = self.path.rstrip("/").split("/")[-1]
        found = int(part) if part.isdigit() else None
        if found not in records:
            return self._answer(404, {"error": "no such item"})
        return self._answer(200, {"id": found, **records[found]})

    def do_POST(self):  # noqa: N802
        cls = type(self)
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("content-length") or 0)) or b"null")
        except ValueError:
            return self._answer(400, {"error": "body"})
        name, quantity, total = (body.get(k) if isinstance(body, dict) else None for k in ("name", "quantity", "total"))
        if not (isinstance(name, str) and name.strip()) or type(quantity) is not int or isinstance(total, bool) \
                or not isinstance(total, (int, float)):
            return self._answer(400, {"error": "fields"})
        if cls.broken:
            name = name.split(",")[0]
            each = total / quantity  # zero answers 500
        else:
            if quantity <= 0:
                return self._answer(400, {"error": "quantity"})
            each = total / quantity
        new = len(cls.records) + 1
        cls.records[new] = {"name": name, "quantity": quantity, "total": total, "each": each}
        return self._answer(201, {"id": new, **cls.records[new]})


def _probed(folder, *, broken: bool, awkward: bool):
    folder.mkdir()
    handler = type("Items", (_Items,), {"broken": broken, "records": {}})
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        cases = ep.edge_cases(ic.parse(LINES)[0], BODIES, awkward=awkward)
        (folder / "test_probe.py").write_text(ep.pytest_edge_checks(cases, None))
        (folder / "conftest.py").write_text(
            f"import pytest\n\n@pytest.fixture\ndef base_url():\n    return 'http://127.0.0.1:{server.server_port}'\n")
        env = {**os.environ, "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"}
        subprocess.run([sys.executable, "-m", "pytest", "test_probe.py", "-q", "-p", "no:cacheprovider", "-o", "addopts=",
                        "--junitxml=report.xml"], cwd=folder, capture_output=True, text=True, env=env, timeout=300)
        report = junit.read(folder / "report.xml")
        return report, {(case["what"], found["kind"]) for test in report.tests
                        if (case := ep._the_case_of(test, cases)) and (found := ep.what_the_test_found(test))}
    finally:
        server.shutdown()


def test_a_product_that_cuts_a_text_at_its_separator_or_fails_on_zero_is_found(tmp_path):
    report, found = _probed(tmp_path / "broken", broken=True, awkward=True)

    assert report.found
    assert (f"with `name` holding a comma, a semicolon, a quote and a bar (`{ep.TEXT_WITH_SEPARATORS}`)",
            "not_kept") in found
    assert ("with `quantity` zero", "server_error") in found


def test_a_product_that_keeps_every_invariant_passes_the_awkward_data(tmp_path):
    report, found = _probed(tmp_path / "kept", broken=False, awkward=True)

    assert report.found and found == set()
    asked = [t.name for t in report.tests]
    assert any("`total` a decimal that is not round (19.99)" in name for name in asked)
    assert any("`quantity` a negative number (-1)" in name for name in asked)


def test_without_awkward_data_the_probe_sends_none_of_it():
    ids = " ".join(case["id"] for case in ep.edge_cases(ic.parse(LINES)[0], BODIES))

    assert "separators" not in ids and "not round" not in ids and " zero" not in ids


@pytest.mark.parametrize("switch, criterion, asked", [
    pytest.param("on", "It answers the total of the items' prices", True, id="on, a criterion that computes"),
    pytest.param("off", "It answers the total of the items' prices", False, id="off"),
    pytest.param("on", "An item can be deleted", False, id="on, no criterion computes or parses"),
])
def test_awkward_data_is_sent_only_when_asked_of_the_suite_and_a_criterion_computes(tmp_path, monkeypatch, switch,
                                                                                    criterion, asked):
    monkeypatch.delenv("SWITCH_OVERRIDES_FROM_SETTINGS", raising=False)
    monkeypatch.setenv("AWKWARD_DATA_IN_THE_SUITE", switch)
    suite.save_criteria(tmp_path, [Criterion("AC-1", criterion, "brief")])

    assert ep.awkward_data_is_asked(tmp_path) is asked


def test_the_defect_says_what_a_product_does_with_awkward_data():
    case = {"method": "POST", "shown": "/items", "what": "with `quantity` zero", "list": "/items"}

    text = ep.edge_description([(case, {"kind": "server_error", "status": 500, "said": "boom"})])

    assert "a number that is a decimal not round, zero or negative" in text and not BANNED.search(text)
