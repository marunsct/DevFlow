"""A README's file-listing row is a listing, never the start line the stranger replay runs (LF.2250).

Measured on one run of a delivered service, every hidden test green: its README's layout block (an untagged fence)
listed `start.sh          the single-step start`. The replay took that row for the start line, because it names the
start script, ran it as written, got `sh: 1: start.sh: not found` (exit 127), and held the release
`not_deliverable`. The README's real start line, further down, was never tried. The README is kept verbatim in
`tests/captured/readme-a-file-layout-row-names-the-start-script.md`.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from app import completion_verdict
from app.acceptance import stranger_replay
from app.stacks import contract, pack_named

_THE_README = (Path(__file__).parent / "captured" / "readme-a-file-layout-row-names-the-start-script.md").read_text()

#: A service that answers every GET on `PORT`, and creates no folder.
_SERVER = """\
import http.server, os
class Answer(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
http.server.HTTPServer(("127.0.0.1", int(os.environ["PORT"])), Answer).serve_forever()
"""

#: What the measured product held beside its README, by name.
_THE_TREE = {"start.sh", "tests", "acceptance", "notes_api", "notes_api/app.py", "app.py", "store.py", "wsgi.py",
             "__init__.py", "__main__.py", "requirements.txt", "requirements-dev.txt", "pytest.ini"}


def _the_measured_service(tmp_path: Path, start: str) -> Path:
    contract.write(tmp_path, pack_named("python-http-api"), "notes-api", "Notes API")
    project = tmp_path / "notes-api"
    (project / "notes_api").mkdir(parents=True)
    for name in ("__init__.py", "app.py", "store.py", "wsgi.py", "__main__.py"):
        (project / "notes_api" / name).write_text("")
    (project / "tests").mkdir()
    (project / "acceptance").mkdir()
    (project / "requirements.txt").write_text("flask\n")
    (project / "requirements-dev.txt").write_text("pytest\n")
    (project / "server.py").write_text(_SERVER)
    (project / "start.sh").write_text(start)
    (project / "README.md").write_text(_THE_README)
    return tmp_path


@pytest.fixture
def started_here(monkeypatch):
    """The product's start runs as a child of this process (in-container mode), for real."""
    monkeypatch.setenv("SANDBOX_EXECUTION_MODE", "in-container")


def _no_install(argv, category, where):
    """A sandbox that runs no install: the start is replayed on what the workspace holds."""
    return {"error": "no install is run here"}


def test_the_measured_readme_s_start_is_its_real_start_line_not_its_layout_row():
    lines = stranger_replay.the_start_lines(_THE_README, ["start.sh"], (), _THE_TREE)

    assert lines == ["cd notes-api", "DATA_DIR=/tmp/notes-data PORT=8080 sh start.sh"]


def test_the_measured_service_starts_from_its_readme(tmp_path, started_here):
    root = _the_measured_service(tmp_path, "#!/bin/sh\ncd \"$(dirname \"$0\")\"\nexec python3 server.py\n")

    assert stranger_replay.what_a_stranger_finds(root, runner=_no_install) == []


def test_a_real_start_line_that_fails_is_a_known_defect_beside_a_layout_row(tmp_path, started_here):
    root = _the_measured_service(tmp_path, "#!/bin/sh\necho 'cannot open the store' >&2\nexit 1\n")

    gaps = stranger_replay.what_a_stranger_finds(root, runner=_no_install)

    assert len(gaps) == 1, gaps
    assert gaps[0].startswith("At release the stranger replay fails: the README start line fails as written: ")
    assert "sh start.sh" in gaps[0] and "cannot open the store" in gaps[0]
    assert "single-step start" not in gaps[0]
    assert completion_verdict.is_a_known_defect(gaps[0])


_A_LAYOUT_THEN_A_START = (
    "# App\n\n## Layout\n\n```\nstart.sh     the start\nsrc/         the code\n```\n\n"
    "## Running\n\nStart it:\n\n```{fence}\n{line}\n```\n"
)


@pytest.mark.parametrize(
    ("fence", "line", "start"),
    [
        ("sh", "./start.sh", "./start.sh"),
        ("console", "$ PORT=8080 ./start.sh", "PORT=8080 ./start.sh"),
        ("sh", "bash start.sh", "bash start.sh"),
    ],
    ids=["a script path", "a prompt line", "a shell running the script"],
)
def test_a_start_line_after_a_layout_row_is_still_read(fence, line, start):
    readme = _A_LAYOUT_THEN_A_START.format(fence=fence, line=line)

    assert stranger_replay.the_start_lines(readme, ["start.sh"], (), {"start.sh", "src"}) == [start]


@pytest.mark.parametrize(
    "line",
    ["start.sh  --port 8080", "./start.sh    the start", "serve.sh    the start"],
    ids=["an option after the gap", "a path the README runs", "a name the product does not hold"],
)
def test_a_line_that_is_not_a_listing_row_is_still_a_start(line):
    readme = f"# App\n\n## Running\n\nStart it:\n\n```sh\n{line}\n```\n"

    assert stranger_replay.the_start_lines(readme, ["start.sh", "serve.sh"], (), {"start.sh", "src"}) == [line]
