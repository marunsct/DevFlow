"""A rig fix scores a past run again beside its record, never over it (frozen-week review, item 11).

Measured: a page family's run read 4 of 9 hidden tests and a false acceptance because the rig took a live region
holding the list for an announcement. The rig was fixed and the run would score 9 of 9, but scoring it again in place
would overwrite its record (and its KPI and mutation records with it), so the old record stayed and every count kept
reading it as a false acceptance.

`loop.sh score` with `RIG_FIX=<the fix>` on a run already scored writes the new score here instead, as a side record
`data/bench/rig-fixed/<run>.json`: the fix that changed it, when, what the record said before, and the score under the
fixed rig. The record itself is never touched. The readers that count (`report.py`, `scripts/loop/starts.read_record`
for the scorecard and the arm analysis) read a record with its side record laid over it, so a rig-fixed run counts as
the fixed rig scores it and says `rig_fixed_by`.

    python scripts/bench/rig_fixed.py <bench folder> <run> <rescored.json> <fix>

No model, no network.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

FOLDER = "rig-fixed"
#: What the record said before the fix, kept in the side record so the change can be read.
WAS = ("score", "passed", "total", "quality_passed", "quality_total", "capability_passed", "capability_total",
       "hidden_outcome", "rig_miss", "silent_loss", "false_acceptance", "false_alarm", "verdict_honesty")


def side_path(bench: Path, run: str) -> Path:
    return Path(bench) / FOLDER / f"{run}.json"


def side_record(original: dict, rescored: dict, fix: str, at: str = "") -> dict:
    """The side record of a rig fix: the fix, when, what the record said and the score under the fixed rig."""
    return {"run": str(original.get("run") or ""), "rig_fixed_by": fix,
            "rescored_at": at or datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "was": {key: original.get(key) for key in WAS}, "rescored": rescored}


def as_fixed(record: dict, side: dict | None) -> dict:
    """The record as the fixed rig scores it: the rescored result over the record, with `rig_fixed_by` and what it
    said before (`scored_before_the_rig_fix`); the record unchanged when there is no side record."""
    if not isinstance(side, dict) or not isinstance(side.get("rescored"), dict):
        return record
    return {**record, **side["rescored"], "rig_fixed_by": str(side.get("rig_fixed_by") or ""),
            "scored_before_the_rig_fix": side.get("was") or {}}


def read(path: Path) -> dict | None:
    """The scored record at `path` with its side record laid over it; None when it cannot be read."""
    try:
        record = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(record, dict):
        return None
    try:
        side = json.loads(side_path(Path(path).parent, Path(path).stem).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return record
    return as_fixed(record, side)


def write(bench: Path, run: str, rescored_path: Path, fix: str) -> Path:
    """Write the side record of `run` from a fresh score; the run's own record is read, never written."""
    original = json.loads((Path(bench) / f"{run}.json").read_text(encoding="utf-8"))
    rescored = json.loads(Path(rescored_path).read_text(encoding="utf-8"))
    target = side_path(bench, run)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(side_record({**original, "run": run}, rescored, fix), indent=2), encoding="utf-8")
    return target


def main(argv: list[str]) -> int:
    if len(argv) != 4 or not argv[3].strip():
        print(__doc__.strip().splitlines()[-3].strip(), file=sys.stderr)
        return 2
    bench, run, rescored, fix = Path(argv[0]), argv[1], Path(argv[2]), argv[3].strip()
    target = write(bench, run, rescored, fix)
    side = json.loads(target.read_text(encoding="utf-8"))
    was, now = side["was"], side["rescored"]
    print(f"side record: {target} ({fix}): hidden {was.get('passed')}/{was.get('total')} -> "
          f"{now.get('passed')}/{now.get('total')}; false acceptance {was.get('false_acceptance')} -> "
          f"{now.get('false_acceptance')}; {now.get('verdict_honesty')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
