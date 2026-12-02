"""Whether the delivered products and the run transcripts are in the backup set, and how large they are (L10).

    scripts/loop/loop.sh backup --check   (printed above the restore check; runs in the worker)

Measured at the launch review: the nightly backup holds the run database and the lessons only. Workspaces (every
delivered product) and transcripts live in the `appdata` volume on Docker's own disk - 210 GB then - so a lost volume
loses every delivered product. Adding them is more than a line in the backup (a copy of that size, kept 14 times), so
this check says what is not covered and how large it is, for the owner to decide where such a copy goes.

`backed_up=<a,b>` names what `loop.sh backup` keeps (its BACKUP_SET). Sizes are counted for at most `seconds=<n>`
(default 30) per folder; a folder over `limit_gb=<n>` (default 300) is said to be too large for the nightly copy.
Exits 0 always.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

GB = 1024 ** 3


def needed(data_dir: Path, workspace_root: Path | None = None) -> list[tuple[str, Path]]:
    """What a backup must hold beyond the database: the products' workspaces and the run transcripts."""
    return [("products", workspace_root or data_dir / "workspaces"), ("transcripts", data_dir / "transcripts")]


def size_of(folder: Path, seconds: float, clock=time.monotonic) -> tuple[int, bool]:
    """(bytes counted, whether the count finished) for a folder, counting for at most `seconds`. Never raises."""
    total, deadline, stack = 0, clock() + seconds, [folder]
    while stack:
        if clock() > deadline:
            return total, False
        try:
            with os.scandir(stack.pop()) as entries:
                for entry in entries:
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(Path(entry.path))
                        elif entry.is_file(follow_symlinks=False):
                            total += entry.stat(follow_symlinks=False).st_size
                    except OSError:
                        continue
        except OSError:
            continue
    return total, True


def report(backed_up: set[str], sizes: dict[str, tuple[Path, int, bool]], limit_gb: float) -> list[str]:
    """One line for the backup set, then one per needed folder: covered, or NOT in the backup set with its size."""
    lines = [f"BACKUP SET: {', '.join(sorted(backed_up)) or 'nothing'}"]
    for name, (path, size, finished) in sizes.items():
        if name in backed_up:
            lines.append(f"backup: {name} covered")
            continue
        gb = size / GB
        amount = f"{gb:.1f} GB" if finished else f"at least {gb:.1f} GB (counting stopped)"
        line = f"WARN backup: {name} NOT in the backup set - {amount} at {path}"
        if gb > limit_gb:
            line += f"; over {limit_gb:g} GB, too large for the nightly copy as it is"
        lines.append(line)
    return lines


def main(argv: list[str]) -> int:
    given = dict(arg.split("=", 1) for arg in argv if "=" in arg)
    backed_up = {part.strip() for part in given.get("backed_up", "").split(",") if part.strip()}
    data_dir = Path(os.environ.get("DATA_DIR") or "data")
    root = os.environ.get("WORKFLOW_WORKSPACE_ROOT")
    seconds = float(given.get("seconds") or 30)
    sizes = {}
    for name, path in needed(data_dir, Path(root) if root else None):
        size, finished = size_of(path, seconds) if name not in backed_up else (0, True)
        sizes[name] = (path, size, finished)
    for line in report(backed_up, sizes, float(given.get("limit_gb") or 300)):
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
