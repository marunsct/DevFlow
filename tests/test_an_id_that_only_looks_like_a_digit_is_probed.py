"""An id route is asked with a character that passes a check for digits and converts to no number.

Measured on a product with every hidden test passing: `GET /notes/²` answered 500, because the character passes
`isdigit()` and fails `int()`. Its review had found it and rated it low; no probe asked, and the release did not say so.
Over 300 recent runs, four had it in their reviews, each with this very request.
"""
from __future__ import annotations

import re
import threading
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.acceptance import edge_probe, interface_contract

LINES = ["AC-1 GET /notes/{id} -> 200, 404", "AC-2 DELETE /notes/{id} -> 204, 404"]


class _Service(BaseHTTPRequestHandler):
    """Answers 404 to every id, after the digit check of the measured product."""

    def log_message(self, *args):
        pass

    def _answer(self):
        part = urllib.parse.unquote(self.path).rpartition("/")[2]
        try:
            status = 404 if not part.isdigit() or int(part) else 200
        except ValueError:
            status = 500
        self.send_response(status)
        self.send_header("content-length", "0")
        self.end_headers()

    do_GET = do_DELETE = _answer


@pytest.fixture
def service():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Service)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def _status(url: str, method: str) -> int:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        return opener.open(urllib.request.Request(url, method=method), timeout=10).status
    except urllib.error.HTTPError as refused:
        return refused.code


def test_a_digit_check_that_lets_through_what_no_conversion_takes_is_asked_for_on_every_id_route(service):
    cases = [case for case in edge_probe.edge_cases(interface_contract.parse(LINES)[0], []) if " at id " in f" {case['what']}"]

    failing = {(case["method"], case["what"]) for case in cases if _status(service + case["path"], case["method"]) >= 500}

    assert failing == {("GET", "at id `%C2%B2`"), ("DELETE", "at id `%C2%B2`")}


def test_the_defect_names_the_character_and_the_way_out():
    found = [({"method": "GET", "shown": "/notes/{id}", "what": "at id `%C2%B2`"}, {"kind": "server_error", "status": 500})]

    text = edge_probe.edge_description(found)

    assert "²" in text and "0 to 9" in text and "64 bits" not in text
    assert not re.search(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", text, re.I)


def test_a_defect_about_another_id_says_nothing_of_it():
    found = [({"method": "GET", "shown": "/notes/{id}", "what": "at id `-1`"}, {"kind": "server_error", "status": 500})]

    assert "²" not in edge_probe.edge_description(found)
