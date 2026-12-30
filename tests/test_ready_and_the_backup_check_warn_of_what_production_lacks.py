"""`ready` warns of production settings and of no notification channel; `backup --check` says what is not covered.

Measured at the launch review: the live worker ran with ENV=development, an empty SETTINGS_ENCRYPTION_KEY, a `.env`
naming one sandbox mode while the worker ran another, and no notification channel - a run waited 9.5 hours at a gate
with nobody told - and `ready` said none of it. The nightly backup held the database alone; every delivered product
(210 GB of workspaces) and the transcripts were in no backup, and nothing said so.

The script runs for real, in a copy under a temporary root, with `docker` a stand-in that runs the worker's scripts
here and answers the database's questions; the model's own check is a stand-in that says ALL READY.
"""
from __future__ import annotations

import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[1] / "scripts" / "loop"
BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.IGNORECASE)

FAKE_DOCKER = """#!/bin/sh
case "$*" in
  "compose ps"*) exit 0 ;;
  "compose exec -T worker python -"*) shift 6; exec "$WORKER_PYTHON" - "$@" ;;
  *pg_restore*) cat >/dev/null; exit 0 ;;
  *-tAc*) echo 5 ;;
  *) exit 0 ;;
esac
"""


def _script(path: Path, text: str) -> None:
    path.write_text(text)
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


@pytest.fixture
def loop(tmp_path):
    scripts = tmp_path / "scripts" / "loop"
    scripts.mkdir(parents=True)
    for name in ("loop.sh", "production_ready.py", "backup_coverage.py", "evidence_backup.py", "db_waits.py"):
        shutil.copy(SOURCE / name, scripts / name)
    # The model's check and the others `ready` runs, as stand-ins: this is about the lines beside the verdict.
    (scripts / "disk_ready.py").write_text("print('DISK ok')\n")
    (scripts / "model_ready.py").write_text("print('READY default')\nprint('ALL READY')\n")
    (scripts / "lookup_ready.py").write_text("print('LOOKUPS stand-in: answers')\n")
    (tmp_path / ".venv" / "bin").mkdir(parents=True)
    (tmp_path / ".venv" / "bin" / "python").symlink_to(sys.executable)
    stand_ins = tmp_path / "stand-ins"
    stand_ins.mkdir()
    _script(stand_ins / "docker", FAKE_DOCKER)
    data = tmp_path / "worker-data"
    (data / "workspaces" / "run-1").mkdir(parents=True)
    (data / "workspaces" / "run-1" / "app.py").write_text("x" * 2048)
    (data / "transcripts").mkdir()
    dump = tmp_path / "data" / "backups" / "2026-12-01"
    dump.mkdir(parents=True)
    (dump / "langchain.dump").write_text("dump")

    def run(*words, env_file="", **worker_env):
        (tmp_path / ".env").write_text(env_file)
        environment = {
            "PATH": f"{stand_ins}{os.pathsep}{os.environ['PATH']}", "WORKER_PYTHON": sys.executable,
            "DATA_DIR": str(data), "HOME": str(tmp_path), **worker_env,
        }
        return subprocess.run(["bash", str(scripts / "loop.sh"), *words], capture_output=True, text=True,
                              env=environment, timeout=60)

    return run


def test_ready_warns_of_development_an_empty_key_a_mode_mismatch_and_no_channel_and_keeps_its_verdict(loop):
    done = loop("ready", env_file="SANDBOX_EXECUTION_MODE=in-container\n", ENV="development",
                SANDBOX_EXECUTION_MODE="container", SETTINGS_ENCRYPTION_KEY="")

    lines = done.stdout.splitlines()
    warned = [line for line in lines if line.startswith("WARN")]
    assert done.returncode == 0 and lines[-1] == "ALL READY"
    assert any("ENV=production" in line for line in warned)
    assert any("SETTINGS_ENCRYPTION_KEY is empty" in line for line in warned)
    assert any("sandbox mode mismatch" in line for line in warned)
    assert any("no notification channel" in line for line in warned)
    assert "in-container" not in done.stdout  # names only, never a value


def test_ready_says_a_production_worker_is_set_up_and_prints_no_value(loop):
    done = loop("ready", env_file='SANDBOX_EXECUTION_MODE="container"\n', ENV="production",
                SANDBOX_EXECUTION_MODE="container", SETTINGS_ENCRYPTION_KEY="the-key-value",
                NOTIFY_WEBHOOK_URL="https://hooks.example/the-hook-value")

    assert done.returncode == 0 and done.stdout.splitlines()[-1] == "ALL READY"
    assert not [line for line in done.stdout.splitlines() if line.startswith("WARN")]
    assert "the-key-value" not in done.stdout and "the-hook-value" not in done.stdout


def test_the_backup_check_says_products_and_transcripts_are_not_in_the_backup_set(loop):
    done = loop("backup", "--check")

    assert done.returncode == 0, done.stderr
    assert any(line.startswith("WARN backup: products NOT in the backup set") for line in done.stdout.splitlines())
    assert any(line.startswith("WARN backup: transcripts NOT in the backup set") for line in done.stdout.splitlines())
    assert "restore check" in done.stdout


def _coverage():
    import importlib.util

    spec = importlib.util.spec_from_file_location("backup_coverage", SOURCE / "backup_coverage.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_a_folder_over_the_limit_is_said_to_be_too_large_and_one_covered_is_not_warned_of(tmp_path):
    lines = _coverage().report({"database", "transcripts"},
                               {"products": (tmp_path, 400 * 1024 ** 3, True), "transcripts": (tmp_path, 1, True)}, 300)

    assert lines[1].startswith("WARN backup: products NOT in the backup set - 400.0 GB")
    assert "over 300 GB, too large for the nightly copy" in lines[1]
    assert lines[2] == "backup: transcripts covered"


def test_what_ready_and_the_backup_check_print_names_no_banned_word(loop):
    printed = loop("ready", ENV="development", NOTIFY_EMAIL="someone@example.com").stdout + loop("backup", "--check").stdout

    assert not BANNED.search(printed)
