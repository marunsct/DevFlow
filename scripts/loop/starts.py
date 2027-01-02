"""Every started run is a record; rates are by starts, with intervals (Fable review 2026-12-16, C2).

A rate over scored runs alone left the failed starts out: "13 of 14 delivered" was 13 of 15 once the run that never
reached a score was counted. This module is the one reading of a run's outcome that the scorecard, the qualification
criteria (`qualify.py`) and the failure taxonomy (`taxonomy.py`) share:

- `outcome`: `failed` (the run ended failed or cancelled, scored or not), `delivered` (any delivered verdict, or a
  completed run scored before verdicts existed), `held` (`not_deliverable`), or `unfinished` (still running, or a
  record that names no status);
- `wilson`: the 95% Wilson score interval of k of n, the interval the review asks every rate to carry;
- `pass_twice`: pass^2, briefs whose two runs were both delivered with full hidden marks;
- `rig_miss`: the hidden rig could not find the product's shape, so the tests it lost are no loss;
- `percentile`: nearest-rank, for the time criterion.

- `read_record`: a scored record as the counts read it, a rig fix's side record laid over it
  (`scripts/bench/rig_fixed.py`), so a record a fixed rig scored again counts as the fixed rig scores it.

No model, no network; reads no file but the records it is asked for and `scripts/bench`'s own code.
"""
from __future__ import annotations

import math
from collections import defaultdict

#: The two-sided 95% normal quantile.
Z95 = 1.959963984540054
FAILED, DELIVERED, HELD, UNFINISHED = "failed", "delivered", "held", "unfinished"
_ENDED_FAILED = ("failed", "cancelled")


def status_of(record: dict) -> str:
    """The run's own status as the record keeps it: `harness.status`, or the start record's `outcome`."""
    harness = record.get("harness") if isinstance(record.get("harness"), dict) else {}
    return str(harness.get("status") or record.get("outcome") or "").strip().lower()


def verdict_of(record: dict) -> str:
    harness = record.get("harness") if isinstance(record.get("harness"), dict) else {}
    return str(record.get("verdict") or harness.get("verdict") or "")


def outcome(record: dict) -> str:
    """What a started run came to: failed, delivered, held or unfinished."""
    if (record.get("part") or {}).get("goes_on"):
        # One part of a brief built in parts, with the next built on it: the chain's last part is its outcome.
        return UNFINISHED
    status = status_of(record)
    if status in _ENDED_FAILED or str(record.get("outcome") or "") in _ENDED_FAILED:
        return FAILED
    verdict = verdict_of(record)
    if verdict == "not_deliverable" or verdict.startswith("not_deliverable"):
        return HELD
    if verdict.startswith("delivered"):
        return DELIVERED
    if status == "completed":
        # Scored before the release had verdicts: a completed run was its delivery.
        return DELIVERED
    return UNFINISHED


def full_marks(record: dict) -> bool:
    """Every hidden test passed, on a run the hidden tests scored."""
    if record.get("unscored") or record.get("brief_mismatch"):
        return False
    try:
        return float(record.get("score")) >= 1
    except (TypeError, ValueError):
        return False


def quality_lost(record: dict) -> bool:
    return int(record.get("quality_total") or 0) > int(record.get("quality_passed") or 0)


def _score_module():
    """`scripts/bench/score.py`, whose `hidden_outcome` is the one reading of a rig miss."""
    import importlib.util
    import sys
    from pathlib import Path

    if "bench_score_for_starts" not in sys.modules:
        path = Path(__file__).resolve().parents[1] / "bench" / "score.py"
        spec = importlib.util.spec_from_file_location("bench_score_for_starts", path)
        module = importlib.util.module_from_spec(spec)
        sys.modules["bench_score_for_starts"] = module
        spec.loader.exec_module(module)
    return sys.modules["bench_score_for_starts"]


def read_record(path) -> dict | None:
    """The scored record at `path`, with a rig fix's side record laid over it; None when it cannot be read."""
    import importlib.util
    import sys
    from pathlib import Path

    if "bench_rig_fixed_for_starts" not in sys.modules:
        source = Path(__file__).resolve().parents[1] / "bench" / "rig_fixed.py"
        spec = importlib.util.spec_from_file_location("bench_rig_fixed_for_starts", source)
        module = importlib.util.module_from_spec(spec)
        sys.modules["bench_rig_fixed_for_starts"] = module
        spec.loader.exec_module(module)
    return sys.modules["bench_rig_fixed_for_starts"].read(Path(path))


def rig_miss(record: dict) -> bool:
    """Whether the run lost tests only because the hidden rig could not find the product's shape (combined plan
    2026-12-22, item 1): the record's own `rig_miss`, or for a record scored before it was kept, read from its tests'
    messages the same way. Neither a loss nor a pass; the scorecards count it apart."""
    if isinstance(record.get("rig_miss"), bool):
        return record["rig_miss"]
    if record.get("brief_mismatch") or not (record.get("tests") or record.get("notes")):
        return False
    return _score_module().hidden_outcome(record) == "rig_miss"


def lost_something(record: dict) -> bool:
    """A scored run that lost a hidden or a quality test; a rig miss lost none (`rig_miss`)."""
    scored = not record.get("unscored") and not record.get("brief_mismatch") and record.get("score") is not None
    return scored and (not full_marks(record) or quality_lost(record)) and not rig_miss(record)


def wilson(k: int, n: int, z: float = Z95) -> tuple[float, float] | None:
    """The Wilson score interval of k successes in n trials, as fractions; None when n is 0."""
    if n <= 0:
        return None
    p = k / n
    denominator = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denominator
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denominator
    return max(0.0, centre - half), min(1.0, centre + half)


def _whole(fraction: float) -> int:
    return int(fraction * 100 + 0.5)


def rate(k: int, n: int) -> str:
    """"k/n (87%, 62-96%)": the rate with its 95% Wilson interval; "0/0" when nothing was counted."""
    bounds = wilson(k, n)
    if bounds is None:
        return f"{k}/{n}"
    return f"{k}/{n} ({_whole(k / n)}%, {_whole(bounds[0])}-{_whole(bounds[1])}%)"


def pass_twice(runs: list[tuple[str, dict]]) -> tuple[int, int]:
    """(briefs whose first two finished runs were both delivered with full hidden marks, briefs with two finished runs).

    `runs` is [(brief, record)] in the order they ran; a brief with fewer than two finished runs is not counted."""
    by_brief: dict[str, list[dict]] = defaultdict(list)
    for brief, record in runs:
        if outcome(record) != UNFINISHED:
            by_brief[brief].append(record)
    pairs = [records[:2] for records in by_brief.values() if len(records) >= 2]
    good = sum(all(outcome(r) == DELIVERED and full_marks(r) for r in pair) for pair in pairs)
    return good, len(pairs)


def percentile(values: list[float], share: float) -> float | None:
    """The nearest-rank percentile (`share` in 0-1); None for no values."""
    ordered = sorted(values)
    if not ordered:
        return None
    rank = max(1, math.ceil(share * len(ordered)))
    return ordered[rank - 1]


__all__ = ["DELIVERED", "FAILED", "HELD", "UNFINISHED", "full_marks", "lost_something", "outcome", "pass_twice",
           "percentile", "quality_lost", "rate", "read_record", "rig_miss", "status_of", "verdict_of", "wilson"]
