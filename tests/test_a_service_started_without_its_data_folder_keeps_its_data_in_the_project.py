"""A service started as its README says, with no `DATA_DIR`, keeps its data in the project's `data` folder (LF.2062).

Measured on two Python service releases that passed every hidden test: at release the stranger replay ran the README's
own start line, `sh start.sh` with only `PORT` set, and both services stopped at start - one read `DATA_DIR` with no
default (adopted advice: refuse to start without it), the other opened its database under a default folder it never
made. Both were not deliverable. The brief and every start the harness makes hand the service `DATA_DIR`; a person
following the README does not. The kept start file now gives it a default, `data`, and makes the folder (the full-stack
start file did this already); the README names that default; and what the replay's own start writes there is removed,
since the replay runs after the release cleared the run's data.
"""
from __future__ import annotations

import os
import re
import stat
import subprocess
import time
from pathlib import Path

import pytest

from app.acceptance import stranger_replay
from app.stacks import contract, pack_named, release_docs
from app.stacks.packs import ALL_PACKS

_BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

#: Every pack that keeps a `start.sh` of its own.
STARTED_BY_SCRIPT = sorted(pack.name for pack in ALL_PACKS if "start.sh" in (pack.files or {}))

#: The programs a start file runs, replaced by one that says which data folder it was handed and whether it exists.
_TOOLS = ("go", "cargo", "mvn", "npm", "node", "bundle", "php", "dotnet", "java", "python3", "deno", "bun")
_SAYS = '#!/bin/sh\n[ -d "$DATA_DIR" ] && made=made || made=missing\necho "${DATA_DIR:-unset} $made" >> "$REPORT"\n'


def _executable(path: Path, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


def _the_kept_start(tmp_path: Path, pack_name: str) -> Path:
    pack = pack_named(pack_name)
    project = tmp_path / "notes-api"
    project.mkdir()
    (project / "start.sh").write_text(pack.filled_files(pack.files, "notes-api", "Notes", "notes_api")["start.sh"])
    _executable(project / ".venv" / "bin" / "python", _SAYS)
    for tool in _TOOLS:
        _executable(tmp_path / "tools" / tool, _SAYS)
    return project


def _started(project: Path, tmp_path: Path, **given: str) -> list[str]:
    report = tmp_path / "report.txt"
    env = {"PATH": f"{tmp_path / 'tools'}:/usr/bin:/bin", "HOME": str(tmp_path), "PORT": "8123",
           "REPORT": str(report), **given}
    subprocess.run(["sh", "start.sh"], cwd=project, env=env, capture_output=True, text=True, timeout=30)
    return report.read_text().splitlines() if report.is_file() else []


@pytest.mark.parametrize("pack_name", STARTED_BY_SCRIPT)
def test_a_kept_start_with_no_data_folder_given_hands_the_service_the_project_s_data_folder_made(tmp_path, pack_name):
    project = _the_kept_start(tmp_path, pack_name)

    said = _started(project, tmp_path)

    assert said[:1] == ["data made"], said
    assert (project / "data").is_dir()


@pytest.mark.parametrize("pack_name", ["python-http-api", "node-http-api", "go-http-api"])
def test_a_kept_start_hands_the_service_the_data_folder_it_is_given(tmp_path, pack_name):
    project = _the_kept_start(tmp_path, pack_name)
    given = tmp_path / "elsewhere" / "fresh"

    said = _started(project, tmp_path, DATA_DIR=str(given))

    assert said[:1] == [f"{given} made"], said
    assert not (project / "data").exists()


def test_the_way_a_start_file_is_described_for_another_framework_uses_none_of_the_banned_words():
    described = pack_named("python-http-api").framework_files["start.sh"]

    assert 'DATA_DIR="${DATA_DIR:-data}"' in described
    assert not _BANNED.search(described)


#: A service that refuses to start without `DATA_DIR`, and writes its database there as it starts.
_REFUSES_WITHOUT_IT = """\
import http.server, os, sqlite3
data = os.environ["DATA_DIR"]
sqlite3.connect(os.path.join(data, "notes.db")).execute("CREATE TABLE IF NOT EXISTS notes (id INTEGER)")
class Answer(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
http.server.HTTPServer(("127.0.0.1", int(os.environ["PORT"])), Answer).serve_forever()
"""

_README = "# Notes\n\n## Running it\n\nThen start it; it stays running until you stop it (Ctrl-C):\n\n```sh\nsh start.sh\n```\n"


def _a_released_service(tmp_path: Path, start: str) -> Path:
    contract.write(tmp_path, pack_named("python-http-api"), "notes", "Notes")
    marker = tmp_path / ".project-directory"
    marker.write_text("notes\n")
    an_hour_ago = time.time() - 3600
    os.utime(marker, (an_hour_ago, an_hour_ago))
    project = tmp_path / "notes"
    project.mkdir(exist_ok=True)
    (project / ".gitignore").write_text(".venv/\ndata/\n")
    (project / "server.py").write_text(_REFUSES_WITHOUT_IT)
    _executable(project / ".venv" / "bin" / "python", '#!/bin/sh\nexec python3 server.py\n')
    (project / "start.sh").write_text(start)
    (project / "README.md").write_text(_README)
    return project


@pytest.fixture
def started_here(monkeypatch):
    """The product's start runs as a child of this process (in-container mode), for real."""
    monkeypatch.setenv("SANDBOX_EXECUTION_MODE", "in-container")


def _no_install(argv, category, where):
    """A sandbox that runs no install: the start is replayed on what the workspace holds."""
    return {"error": "no install is run here"}


def test_a_service_that_refuses_to_start_without_its_data_folder_starts_from_the_readme_through_the_kept_start(
        tmp_path, started_here):
    pack = pack_named("python-http-api")
    _a_released_service(tmp_path, pack.filled_files(pack.files, "notes", "Notes", "notes")["start.sh"])

    gaps = stranger_replay.what_a_stranger_finds(tmp_path, runner=_no_install)

    assert gaps == []


def test_the_data_the_stranger_s_start_wrote_does_not_ship(tmp_path, started_here):
    project = _a_released_service(
        tmp_path, '#!/bin/sh\ncd "$(dirname "$0")" || exit 1\nexport DATA_DIR="${DATA_DIR:-data}"\n'
                  'mkdir -p "$DATA_DIR"\nexec python3 server.py\n')

    gaps = stranger_replay.what_a_stranger_finds(tmp_path, runner=_no_install)

    assert gaps == []
    assert [p.name for p in (project / "data").rglob("*") if p.is_file()] == []


def test_the_readme_names_the_default_the_kept_start_gives_a_variable_the_specification_left_without_one(
        tmp_path, monkeypatch):
    monkeypatch.setenv("RELEASE_DOCS_REQUIRED", "on")
    contract.write(tmp_path, pack_named("python-http-api"), "notes", "Notes")
    project = tmp_path / "notes"
    project.mkdir()
    (project / "start.sh").write_text(
        '#!/bin/sh\ncd "$(dirname "$0")" || exit 1\nexport DATA_DIR="${DATA_DIR:-data}"\nmkdir -p "$DATA_DIR"\n'
        'exec .venv/bin/python -m uvicorn notes.main:app --port "${PORT:-8000}"\n')
    spec = tmp_path / "docs" / "technical_specification.md"
    spec.parent.mkdir()
    spec.write_text("# Spec\n\n## Configuration\n"
                    "- variable: PORT; type: integer; default: 8000; description: the port it listens on\n"
                    "- variable: DATA_DIR; type: path; description: where the database file is kept\n\n## Testing\n")

    release_docs.complete_the_handoff(tmp_path)

    readme = (project / "README.md").read_text()
    assert "| `DATA_DIR` | data | where the database file is kept |" in readme
    assert "| `PORT` | 8000 | the port it listens on |" in readme
