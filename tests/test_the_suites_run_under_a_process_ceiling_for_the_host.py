"""`loop.sh suite` and `suite-production` start their tests under a process ceiling high enough for the host.

The sandbox caps the user's processes and threads (RLIMIT_NPROC, `SANDBOX_MOST_PROCESSES`, 4096 for the product), and
the count is the whole user's: measured on a host busy with other work, the user alone held 4,159 threads and the
suite's sandboxed commands failed with "can't start new thread". The suites set a ceiling from what the user holds
(at least 32768); a value set in the environment wins, and the product's own default does not move.
"""
from __future__ import annotations

import os
import re
import shutil
import stat
import subprocess
from pathlib import Path

from app.tools import sandbox

ROOT = Path(__file__).resolve().parent.parent


def _a_tree(tmp_path: Path) -> Path:
    (tmp_path / "scripts" / "loop").mkdir(parents=True)
    shutil.copy(ROOT / "scripts" / "loop" / "loop.sh", tmp_path / "scripts" / "loop" / "loop.sh")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "production_defaults_expected.txt").write_text("# none\n")
    python = tmp_path / ".venv" / "bin" / "python"
    python.parent.mkdir(parents=True)
    # Stands in for pytest: says the ceiling it was started under as its count of passed tests.
    python.write_text("#!/bin/sh\n"
                      "case \"$*\" in *xdist*) exit 1 ;; esac\n"
                      "printf '%s passed in 1.00s\\n' \"${SANDBOX_MOST_PROCESSES:-0}\"\n")
    python.chmod(python.stat().st_mode | stat.S_IEXEC)
    return tmp_path / "scripts" / "loop" / "loop.sh"


def _ceiling(script: Path, step: str, **env: str) -> int:
    base = {k: v for k, v in os.environ.items() if k not in ("COMPOSE_FILE", "SANDBOX_MOST_PROCESSES")}
    base["PATH"] = "/usr/bin:/bin"  # no docker, no npx: only the suite's own steps run
    done = subprocess.run(["bash", str(script), step], capture_output=True, text=True, env={**base, **env}, timeout=60)
    log = (script.parent.parent.parent / "data" / "loop" / f"{step}.log").read_text()
    return int(re.search(r"(\d+) passed", log).group(1))


def test_both_suites_start_under_a_ceiling_well_above_the_product_s(tmp_path):
    script = _a_tree(tmp_path)

    for step in ("suite", "suite-production"):
        assert _ceiling(script, step) >= 32768, step


def test_a_ceiling_set_in_the_environment_wins(tmp_path):
    assert _ceiling(_a_tree(tmp_path), "suite", SANDBOX_MOST_PROCESSES="5000") == 5000


def test_the_product_s_default_is_unchanged():
    source = (ROOT / "src" / "app" / "tools" / "sandbox.py").read_text()

    assert 'os.environ.get("SANDBOX_MOST_PROCESSES", "4096")' in source
    assert sandbox.MOST_PROCESSES >= 1024
