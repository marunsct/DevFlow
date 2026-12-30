"""The stranger replay starts the product as a stranger's machine would: no tool of the project's own on the PATH
(LF.2406).

Measured on a delivered service: its start file ran `command -v gunicorn && exec gunicorn ...`. In the sandbox the
project's virtualenv led the PATH, so the locked suite and the stranger replay both passed; started anywhere else the
bare name found another environment's copy, without the product's framework, and not one hidden test reached it. Now
the replay puts no folder of the project's installs ahead on the PATH, and each such tool the start names by its bare
name is first found as a stand-in that runs the next copy on the PATH or, with none, says so.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from app.acceptance import stranger_replay
from app.stacks import contract, pack_named

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

_SERVER = """\
import http.server, os
class Answer(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
http.server.HTTPServer(("127.0.0.1", int(os.environ["PORT"])), Answer).serve_forever()
"""

#: The project's own server program, as an install puts one in its virtualenv's programs.
_ITS_OWN_SERVER = "#!/bin/sh\nexec python3 server.py\n"


@pytest.fixture
def started_here(monkeypatch):
    """The product's start runs as a child of this process (in-container mode), for real."""
    monkeypatch.setenv("SANDBOX_EXECUTION_MODE", "in-container")


def _its_own_programs(project: Path) -> None:
    programs = project / ".venv" / "bin"
    programs.mkdir(parents=True, exist_ok=True)
    if not (programs / "python3").exists():
        (programs / "python3").symlink_to(sys.executable)
    (programs / "serve-notes").write_text(_ITS_OWN_SERVER)
    (programs / "serve-notes").chmod(0o755)


def _a_service(root: Path, start: str) -> Path:
    contract.write(root, pack_named("python-http-api"), "notes", "Notes")
    project = root / "notes"
    project.mkdir()
    (project / "server.py").write_text(_SERVER)
    (project / "start.sh").write_text(start)
    (project / "README.md").write_text("# Notes\n\nStart it:\n\n```sh\nsh start.sh\n```\n")
    (project / "requirements.txt").write_text("framework>=1\n")
    _its_own_programs(project)
    return project


def _installs(root: Path):
    """The install edge: a fresh checkout's install puts the project's own programs in its virtualenv."""
    def run(argv, category, where):
        _its_own_programs(root / where)
        return {"returncode": 0, "stdout": "", "stderr": ""}
    return run


_BARE = "#!/bin/sh\ncommand -v serve-notes >/dev/null && exec serve-notes\nexec python3 -c 'raise SystemExit(3)'\n"


def test_a_start_that_runs_the_project_s_own_tool_by_its_bare_name_is_a_gap_that_names_it(tmp_path, started_here):
    _a_service(tmp_path, _BARE)

    gaps = stranger_replay.what_a_stranger_finds(tmp_path, runner=_installs(tmp_path))

    assert len(gaps) == 1, gaps
    assert gaps[0].startswith(stranger_replay.STRANGER_REPLAY_FAILS + stranger_replay.README_START_FAILS)
    # What a fixer reads: the tool run by its bare name, and the project's own copy to name by its path instead.
    assert "`serve-notes` by its bare name" in gaps[0]
    assert "`notes/.venv/bin/serve-notes`" in gaps[0]
    assert not BANNED.search(gaps[0])
    # Nothing of the replay's own is left in the workspace to ship.
    assert not (tmp_path / stranger_replay.STAND_INS).exists()


def test_a_start_that_names_the_project_s_own_copy_by_its_path_adds_no_gap(tmp_path, started_here):
    _a_service(tmp_path, "#!/bin/sh\nexec .venv/bin/serve-notes\n")

    assert stranger_replay.what_a_stranger_finds(tmp_path, runner=_installs(tmp_path)) == []


def test_a_bare_interpreter_every_machine_has_still_starts_the_product(tmp_path, started_here):
    # `python3` is in the project's virtualenv too; its stand-in runs the next copy on the PATH, the machine's own.
    _a_service(tmp_path, "#!/bin/sh\nexec python3 server.py\n")

    assert stranger_replay.what_a_stranger_finds(tmp_path, runner=_installs(tmp_path)) == []


def test_in_a_command_s_own_container_the_start_s_path_is_the_stand_ins_alone(tmp_path, monkeypatch):
    """The image's own PATH, behind only the stand-ins: a caller's PATH takes the project's virtualenv off the front."""
    from app.acceptance import start_probe

    monkeypatch.setenv("SANDBOX_EXECUTION_MODE", "container")
    _a_service(tmp_path, _BARE)
    given: dict = {}

    def in_its_container(repo_root, project, env, ready, command="", wait=0, printed=False):
        given.update(env)
        # The stand-in as the container runs it: the next copy on the PATH, else what it says.
        ran = subprocess.run(["sh", "-c", "exec serve-notes"], capture_output=True, text=True,
                             env={"PATH": env["PATH"] + os.pathsep + "/usr/bin:/bin"}, timeout=10)
        return f"the service exited with code {ran.returncode} before answering", ran.stderr

    monkeypatch.setattr(start_probe, "_probe_in_its_container", in_its_container)

    gaps = stranger_replay.what_a_stranger_finds(tmp_path, runner=_installs(tmp_path))

    assert given["PATH"] == str(tmp_path / stranger_replay.STAND_INS)
    assert len(gaps) == 1 and "exited with code 127" in gaps[0], gaps
    assert "`serve-notes` by its bare name" in gaps[0]
