"""An HTTP service in Python, on FastAPI."""

from __future__ import annotations

from app.stacks import StackPack
from app.stacks.packs import _python
from app.stacks.packs import _sandbox as sandbox
from app.stacks.packs._service import DATA_FOLDER

REQUIREMENTS = """fastapi>=0.115
uvicorn>=0.30
"""

REQUIREMENTS_DEV = """pytest>=8
httpx>=0.27
pytest-timeout>=2
"""

MAIN = '''"""The service's HTTP interface."""

from fastapi import FastAPI

app = FastAPI(title="{{title}}")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
'''

CONFTEST = '''"""Starts the service for the acceptance suite. The harness owns this file.

The service runs as its own process, the way a user's client meets it, with
`PORT` and `DATA_DIR` set: a service that stores anything keeps it under
`DATA_DIR`. Every test file gets a service of its own with an empty `DATA_DIR`,
so records, counts and limits one file leaves never reach another; the tests of
one file share theirs, and `service.restart()` keeps it.
"""

import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

PROJECT = Path(__file__).resolve().parent.parent
LOG = PROJECT / "test-results" / "service.log"


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class Service:
    """The running service: its address, and a restart that keeps its data."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.port = _free_port()
        self.url = f"http://127.0.0.1:{self.port}"
        self._process = None

    def start(self) -> None:
        env = {**os.environ, "PORT": str(self.port), "DATA_DIR": str(self.data_dir)}
        # The way the brief starts it, when the project has its `start.sh`:
        # what the customer runs is what every test here proves starts.
        brief_s_way = ["sh", "start.sh"] if (PROJECT / "start.sh").is_file() else None
        # Everything the service prints goes to a file the harness reads when a test meets a server error: a
        # 500 says nothing about its cause, the traceback the service logged does. (A file, not a pipe: a pipe
        # nobody reads fills up and stops the service.)
        LOG.parent.mkdir(parents=True, exist_ok=True)
        self._log = open(LOG, "a", encoding="utf-8")
        self._process = subprocess.Popen(
            brief_s_way or [sys.executable, "-m", "uvicorn", "{{package}}.main:app",
             "--host", "127.0.0.1", "--port", str(self.port)],
            cwd=PROJECT, env=env, stdout=self._log, stderr=subprocess.STDOUT, text=True,
            start_new_session=True,
        )
        deadline = time.monotonic() + 30
        while True:
            try:
                with urllib.request.urlopen(f"{self.url}/health", timeout=1):
                    return
            except OSError:
                if self._process.poll() is not None or time.monotonic() > deadline:
                    self.stop()
                    output = LOG.read_text(encoding="utf-8", errors="replace") if LOG.is_file() else ""
                    pytest.fail(f"The service did not start:\\n{output[-3000:]}")
                time.sleep(0.2)

    def stop(self) -> None:
        # The whole group: a start script that runs the server as its child
        # would leave it serving the port after the script itself had gone.
        if self._process and self._process.poll() is None:
            try:
                os.killpg(self._process.pid, 15)
                self._process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(self._process.pid, 9)
            except ProcessLookupError:
                pass
        log = getattr(self, "_log", None)
        if log is not None and not log.closed:
            log.close()

    def restart(self) -> None:
        self.stop()
        self.start()


@pytest.fixture(scope="session")
def _service_log():
    LOG.unlink(missing_ok=True)


@pytest.fixture(scope="module")
def service(tmp_path_factory, _service_log):
    running = Service(tmp_path_factory.mktemp("service-data"))
    running.start()
    yield running
    running.stop()


@pytest.fixture(scope="module")
def base_url(service) -> str:
    return service.url
'''

#: How a person (or anything that deploys it) starts the service: the port in
#: PORT, the interface in HOST (default 127.0.0.1), its data under DATA_DIR (default `data`, made here: LF.2062).
START = """#!/bin/sh
cd "$(dirname "$0")" || exit 1
""" + DATA_FOLDER + """exec .venv/bin/python -m uvicorn {{package}}.main:app --host "${HOST:-127.0.0.1}" --port "${PORT:-8000}"
"""

SMOKE_UNIT = '''from fastapi.testclient import TestClient

from {{package}}.main import app


def test_the_service_reports_its_health():
    assert TestClient(app).get("/health").json() == {"status": "ok"}
'''

SMOKE_ACCEPTANCE = '''import httpx


def test_the_running_service_answers(base_url):
    assert httpx.get(f"{base_url}/health").json() == {"status": "ok"}
'''

GUIDE = _python.UNIT_GUIDE + """
The application object is `app` in `{{package}}/main.py`; add routes there or in
modules it includes. A service that stores data keeps it under the directory in
the `DATA_DIR` environment variable (default `data/`), never in memory only. A
unit test calls routes through `fastapi.testclient.TestClient(app)`."""

ACCEPTANCE_GUIDE = """Acceptance tests go in `acceptance/`, named `test_<feature>.py`, as pytest
functions. The suite's `conftest.py` starts the real service as its own process:
take the `base_url` fixture and call it with `httpx` (`httpx.post(f"{base_url}/items",
json={...})`), checking status codes and JSON bodies exactly as a client would.
To prove data survives a restart, take the `service` fixture and call
`service.restart()` between the write and the read. Each test file starts its own
service on an empty store, and the tests of one file share it, so a test must not
assume it starts empty: create what it reads, and look for its own records rather
than counting all of them. A fixture of a test file that takes `base_url` or
`service` is scoped to the file or to one test, never to the session. A record's
id is the one the service's answer gives it, never one the test counts for itself.
""" + _python.NAMING + _python.SHARED_HELPERS

PACK = StackPack(
    # The per-test time limit `pytest.ini` sets is this plugin's (`_python.PYTEST_INI`).
    setup_packages=("pytest-timeout",),
    held_back=_python.HELD_BACK,
    sandbox_image=sandbox.PYTHON,
    known_errors=_python.PYTHON_KNOWN_ERRORS,
    framework_files={
        "requirements.txt": "the framework and the server that runs it, one requirement per line as pip reads them",
        "{{package}}/main.py": (
            "the service's application object, importable as `{{package}}.main`, with a route `GET /health` that "
            'answers 200 with {"status": "ok"}'
        ),
        "start.sh": (
            'starts the service from the project folder with `.venv/bin/python`: `cd "$(dirname "$0")" || exit 1`, '
            'then `export DATA_DIR="${DATA_DIR:-data}"` and `mkdir -p "$DATA_DIR"`, then `exec .venv/bin/python ...`, '
            'listening on "${HOST:-127.0.0.1}" and "${PORT:-8000}"'
        ),
        "tests/test_scaffold_smoke.py": (
            "one unit test of the application that passes as written, through the framework's own test client"
        ),
    },
    name="python-http-api",
    title="HTTP service in Python on FastAPI",
    kind="http_api",
    language="python",
    frameworks=("fastapi", "starlette", "uvicorn"),
    files={
        "requirements.txt": REQUIREMENTS,
        "requirements-dev.txt": REQUIREMENTS_DEV,
        "pytest.ini": _python.PYTEST_INI,
        ".gitignore": _python.GITIGNORE,
        "{{package}}/__init__.py": '"""{{title}}."""\n',
        "{{package}}/main.py": MAIN,
        "acceptance/conftest.py": CONFTEST,
        "start.sh": START,
    },
    install=_python.INSTALL,
    unit_test=_python.UNIT_TEST,
    acceptance_test=_python.ACCEPTANCE_TEST,
    acceptance_selection=_python.pytest_selection,
    acceptance_exclusion=_python.pytest_exclusion,
    unit_report="test-results/unit.xml",
    acceptance_report="test-results/acceptance.xml",
    unit_dir="tests",
    acceptance_dir="acceptance",
    acceptance_pattern="test_*.py",
    unit_pattern="test_*.py",
    entrypoint="{{package}}/main.py",
    wired_by_imports=True,
    unit_test_names=_python.UNIT_TEST_NAMES,
    test_helpers=_python.TEST_HELPERS,
    kept_files=("pytest.ini", "acceptance/conftest.py", "start.sh"),
    kept_scripts={},
    smoke_files={
        "tests/test_scaffold_smoke.py": SMOKE_UNIT,
        "acceptance/test_scaffold_smoke.py": SMOKE_ACCEPTANCE,
    },
    guide=GUIDE,
    acceptance_guide=ACCEPTANCE_GUIDE,
    stack={
        "language": "Python",
        "framework": "FastAPI",
        "frontend_framework": "",
        "testing_framework": "pytest for unit tests, pytest with httpx against the running service for acceptance tests",
    },
    check_families=frozenset({"python"}),
    test_bugs=_python.TEST_BUGS,
    ci_setup=_python.CI_SETUP,
    release_files={
        "Dockerfile": _python.service_dockerfile("uvicorn {{package}}.main:app"),
        ".dockerignore": _python.DOCKERIGNORE,
    },
)
