"""A README start line that leaves a value to the reader (`PORT=<port> DATA_DIR=<dir> ./start.sh`) is replayed with values.

Measured: a product whose README said exactly that was called not deliverable although every hidden test passed: the
replay ran the line as written, the shell read `<port>` as a redirect from a file of that name, and the service never
started.
"""
from __future__ import annotations

import subprocess

from app.acceptance import stranger_replay


def test_a_port_and_a_directory_left_to_the_reader_are_filled_in():
    script = stranger_replay.on_this_port(["PORT=<port> DATA_DIR=<dir> ./start.sh"], 4321)

    assert script.startswith("PORT=4321 DATA_DIR=")
    assert "<" not in script and ">" not in script
    assert script.endswith("./start.sh")


def test_a_port_flag_left_to_the_reader_is_filled_in():
    assert stranger_replay.on_this_port(["node serve.js --port <port>"], 5000) == "node serve.js --port 5000"
    assert stranger_replay.on_this_port(["node serve.js --port=<PORT>"], 5000) == "node serve.js --port=5000"


def test_a_setting_that_is_neither_a_port_nor_a_place_is_left_as_written():
    assert stranger_replay.on_this_port(["API_KEY=<your key> ./start.sh"], 5000) == "API_KEY=<your key> ./start.sh"


def test_the_filled_line_really_starts_the_script_with_the_values(tmp_path):
    (tmp_path / "start.sh").write_text('#!/bin/sh\necho "$PORT" > port.txt\n[ -d "$DATA_DIR" ] && echo ok > dir.txt\n')
    script = stranger_replay.on_this_port(["PORT=<port> DATA_DIR=<dir> sh start.sh"], 4321)

    done = subprocess.run(["sh", "-c", script], cwd=tmp_path, capture_output=True, text=True, timeout=20)

    assert done.returncode == 0, done.stderr
    assert (tmp_path / "port.txt").read_text().strip() == "4321"
    assert (tmp_path / "dir.txt").read_text().strip() == "ok"
