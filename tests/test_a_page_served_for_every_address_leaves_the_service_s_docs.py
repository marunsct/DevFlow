"""A page served for every address must not take the documentation and schema the service's framework serves (LF.2143).

Measured on a medium run of a page beside its own service: the page's middleware was rewritten to answer every address
outside the service's prefix before any route ran. The framework's own documentation and schema paths - which the
brief, the README and the locked suite named - answered with the page, so the documented tests of them failed; the
contract held page lines only, so the foundation smoke asked nothing. Where the pack says its framework serves such
paths (`StackPack.generated_docs`) and the product's documents or suite name one, the smoke asks it beside the page and
fails when the page's own document answers; the release asks it again. The product here is a small server on a local
port, smoked through the pytest module the smoke writes, the way its other tests run it.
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
from types import SimpleNamespace

import pytest

from workflow_nodes import a_test_round, reported

from app.acceptance import foundation_smoke as smoke
from app.acceptance import interface_contract as ic
from app.acceptance import probes_at_release, suite
from app.acceptance.criteria import Criterion
from app.graph import start_first
from app.stacks import contract
from app.stacks.packs import _fullstack, fullstack_frameworks

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

#: The pack fact under test: what the page-with-its-service pack's framework serves by itself.
GENERATED = fullstack_frameworks.REACT_FASTAPI.generated_docs

PAGE = b"<!doctype html><html lang='en'><head><title>Notes</title></head><body><div id='root'></div></body></html>"
DOCS_PAGE = b"<!doctype html><html><head><title>Service - documentation</title></head><body>docs</body></html>"
SCHEMA = {"openapi": "3.1.0", "paths": {"/api/health": {"get": {}}}}

#: As on that run: the contract names page controls only.
PAGE_LINES = ['AC-1 page /register textbox "Username"', 'AC-1 page /login textbox "Email"']
#: A contract with a route of the service too.
WITH_A_ROUTE = [*PAGE_LINES, "AC-2 GET /api/health -> 200"]
CRITERIA = [Criterion("AC-1", "A visitor makes an account and signs in on the page.", "brief"),
            Criterion("AC-2", "The service answers its health route.", "brief"),
            Criterion("AC-3", "The service's documentation is available.", "brief")]
README = "# Notes\n\nInteractive documentation of the service is at `http://localhost:8000/docs`.\n"
SUITE_FILE = ("import { test, expect } from '@playwright/test';\n\n"
              "test('[AC-3] the schema lists the health route', async ({ request }) => {\n"
              "  const answer = await request.get('/openapi.json');\n"
              "  expect(answer.ok()).toBeTruthy();\n});\n")


class _Product(BaseHTTPRequestHandler):
    """A page beside its service. `page_first`: the page answers every address outside `/api` before any route."""

    page_first = False

    def log_message(self, *args):  # noqa: D401 - quiet
        pass

    def _answer(self, status, raw, kind):
        self.send_response(status)
        self.send_header("content-type", kind)
        self.send_header("content-length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):  # noqa: N802
        path = self.path.split("?", 1)[0]
        if type(self).page_first and not path.startswith("/api"):
            return self._answer(200, PAGE, "text/html")
        if path == "/api/health":
            return self._answer(200, json.dumps({"status": "ok"}).encode(), "application/json")
        if path == "/docs":
            return self._answer(200, DOCS_PAGE, "text/html")
        if path == "/openapi.json":
            return self._answer(200, json.dumps(SCHEMA).encode(), "application/json")
        if not path.startswith("/api"):
            # What no route answered is the page: it routes on the client.
            return self._answer(200, PAGE, "text/html")
        self._answer(404, b'{"detail": "Not Found"}', "application/json")


def _a_product(tmp_path, monkeypatch, *, page_first, lines=PAGE_LINES, readme=README, suite_file=SUITE_FILE):
    project = tmp_path / "app"
    (project / "acceptance").mkdir(parents=True)
    (project / "test-results").mkdir()
    handler = type("Product", (_Product,), {"page_first": page_first})
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    (project / "acceptance" / "conftest.py").write_text(
        f"import pytest\n\n@pytest.fixture\ndef base_url():\n    return 'http://127.0.0.1:{server.server_port}'\n")
    (project / "README.md").write_text(readme)
    (project / "acceptance" / "api-docs.spec.js").write_text(suite_file)
    # The pack's own facts; its runner is the pytest one, which runs here without a browser.
    pack = SimpleNamespace(probe_runner="pytest", kind="fullstack", generated_docs=GENERATED,
                           acceptance_dir="acceptance", acceptance_pattern="*.spec.js")
    monkeypatch.setattr(contract, "the_pack", lambda root: (pack, {"project": "app"}))
    suite.save_criteria(tmp_path, CRITERIA)
    ic.record_at_lock(tmp_path, lines)

    def run(argv, _kind, _project):
        env = {**os.environ, "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"}
        done = subprocess.run([sys.executable, *argv[1:], "-o", "addopts="], cwd=project, capture_output=True,
                              text=True, env=env, timeout=180)
        return {"returncode": done.returncode, "stdout": done.stdout}

    monkeypatch.setattr(suite, "_sandbox_runner", lambda root: run)
    monkeypatch.setattr(suite, "is_locked", lambda root: True)
    return SimpleNamespace(root=tmp_path, run=run, server=server)


@pytest.mark.parametrize("lines", [PAGE_LINES, WITH_A_ROUTE], ids=["page-lines-only", "with-a-route"])
def test_a_page_answering_the_documentation_fails_the_smoke_at_that_path(tmp_path, monkeypatch, lines):
    product = _a_product(tmp_path, monkeypatch, page_first=True, lines=lines)

    result = smoke.run(product.root)

    assert result is not None, "the smoke is asked where the documents name the service's documentation"
    assert (result.held, result.step, result.method, result.path, result.status) == (False, "docs", "GET", "/docs", 200)
    assert result.passed == ["start", "page"]
    defect = smoke.a_defect(result, "backend")
    assert defect.severity == "blocking"
    assert "`GET /docs` answered 200 with the very document the page answers" in defect.description
    assert "must answer only what no route of the service answered" in defect.description
    product.server.shutdown()


def test_a_page_that_answers_only_what_no_route_answered_holds(tmp_path, monkeypatch):
    product = _a_product(tmp_path, monkeypatch, page_first=False)

    result = smoke.run(product.root)

    assert result is not None and result.held is True and result.passed == ["start", "page", "docs"]
    product.server.shutdown()


def test_a_path_no_document_names_is_never_asked(tmp_path, monkeypatch):
    """A product may move or turn off its framework's own documentation: only a path its documents name is held."""
    product = _a_product(tmp_path, monkeypatch, page_first=True, lines=WITH_A_ROUTE,
                         readme="# Notes\n\nSee docs/technical_specification.md.\n", suite_file="// none\n")

    result = smoke.run(product.root)

    assert result is not None and result.held is True and "docs" not in result.passed
    assert smoke.run(product.root, docs_only=True) is None
    product.server.shutdown()


def test_the_round_raises_it_as_the_one_defect_fixed_first(tmp_path, monkeypatch):
    product = _a_product(tmp_path, monkeypatch, page_first=True)
    others = [reported("[AC-1] A visitor can sign in - the acceptance suite says this does not work yet.")]

    update, _ = a_test_round(product.root, others, patches={
        "app.graph.acceptance_nodes.suite.is_locked": lambda root: True,
        "app.acceptance.suite.is_locked": lambda root: True,
    })

    defects = update["remediation"].defects
    smoked = [d for d in defects if smoke.is_a_smoke_defect(d)]
    assert len(smoked) == 1 and "`GET /docs`" in smoked[0].description
    assert start_first.held_back(defects) == {at for at, d in enumerate(defects) if not smoke.is_a_smoke_defect(d)}
    product.server.shutdown()


def test_the_release_asks_it_again_whatever_the_suite_said(tmp_path, monkeypatch):
    product = _a_product(tmp_path, monkeypatch, page_first=True)

    gaps = probes_at_release.what_the_probes_still_find(product.root, runner=product.run)

    taken = [g for g in gaps if "`GET /docs`" in g]
    assert len(taken) == 1 and taken[0].startswith(probes_at_release.STILL_FINDS + smoke.FOUNDATION_FAILS)
    product.server.RequestHandlerClass.page_first = False
    assert not [g for g in probes_at_release.what_the_probes_still_find(product.root, runner=product.run)
                if "`GET /docs`" in g]
    product.server.shutdown()


def test_a_documentation_path_is_named_only_as_an_address_of_its_own():
    texts = ["The specification is in /docs/technical_specification.md and docs/sprint_plan.md.",
             "Open http://localhost:8000/docs for the documentation.", "const a = await request.get('/openapi.json');"]

    assert smoke.the_docs_named(GENERATED, texts) == ["/docs", "/openapi.json"]
    assert smoke.the_docs_named(GENERATED, texts[:1]) == []
    assert smoke.the_docs_named(GENERATED, ["The schema is /openapi.jsonl."]) == []


def test_only_a_pack_whose_framework_serves_them_declares_documentation_paths():
    assert {"/docs", "/openapi.json"} <= set(fullstack_frameworks.REACT_FASTAPI.generated_docs)
    assert fullstack_frameworks.REACT_EXPRESS.generated_docs == ()
    assert _fullstack.FASTAPI_PAGE_LAST in fullstack_frameworks.VUE_FASTAPI.guide


def test_the_new_words_hold_no_product_words():
    failed = smoke.Result(held=False, step="docs", method="GET", path="/docs", status=200, said="<!doctype html>",
                          why=smoke.THE_PAGE_ANSWERED, passed=["start", "page"])
    defect = smoke.a_defect(failed, "backend")

    assert not BANNED.search(" ".join([defect.description, defect.reproduction_steps, defect.expected_behavior,
                                       defect.actual_behavior, _fullstack.FASTAPI_PAGE_LAST]))


@pytest.mark.skipif(shutil.which("node") is None, reason="no node to read the spec")
def test_the_playwright_spec_with_documentation_paths_is_javascript_node_can_read(tmp_path):
    plan, _ = smoke.the_smoke(ic.parse(PAGE_LINES)[0], [], page="/", docs=["/docs", "/openapi.json"])
    (tmp_path / "smoke.spec.mjs").write_text(smoke.playwright_smoke([plan]))

    done = subprocess.run(["node", "--check", str(tmp_path / "smoke.spec.mjs")], capture_output=True, text=True)

    assert done.returncode == 0, done.stderr
