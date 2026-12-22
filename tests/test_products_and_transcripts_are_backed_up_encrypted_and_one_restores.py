"""The delivered products and the transcripts are in the nightly backup, encrypted, and one restores (plan 12-22, item 9).

Measured at the deep review of 12-22: the nightly backup held the database alone, in a file the group could read; the
products (17.7 GB) and transcripts (13.6 GB) lived only in one Docker volume. `scripts/loop/evidence_backup.py` archives
each run's workspace and transcripts with `gpg --symmetric` under an operator-declared key file, refuses (and says so)
with no key, and `backup --check` decrypts one product into a scratch folder. These tests use the host's real `tar` and
`gpg` on a stand-in of the worker's data folder.
"""
from __future__ import annotations

import importlib.util
import os
import shutil
import stat
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "scripts" / "loop"
NOW = datetime(2026, 12, 22, 3, 0, tzinfo=timezone.utc)

pytestmark = pytest.mark.skipif(shutil.which("gpg") is None or shutil.which("tar") is None,
                                reason="needs the host's gpg and tar")


def _module():
    spec = importlib.util.spec_from_file_location("evidence_backup_under_test", SOURCE / "evidence_backup.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses read their module's namespace
    spec.loader.exec_module(module)
    return module


E = _module()


@pytest.fixture
def world(tmp_path):
    """A worker data folder with two finished runs and a live one, a key file, and the worker as a local stand-in."""
    data = tmp_path / "worker-data"
    for run in ("run-1", "run-2", "run-live"):
        workspace = data / "workspaces" / "default" / f"workspace-{run}"
        (workspace / "src").mkdir(parents=True)
        (workspace / "src" / "app.py").write_text(f"print('the product of {run}')\n")
        (workspace / "node_modules" / "left-pad").mkdir(parents=True)
        (workspace / "node_modules" / "left-pad" / "index.js").write_text("installed, never written by the run\n")
        (data / "transcripts").mkdir(parents=True, exist_ok=True)
        (data / "transcripts" / f"{run}.jsonl").write_text('{"kind": "model_request"}\n{"kind": "model_response"}\n')
    key = tmp_path / "backup.key"
    key.write_text("a long operator passphrase\n")
    key.chmod(0o600)
    listing = "\n".join(
        [str(p).replace(str(data), "/app/data") for p in sorted((data / "workspaces" / "default").iterdir())]
        + [str(p).replace(str(data), "/app/data") for p in sorted((data / "transcripts").iterdir())])

    def worker(argv):
        return [arg.replace("/app/data", str(data)) for arg in argv]

    rows = [E.RunRow("run-1", "completed", "2026-12-21T10:00:00+00:00"),
            E.RunRow("run-2", "failed", "2026-12-21T11:00:00+00:00"),
            E.RunRow("run-live", "running", "2026-12-22T02:59:00+00:00")]
    return {"data": data, "key": key, "listing": listing, "worker": worker, "rows": rows,
            "where": tmp_path / "backup" / "evidence", "tmp": tmp_path}


def _backup(world, rows=None, now=NOW, most=200, days=60):
    said: list[str] = []
    failed = E.backup(rows or world["rows"], world["listing"], world["key"], world["where"], world["worker"], now=now,
                      most=most, retention_days=days, exclude=E.DEFAULT_EXCLUDE, say=said.append)
    return failed, said


def test_each_finished_runs_product_and_transcript_is_archived_encrypted_and_the_live_one_waits(world):
    failed, said = _backup(world)

    where = world["where"]
    assert failed == 0
    assert sorted(p.name for p in where.iterdir() if p.is_dir()) == ["run-1", "run-2"]
    archive = (where / "run-1" / E.PRODUCT).read_bytes()
    assert b"the product of run-1" not in archive and b"app.py" not in archive  # encrypted, not merely compressed
    assert stat.S_IMODE((where / "run-1" / E.PRODUCT).stat().st_mode) == 0o600
    assert stat.S_IMODE(where.stat().st_mode) == 0o700
    assert "2 run(s) archived, 0 failed" in said[-1] and "1 still to archive" not in said[-1]


def test_the_check_restores_a_product_without_its_installed_folders_and_its_transcript(world):
    _backup(world)
    scratch = world["tmp"] / "scratch"
    scratch.mkdir()

    ok, line = E.restore_one(world["where"], world["key"], scratch)

    assert ok, line
    restored = list((scratch / "product").rglob("*"))
    assert any(p.name == "app.py" for p in restored)
    assert not any(p.name == "node_modules" for p in restored)
    assert "product restored (1 files), transcript restored (2 lines)" in line


def test_the_check_fails_with_the_wrong_key(world):
    _backup(world)
    wrong = world["tmp"] / "wrong.key"
    wrong.write_text("not the passphrase\n")
    wrong.chmod(0o600)
    scratch = world["tmp"] / "scratch"
    scratch.mkdir()

    ok, line = E.restore_one(world["where"], wrong, scratch)

    assert not ok and "did NOT restore" in line


def test_a_run_is_archived_again_only_when_its_record_changed_and_newest_first_up_to_the_nights_limit(world):
    _, said_first = _backup(world, most=1)
    held_first = sorted(E.load_manifest(world["where"]))
    _, _ = _backup(world)
    unchanged_written = (world["where"] / "run-1" / E.PRODUCT).stat().st_mtime_ns
    _, said_same = _backup(world)
    rows = [E.RunRow("run-1", "completed", "2026-12-22T01:00:00+00:00"), *world["rows"][1:]]
    _, said_changed = _backup(world, rows=rows)

    assert held_first == ["run-2"] and "1 still to archive" in said_first[-1]
    assert "0 run(s) archived" in said_same[-1]
    assert (world["where"] / "run-1" / E.PRODUCT).stat().st_mtime_ns >= unchanged_written
    assert "1 run(s) archived" in said_changed[-1]


def test_an_archive_goes_only_once_its_workspace_is_gone_and_it_is_older_than_the_retention(world):
    _backup(world)
    shutil.rmtree(world["data"] / "workspaces" / "default" / "workspace-run-1")
    world["listing"] = "\n".join(line for line in world["listing"].splitlines() if "workspace-run-1" not in line)

    _backup(world, now=NOW + timedelta(days=30))
    kept_at_thirty = sorted(E.load_manifest(world["where"]))
    _backup(world, now=NOW + timedelta(days=61))

    assert kept_at_thirty == ["run-1", "run-2"]
    assert sorted(E.load_manifest(world["where"])) == ["run-2"]  # run-2's workspace still exists: kept
    assert not (world["where"] / "run-1").exists()


@pytest.mark.parametrize("declare, mode, said", [
    ("", 0o600, "no BACKUP_KEY_FILE is declared"),
    ("missing.key", 0o600, "does not exist"),
    ("backup.key", 0o644, "can be read by others"),
])
def test_without_a_usable_key_the_parts_are_refused_and_never_written_plain(world, declare, mode, said):
    world["key"].chmod(mode)
    environ = {"BACKUP_KEY_FILE": str(world["tmp"] / declare) if declare else ""}

    with pytest.raises(E.Refused, match=said):
        E.key_file(environ)


# --- through loop.sh -------------------------------------------------------------------------------------------------

FAKE_DOCKER = """#!/bin/sh
case "$*" in
  "compose ps"*) exit 0 ;;
  *pg_dump*) printf 'THE-DATABASE-DUMP' ;;
  *pg_restore*) cat > "$RESTORED_TO" ;;
  *json_agg*) echo '[]' ;;
  *) exit 0 ;;
esac
"""


@pytest.fixture
def loop(tmp_path):
    scripts = tmp_path / "scripts" / "loop"
    scripts.mkdir(parents=True)
    for name in ("loop.sh", "evidence_backup.py"):
        shutil.copy(SOURCE / name, scripts / name)
    (tmp_path / ".venv" / "bin").mkdir(parents=True)
    (tmp_path / ".venv" / "bin" / "python").symlink_to(sys.executable)
    stand_ins = tmp_path / "stand-ins"
    stand_ins.mkdir()
    (stand_ins / "docker").write_text(FAKE_DOCKER)
    (stand_ins / "docker").chmod(0o755)
    key = tmp_path / "backup.key"
    key.write_text("a long operator passphrase\n")
    key.chmod(0o600)

    def run(*words, **env):
        environment = {"PATH": f"{stand_ins}{os.pathsep}{os.environ['PATH']}", "HOME": str(tmp_path),
                       "RESTORED_TO": str(tmp_path / "restored"), **env}
        return subprocess.run(["bash", str(scripts / "loop.sh"), *words], capture_output=True, text=True,
                              env=environment, timeout=120, cwd=tmp_path)

    return tmp_path, key, run


def test_with_no_key_the_nightly_says_the_parts_are_refused_and_writes_none(loop):
    root, _, run = loop
    done = run("backup")

    assert done.returncode == 0, done.stderr
    assert "evidence backup refused: no BACKUP_KEY_FILE is declared" in done.stdout
    assert not (root / "data" / "backups" / "evidence").exists()


def test_with_a_key_the_dump_copy_off_the_data_disk_is_encrypted_and_restore_reads_it(loop):
    root, key, run = loop
    off_disk = root / "external"
    done = run("backup", BACKUP_DIR=str(off_disk), BACKUP_KEY_FILE=str(key))

    assert done.returncode == 0, done.stderr
    day = next((off_disk / "daily").iterdir())
    assert sorted(p.name for p in day.iterdir()) == ["langchain.dump.gpg"]
    assert b"THE-DATABASE-DUMP" not in (day / "langchain.dump.gpg").read_bytes()
    local = next((root / "data" / "backups").glob("20*"))
    assert stat.S_IMODE((local / "langchain.dump").stat().st_mode) == 0o600  # readable by this user alone
    assert "backup copied (encrypted)" in done.stdout

    restored = run("restore", str(day), "scratch_db", BACKUP_KEY_FILE=str(key))
    assert restored.returncode == 0, restored.stderr
    assert (root / "restored").read_text() == "THE-DATABASE-DUMP"
