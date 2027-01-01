"""Whether the disks the harness writes to have room for another run (LR.3, LF.1802).

Measured twice: the disk the database lives on filled (a model server's logs grew without bound), Postgres stopped
with "No space left on device" and every run failed; runs sat stopped for eleven hours. Nothing checked the space
before a run started. Prints one line per disk; exits 1 when the free space is below `DISK_MIN_FREE_GB` (default 50)
or `DISK_MIN_FREE_PERCENT` (default 5), and warns from twice those.

Two kinds of disk. The host's (default: the repository's data directory, where Postgres keeps its data). And the one
the containers write to (LF.1802): under Docker Desktop that is the disk of its own virtual machine, not the host's.
Measured: it reached 99% and Redis could not write ("No space left on device") while this check read the host disk and
said "DISK OK". It is read inside the running services (`DOCKER_DISKS`, default `redis:/data worker:/app/data`), and
below twice the floor the line says what is safe to remove: the build cache, never the volumes.

Usage: python3 disk_ready.py [path ...]   (default: the repository's data directory, then the containers' disk)
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

GB = 1024 ** 3
ROOT = Path(__file__).resolve().parents[2]
#: Where the containers write: (compose service, a folder it writes to).
DOCKER_DISKS = "redis:/data worker:/app/data"
#: Build cache not used for this long is what the nightly removes, and what the advice names.
BUILD_CACHE_KEEP_HOURS = 168


def verdict(path: str, total: int, free: int, *, min_gb: float, min_percent: float) -> tuple[int, str]:
    """(exit code, line) for one disk: 1 below the floor, 0 otherwise (a warning from twice the floor)."""
    gb, percent = free / GB, (100.0 * free / total) if total else 0.0
    said = f"{path}: {gb:.0f} GB free ({percent:.0f}%)"
    if gb < min_gb or percent < min_percent:
        return 1, f"DISK FULL SOON {said}, under the floor of {min_gb:.0f} GB / {min_percent:.0f}%: start nothing; clear space"
    if gb < 2 * min_gb or percent < 2 * min_percent:
        return 0, f"DISK LOW {said}: clear space before it reaches {min_gb:.0f} GB"
    return 0, f"DISK OK {said}"


def read_df(text: str) -> tuple[str, int, int] | None:
    """(filesystem, total bytes, available bytes) from `df -Pk` output; None when it holds no such line."""
    for line in text.splitlines()[1:]:
        fields = line.split()
        if len(fields) >= 6 and fields[1].isdigit() and fields[3].isdigit():
            return fields[0], int(fields[1]) * 1024, int(fields[3]) * 1024
    return None


def reclaimable(system_df: str, kind: str) -> str:
    """What `docker system df --format '{{json .}}'` says is reclaimable of `kind` ("Build Cache"); "" when unread."""
    for line in system_df.splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and row.get("Type") == kind:
            return str(row.get("Reclaimable") or "").split(" ")[0]
    return ""


def what_is_safe_to_prune(system_df: str) -> str:
    """The advice for a containers' disk running short: the build cache, and never the volumes."""
    cache = reclaimable(system_df, "Build Cache")
    said = f" ({cache} reclaimable)" if cache else ""
    return (f"; safe to prune: the build cache{said}, `docker builder prune -f --filter "
            f"until={BUILD_CACHE_KEEP_HOURS}h`; never the volumes (Redis, the runs' workspaces)")


def _docker(*args: str, timeout: float = 30) -> str:
    """One docker command's output, from the repository (its compose project); "" when it fails."""
    try:
        done = subprocess.run(["docker", *args], cwd=ROOT, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout if done.returncode == 0 else ""


def containers_disks(spec: str) -> list[tuple[str, int, int]]:
    """(where, total, free) for each distinct disk the services in `spec` write to; read inside each one."""
    found: dict[str, tuple[str, int, int]] = {}
    for item in spec.split():
        service, _, folder = item.partition(":")
        read = read_df(_docker("compose", "exec", "-T", service, "df", "-Pk", folder or "/"))
        if read is None:
            continue
        filesystem, total, free = read
        key = f"{filesystem} {total}"
        if key not in found:
            found[key] = (f"the containers' disk ({service} {folder or '/'})", total, free)
    return list(found.values())


def main(argv: list[str]) -> int:
    min_gb = float(os.environ.get("DISK_MIN_FREE_GB", "50"))
    min_percent = float(os.environ.get("DISK_MIN_FREE_PERCENT", "5"))
    worst = 0
    for path in argv or [str(ROOT / "data")]:
        usage = shutil.disk_usage(path)
        code, line = verdict(path, usage.total, usage.free, min_gb=min_gb, min_percent=min_percent)
        print(line)
        worst = max(worst, code)
    if argv:
        return worst
    spec = os.environ.get("DOCKER_DISKS", DOCKER_DISKS)
    disks = containers_disks(spec)
    if not disks and spec.strip():
        print("DISK NOT READ the containers' disk: no service answered `df` (is Docker up?)")
    for where, total, free in disks:
        code, line = verdict(where, total, free, min_gb=min_gb, min_percent=min_percent)
        if not line.startswith("DISK OK"):
            # The cache's size is asked only when the disk blocks a start: `docker system df` took 37 s on a large build
            # cache, and two minutes in every check of a disk that was only low (LF.2464).
            line += what_is_safe_to_prune(
                _docker("system", "df", "--format", "{{json .}}", timeout=120) if code else "")
        print(line)
        worst = max(worst, code)
    return worst


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
