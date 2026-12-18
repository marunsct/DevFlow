"""A test suite is refused when the host is short of memory.

Measured: a suite beside a model server and four runs ran the host out of memory and the server was killed.
"""
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "loop" / "memory_ready.py"


@pytest.mark.parametrize(("available_gb", "code"), [(7, 1), (44, 0)])
def test_the_check_refuses_below_the_floor(tmp_path, monkeypatch, available_gb, code):
    monkeypatch.delenv("SUITE_MIN_FREE_GB", raising=False)
    meminfo = tmp_path / "meminfo"
    meminfo.write_text(f"MemTotal: 95420416 kB\nMemAvailable: {available_gb * 1048576} kB\n")

    done = subprocess.run([sys.executable, str(SCRIPT), str(meminfo)], capture_output=True, text=True)

    assert done.returncode == code, done.stdout


@pytest.mark.parametrize(("available_gb", "workers"), [(13, "4"), (24, "8"), (58, "12")])
def test_the_workers_run_at_once_follow_the_free_memory(tmp_path, available_gb, workers):
    meminfo = tmp_path / "meminfo"
    meminfo.write_text(f"MemAvailable: {available_gb * 1048576} kB\n")

    done = subprocess.run([sys.executable, str(SCRIPT), "--workers", str(meminfo)], capture_output=True, text=True)

    assert done.stdout.strip() == workers, done.stderr
