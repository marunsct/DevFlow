"""The watchdog reads the memory where the harness and its commands run, not the host's alone, on two readings.

Measured in the frozen week: the Docker VM the worker and every command's container run in had 1.15 GB available of
10 GB with no run live, its swap full, and workers were killed there for memory while the host beside it had 60 GB
free. The watchdog read the host's memory only, so it would have resumed runs straight back into the shortage. And the
host's four "critical" readings of one day were single samples, each recovered thirty seconds later.
"""
from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "scripts" / "loop"

#: Answers each call the watchdog makes to Docker; the worker's /proc/meminfo is `$WORKER_MEMINFO`.
DOCKER = """#!/bin/sh
case "$*" in
  *"ps -q --status running worker"*) echo worker-1 ;;
  *"ps -q db"*) echo db-1 ;;
  *"exec -T worker cat /proc/meminfo"*) cat "$WORKER_MEMINFO" ;;
  *"exec -T worker python -"*) cat >/dev/null; printf 'READY default\\nALL READY\\n' ;;
  *"exec -T worker sh -c"*) : ;;
  *psql*) echo '[]' ;;
esac
"""


def _executable(path: Path, text: str) -> None:
    path.write_text(text)
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


def _check(tmp_path: Path, worker_mem_available_kb: int) -> dict:
    loop = tmp_path / "scripts" / "loop"
    loop.mkdir(parents=True)
    shutil.copy(SOURCE / "watchdog.py", loop / "watchdog.py")
    _executable(loop / "disk_ready.py", "print('DISK OK /data: 400 GB free (40%)')\n")
    _executable(loop / "model_ready.py", "")
    stand_ins = tmp_path / "stand-ins"
    stand_ins.mkdir()
    _executable(stand_ins / "docker", DOCKER)
    meminfo = tmp_path / "meminfo"
    meminfo.write_text(f"MemTotal:       10221568 kB\nMemAvailable:   {worker_mem_available_kb} kB\n")
    done = subprocess.run(
        [sys.executable, str(loop / "watchdog.py"), "--dry-run"], capture_output=True, text=True, timeout=120,
        cwd=tmp_path, env={"PATH": f"{stand_ins}{os.pathsep}{os.environ['PATH']}", "WORKER_MEMINFO": str(meminfo),
                           "WATCHDOG_READING_GAP_SECONDS": "0", "WATCHDOG_MIN_MEMORY_GB": "0"})
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


def test_memory_short_where_commands_run_is_alerted_though_the_host_has_plenty(tmp_path):
    summary = _check(tmp_path, worker_mem_available_kb=1_205_248)  # 1.15 GB

    assert summary["vm_memory_gb"] == 1.1
    assert "vm-memory" in summary["alerts"]


def test_memory_to_spare_where_commands_run_raises_nothing(tmp_path):
    summary = _check(tmp_path, worker_mem_available_kb=4_194_304)  # 4 GB

    assert summary["vm_memory_gb"] == 4.0
    assert "vm-memory" not in summary["alerts"]


def _watchdog():
    import importlib.util

    spec = importlib.util.spec_from_file_location("watchdog_two_readings", SOURCE / "watchdog.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_a_single_low_reading_that_recovers_is_not_low():
    readings = iter([0.8, 3.2])

    assert _watchdog().two_readings(lambda: next(readings), 1.5, lambda seconds: None, 5) == 3.2


def test_two_low_readings_in_a_row_are_low():
    readings = iter([0.8, 1.1])

    assert _watchdog().two_readings(lambda: next(readings), 1.5, lambda seconds: None, 5) == 1.1
