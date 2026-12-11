"""The creates the probe sends at once each carry their own name, so a store that merges a repeat is not called lossy.

Measured on a held-out pantry service whose brief says adding the same name to the same place adds to its quantity: the
probe sent sixteen identical creates, the product (correctly) merged them into one item, and the release called the
product one that loses writes made at the same moment.
"""
import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app.acceptance import concurrent_write_probe as cw
from app.acceptance import interface_contract as ic
from app.acceptance import junit

LINES = ["AC-1 POST /items -> 201", "AC-2 GET /items -> 200"]


class _Merging(BaseHTTPRequestHandler):
    """A store that merges a create with the same name into the record it already has, as a pantry's rule does."""

    records: dict = {}
    lock = threading.Lock()

    def log_message(self, *args):
        pass

    def _answer(self, status, body):
        raw = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):  # noqa: N802
        self._answer(200, [{"id": k, **v} for k, v in sorted(type(self).records.items())])

    def do_POST(self):  # noqa: N802
        body = json.loads(self.rfile.read(int(self.headers.get("content-length") or 0)) or b"{}")
        cls = type(self)
        with cls.lock:
            for key, record in cls.records.items():
                if record.get("name") == body.get("name"):
                    record["quantity"] = record.get("quantity", 0) + body.get("quantity", 0)
                    return self._answer(201, {"id": key, **record})
            new = len(cls.records) + 1
            cls.records[new] = body
        self._answer(201, {"id": new, **body})


def test_a_store_that_merges_a_repeat_is_not_called_lossy(tmp_path):
    handler = type("Store", (_Merging,), {"records": {}, "lock": threading.Lock()})
    server = type("Server", (ThreadingHTTPServer,), {"request_queue_size": 64})(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        lines = ic.parse(LINES)[0]
        asked, _ = cw.concurrent_write_checks(lines)
        body = {"name": "Milk", "quantity": 2}
        (tmp_path / "test_probe.py").write_text(cw.pytest_concurrent_write_checks(asked, lines, [body]))
        (tmp_path / "conftest.py").write_text(
            f"import pytest\n\n@pytest.fixture\ndef base_url():\n    return 'http://127.0.0.1:{server.server_port}'\n")
        env = {**os.environ, "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"}
        subprocess.run([sys.executable, "-m", "pytest", "test_probe.py", "-q", "-p", "no:cacheprovider", "-o", "addopts=",
                        "--junitxml=report.xml"], cwd=tmp_path, capture_output=True, text=True, env=env, timeout=120)
        report = junit.read(tmp_path / "report.xml")
    finally:
        server.shutdown()

    assert report.found and [t.outcome for t in report.tests] == ["passed"]
    # The probe's first create, then one item for each of the creates sent at once: the names differed, nothing merged.
    assert len(handler.records) == cw.AT_ONCE + 1


def test_the_browser_spec_varies_the_naming_field_too():
    lines = ic.parse(LINES)[0]
    asked, _ = cw.concurrent_write_checks(lines)
    spec = cw.playwright_concurrent_write_checks(asked, lines, [{"name": "Milk"}])
    assert "data: varied(number)" in spec
