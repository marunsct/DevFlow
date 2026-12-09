"""A README start line that keeps data in a system folder (`export DATA_DIR=/var/lib/<name>`) is replayed with a folder
the replaying user can write.

Measured: a service's README started it with `export DATA_DIR=/var/lib/<name>`, `export PORT=8000`, `sh start.sh`.
The release replayed that line as written, as a user who is not root, and the service exited at start on "Permission
denied" making that folder; a product whose every other check passed was called not deliverable. A stranger without
that system folder picks one of their own.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from app.acceptance import stranger_replay

not_as_root = pytest.mark.skipif(os.geteuid() == 0, reason="root can write every folder")

README = """# A service

## Starting the service

Set the two environment variables and run `start.sh`:

```sh
export DATA_DIR={place}
export PORT=8000
sh start.sh
```

`DATA_DIR` defaults to `data`.
"""

#: What the service's own start does with the folder: makes it, then keeps a file in it.
START = '#!/bin/sh\nmkdir -p "$DATA_DIR" || exit 3\necho "$PORT" > "$DATA_DIR/kept.txt" || exit 3\n' \
        'echo "$DATA_DIR" > where.txt\n'


def _replayed(project: Path, place: str, port: int = 4321) -> subprocess.CompletedProcess[str]:
    (project / "start.sh").write_text(START)
    lines = stranger_replay.the_start_lines(README.format(place=place), ["start.sh"])
    script = stranger_replay.on_this_port(lines, port)
    return subprocess.run(["sh", "-c", script], cwd=project, capture_output=True, text=True, timeout=20)


@not_as_root
@pytest.mark.skipif(os.access("/var/lib", os.W_OK), reason="this user can write the system folder")
def test_the_measured_system_folder_is_replaced_by_one_the_reader_can_write(tmp_path):
    done = _replayed(tmp_path, "/var/lib/the-service")

    assert done.returncode == 0, done.stderr
    used = Path((tmp_path / "where.txt").read_text().strip())
    assert used != Path("/var/lib/the-service")
    assert (used / "kept.txt").read_text().strip() == "4321"


@not_as_root
def test_a_folder_under_one_the_user_cannot_write_is_replaced(tmp_path):
    locked = tmp_path / "locked"
    locked.mkdir()
    locked.chmod(0o555)
    project = tmp_path / "project"
    project.mkdir()
    try:
        done = _replayed(project, str(locked / "data"))
    finally:
        locked.chmod(0o755)

    assert done.returncode == 0, done.stderr
    assert not (locked / "data").exists()
    assert Path((project / "where.txt").read_text().strip()).is_dir()


def test_a_folder_the_user_can_write_is_kept_as_written(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    done = _replayed(project, str(tmp_path / "kept" / "data"))

    assert done.returncode == 0, done.stderr
    assert (project / "where.txt").read_text().strip() == str(tmp_path / "kept" / "data")
    assert (tmp_path / "kept" / "data" / "kept.txt").read_text().strip() == "4321"


@not_as_root
def test_a_file_under_a_folder_the_user_cannot_write_keeps_its_name_in_a_fresh_folder(tmp_path):
    locked = tmp_path / "locked"
    locked.mkdir()
    locked.chmod(0o555)
    (tmp_path / "start.sh").write_text('#!/bin/sh\necho "$DB_FILE" > where.txt\n')
    script = stranger_replay.on_this_port([f"DB_FILE={locked}/app.db sh start.sh"], 4321)
    try:
        done = subprocess.run(["sh", "-c", script], cwd=tmp_path, capture_output=True, text=True, timeout=20)
    finally:
        locked.chmod(0o755)

    assert done.returncode == 0, done.stderr
    used = Path((tmp_path / "where.txt").read_text().strip())
    assert used.name == "app.db"
    assert used.parent.is_dir() and used.parent != locked


@not_as_root
def test_a_folder_that_exists_is_kept_as_written_even_when_the_user_cannot_write_it(tmp_path):
    shared = tmp_path / "shared"
    shared.mkdir()
    shared.chmod(0o555)
    (tmp_path / "start.sh").write_text('#!/bin/sh\necho "$LIB_DIR" > where.txt\n')
    script = stranger_replay.on_this_port([f"LIB_DIR={shared} sh start.sh"], 4321)
    try:
        done = subprocess.run(["sh", "-c", script], cwd=tmp_path, capture_output=True, text=True, timeout=20)
    finally:
        shared.chmod(0o755)

    assert done.returncode == 0, done.stderr
    assert (tmp_path / "where.txt").read_text().strip() == str(shared)


@pytest.mark.parametrize("line", [
    "export EXTRA_PATH=/opt/one:/opt/two",
    "export DATA_DIR=data",
    "DATA_DIR=./var/data sh start.sh",
    "export CONFIG=/etc/app.conf",
    'DATA_DIR="$HOME/data" sh start.sh',
])
def test_a_relative_place_or_a_setting_that_is_not_a_place_is_left_as_written(line):
    assert stranger_replay.on_this_port([line], 4321) == line
