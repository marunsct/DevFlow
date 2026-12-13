"""A README start line that changes into the project's folder is replayed from the root of what ships (LF.2146).

Measured on a delivered service that passed every hidden test: the project's README, kept in the project's folder,
started it with `cd <project> && PORT=8000 DATA_DIR=./data ./start.sh` - right for a stranger who clones the repository
and reads the README from its root. The release replayed the line from the README's own folder (and, on the fresh
checkout, from the checkout's copy of the project folder), `cd` found no such folder there, and the product was
refused as not deliverable.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from app import completion_verdict
from app.acceptance import stranger_replay
from app.stacks import contract, pack_named

_PROJECT = "notes-api"

#: A service that answers every GET on `PORT`, and must be started from its own folder.
_SERVER = """\
import http.server, os
os.makedirs(os.environ.get("DATA_DIR", "data"), exist_ok=True)
class Answer(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
http.server.HTTPServer(("127.0.0.1", int(os.environ["PORT"])), Answer).serve_forever()
"""


def _readme(line: str) -> str:
    return f"# Notes\n\nStart it:\n\n```sh\n{line}\n```\n"


@pytest.fixture
def started_here(monkeypatch):
    """The product's start runs as a child of this process (in-container mode), for real."""
    monkeypatch.setenv("SANDBOX_EXECUTION_MODE", "in-container")


def _a_service(root: Path, readme: str, *, readme_at_the_root: bool = False) -> Path:
    contract.write(root, pack_named("python-http-api"), _PROJECT, "Notes")
    project = root / _PROJECT
    project.mkdir()
    (project / "server.py").write_text(_SERVER)
    start = project / "start.sh"
    start.write_text("#!/bin/sh\nexec python3 server.py\n")
    start.chmod(0o755)
    (project / "requirements.txt").write_text("framework>=1\n")
    (root / "README.md" if readme_at_the_root else project / "README.md").write_text(readme)
    return project


class _Install:
    """The install edge: each install command run and the folder it ran in; `answer` when it is not run at all."""

    def __init__(self, answer: dict | None = None):
        self.answer, self.ran = answer, []

    def __call__(self, argv, category, where):
        self.ran.append((list(argv), category, where))
        return self.answer if self.answer is not None else {"returncode": 0, "stdout": "", "stderr": ""}


_INTO_THE_PROJECT = f"cd {_PROJECT} && PORT=8000 DATA_DIR=./data ./start.sh"


def test_a_project_readme_that_changes_into_its_folder_starts_on_a_fresh_install_from_the_root(tmp_path, started_here):
    _a_service(tmp_path, _readme(_INTO_THE_PROJECT))
    install = _Install()

    assert stranger_replay.what_a_stranger_finds(tmp_path, runner=install) == []
    # The checkout keeps the project's place under the root, so the README's `cd` resolves there as in a clone.
    assert {where for _, _, where in install.ran} == {f"{stranger_replay.FRESH_CHECKOUT}/{_PROJECT}"}
    assert not (tmp_path / stranger_replay.FRESH_CHECKOUT).exists()


def test_a_project_readme_that_changes_into_its_folder_starts_from_the_root_of_the_workspace(tmp_path, started_here):
    _a_service(tmp_path, _readme(_INTO_THE_PROJECT))
    not_run = _Install({"error": "Command execution is disabled."})

    assert stranger_replay.what_a_stranger_finds(tmp_path, runner=not_run) == []


def test_a_separate_cd_line_into_the_project_folder_starts_from_the_root(tmp_path, started_here):
    _a_service(tmp_path, _readme(f"cd {_PROJECT}\n./start.sh"))

    assert stranger_replay.what_a_stranger_finds(tmp_path, runner=_Install()) == []


def test_a_root_readme_that_changes_into_the_project_folder_starts_on_a_fresh_install(tmp_path, started_here):
    _a_service(tmp_path, _readme(_INTO_THE_PROJECT), readme_at_the_root=True)
    install = _Install()

    assert stranger_replay.what_a_stranger_finds(tmp_path, runner=install) == []
    # Not the workspace the run installed into: the product's own install ran on a checkout of what ships.
    assert {where for _, _, where in install.ran} == {f"{stranger_replay.FRESH_CHECKOUT}/{_PROJECT}"}


def test_a_cd_that_resolves_from_its_own_folder_still_starts_there(tmp_path, started_here):
    project = _a_service(tmp_path, _readme("cd service && ./start.sh"))
    (project / "service").mkdir()
    (project / "service" / "server.py").write_text(_SERVER)
    start = project / "service" / "start.sh"
    start.write_text("#!/bin/sh\nexec python3 server.py\n")
    start.chmod(0o755)

    assert stranger_replay.what_a_stranger_finds(tmp_path, runner=_Install()) == []


@pytest.mark.parametrize("runner", [_Install(), _Install({"error": "Command execution is disabled."})],
                         ids=["on a fresh install", "in the workspace"])
def test_a_cd_into_a_folder_no_start_place_has_still_fails_as_written(tmp_path, started_here, runner):
    _a_service(tmp_path, _readme("cd no-such-folder && PORT=8000 ./start.sh"))

    gaps = stranger_replay.what_a_stranger_finds(tmp_path, runner=runner)

    assert len(gaps) == 1, gaps
    assert gaps[0].startswith(stranger_replay.STRANGER_REPLAY_FAILS + stranger_replay.README_START_FAILS)
    assert "no-such-folder" in gaps[0]
    # A README line that fails before the product answers is about the README: a known defect (LF.2203).
    assert not completion_verdict.is_blocking(gaps[0]) and completion_verdict.is_a_known_defect(gaps[0])
