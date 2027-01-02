"""A start file the team wrote is given the defaults the packs' start files have, at release (LF.2128).

Measured on three releases that passed every hidden test: the stranger replay ran the README's `sh start.sh` with only
`PORT` set, the product's own start stopped on "DATA_DIR environment variable is not set", and each was not
deliverable. The brief names `DATA_DIR` and gives it no default; a pack's kept start file gives one (LF.2062), a start
file written for a proven setup did not.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from types import SimpleNamespace

import pytest

from app import completion_verdict
from app.acceptance import junit, stranger_replay, suite
from app.acceptance.criteria import Criterion, number
from app.graph import delivery
from app.stacks import contract, pack_named, release_docs
from app.stacks.custom_setup import PROVEN_SETUP, pack_from
from app.stacks.packs._service import DATA_FOLDER, HOST_DEFAULT

#: A service that refuses to start without `DATA_DIR`, then serves every GET on `PORT`.
SERVER = """\
import http.server, os, sys
data = os.environ.get("DATA_DIR")
if not data:
    sys.exit("DATA_DIR environment variable is not set")
os.makedirs(data, exist_ok=True)
class Answer(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
http.server.HTTPServer(("127.0.0.1", int(os.environ["PORT"])), Answer).serve_forever()
"""

README = "# Notes\n\n## Running it\n\nFrom this directory:\n\n```sh\nsh start.sh\n```\n"

SETUP = {
    "kind": "http_api", "language": "python", "install": [["python3", "-m", "pip", "install", "-r", "requirements.txt"]],
    "unit_test": ["python3", "-m", "pytest", "tests"], "acceptance_test": ["python3", "-m", "pytest", "acceptance"],
    "unit_report": "test-results/unit.xml", "acceptance_report": "test-results/acceptance.xml",
    "unit_dir": "tests", "acceptance_dir": "acceptance", "unit_pattern": "test_*.py",
    "acceptance_pattern": "test_*.py", "kept": {"start.sh": "", "requirements.txt": ""},
}


def _a_proven_setup(tmp_path, start: str = "#!/bin/sh\nexec python3 server.py\n", server: str = SERVER):
    setup = json.loads(json.dumps(SETUP))
    contract.write(tmp_path, pack_from({"pack": PROVEN_SETUP, "setup": setup}), "notes", "Notes",
                   extra={"setup": setup})
    project = tmp_path / "notes"
    project.mkdir(exist_ok=True)
    (project / "server.py").write_text(server)
    (project / "start.sh").write_text(start)
    (project / "requirements.txt").write_text("")
    (project / "README.md").write_text(README)
    return tmp_path


@pytest.fixture
def started_here(monkeypatch):
    """The product's start runs as a child of this process (in-container mode), for real."""
    monkeypatch.setenv("SANDBOX_EXECUTION_MODE", "in-container")


def _no_install(argv, category, where):
    """A sandbox that runs no install: the start is replayed on what the workspace holds."""
    return {"error": "no install is run here"}


def test_a_start_file_with_no_data_folder_default_is_given_the_pack_s_and_the_readme_s_start_then_starts(
        tmp_path, started_here):
    root = _a_proven_setup(tmp_path)
    before = stranger_replay.what_a_stranger_finds(root, runner=_no_install)
    assert len(before) == 1 and "DATA_DIR" in before[0], before

    release_docs.complete_the_handoff(root)

    assert (root / "notes" / "start.sh").read_text() == "#!/bin/sh\n" + DATA_FOLDER + "exec python3 server.py\n"
    assert stranger_replay.what_a_stranger_finds(root, runner=_no_install) == []
    notes = release_docs.what_the_start_was_given(root)
    assert len(notes) == 1 and notes[0].startswith(release_docs.START_DEFAULTS_ADDED) and "`DATA_DIR`" in notes[0]
    assert not completion_verdict.is_blocking(notes[0])


def test_the_start_given_only_port_runs_past_the_missing_data_folder(tmp_path):
    root = _a_proven_setup(tmp_path, server='import os, sys\nd = os.environ.get("DATA_DIR")\n'
                                            'sys.exit("DATA_DIR environment variable is not set") if not d else None\n'
                                            'print("started in", d)\n',
                           start=f"#!/bin/sh\nexec {sys.executable} server.py\n")
    only_port = {"PATH": os.environ.get("PATH", ""), "PORT": "8123"}
    run = lambda: subprocess.run(["sh", "start.sh"], cwd=root / "notes", env=only_port, capture_output=True,  # noqa: E731
                                 text=True, timeout=30)
    assert run().returncode == 1

    release_docs.default_what_the_start_reads(root)

    started = run()
    assert started.returncode == 0, started.stderr
    assert "started in data" in started.stdout and (root / "notes" / "data").is_dir()


def test_it_is_given_once_and_its_note_is_kept_for_a_later_release(tmp_path):
    root = _a_proven_setup(tmp_path)
    first = release_docs.default_what_the_start_reads(root)
    text = (root / "notes" / "start.sh").read_text()

    assert release_docs.default_what_the_start_reads(root) == []
    assert (root / "notes" / "start.sh").read_text() == text
    assert release_docs.what_the_start_was_given(root) == first


def test_the_defaults_follow_its_comments_options_and_move_to_its_own_folder_and_cover_the_interface(tmp_path):
    start = '#!/usr/bin/env bash\n# Start the service.\nset -eu\ncd "$(dirname "$0")" || exit 1\nexec python3 server.py\n'
    root = _a_proven_setup(tmp_path, start=start, server=SERVER.replace(
        '("127.0.0.1",', '(os.environ["HOST"],'))

    release_docs.default_what_the_start_reads(root)

    assert (root / "notes" / "start.sh").read_text() == (
        '#!/usr/bin/env bash\n# Start the service.\nset -eu\ncd "$(dirname "$0")" || exit 1\n'
        + DATA_FOLDER + HOST_DEFAULT + "exec python3 server.py\n")


@pytest.mark.parametrize("line", [
    'exec env DATA_DIR="${DATA_DIR:-./store}" python3 server.py',
    ': "${DATA_DIR:=./store}"\nexec python3 server.py',
    "DATA_DIR=./store exec python3 server.py",
    "export DATA_DIR=./store\nexec python3 server.py",
    '[ -z "$DATA_DIR" ] && DATA_DIR=./store\nexport DATA_DIR\nexec python3 server.py',
])
def test_a_start_file_that_gives_the_data_folder_itself_is_left_as_it_is(tmp_path, line):
    start = f"#!/bin/sh\n{line}\n"
    root = _a_proven_setup(tmp_path, start=start)

    assert release_docs.default_what_the_start_reads(root) == []
    assert (root / "notes" / "start.sh").read_text() == start


@pytest.mark.parametrize("guard", [
    '[ -z "$DATA_DIR" ] && { echo "set DATA_DIR" >&2; exit 2; }',
    'if [ -z "${DATA_DIR:-}" ]; then\n  echo "DATA_DIR is not set" >&2\n  exit 1\nfi',
    'DATA_DIR="${DATA_DIR:-}"\nif [ -z "$DATA_DIR" ]\nthen echo "DATA_DIR is not set" >&2; exit 1; fi',
])
def test_a_start_file_that_stops_without_the_data_folder_is_given_its_default(tmp_path, guard):
    """Measured on a delivered product: the start file's own check stopped a stranger's start, and was read as giving
    the setting a default, so the release gave none."""
    root = _a_proven_setup(tmp_path, start=f'#!/bin/sh\n{guard}\necho "started in $DATA_DIR"\n')

    release_docs.default_what_the_start_reads(root)

    started = subprocess.run(["sh", "start.sh"], cwd=root / "notes", capture_output=True, text=True, timeout=30,
                             env={"PATH": os.environ.get("PATH", ""), "PORT": "8123"})
    assert (started.returncode, started.stdout) == (0, "started in data\n")


def test_a_start_asked_to_refuse_without_the_data_folder_is_given_no_default(tmp_path):
    start = '#!/bin/sh\n[ -n "$DATA_DIR" ] || exit 1\nexec python3 server.py\n'
    root = _a_proven_setup(tmp_path, start=start)
    suite.save_criteria(tmp_path, [
        Criterion("AC-001", "The service exits with 1 when DATA_DIR is not set.", "brief")])

    assert release_docs.default_what_the_start_reads(root) == []


def test_a_default_a_later_pass_took_out_is_no_longer_said_to_be_given(tmp_path):
    root = _a_proven_setup(tmp_path)
    release_docs.default_what_the_start_reads(root)
    (root / "notes" / "start.sh").write_text("#!/bin/sh\nexec python3 server.py --data data\n")

    assert release_docs.what_the_start_was_given(root) == []


def test_a_start_file_that_is_not_a_shell_script_is_named_not_changed(tmp_path):
    start = "#!/usr/bin/env python3\nimport runpy\nrunpy.run_path('server.py')\n"
    root = _a_proven_setup(tmp_path, start=start)

    notes = release_docs.default_what_the_start_reads(root)

    assert (root / "notes" / "start.sh").read_text() == start
    assert len(notes) == 1 and notes[0].startswith(release_docs.START_IS_NOT_A_SHELL_SCRIPT) and "`python3`" in notes[0]
    assert not completion_verdict.is_blocking(notes[0])


def test_a_product_that_reads_none_of_them_outside_its_tests_is_left_as_it_is(tmp_path):
    root = _a_proven_setup(tmp_path, server="print('no settings read here')\n")
    (root / "notes" / "tests").mkdir()
    (root / "notes" / "tests" / "test_server.py").write_text('import os\nos.environ["DATA_DIR"]\n')

    assert release_docs.default_what_the_start_reads(root) == []
    assert (root / "notes" / "start.sh").read_text() == "#!/bin/sh\nexec python3 server.py\n"


def test_a_pack_s_own_start_file_is_never_touched(tmp_path):
    contract.write(tmp_path, pack_named("python-http-api"), "notes", "Notes")
    project = tmp_path / "notes"
    project.mkdir()
    (project / "server.py").write_text(SERVER)
    (project / "start.sh").write_text("#!/bin/sh\nexec python3 server.py\n")

    assert release_docs.default_what_the_start_reads(tmp_path) == []
    assert (project / "start.sh").read_text() == "#!/bin/sh\nexec python3 server.py\n"


def test_the_readme_s_configuration_names_the_default_it_was_given(tmp_path, monkeypatch):
    monkeypatch.setenv("RELEASE_DOCS_REQUIRED", "on")
    root = _a_proven_setup(tmp_path)
    (root / "docs").mkdir()
    (root / "docs" / "technical_specification.md").write_text(
        "# Spec\n\n## Configuration\n\n- variable: `DATA_DIR`; description: where the notes are kept\n")

    release_docs.complete_the_handoff(root)

    assert "| `DATA_DIR` | data | where the notes are kept |" in (root / "notes" / "README.md").read_text()


def test_through_the_release_the_start_is_given_its_default_and_the_stranger_s_start_passes(
        tmp_path, monkeypatch, started_here):
    """The release node: a green locked suite, no pack, a product that refuses to start without `DATA_DIR`."""
    monkeypatch.setenv("ALLOW_COMMAND_EXECUTION", "false")
    (tmp_path / ".project-directory").write_text("notes\n")
    project = tmp_path / "notes"
    project.mkdir()
    (project / "server.py").write_text(SERVER)
    (project / "start.sh").write_text("#!/bin/sh\nexec python3 server.py\n")
    (project / "README.md").write_text(README)
    suite.save_criteria(tmp_path, number("# Brief\n## Features\n- Add a note\n"))
    spec = project / "acceptance" / "test_notes.py"
    spec.parent.mkdir(parents=True)
    spec.write_text("def test_adds():\n    '[AC-1]'\n")
    suite.lock(tmp_path)
    report = junit.Report(found=True, tests=[junit.TestResult(name="[AC-1] adds")])
    monkeypatch.setattr(suite, "run", lambda root: suite._judged(
        root, suite.AcceptanceResult(ran=True, command="pytest acceptance", report=report), True))
    monkeypatch.setattr("app.graph.workflow._stop_if_cancelled", lambda run_id: None)

    update = delivery.release({"repository": SimpleNamespace(root_path=str(tmp_path)),
                               "product_intake": SimpleNamespace(product_name="Notes")},
                              {"configurable": {"thread_id": "t"}}, None)
    gaps = [str(gap) for gap in update.get("completion_gaps") or []]

    assert not [gap for gap in gaps if gap.startswith(stranger_replay.STRANGER_REPLAY_FAILS)], gaps
    given = [gap for gap in gaps if gap.startswith(release_docs.START_DEFAULTS_ADDED)]
    assert len(given) == 1 and not completion_verdict.is_blocking(given[0]), gaps
    assert (project / "start.sh").read_text().startswith("#!/bin/sh\n" + DATA_FOLDER)
