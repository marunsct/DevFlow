"""The edge probe follows what the specification says of a value a field cannot hold (M2.30, M2.48).

Measured on one batch of runs: the specification said a text field sent a number, a list or an object "is stored as an
empty text, never refused", or that a time the server sets "is ignored" when a client sends it; the probe asked for a
refusal, and the product changed sides with every fix, two runs being planned again for it.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.acceptance import edge_probe as ep
from app.acceptance import interface_contract as ic
from app.acceptance import junit

CONTRACT = ["AC-1 POST /notes -> 201 or 400", "AC-2 PUT /notes/{id} -> 200 or 400", "AC-3 GET /notes/{id} -> 200",
            "AC-4 PUT /notes/{id}/stars -> 200 or 400"]
BODIES = [{"title": "Milk", "body": "two", "written_at": "2024-03-09", "stars": 3}]


def _accepted(field: str, form: str, holds: dict, path: str = "/notes"):
    case = next(c for c in ep.edge_cases(ic.parse(CONTRACT)[0], BODIES)
                if c["shown"] == path and c["field"] == field and c["form"] == form)
    return case, {"kind": "accepted_invalid", "status": 201, "said": "{}", "holds": holds}


def _stands(finding, *statements: str) -> bool:
    return bool(ep.those_the_specification_does_not_settle([finding], list(statements)))


@pytest.mark.parametrize("statement", [
    "AC-15: an omitted or non-string `body` is stored and returned as `\"\"`, so every note has all its keys.",
    "`body` string, optional; a non-string `body` is stored as `\"\"` rather than refused, since the brief's only refusal "
    "rule is the title's.",
    "`body` absent, null or not a string on `POST /notes`: not an error - it is stored as the empty string.",
    "`title` (string, required, refused when absent, not a string, or empty) and `body` (string, optional; absent or "
    "non-string becomes `\"\"`).",
    "a `body` that is not text is stored as \"\" and never refused -> 201",
    "When the request omits `body`, or gives it as anything other than a JSON string, it is stored as the empty string.",
], ids=["a-criterion", "rather-than-refused", "not-an-error", "beside-another-field-s-refusal", "never-refused", "anything-other-than"])
@pytest.mark.parametrize("form", ["list", "object"])
def test_a_value_the_specification_says_is_taken_is_no_finding(statement, form) -> None:
    assert not _stands(_accepted("body", form, {"body": ""}), statement)


@pytest.mark.parametrize("statement", [
    "A `written_at` key in the request body is ignored; only `title` and `body` are read.",
    "reads only `title` and `body` (a supplied `written_at` is ignored), then checks the title",
    "`written_at` is set by the server at the moment of the write.",
])
@pytest.mark.parametrize("form", ["list", "impossible date", "not a date"])
def test_a_field_the_server_sets_or_ignores_is_held_to_no_refusal(statement, form) -> None:
    assert not _stands(_accepted("written_at", form, {"written_at": "2027-01-02T06:25:58Z"}), statement)


@pytest.mark.parametrize("field, form, statements", [
    ("body", "list", []),
    ("body", "list", ["`body` string, optional, default `\"\"`."]),
    # The title's rule is not the body's, whichever comes first.
    ("body", "list", ["a non-string `title` is stored as its text; `body` is a string."]),
    ("title", "list", ["`title` is refused with 400 when it is not a string; a non-string `body` becomes `\"\"`."]),
    # It says both: nothing is settled.
    ("body", "list", ["a non-string `body` is stored as `\"\"`", "a present non-string `body` is refused with 400"]),
    # `body` is the field's name there, and the request's own body is not it.
    ("body", "list", ["`body` is a string.", "On `GET /notes` the parsed body is ignored, not refused."]),
    # Nothing is said of a date that does not exist.
    ("written_at", "impossible date", ["a `written_at` that is not a string is stored as null"]),
    ("written_at", "not a date", ["`written_at` is ignored when it is null."]),
], ids=["nothing-said", "only-the-type", "another-field-s-rule", "refused-beside-another-s", "both-said",
        "the-request-s-body", "a-date-not-spoken-of", "ignored-only-sometimes"])
def test_a_value_the_specification_does_not_speak_for_is_still_a_finding(field, form, statements) -> None:
    assert _stands(_accepted(field, form, {field: "['two']"}), *statements)


def test_a_write_that_does_not_take_the_field_is_held_to_no_refusal_of_it() -> None:
    part = "/notes/{id}/stars"
    assert not _stands(_accepted("title", "list", {}, part))
    assert not _stands(_accepted("title", "list", {"title": "Milk"}, part))
    assert _stands(_accepted("stars", "list", {"stars": "[3]"}, part))
    # A write of the whole record that keeps the old value and says it was changed still loses what was sent.
    assert _stands(_accepted("title", "list", {"title": "Milk"}, "/notes/{id}"))


class _Notes(BaseHTTPRequestHandler):
    """Stores a body that is not text as an empty text, and a title of any type as its text."""

    def log_message(self, *args):
        pass

    def do_POST(self):  # noqa: N802
        try:
            sent = json.loads(self.rfile.read(int(self.headers.get("content-length") or 0)))
        except ValueError:
            sent = None
        title = sent.get("title") if isinstance(sent, dict) else None
        status, answer = (400, {"error": "title"}) if not title else (201, {
            "id": 1, "title": str(title), "body": sent["body"] if isinstance(sent.get("body"), str) else ""})
        raw = json.dumps(answer).encode()
        self.send_response(status)
        self.send_header("content-length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def test_the_probe_of_a_running_product_keeps_only_what_its_specification_does_not_say(tmp_path) -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Notes)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        cases = ep.edge_cases(ic.parse(["AC-1 POST /notes -> 201 or 400"])[0], [{"title": "Milk", "body": "two"}])
        (tmp_path / "test_probe.py").write_text(ep.pytest_edge_checks(cases, None))
        (tmp_path / "conftest.py").write_text(
            f"import pytest\n\n@pytest.fixture\ndef base_url():\n    return 'http://127.0.0.1:{server.server_port}'\n")
        subprocess.run([sys.executable, "-m", "pytest", "test_probe.py", "-q", "-p", "no:cacheprovider", "-o", "addopts=",
                        "--junitxml=report.xml"], cwd=tmp_path, capture_output=True, timeout=300,
                       env={**os.environ, "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"})
        report = junit.read(tmp_path / "report.xml")
    finally:
        server.shutdown()
    found = [(ep._the_case_of(test, cases), finding) for test in report.tests
             if (finding := ep.what_the_test_found(test)) is not None]
    assert {case["field"] for case, _ in found} == {"title", "body"}

    kept = ep.those_the_specification_does_not_settle(found, ["a non-string `body` is stored as an empty text"])

    assert {case["field"] for case, _ in kept} == {"title"}
