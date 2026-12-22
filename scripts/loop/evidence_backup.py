"""The delivered products and the run transcripts in the nightly backup, encrypted (combined plan 12-22, item 9).

    scripts/loop/loop.sh backup            the database, then this: `evidence_backup.py backup`
    scripts/loop/loop.sh backup --check    the database's restore check, and this one: `evidence_backup.py check`
    scripts/loop/loop.sh restore <dir> <new-db>   reads an encrypted dump copy through `evidence_backup.py decrypt`

Measured at the deep review of 12-22: the nightly backup held the database (6.4 GB, with password hashes and briefs)
in a file the group could read; the products (17.7 GB) and transcripts (13.6 GB) lived only in one Docker volume.
A lost volume lost every delivered product and the evidence every audit reads.

What this keeps. One encrypted archive of each run's workspace (its dependency folders and caches left out, see
`BACKUP_EXCLUDE`) and one of its transcripts, under `<BACKUP_DIR or data/backups>/evidence/<run>/`, with
`manifest.json` saying which version of the run each archive holds (the run record's `updated_at`). A run is archived
again only when its record has changed since, and never while it is live (running, queued, pending): the first night
archives the newest `BACKUP_EVIDENCE_MAX_RUNS` (default 200) and the next nights the rest, so no night runs for hours.

Encrypted or not kept. The key is a file the operator declares (`BACKUP_KEY_FILE` in `data/loop/ops.env`), read by
`gpg --symmetric` (AES256) as its passphrase; it must be readable by its owner alone. With no key declared, or no
`gpg`, these parts are refused and the refusal is said - they are never written unencrypted. With a key, the copy of
the database dump made off the data disk is encrypted too (`langchain.dump.gpg`; `seal`).

Retention. An archive is removed when its run's workspace is gone from the volume (the nightly retention removed it)
and the archive was written more than `RETENTION_DAYS` days ago (default 60): no product loses its last copy while it
still exists, and none is kept long past the retention the owner set.

The check (`check`) decrypts the newest product archive into a fresh scratch folder, counts its files, and decrypts
its transcript: a backup nobody has restored is a hope, not a backup. Exit 1 when a declared backup does not restore.
"""
from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Iterable, Sequence

ROOT = Path(__file__).resolve().parents[2]
#: Where the worker keeps the workspaces and transcripts (the `appdata` volume).
WORKER_DATA = "/app/data"
#: Runs whose files may still be changing: archived once they are not.
LIVE_STATUSES = frozenset({"running", "queued", "pending"})
#: Folders that are installed or rebuilt, never written by the run: left out of a product's archive.
DEFAULT_EXCLUDE = ("node_modules", ".venv", "venv", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
                   ".gradle", ".m2", ".cache")
DEFAULT_MAX_RUNS = 200
DEFAULT_RETENTION_DAYS = 60
PRODUCT = "product.tar.gz.gpg"
TRANSCRIPT = "transcript.tar.gz.gpg"
SAID = "evidence backup"


class Refused(Exception):
    """The encrypted parts cannot be written: no key declared, a key others can read, or no gpg. Said, never bypassed."""


@dataclass
class RunRow:
    run_id: str
    status: str
    updated_at: str


@dataclass
class Inventory:
    """Where each run's workspace and transcripts are inside the worker."""
    workspaces: dict[str, str] = field(default_factory=dict)  # run id -> /app/data/workspaces/<tenant>/workspace-<run>
    transcripts: dict[str, list[str]] = field(default_factory=dict)  # run id -> [/app/data/transcripts/<run>.jsonl]


# --- the key --------------------------------------------------------------------------------------------------------


def key_file(environ: dict[str, str] | os._Environ = os.environ) -> Path:
    """The declared key file, checked; raises `Refused` saying why it cannot be used. Never reads it."""
    declared = (environ.get("BACKUP_KEY_FILE") or "").strip()
    if not declared:
        raise Refused("no BACKUP_KEY_FILE is declared (data/loop/ops.env): products and transcripts are not backed up, "
                      "and are never written unencrypted")
    path = Path(declared).expanduser()
    try:
        info = path.stat()
    except OSError:
        raise Refused(f"the declared BACKUP_KEY_FILE does not exist ({path}): products and transcripts are not backed up")
    if not stat.S_ISREG(info.st_mode) or info.st_size == 0:
        raise Refused(f"the declared BACKUP_KEY_FILE is not a non-empty file ({path})")
    if info.st_mode & 0o077:
        raise Refused(f"the declared BACKUP_KEY_FILE can be read by others (mode {stat.S_IMODE(info.st_mode):o}); "
                      f"`chmod 600 {path}` first")
    if shutil.which("gpg") is None:
        raise Refused("gpg is not installed on this host: products and transcripts are not backed up")
    return path


def gpg_encrypt(key: Path, out: Path) -> list[str]:
    """gpg reading stdin and writing `out`, encrypted with the key file as passphrase (no agent cache)."""
    return ["gpg", "--batch", "--yes", "--quiet", "--pinentry-mode", "loopback", "--no-symkey-cache",
            "--passphrase-file", str(key), "--symmetric", "--cipher-algo", "AES256", "--compress-algo", "none",
            "-o", str(out)]


def gpg_decrypt(key: Path, source: Path) -> list[str]:
    return ["gpg", "--batch", "--quiet", "--pinentry-mode", "loopback", "--no-symkey-cache",
            "--passphrase-file", str(key), "-d", str(source)]


# --- what there is ---------------------------------------------------------------------------------------------------


def read_inventory(listing: str, data: str = WORKER_DATA) -> Inventory:
    """Workspaces and transcripts from `find` output: one path a line, as `inventory_command` prints them."""
    found = Inventory()
    workspaces, transcripts = f"{data}/workspaces/", f"{data}/transcripts/"
    for line in listing.splitlines():
        path = line.strip()
        if path.startswith(workspaces):
            name = path.rsplit("/", 1)[-1]
            if name.startswith("workspace-") and path.count("/") == workspaces.count("/") + 1:
                found.workspaces[name[len("workspace-"):]] = path
        elif path.startswith(transcripts) and path.endswith(".jsonl"):
            name = path.rsplit("/", 1)[-1]
            run = name[: -len(".jsonl")].split(".", 1)[0]
            found.transcripts.setdefault(run, []).append(path)
    return found


def inventory_command(data: str = WORKER_DATA) -> list[str]:
    return ["sh", "-c", f"find {data}/workspaces -mindepth 2 -maxdepth 2 -type d -name 'workspace-*' 2>/dev/null; "
                        f"find {data}/transcripts -maxdepth 1 -type f -name '*.jsonl' 2>/dev/null; true"]


def runs_due(rows: Sequence[RunRow], inventory: Inventory, manifest: dict, most: int) -> list[RunRow]:
    """The runs to archive tonight: not live, with files, changed since their archive; newest first, at most `most`."""
    due = [row for row in rows
           if row.status not in LIVE_STATUSES
           and (row.run_id in inventory.workspaces or row.run_id in inventory.transcripts)
           and (manifest.get(row.run_id) or {}).get("updated_at") != row.updated_at]
    due.sort(key=lambda row: row.updated_at or "", reverse=True)
    return due[: max(0, most)]


def expired(manifest: dict, inventory: Inventory, now: datetime, days: float) -> list[str]:
    """Runs whose archives go: the workspace is gone from the volume and the archive is older than `days` days."""
    gone = []
    for run, entry in manifest.items():
        if run in inventory.workspaces:
            continue
        try:
            written = datetime.fromisoformat(str(entry.get("written")))
        except (TypeError, ValueError):
            continue
        if written.tzinfo is None:
            written = written.replace(tzinfo=timezone.utc)
        if now - written > timedelta(days=days):
            gone.append(run)
    return gone


# --- writing ---------------------------------------------------------------------------------------------------------

Worker = Callable[[list[str]], list[str]]
"""Turns a command to run inside the worker into the argv that runs it from the host."""


def in_the_worker(argv: list[str]) -> list[str]:
    return ["docker", "compose", "exec", "-T", "worker", *argv]


def _pipe_into(source: list[str], sink: list[str], timeout: float) -> tuple[bool, str]:
    """`source | sink`; (both exited 0, what either said on stderr)."""
    with tempfile.TemporaryFile() as errors_a, tempfile.TemporaryFile() as errors_b:
        first = subprocess.Popen(source, stdout=subprocess.PIPE, stderr=errors_a, cwd=ROOT)
        second = subprocess.Popen(sink, stdin=first.stdout, stderr=errors_b, cwd=ROOT)
        assert first.stdout is not None
        first.stdout.close()
        try:
            second.wait(timeout=timeout)
            first.wait(timeout=60)
        except subprocess.TimeoutExpired:
            first.kill()
            second.kill()
            return False, "timed out"
        errors_a.seek(0)
        errors_b.seek(0)
        said = (errors_a.read() + errors_b.read()).decode("utf-8", "replace").strip()
        return first.returncode == 0 and second.returncode == 0, said[-300:]


def archive(worker: Worker, folder: str, names: list[str], excludes: Iterable[str], key: Path, out: Path,
            timeout: float = 1800) -> tuple[bool, str]:
    """`names` under `folder` in the worker, gzipped and encrypted into `out`; written whole or not at all."""
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_name(out.name + ".part")
    tar = ["nice", "-n", "19", "tar", "-C", folder, *[f"--exclude={name}" for name in excludes], "-czf", "-", *names]
    ok, said = _pipe_into(worker(tar), gpg_encrypt(key, part), timeout)
    if ok and part.exists() and part.stat().st_size > 0:
        part.chmod(0o600)
        part.replace(out)
        return True, ""
    part.unlink(missing_ok=True)
    return False, said or "nothing was written"


def load_manifest(where: Path) -> dict:
    try:
        return json.loads((where / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_manifest(where: Path, manifest: dict) -> None:
    part = where / "manifest.json.part"
    part.write_text(json.dumps(manifest, indent=1, sort_keys=True), encoding="utf-8")
    part.chmod(0o600)
    part.replace(where / "manifest.json")


def evidence_dir(environ: dict[str, str] | os._Environ = os.environ) -> Path:
    base = (environ.get("BACKUP_DIR") or "").strip()
    return Path(base) / "evidence" if base else ROOT / "data" / "backups" / "evidence"


def excludes(environ: dict[str, str] | os._Environ = os.environ) -> list[str]:
    said = (environ.get("BACKUP_EXCLUDE") or "").replace(",", " ").split()
    return said or list(DEFAULT_EXCLUDE)


def backup(rows: Sequence[RunRow], listing: str, key: Path, where: Path, worker: Worker, *,
           now: datetime, most: int, retention_days: float, exclude: Sequence[str],
           say: Callable[[str], None] = print) -> int:
    """Archive the runs due, drop the expired; one line said per outcome. Returns how many runs failed."""
    where.mkdir(parents=True, exist_ok=True)
    os.chmod(where, 0o700)
    inventory = read_inventory(listing)
    manifest = load_manifest(where)
    due = runs_due(rows, inventory, manifest, most)
    failed = written = 0
    for row in due:
        entry: dict = {"updated_at": row.updated_at, "status": row.status, "written": now.isoformat()}
        target = where / row.run_id
        ok = True
        workspace = inventory.workspaces.get(row.run_id)
        if workspace:
            parent, name = workspace.rsplit("/", 1)
            done, said = archive(worker, parent, [name], exclude, key, target / PRODUCT)
            ok &= done
            if done:
                entry["product"] = PRODUCT
            else:
                say(f"{SAID}: {row.run_id} product NOT archived ({said})")
        transcripts = inventory.transcripts.get(row.run_id) or []
        if transcripts:
            done, said = archive(worker, f"{WORKER_DATA}/transcripts", [p.rsplit("/", 1)[-1] for p in transcripts],
                                 (), key, target / TRANSCRIPT)
            ok &= done
            if done:
                entry["transcript"] = TRANSCRIPT
            else:
                say(f"{SAID}: {row.run_id} transcript NOT archived ({said})")
        if ok:
            manifest[row.run_id] = entry
            written += 1
            save_manifest(where, manifest)
        else:
            failed += 1
    removed = expired(manifest, inventory, now, retention_days)
    for run in removed:
        shutil.rmtree(where / run, ignore_errors=True)
        manifest.pop(run, None)
    if removed or not due:
        save_manifest(where, manifest)
    waiting = len(runs_due(rows, inventory, manifest, len(rows)))
    say(f"{SAID} -> {where}: {written} run(s) archived, {failed} failed, {len(removed)} expired removed, "
        f"{len(manifest)} held, {waiting} still to archive (encrypted with gpg AES256)")
    return failed


# --- checking --------------------------------------------------------------------------------------------------------


def restore_one(where: Path, key: Path, scratch: Path) -> tuple[bool, str]:
    """Decrypt the newest product archive (and its transcript) into `scratch`; (restored, the line saying so)."""
    manifest = load_manifest(where)
    held = sorted(((entry.get("written") or "", run) for run, entry in manifest.items() if entry.get("product")),
                  reverse=True)
    if not held:
        return False, f"{SAID} restore check: no product archive under {where}"
    _, run = held[0]
    product = scratch / "product"
    product.mkdir(parents=True)
    ok, said = _pipe_into(gpg_decrypt(key, where / run / PRODUCT), ["tar", "-xzf", "-", "-C", str(product)], 1800)
    files = sum(len(names) for _, _, names in os.walk(product))
    if not ok or files == 0:
        return False, f"{SAID} restore check: {run} product did NOT restore ({said or 'no files'})"
    line = f"{SAID} restore check: {run} product restored ({files} files)"
    if manifest[run].get("transcript"):
        transcript = scratch / "transcript"
        transcript.mkdir()
        ok, said = _pipe_into(gpg_decrypt(key, where / run / TRANSCRIPT),
                              ["tar", "-xzf", "-", "-C", str(transcript)], 1800)
        lines = sum(path.read_bytes().count(b"\n") for path in transcript.glob("*.jsonl")) if ok else 0
        if not ok or lines == 0:
            return False, f"{line}; its transcript did NOT restore ({said or 'empty'})"
        line += f", transcript restored ({lines} lines)"
    return True, line


def seal(source: Path, target: Path, key: Path) -> list[Path]:
    """Each file of `source` encrypted into `target` as `<name>.gpg` (the database dump's copy off the data disk)."""
    target.mkdir(parents=True, exist_ok=True)
    os.chmod(target, 0o700)
    written = []
    for path in sorted(source.iterdir()):
        if not path.is_file():
            continue
        out = target / f"{path.name}.gpg"
        part = out.with_name(out.name + ".part")
        with path.open("rb") as reading:
            done = subprocess.run(gpg_encrypt(key, part), stdin=reading, capture_output=True)
        if done.returncode != 0:
            part.unlink(missing_ok=True)
            raise RuntimeError(f"gpg could not encrypt {path.name}")
        part.chmod(0o600)
        part.replace(out)
        written.append(out)
    return written


# --- the host's side -------------------------------------------------------------------------------------------------


def _db_container() -> str:
    done = subprocess.run(["docker", "compose", "ps", "-q", "db"], capture_output=True, text=True, cwd=ROOT)
    return (done.stdout.split() or ["langchain-db-1"])[0]


def rows_from_the_run_store() -> list[RunRow]:
    query = ("select coalesce(json_agg(json_build_object('run_id', run_id, 'status', status, "
             "'updated_at', updated_at)), '[]') from runs")
    done = subprocess.run(["docker", "exec", _db_container(), "psql", "-U", "postgres", "-d", "langchain", "-tAc", query],
                          capture_output=True, text=True, cwd=ROOT, timeout=120)
    if done.returncode != 0:
        raise RuntimeError("the run store did not answer")
    return [RunRow(str(r["run_id"]), str(r["status"] or ""), str(r["updated_at"] or ""))
            for r in json.loads(done.stdout.strip() or "[]")]


def main(argv: list[str]) -> int:
    what = argv[0] if argv else ""
    if what == "has-key":
        try:
            key_file()
        except Refused:
            return 1
        return 0
    if what == "covered":
        # What `backup --check` may count as backed up: the parts, when a key is declared and an archive is held.
        try:
            key_file()
        except Refused:
            return 0
        if load_manifest(evidence_dir()):
            print(",products,transcripts")
        return 0
    if what == "decrypt" and len(argv) == 2:
        key = key_file()
        return subprocess.run(gpg_decrypt(key, Path(argv[1]))).returncode
    if what == "seal" and len(argv) == 3:
        key = key_file()
        for out in seal(Path(argv[1]), Path(argv[2]), key):
            print(f"backup copied encrypted -> {out}")
        return 0
    if what not in {"backup", "check"}:
        print("usage: evidence_backup.py backup|check|covered|decrypt <file>|seal <dir> <target>", file=sys.stderr)
        return 2
    try:
        key = key_file()
    except Refused as why:
        # Refused and said; with nothing declared this is no failure of the night, only what is not covered.
        print(f"{SAID} refused: {why}" if what == "backup" else f"{SAID} restore check: refused - {why}")
        return 0
    where = evidence_dir()
    if what == "check":
        scratch = Path(tempfile.mkdtemp(prefix="evidence-restore-check-"))
        try:
            ok, line = restore_one(where, key, scratch)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)
        print(line)
        return 0 if ok else 1
    listing = subprocess.run(in_the_worker(inventory_command()), capture_output=True, text=True, cwd=ROOT,
                             timeout=600).stdout
    try:
        most = int(os.environ.get("BACKUP_EVIDENCE_MAX_RUNS") or DEFAULT_MAX_RUNS)
        days = float(os.environ.get("RETENTION_DAYS") or DEFAULT_RETENTION_DAYS)
    except ValueError:
        most, days = DEFAULT_MAX_RUNS, DEFAULT_RETENTION_DAYS
    if not os.environ.get("BACKUP_DIR"):
        print(f"{SAID}: no BACKUP_DIR declared - the archives stay under {where}, off Docker's disk but not off this host")
    failed = backup(rows_from_the_run_store(), listing, key, where, in_the_worker, now=datetime.now(timezone.utc),
                    most=most, retention_days=days, exclude=excludes())
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
