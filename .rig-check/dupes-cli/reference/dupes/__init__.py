"""Find groups of files with exactly the same contents under a folder. Reads only; never changes anything."""

from __future__ import annotations

import hashlib
import os
from collections import defaultdict

CHUNK = 1024 * 1024


def _files(folder: str):
    """Every regular file under `folder`, however deep, with its size."""
    for root, _dirs, names in os.walk(folder):
        for name in names:
            path = os.path.join(root, name)
            if os.path.islink(path) or not os.path.isfile(path):
                continue
            try:
                yield path, os.path.getsize(path)
            except OSError:
                continue


def _digest(path: str) -> str | None:
    """The file's SHA-256, read in parts so a big file is never held in memory whole."""
    digest = hashlib.sha256()
    try:
        with open(path, "rb") as handle:
            for part in iter(lambda: handle.read(CHUNK), b""):
                digest.update(part)
    except OSError:
        return None
    return digest.hexdigest()


def find_duplicates(folder: str, min_size: int = 0) -> dict:
    """The groups of identical files (the one wasting most space first) and the space kept by keeping one of each."""
    by_size: dict[int, list[str]] = defaultdict(list)
    for path, size in _files(folder):
        if size > 0 and size >= min_size:
            by_size[size].append(path)
    groups = []
    for size, paths in by_size.items():
        if len(paths) < 2:
            continue
        by_hash: dict[str, list[str]] = defaultdict(list)
        for path in paths:
            digest = _digest(path)
            if digest is not None:
                by_hash[digest].append(path)
        for digest, same in by_hash.items():
            if len(same) >= 2:
                same.sort()
                groups.append({"hash": digest, "size": size, "files": same, "wasted": size * (len(same) - 1)})
    groups.sort(key=lambda g: (-g["wasted"], g["files"][0]))
    return {"groups": groups, "reclaimable_bytes": sum(g["wasted"] for g in groups)}


def human(size: int) -> str:
    """A size in bytes, with a larger unit beside it once it reaches a KiB."""
    if size < 1024:
        return f"{size} bytes"
    value, unit = float(size), "bytes"
    for unit in ("KiB", "MiB", "GiB", "TiB"):
        value /= 1024
        if value < 1024:
            break
    return f"{size} bytes ({value:.1f} {unit})"
