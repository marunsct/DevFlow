"""The scorer's service fixture takes all a service writes: a product that logs much is not stopped by the scorer.

Measured: the fixtures captured the service's output in a pipe nothing read. A service that logged each request
blocked on the full pipe, every later request timed out, and two cases the product handled were scored as lost.
"""
from __future__ import annotations

import importlib.util
import inspect
import sys
from pathlib import Path

import pytest

BENCHMARKS = Path(__file__).resolve().parents[1] / "benchmarks"
FIXTURES = sorted(path for path in BENCHMARKS.glob("*/*/conftest.py") if "class Service" in path.read_text())

#: Writes far more than a pipe holds before it listens, then answers every request.
PRODUCT = f"""exec {sys.executable} -c '
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
print("request logged\\n" * 20000, flush=True)
class Answers(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()
HTTPServer(("127.0.0.1", int(os.environ["PORT"])), Answers).serve_forever()
'
"""


@pytest.mark.parametrize("fixtures", FIXTURES, ids=lambda path: f"{path.parts[-3]}-{path.parts[-2]}")
def test_a_service_that_writes_more_than_a_pipe_holds_still_starts(fixtures, tmp_path, monkeypatch):
    (tmp_path / "start.sh").write_text(PRODUCT)
    monkeypatch.setenv("PRODUCT_DIR", str(tmp_path))
    spec = importlib.util.spec_from_file_location(f"scorer_{fixtures.parts[-3].replace('-', '_')}", fixtures)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    # The later fixtures are given their log file; the earlier ones keep their own.
    wants_a_log = "log" in inspect.signature(module.Service).parameters
    service = module.Service(tmp_path / "data", *([tmp_path / "service.log"] if wants_a_log else []))

    try:
        service.start()
        assert service.process.poll() is None
    finally:
        service.stop()
