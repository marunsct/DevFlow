"""A setup replayed from the library starts this product, on this stack's framework.

Measured on two runs of one brief: the setup held a stub of another product on the language's own HTTP server, kept
under the framework's name after it had proved there. Every stage was told the stub is what the product serves, while
the start script ran the team's own file, and the delivered report advised removing the real application. At release a
default added for a setting only the stub reads broke the product's own test, and the harness set the test aside.
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from app.stacks import contract, custom_setup, release_docs
from app.stacks.custom_setup import PROVEN_SETUP

STUB = ('"""A service on the standard library\'s server: no falcon here."""\n'
        "from http.server import HTTPServer\n\n\ndef create_server(port):\n    return HTTPServer(('', port), None)\n")
REAL = "import falcon\n\n\ndef create_app():\n    app = falcon.App()\n    return app\n"
DECLARATION = {
    "kind": "http_api", "language": "python", "unit_test": ["pytest", "tests"], "acceptance_test": ["pytest", "acceptance"],
    "unit_report": "u.xml", "acceptance_report": "a.xml", "unit_dir": "tests", "acceptance_dir": "acceptance",
    "unit_pattern": "test_*.py", "acceptance_pattern": "test_*.py", "kept_files": ["pytest.ini", "start.sh"],
    "smoke_files": ["tests/test_smoke.py"], "layer": "python-http-api",
}


def _stack(framework: str):
    return SimpleNamespace(language="Python 3", framework=framework, frontend_framework="", testing_framework="pytest")


@pytest.fixture
def library(tmp_path, monkeypatch):
    monkeypatch.setenv("PROVEN_SETUP_LIBRARY", str(tmp_path / "library"))
    (tmp_path / "library").mkdir()
    return tmp_path / "library"


def _replayable(application: str) -> dict:
    return {"declaration": json.dumps(DECLARATION),
            "files": {"pytest.ini": "[pytest]\n", "start.sh": "#!/bin/sh\nexec python -m {{package}}.main\n",
                      "{{package}}/main.py": application, "requirements.txt": "# no falcon: nothing to install\n"}}


def _kept(library, stack, application: str) -> None:
    (library / f"{custom_setup.library_key(stack)}.json").write_text(
        json.dumps({"format": custom_setup.ENTRY_FORMAT, **_replayable(application)}))


def test_a_setup_whose_application_does_not_use_the_framework_is_not_replayed(library, tmp_path):
    _kept(library, _stack("Falcon"), STUB)

    assert custom_setup.replay(tmp_path / "notes-api", _stack("Falcon"), kind="http_api") == []


def test_a_setup_on_the_framework_is_replayed(library, tmp_path):
    _kept(library, _stack("Falcon"), REAL)

    assert "notes_api/main.py" in custom_setup.replay(tmp_path / "notes-api", _stack("Falcon"), kind="http_api")


@pytest.mark.parametrize("framework", ["none", "Python standard library http.server", "Plain Python"])
def test_a_stack_with_no_framework_takes_the_setup_without_one(library, tmp_path, framework):
    _kept(library, _stack(framework), STUB)

    assert custom_setup.replay(tmp_path / "notes-api", _stack(framework), kind="http_api")


def test_a_setup_is_not_kept_under_the_name_of_a_framework_it_does_not_use(library):
    custom_setup.remember(_stack("Falcon"), _replayable(STUB), project="notes-api")
    assert list(library.glob("*.json")) == []

    custom_setup.remember(_stack("Falcon"), _replayable(REAL), project="notes-api")
    assert len(list(library.glob("*.json"))) == 1


# --- the served file is the one the start script runs ---

def _workspace(tmp_path, start: str, files: dict[str, str]):
    setup = {**DECLARATION, "install": [], "kept": {}}
    pack = custom_setup.pack_from({"pack": PROVEN_SETUP, "setup": setup})
    contract.write(tmp_path, pack, "notes-api", "Notes", "notes_api", extra={"setup": setup})
    for name, text in {"start.sh": start, "notes_api/main.py": STUB, **files}.items():
        path = tmp_path / "notes-api" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return tmp_path


@pytest.mark.parametrize(("command", "served"), [
    ("exec .venv/bin/python server.py", "server.py"),
    ("exec .venv/bin/python -m notes_api.service", "notes_api/service.py"),
    ("exec gunicorn --bind 127.0.0.1:8000 notes_api.service:app", "notes_api/service.py"),
    ("# was: exec python server.py\nexec python -m notes_api.main", "notes_api/main.py"),
    ("exec some-program", "notes_api/main.py"),
])
def test_every_stage_is_told_the_file_the_start_script_runs(tmp_path, command, served):
    from app.agents.shared_facts import facts_from_the_workspace

    root = _workspace(tmp_path, f"#!/bin/sh\n{command}\n", {"server.py": REAL, "notes_api/service.py": REAL})

    [line] = [line for line in facts_from_the_workspace(root, built=False) if "What the product serves" in line]
    assert f": `notes-api/{served}`. " in line


# --- the harness's own edit at release gives way to the product's test ---

SERVICE = 'import os\nos.environ["DATA_DIR"]\n'


def test_a_start_file_default_that_breaks_a_unit_test_is_taken_back(tmp_path):
    start = "#!/bin/sh\nexec python3 server.py\n"
    root = _workspace(tmp_path, start, {"server.py": SERVICE})
    script = root / "notes-api" / "start.sh"

    def failing() -> list[str]:
        return [] if script.read_text() == start else ["test_the_start_file_is_two_lines"]

    release_docs.default_the_start_unless_a_test_breaks(root, failing)
    release_docs.complete_the_handoff(root)

    assert script.read_text() == start
    assert release_docs.what_the_start_was_given(root) == []


def test_a_start_file_default_that_breaks_nothing_stays(tmp_path):
    root = _workspace(tmp_path, "#!/bin/sh\nexec python3 server.py\n", {"server.py": SERVICE})

    release_docs.default_the_start_unless_a_test_breaks(root, lambda: [])

    assert "DATA_DIR" in (root / "notes-api" / "start.sh").read_text()
    assert release_docs.what_the_start_was_given(root)


def test_the_unit_tests_are_not_run_again_when_the_start_file_needs_nothing(tmp_path):
    root = _workspace(tmp_path, "#!/bin/sh\nexec python3 server.py\n", {"server.py": "print(1)\n"})
    asked: list[int] = []

    release_docs.default_the_start_unless_a_test_breaks(root, lambda: asked.append(1) or [])

    assert asked == []
