"""A service released with no `start.sh` is given one at release (LF.2255).

Measured on one customer-brief service: the brief's "our website ... talks to it" read the Python service as a page and
its service, no pack fitted, and the proven setup (kind `fullstack`) had no start file. The README started it with
`.venv/bin/python -m workshop_signups`, every release check started it that way and passed, and the product shipped
without the `start.sh` every service the harness builds is started with: every hidden test failed at the start.
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from types import SimpleNamespace

import pytest

from app import completion_verdict
from app.acceptance import junit, stranger_replay, suite
from app.acceptance.criteria import number
from app.graph import delivery
from app.stacks import contract, pack_named, release_docs
from app.stacks.custom_setup import PROVEN_SETUP, pack_from

PROJECT = "workshop-sign-ups"

#: The stored setup's record: no pack fitted, the setup stage's own commands, kept files and kind.
SETUP = {
    "kind": "fullstack", "language": "python",
    "stack_line": "language Python 3, framework FastAPI, testing pytest",
    "install": [["python3", "-m", "venv", ".venv"],
                [".venv/bin/python", "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "-e", ".[dev]"]],
    "build": [], "unit_test": [".venv/bin/pytest", "--junitxml=test-results/unit.xml"],
    "acceptance_test": [".venv/bin/pytest", "acceptance", "--junitxml=test-results/acceptance.xml"],
    "unit_report": "test-results/unit.xml", "acceptance_report": "test-results/acceptance.xml",
    "unit_dir": "tests", "acceptance_dir": "acceptance", "unit_pattern": "test_*.py", "acceptance_pattern": "test_*.py",
    "kept": {"pyproject.toml": "[project]\nname = \"workshop-sign-ups\"\n", "tests/conftest.py": "",
             "acceptance/conftest.py": ""},
}

#: The stored README's install, run and configuration sections, as the team wrote them.
README = """# Workshop sign-ups

A small Python backend service that replaces the paper sheet pinned to the
community-centre door. It serves JSON over HTTP and keeps everything in one
SQLite file under `DATA_DIR`.

## Install

From the `workshop-sign-ups/` directory, with Python 3.11 or newer:

```bash
python3 -m venv .venv && .venv/bin/python -m pip install --quiet --disable-pip-version-check -e .[dev]
```

## Run

```bash
.venv/bin/python -m workshop_signups
```

The process binds `0.0.0.0` on the configured port and prints one line.

## Configuration

| Variable  | Meaning                                             | Default                        |
|-----------|-----------------------------------------------------|--------------------------------|
| `PORT`    | the TCP port uvicorn binds                          | `8000`                         |
| `DATA_DIR`| the folder that holds the store                     | `data`, relative to the project directory |

```bash
PORT=9000 DATA_DIR=/var/lib/workshops .venv/bin/python -m workshop_signups
```
"""

#: The product's entry, standing in for the stored one: serves every GET on `PORT`, its store under `DATA_DIR`.
MAIN = """\
import http.server, os
data = os.environ.get("DATA_DIR", "data")
os.makedirs(data, exist_ok=True)
class Answer(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(data.encode())
http.server.HTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8000"))), Answer).serve_forever()
"""


def _the_stored_service(tmp_path, *, kind: str = "fullstack", readme: str = README):
    """The stored product's tree on its proven setup, with its own virtualenv's interpreter, and no `start.sh`."""
    setup = json.loads(json.dumps(SETUP))
    contract.write(tmp_path, pack_from({"pack": PROVEN_SETUP, "setup": setup}), PROJECT, "Workshop sign-ups",
                   "workshop_sign_ups", extra={"setup": setup, "product_kind": kind})
    project = tmp_path / PROJECT
    (project / "workshop_signups").mkdir(parents=True)
    (project / "workshop_signups" / "__init__.py").write_text("")
    (project / "workshop_signups" / "__main__.py").write_text(MAIN)
    (project / "workshop_signups" / "config.py").write_text(
        'import os\nPORT = os.environ.get("PORT")\nDATA_DIR = os.environ.get("DATA_DIR")\n')
    (project / "pyproject.toml").write_text(SETUP["kept"]["pyproject.toml"])
    (project / "README.md").write_text(readme)
    (project / ".venv" / "bin").mkdir(parents=True)
    (project / ".venv" / "bin" / "python").symlink_to(sys.executable)
    return tmp_path


@pytest.fixture
def started_here(monkeypatch):
    """The product's start runs as a child of this process (in-container mode), for real."""
    monkeypatch.setenv("SANDBOX_EXECUTION_MODE", "in-container")


def _no_install(argv, category, where):
    """A sandbox that runs no install: the start is replayed on what the workspace holds."""
    return {"error": "no install is run here"}


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def test_the_service_is_given_a_start_file_that_runs_its_own_start_line_from_its_folder(tmp_path):
    root = _the_stored_service(tmp_path)

    release_docs.complete_the_handoff(root)

    assert (root / PROJECT / "start.sh").read_text() == (
        '#!/bin/sh\ncd "$(dirname "$0")" || exit 1\nexport DATA_DIR="${DATA_DIR:-data}"\nmkdir -p "$DATA_DIR"\n'
        "exec .venv/bin/python -m workshop_signups\n")
    notes = release_docs.what_the_start_was_given(root)
    assert len(notes) == 1 and "`exec .venv/bin/python -m workshop_signups`" in notes[0]
    assert not completion_verdict.is_blocking(notes[0])


def test_started_the_harness_s_way_from_elsewhere_it_serves_on_the_port_with_the_data_folder_given(tmp_path):
    root = _the_stored_service(tmp_path)
    release_docs.complete_the_handoff(root)
    port, data = _free_port(), tmp_path / "given-data"

    service = subprocess.Popen(["sh", str(root / PROJECT / "start.sh")], cwd=tmp_path, start_new_session=True,
                               env={"PATH": os.environ.get("PATH", ""), "PORT": str(port), "HOST": "127.0.0.1",
                                    "DATA_DIR": str(data)})
    try:
        answer = None
        for _ in range(100):
            try:
                answer = urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=1).read().decode()
                break
            except OSError:
                time.sleep(0.1)
    finally:
        os.killpg(service.pid, 15)
        service.wait(timeout=10)

    assert answer == str(data)


def test_the_stranger_replay_after_it_starts_the_product_with_the_file(tmp_path, started_here):
    root = _the_stored_service(tmp_path)

    release_docs.complete_the_handoff(root)

    assert "sh start.sh" in (root / PROJECT / "README.md").read_text()
    assert stranger_replay.what_a_stranger_finds(root, runner=_no_install) == []


@pytest.mark.parametrize(("start", "written"), [
    ("PORT=9000 DATA_DIR=./store .venv/bin/python -m workshop_signups",
     "exec .venv/bin/python -m workshop_signups"),
    (".venv/bin/uvicorn workshop_signups.app:app --port 8000",
     'exec .venv/bin/uvicorn workshop_signups.app:app --port "${PORT:-8000}"'),
    ("export PORT=8000\n.venv/bin/python -m workshop_signups", "exec .venv/bin/python -m workshop_signups"),
])
def test_a_setting_the_readme_writes_out_is_left_to_the_one_the_start_is_given(tmp_path, start, written):
    root = _the_stored_service(tmp_path, readme=f"# Workshop sign-ups\n\n## Run\n\n```bash\n{start}\n```\n")

    release_docs.complete_the_handoff(root)

    assert (root / PROJECT / "start.sh").read_text().splitlines()[-1] == written


@pytest.mark.parametrize("kind", ["cli", "library"])
def test_a_command_or_a_library_is_given_no_start_file(tmp_path, kind):
    root = _the_stored_service(tmp_path, kind=kind)

    release_docs.complete_the_handoff(root)

    assert not (root / PROJECT / "start.sh").exists()


def test_a_start_line_in_another_folder_is_not_guessed_at(tmp_path):
    root = _the_stored_service(tmp_path, readme="# W\n\n## Run\n\n```bash\ncd server && python -m app\n```\n")

    release_docs.complete_the_handoff(root)

    assert not (root / PROJECT / "start.sh").exists()


def test_a_pack_s_start_file_it_does_not_keep_is_put_back_when_missing(tmp_path):
    contract.write(tmp_path, pack_named("fullstack-node"), "notes", "Notes")
    (tmp_path / "notes").mkdir()

    release_docs.complete_the_handoff(tmp_path)

    assert (tmp_path / "notes" / "start.sh").read_text().startswith("#!/bin/sh\n")


def test_through_the_release_the_service_ships_its_start_file_and_the_replay_passes(
        tmp_path, monkeypatch, started_here):
    """The release node: a green locked suite on the stored proven setup, no `start.sh` in the project."""
    monkeypatch.setenv("ALLOW_COMMAND_EXECUTION", "false")
    root = _the_stored_service(tmp_path)
    suite.save_criteria(root, number("# Brief\n## Features\n- Add a workshop\n"))
    spec = root / PROJECT / "acceptance" / "test_workshops.py"
    spec.parent.mkdir(parents=True)
    spec.write_text("def test_adds():\n    '[AC-1]'\n")
    suite.lock(root)
    report = junit.Report(found=True, tests=[junit.TestResult(name="[AC-1] adds")])
    monkeypatch.setattr(suite, "run", lambda where: suite._judged(
        where, suite.AcceptanceResult(ran=True, command="pytest acceptance", report=report), True))
    monkeypatch.setattr("app.graph.workflow._stop_if_cancelled", lambda run_id: None)

    update = delivery.release({"repository": SimpleNamespace(root_path=str(root)),
                               "product_intake": SimpleNamespace(product_name="Workshop sign-ups")},
                              {"configurable": {"thread_id": "t"}}, None)
    gaps = [str(gap) for gap in update.get("completion_gaps") or []]

    assert (root / PROJECT / "start.sh").is_file()
    assert not [gap for gap in gaps if gap.startswith(stranger_replay.STRANGER_REPLAY_FAILS)], gaps
    written = [gap for gap in gaps if gap.startswith(release_docs.START_FILE_WRITTEN)]
    assert len(written) == 1 and not completion_verdict.is_blocking(written[0]), gaps


def _started_with_the_system_s_path_only(root) -> str:
    """What `sh start.sh` prints with no virtual environment on the path, as a stranger or a scorer runs it; the
    project's own `python` prints what it was asked to run."""
    own = root / PROJECT / ".venv" / "bin" / "python"
    own.unlink()
    own.write_text('#!/bin/sh\necho "the product\'s own python: $*"\n')
    own.chmod(0o755)
    done = subprocess.run(["sh", "start.sh"], cwd=root / PROJECT, capture_output=True, text=True, timeout=30,
                          env={"PATH": "/usr/bin:/bin", "DATA_DIR": str(root / "data")})
    return done.stdout


@pytest.mark.parametrize("team_wrote", [
    None,
    '#!/bin/sh\ncd "$(dirname "$0")" || exit 1\nexport DATA_DIR="${DATA_DIR:-data}"\nexec python -m workshop_signups\n',
    "exec python -m workshop_signups\n",
])
def test_a_start_file_naming_python_runs_the_product_s_own(tmp_path, team_wrote):
    """Measured on one run: the README said `python app.py`, the start file was written as that, and the release's own
    start passed because the sandbox puts the virtual environment on the path. Started anywhere else the system's
    python had none of the product's packages: every hidden test failed, on a delivered product."""
    root = _the_stored_service(tmp_path, readme=README.replace("```bash\n.venv/bin/python -m workshop_signups\n```",
                                                               "```bash\npython -m workshop_signups\n```"))
    if team_wrote:
        (root / PROJECT / "start.sh").write_text(team_wrote)

    release_docs.complete_the_handoff(root)

    assert "the product's own python: -m workshop_signups" in _started_with_the_system_s_path_only(root)
    assert not any(completion_verdict.is_blocking(note) for note in release_docs.what_the_start_was_given(root))
