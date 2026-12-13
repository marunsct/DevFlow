"""A README start line naming a path from the root of what ships is replayed from that root (LF.2149).

Measured on a delivered service that passed every hidden test: the project's README, kept in the project's folder,
started it with `bash <project>/start.sh` - right for a stranger who clones the repository and reads the README from
its root. The release replayed the line from the project's folder (on the fresh checkout and in the workspace), bash
found no such file ("No such file or directory", exit 127), and the product was refused as not deliverable. The same
fact as a README saying `cd <project> && ./start.sh` (LF.2146), in another form.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from app import completion_verdict
from app.acceptance import stranger_replay
from app.stacks import contract, pack_named

_PROJECT = "notes-api"

#: A service that answers every GET on `PORT`.
_SERVER = """\
import http.server, os
os.makedirs(os.environ.get("DATA_DIR", "data"), exist_ok=True)
class Answer(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
http.server.HTTPServer(("127.0.0.1", int(os.environ["PORT"])), Answer).serve_forever()
"""


def _start_script(said_where: Path) -> str:
    """A start script that runs the service from its own folder, wherever it is called from, and writes that folder."""
    return (f'#!/bin/sh\nhere="$(cd "$(dirname "$0")" && pwd)"\nprintf "%s" "$here" > "{said_where}"\n'
            'cd "$here" && exec python3 server.py\n')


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
    start.write_text(_start_script(root / "started-from"))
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


_FROM_THE_ROOT = f"bash {_PROJECT}/start.sh"


def test_a_project_readme_naming_its_start_script_from_the_root_starts_on_a_fresh_install(tmp_path, started_here):
    _a_service(tmp_path, _readme(_FROM_THE_ROOT))
    install = _Install()

    assert stranger_replay.what_a_stranger_finds(tmp_path, runner=install) == []
    # The product's own install ran on the checkout, and the script the line names was the checkout's copy.
    assert {where for _, _, where in install.ran} == {f".harness/fresh-checkout/{_PROJECT}"}
    assert (tmp_path / "started-from").read_text() == str(tmp_path / ".harness/fresh-checkout" / _PROJECT)
    assert not (tmp_path / ".harness/fresh-checkout").exists()


def test_a_project_readme_naming_its_start_script_from_the_root_starts_in_the_workspace(tmp_path, started_here):
    _a_service(tmp_path, _readme(_FROM_THE_ROOT))
    not_run = _Install({"error": "Command execution is disabled."})

    assert stranger_replay.what_a_stranger_finds(tmp_path, runner=not_run) == []
    assert (tmp_path / "started-from").read_text() == str(tmp_path / _PROJECT)


@pytest.mark.parametrize("line", [f"./{_PROJECT}/start.sh", f"sh {_PROJECT}/start.sh",
                                  f"PORT=8000 DATA_DIR=./data bash {_PROJECT}/start.sh > start.log 2>&1",
                                  f"python3 {_PROJECT}/server.py"])
def test_other_forms_of_a_path_from_the_root_start_on_a_fresh_install(tmp_path, started_here, line):
    _a_service(tmp_path, _readme(line))

    assert stranger_replay.what_a_stranger_finds(tmp_path, runner=_Install()) == []


def test_a_root_readme_naming_the_start_script_by_its_project_path_starts_on_a_fresh_install(tmp_path, started_here):
    _a_service(tmp_path, _readme(_FROM_THE_ROOT), readme_at_the_root=True)
    install = _Install()

    assert stranger_replay.what_a_stranger_finds(tmp_path, runner=install) == []
    assert (tmp_path / "started-from").read_text() == str(tmp_path / ".harness/fresh-checkout" / _PROJECT)


def test_a_path_found_from_the_readme_s_own_folder_starts_there_not_above(tmp_path, started_here):
    project = _a_service(tmp_path, _readme("bash scripts/start.sh"))
    (project / "scripts").mkdir()
    (project / "scripts" / "start.sh").write_text('#!/bin/sh\ncd "$(dirname "$0")/.." && exec python3 server.py\n')
    # The same path above the project starts nothing: the README's own folder must stay the first choice.
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "start.sh").write_text("#!/bin/sh\necho wrong place; exit 1\n")

    assert stranger_replay.what_a_stranger_finds(tmp_path, runner=_Install()) == []


@pytest.mark.parametrize("runner", [_Install(), _Install({"error": "Command execution is disabled."})],
                         ids=["on a fresh install", "in the workspace"])
def test_a_path_no_start_place_has_still_fails_as_written(tmp_path, started_here, runner):
    _a_service(tmp_path, _readme(f"bash {_PROJECT}/no-such-start.sh"))

    gaps = stranger_replay.what_a_stranger_finds(tmp_path, runner=runner)

    assert len(gaps) == 1, gaps
    assert gaps[0].startswith("At release the stranger replay fails: the README start line fails as written: ")
    assert "no-such-start.sh" in gaps[0]
    # A README line that fails before the product answers is about the README: a known defect (LF.2203).
    assert not completion_verdict.is_blocking(gaps[0]) and completion_verdict.is_a_known_defect(gaps[0])
