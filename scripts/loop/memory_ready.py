#!/usr/bin/env python3
"""Whether the host has memory to spare for a test suite; exit 1 and say so when it has not.

Measured: a suite started with 7 GB available, beside a model server holding 62 GB and four runs, ran the host out
of memory; the kernel killed the model server. The floor is `SUITE_MIN_FREE_GB` (default 12).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

DEFAULT_FLOOR_GB = 12.0


def available_gb(meminfo: str) -> float | None:
    """`MemAvailable` of a /proc/meminfo text, in GB; None when it gives none."""
    for line in meminfo.splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) / 1048576
    return None


def main(argv: list[str]) -> int:
    path = Path(argv[1] if len(argv) > 1 else "/proc/meminfo")
    try:
        floor = float(os.environ.get("SUITE_MIN_FREE_GB") or DEFAULT_FLOOR_GB)
        free = available_gb(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, IndexError):
        return 0  # a host that cannot be read is not held
    if free is None or free >= floor:
        return 0
    print(f"MEMORY LOW: {free:.0f} GB available, a suite needs {floor:.0f} GB. Pause the runs or wait; "
          "SUITE_MIN_FREE_GB lowers the floor.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
