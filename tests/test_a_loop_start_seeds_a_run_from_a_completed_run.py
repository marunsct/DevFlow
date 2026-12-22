"""`loop.sh start` with `SEED_RUN` starts the run seeded from a completed run's product (combined plan 2026-12-22,
item 8).

The medium lane's first trial is a hand cut: part A a small run, then part B seeded on part A's product, as the
chain itself starts its next part (a run seeded from a run, whose green tests are held as its baseline). The start
command could seed only from a directory uploaded as an archive, which is a different seed: the product is copied
out of the worker by hand and its run is not named. The API's start (the HTTP edge) is faked here and records the
body it is sent.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

FAKE_DOCKER = textwrap.dedent("""\
    #!/usr/bin/env bash
    case "$*" in *exec*) cat >/dev/null; echo "ALL READY" ;; esac
    exit 0
    """)

# The API: a token, a new run, and the start, whose body is kept in $CALLS/start.json.
FAKE_CURL = textwrap.dedent("""\
    #!/usr/bin/env bash
    args="$*"
    case "$args" in
      */api/auth/token*) echo '{"access_token": "t"}' ;;
      */start*)
        while [ $# -gt 0 ]; do [ "$1" = "-d" ] && printf '%s' "$2" > "$CALLS/start.json"; shift; done
        printf '{"status": "queued"}\\n202' ;;
      *-X\\ DELETE*) : ;;
      */api/runs*) echo '{"run_id": "run-new"}' ;;
    esac
    exit 0
    """)


def _start(tmp_path: Path, **env: str) -> tuple[subprocess.CompletedProcess, dict]:
    tree = tmp_path / "repo"
    (tree / "scripts" / "loop").mkdir(parents=True)
    # The start checks the switch names it is given against the harness's own register (arms.py), so the copy
    # carries that check and reads the real source.
    for source in [ROOT / "scripts" / "loop" / "loop.sh", *(ROOT / "scripts" / "loop").glob("*.py")]:
        shutil.copy(source, tree / "scripts" / "loop" / source.name)
    (tree / "src").symlink_to(ROOT / "src")
    (tree / "brief.md").write_text("# Part B\n")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name, text in (("docker", FAKE_DOCKER), ("curl", FAKE_CURL)):
        (bin_dir / name).write_text(text)
        (bin_dir / name).chmod(0o755)
    run_env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", "CALLS": str(tmp_path),
               "LOOP_USER": "operator", "LOOP_PASSWORD": "pw", "DISK_MIN_FREE_GB": "0",
               "DISK_MIN_FREE_PERCENT": "0", "DOCKER_DISKS": "", **env}
    for name in ("SEED", "SEED_RUN", "SWITCHES_ON", "SWITCHES_OFF", "PIN_URL", "PIN_MODEL_NAME", "PIN_MODEL"):
        if name not in env:
            run_env.pop(name, None)
    done = subprocess.run(["bash", str(tree / "scripts" / "loop" / "loop.sh"), "start", "brief.md"], cwd=tree,
                          env=run_env, capture_output=True, text=True, timeout=60)
    sent = tmp_path / "start.json"
    return done, json.loads(sent.read_text()) if sent.is_file() else {}


def test_a_start_with_a_run_to_seed_from_is_seeded_from_that_run(tmp_path):
    done, body = _start(tmp_path, SEED_RUN="run-part-a", SWITCHES_ON="MEDIUM_BRIEF_AS_CHAINED_PARTS")

    assert done.returncode == 0, done.stderr
    assert body["source"] == {"type": "run", "run_id": "run-part-a"}
    assert body["switches"] == {"MEDIUM_BRIEF_AS_CHAINED_PARTS": True}


def test_a_start_with_nothing_to_seed_from_sends_no_source(tmp_path):
    done, body = _start(tmp_path)

    assert done.returncode == 0, done.stderr
    assert "source" not in body and body["auto_approve"] is True
