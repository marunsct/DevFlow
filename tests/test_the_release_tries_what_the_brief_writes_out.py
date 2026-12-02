"""At release the delivered product is tried against what the brief itself writes out (launch plan L7, phase 1).

Measured: 13% of "delivered" runs in 14 days had lost a hidden test or a brief edge that nothing at release looked
for, because every check read the specification or the criteria. A text library whose brief says each run of any
other characters becomes a single hyphen kept underscores; a notes service whose brief says a refused write stores
nothing stored one. The checks read the brief alone, try only what it writes out literally, and skip anything vague.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest

from app import completion_verdict
from app.acceptance import brief_checks as bc
from app.acceptance import suite
from app.stacks import contract

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

LIBRARY_BRIEF = """# Product Brief: Text helpers

## Interface
- A Python package named `textkit`, used as `import textkit`.
- `textkit.slugify(text)` returns the text's letters and digits in lower case, with each run of any other characters turned into a single hyphen and no hyphen at either end: `slugify("Hello, World!")` is `"hello-world"`.
- `textkit.word_count(text)` returns the number of words: `word_count("a  b\\nc")` is 3 and `word_count("")` is 0.
- `textkit.truncate(text, limit)` shortens a text nicely; a limit below 1 raises an error.
"""

SERVICE_BRIEF = """# Product Brief: Notes API

## Interface
- JSON over HTTP. A note is `{"id": <integer>, "title": <string>, "body": <string>}`.
- `POST /notes` with `{"title": ..., "body": ...}` creates a note and answers 201 with the note.
- `GET /notes` answers 200 with a JSON array of every note.
- `GET /notes/{id}` answers 200 with the note, or 404 when there is none.
- A title that is missing or empty is refused with 400 or 422, and nothing is stored.
- `GET /health` answers 200.
"""

#: The text library: right, keeping underscores, or contradicting the brief's own example.
RIGHT_SLUGIFY = "re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')"
KEEPS_UNDERSCORES = "re.sub(r'[^\\w]+', '-', text.lower()).strip('-')"
KEEPS_SPACES_AS_UNDERSCORES = "re.sub(r'[^a-z0-9]+', '_', text.lower()).strip('_')"


def _a_library(tmp_path, monkeypatch, slugify: str) -> Path:
    package = tmp_path / "lib" / "textkit"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text(
        "import re\n\n"
        f"def slugify(text):\n    return {slugify}\n\n"
        "def word_count(text):\n    return len(text.split())\n")
    monkeypatch.setattr(contract, "the_pack", lambda root: (
        SimpleNamespace(kind="library", language="python", probe_runner=""), {"project": "lib", "package": "textkit"}))
    return tmp_path


def _run_here(root: Path):
    """The call program run as a process in the project folder: the sandbox is the edge stubbed out."""

    def run(argv, folder):
        done = subprocess.run([sys.executable, *argv[1:]], cwd=root / folder, capture_output=True, text=True,
                              timeout=60)
        return {"returncode": done.returncode, "stdout": done.stdout, "stderr": done.stderr}

    return run


def test_a_library_keeping_underscores_is_noted_with_the_member_tried(tmp_path, monkeypatch):
    root = _a_library(tmp_path, monkeypatch, KEEPS_UNDERSCORES)

    gaps = bc.what_the_brief_checks_find(root, LIBRARY_BRIEF, call_runner=_run_here(root))

    assert len(gaps) == 1
    assert gaps[0].startswith("Brief check, noted: the brief says `textkit.slugify(text)` returns")
    assert '`slugify("a_b")`, the product answered `"a_b"` where the rule gives `"a-b"`' in gaps[0]
    assert completion_verdict.verdict(gaps) == completion_verdict.DELIVERED
    assert not BANNED.search(gaps[0].replace(LIBRARY_BRIEF, ""))


def test_a_library_contradicting_the_brief_s_own_example_blocks(tmp_path, monkeypatch):
    root = _a_library(tmp_path, monkeypatch, KEEPS_SPACES_AS_UNDERSCORES)

    gaps = bc.what_the_brief_checks_find(root, LIBRARY_BRIEF, call_runner=_run_here(root))

    assert gaps == ['Brief check: the brief says `slugify("Hello, World!")` is `"hello-world"`; '
                    'the product answered `"hello_world"`.']
    assert completion_verdict.verdict(gaps) == completion_verdict.NOT_DELIVERABLE


def test_a_library_doing_what_the_brief_writes_out_has_no_gap(tmp_path, monkeypatch):
    root = _a_library(tmp_path, monkeypatch, RIGHT_SLUGIFY)

    assert bc.what_the_brief_checks_find(root, LIBRARY_BRIEF, call_runner=_run_here(root)) == []


def test_only_calls_and_results_written_out_are_read_from_the_brief():
    checks = bc.call_checks(LIBRARY_BRIEF, "textkit")

    tried = [(c["call"]["name"], c["call"]["args"], c["expect"], c["own"]) for c in checks]
    assert tried == [
        ("slugify", ["Hello, World!"], {"value": "hello-world"}, True),
        ("slugify", ["a_b"], {"value": "a-b"}, False),
        ("slugify", ["v1.2"], {"value": "v1-2"}, False),
        ("slugify", ["a _ b"], {"value": "a-b"}, False),
        ("word_count", ["a  b\nc"], {"value": 3}, True),
        ("word_count", [""], {"value": 0}, True),
    ]


@pytest.mark.parametrize("statement", [
    "- `slugify(text)` returns a slug of the text.",  # no literal argument
    "- `slugify(\"A B\")` is `a-b`.",  # a bare word is never taken for a text
    "- `slugify(\"A B\")` is 3 or more characters long.",  # a number that is not the whole result
    "- `slugify(\"A B\")` is probably `\"a-b\"` on most systems.",  # a hedge between the verb and the result
    "- `slugify(\"A B\")` is not `\"a b\"`.",
], ids=["no literal argument", "a bare word", "a number in a sentence", "a hedge", "a negation"])
def test_a_vague_statement_is_skipped_never_guessed(statement):
    assert bc.call_checks("## Interface\n" + statement) == []


def test_a_rule_that_keeps_underscores_is_not_tried_on_an_underscore():
    brief = ("## Interface\n- `slug(text)` keeps letters and digits and underscores; any other characters become a "
             "single hyphen: `slug(\"a b\")` is `\"a-b\"`.\n")

    members = [c["call"]["args"][0] for c in bc.call_checks(brief) if not c["own"]]

    assert "a_b" not in members and "v1.2" in members


def test_a_brief_s_requests_are_read_with_their_stated_outcomes():
    cases, left = bc.request_cases(SERVICE_BRIEF)

    assert [(c["kind"], c["method"], c["path"], c["form"], c["expect"], c["list"], c["own"]) for c in cases] == [
        ("create", "POST", "/notes", "", [201], "", False),
        ("status", "GET", "/notes", "", [200], "", True),
        ("status", "GET", "/health", "", [200], "", True),
        ("refusal", "POST", "/notes", "missing", [400, 422], "/notes", False),
        ("refusal", "POST", "/notes", "empty", [400, 422], "/notes", False),
    ]
    assert [reason for _, reason in left] == ["its route takes a value the brief does not write out"]


class _Notes(BaseHTTPRequestHandler):
    """A notes service kept in memory; each flag is one way of answering otherwise than the brief says."""

    stores_refused = False  # a create refused for its empty title is stored all the same
    wraps_the_list = False  # the list is answered as {"notes": [...]}, not a JSON array
    records: list = []

    def log_message(self, *args):  # noqa: D401 - quiet
        pass

    def _answer(self, status, body=None):
        raw = json.dumps(body).encode() if body is not None else b""
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):  # noqa: N802
        cls = type(self)
        if self.path == "/health":
            return self._answer(200, {"ok": True})
        if self.path == "/notes":
            return self._answer(200, {"notes": cls.records} if cls.wraps_the_list else cls.records)
        return self._answer(404, {"error": "none"})

    def do_POST(self):  # noqa: N802
        cls = type(self)
        body = json.loads(self.rfile.read(int(self.headers.get("content-length") or 0)) or b"null")
        record = {"id": len(cls.records) + 1, "title": body.get("title"), "body": body.get("body")}
        if not body.get("title"):
            if cls.stores_refused:
                cls.records.append(record)
            return self._answer(400, {"error": "title"})
        cls.records.append(record)
        return self._answer(201, record)


def _a_service(tmp_path, monkeypatch, **faults):
    """A project on a pytest-probed pack whose probe runner runs here, against an in-memory service with `faults`."""
    handler = type("Notes", (_Notes,), {"records": [], **faults})
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    project = tmp_path / "app"
    (project / "acceptance").mkdir(parents=True)
    (project / "acceptance" / "conftest.py").write_text(
        f"import pytest\n\n@pytest.fixture\ndef base_url():\n    return 'http://127.0.0.1:{server.server_port}'\n")
    monkeypatch.setattr(contract, "the_pack", lambda root: (
        SimpleNamespace(kind="service", language="python", probe_runner="pytest"), {"project": "app"}))

    def run(argv, category, folder):
        env = {**os.environ, "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"}
        done = subprocess.run([sys.executable, *argv[1:], "-o", "addopts="], cwd=tmp_path / folder,
                              capture_output=True, text=True, env=env, timeout=300)
        return {"returncode": done.returncode, "stdout": done.stdout, "stderr": done.stderr}

    return server, run


def test_a_refused_write_that_stores_a_note_is_noted(tmp_path, monkeypatch):
    server, run = _a_service(tmp_path, monkeypatch, stores_refused=True)
    try:
        gaps = bc.what_the_brief_checks_find(tmp_path, SERVICE_BRIEF, runner=run)
    finally:
        server.shutdown()

    assert len(gaps) == 2
    assert all(gap.startswith("Brief check, noted: the brief says A title that is missing or empty is refused with "
                              "400 or 422, and nothing is stored; the product answered 400 to `POST /notes`")
               for gap in gaps)
    assert "with `title` empty, yet `GET /notes` then listed" in gaps[1]
    assert completion_verdict.verdict(gaps) == completion_verdict.DELIVERED
    assert not any(BANNED.search(gap) for gap in gaps)


def test_a_list_answered_otherwise_than_the_brief_writes_blocks(tmp_path, monkeypatch):
    server, run = _a_service(tmp_path, monkeypatch, wraps_the_list=True)
    try:
        gaps = bc.what_the_brief_checks_find(tmp_path, SERVICE_BRIEF, runner=run)
    finally:
        server.shutdown()

    assert len(gaps) == 1
    assert gaps[0].startswith("Brief check: the brief says `GET /notes` answers 200 with a JSON array of every note; "
                              "the product answered `GET /notes` with 200 (`{\"notes\": [")
    assert gaps[0].endswith("), not a JSON array.")
    assert completion_verdict.verdict(gaps) == completion_verdict.NOT_DELIVERABLE


def test_a_service_answering_as_the_brief_writes_has_no_gap_and_its_coverage_is_kept(tmp_path, monkeypatch):
    server, run = _a_service(tmp_path, monkeypatch)
    try:
        gaps = bc.what_the_brief_checks_find(tmp_path, SERVICE_BRIEF, runner=run)
    finally:
        server.shutdown()

    assert gaps == []
    kept = json.loads((tmp_path / ".harness" / "contract-probe.json").read_text())["brief_checks"]
    assert kept["requests"] == 5 and kept["tried"] == 5 and kept["found"] == 0


def test_no_brief_known_tries_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(suite, "_state", lambda root: {})

    assert bc.what_the_brief_checks_find(tmp_path, "") == []


@pytest.mark.skipif(shutil.which("node") is None, reason="no node to read the spec")
def test_the_playwright_spec_is_javascript_node_can_read(tmp_path):
    cases, _ = bc.request_cases(SERVICE_BRIEF)
    spec = bc.playwright_brief_checks(cases, {"signup": "/signup", "signin": "/signin", "body": {"username": "a",
                                                                                                "password": "b"}})
    (tmp_path / "brief.spec.mjs").write_text(spec)

    done = subprocess.run(["node", "--check", str(tmp_path / "brief.spec.mjs")], capture_output=True, text=True)

    assert done.returncode == 0, done.stderr


def test_the_gap_texts_carry_none_of_the_banned_words():
    texts = [bc.BRIEF_CHECK, bc.BRIEF_CHECK_NOTED, bc.PLAIN_BODY_REFUSED, bc.SIGNED_IN_FIRST,
             bc.request_finding({"kind": "create", "method": "POST", "path": "/x", "said": "s", "own": False},
                                {"status": 400, "said": "no"})]
    assert not any(BANNED.search(text) for text in texts)
