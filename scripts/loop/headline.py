"""The four headline measures of a run and their intervals (combined plan 2026-12-22, item 1; plateau review 5).

Full hidden marks have sat at 86-95% for eight weeks and can no longer show an improvement. The measures that still
can, and that the frozen week's arms are judged by, are read here from a scored record (`data/bench/<run>.json`) and
its KPI ledger row:

- `clean`: a clean delivery - the verdict is plain `delivered` and every hidden and quality test passed. Counted over
  finished starts, a failed start included (it delivered nothing); a rig miss (`starts.rig_miss`) is counted apart;
- `mutation`: the locked suite's mutation score, left out when it rests on fewer than six conclusive changes
  (`kpi_ledger.FEWEST_CONCLUSIVE_MUTANTS`);
- `closed`: the share of raised defects fixed, over the runs that raised any (ratio of the sums, the run the unit);
- `second_pass`: second-pass model minutes (`observability.pass_minutes`);
- `open`: defects left open, and `full_pass` (every hidden and quality test passed; a failed start did not), the
  must-hold measure of every arm.

Each comes with a 95% interval: Wilson for a share, Student's t for a mean, the delta method over runs for a ratio.
No model, no network; reads nothing itself.
"""
from __future__ import annotations

import math
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import starts  # noqa: E402

#: Two-sided 97.5% quantiles of Student's t by degrees of freedom 1-30; past 30 the normal one.
_T975 = (12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.160, 2.145, 2.131,
         2.120, 2.110, 2.101, 2.093, 2.086, 2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042)
#: A mutation score over fewer conclusive changes is thin and left out (as `kpi_ledger.FEWEST_CONCLUSIVE_MUTANTS`).
FEWEST_CONCLUSIVE_MUTANTS = 6
#: The measures, in the order they are printed: (key, label, kind) - kind is `share`, `mean` or `ratio`.
MEASURES = (
    ("clean", "Clean delivery", "share"),
    ("mutation", "Locked-suite mutation score", "mean"),
    ("closed", "Defects closed", "ratio"),
    ("second_pass", "Second-pass minutes", "mean"),
)


def t975(df: int) -> float:
    """The two-sided 95% critical value of Student's t; the normal one past 30 degrees of freedom."""
    if df < 1:
        return float("nan")
    return _T975[df - 1] if df <= len(_T975) else starts.Z95


def _number(value) -> float | None:
    try:
        found = float(value)
    except (TypeError, ValueError):
        return None
    return found if found == found else None


def measures(record: dict, row: dict | None = None) -> dict:
    """One run's headline measures; None for each that does not apply or was not recorded."""
    row = row or {}
    outcome = starts.outcome(record)
    rig_miss = starts.rig_miss(record)
    finished = outcome != starts.UNFINISHED
    scored = not record.get("unscored") and not record.get("brief_mismatch") and record.get("score") is not None
    passed_all = starts.full_marks(record) and not starts.quality_lost(record)
    clean = None
    full_pass = None
    if finished and not rig_miss and not (outcome == starts.DELIVERED and not starts.verdict_of(record)):
        # A completed run scored before verdicts were kept says nothing of a plain delivery: not counted.
        clean = outcome == starts.DELIVERED and starts.verdict_of(record) == "delivered" and scored and passed_all
        if outcome == starts.FAILED:
            full_pass = False
        elif scored:
            full_pass = passed_all
    mutation = _number(row.get("mutation_score"))
    conclusive = _number(row.get("mutation_conclusive"))
    if conclusive is not None and conclusive < FEWEST_CONCLUSIVE_MUTANTS:
        mutation = None
    raised, fixed = _number(row.get("defects_raised")), _number(row.get("defects_fixed"))
    return {
        "rig_miss": rig_miss,
        "finished": finished,
        "clean": clean,
        "full_pass": full_pass,
        "mutation": mutation,
        "raised": raised,
        "fixed": fixed,
        "closed": (fixed / raised) if raised and fixed is not None else None,
        "open": _number(row.get("defects_left_open")),
        "second_pass": _number(row.get("second_pass_minutes")),
    }


def share(values: list[bool | None]) -> tuple[int, int, tuple[float, float] | None]:
    """(true, counted, Wilson 95% interval) over the values that are not None."""
    counted = [bool(v) for v in values if v is not None]
    return sum(counted), len(counted), starts.wilson(sum(counted), len(counted))


def mean_interval(values: list[float | None]) -> tuple[float | None, float | None, float | None, int]:
    """(mean, low, high, n): Student's t 95% interval; the bounds are None below two values."""
    found = [v for v in values if v is not None]
    if not found:
        return None, None, None, 0
    mean = statistics.fmean(found)
    if len(found) < 2:
        return mean, None, None, 1
    half = t975(len(found) - 1) * statistics.stdev(found) / math.sqrt(len(found))
    return mean, mean - half, mean + half, len(found)


def ratio_interval(pairs: list[tuple[float | None, float | None]]) -> tuple[float | None, float | None, float | None, int]:
    """(sum y / sum x, low, high, runs) over (y, x) pairs with x > 0: the delta-method 95% interval with the run as the
    unit, since one run's defects are not independent of each other."""
    found = [(y, x) for y, x in pairs if y is not None and x]
    if not found:
        return None, None, None, 0
    n = len(found)
    ratio = sum(y for y, _ in found) / sum(x for _, x in found)
    if n < 2:
        return ratio, None, None, n
    mean_x = sum(x for _, x in found) / n
    variance = sum((y - ratio * x) ** 2 for y, x in found) / (n - 1) / (n * mean_x * mean_x)
    half = t975(n - 1) * math.sqrt(variance)
    return ratio, max(0.0, ratio - half), min(1.0, ratio + half), n


def headline(runs: list[dict]) -> dict:
    """The group's figures: {key: (value, low, high, n)} for each of `MEASURES`, plus `rig_miss` (count),
    `full_pass` and `open` the same way. `runs` are `measures` dicts."""
    clean_k, clean_n, clean_bounds = share([r["clean"] for r in runs])
    pass_k, pass_n, pass_bounds = share([r["full_pass"] for r in runs])
    return {
        "clean": (clean_k / clean_n if clean_n else None, *(clean_bounds or (None, None)), clean_n),
        "full_pass": (pass_k / pass_n if pass_n else None, *(pass_bounds or (None, None)), pass_n),
        "mutation": mean_interval([r["mutation"] for r in runs]),
        "closed": ratio_interval([(r["fixed"], r["raised"]) for r in runs]),
        "open": mean_interval([r["open"] for r in runs]),
        "second_pass": mean_interval([r["second_pass"] for r in runs]),
        "rig_miss": sum(1 for r in runs if r["rig_miss"]),
    }


def cell(figure: tuple, kind: str) -> str:
    """One figure as a table cell: "47% (41-53%, n=365)", "0.65 (0.62-0.68, n=40)"; "-" when nothing was counted."""
    value, low, high, n = figure
    if value is None:
        return "-"
    if kind in ("share", "ratio"):
        said = f"{value:.0%}"
        bounds = f"{low:.0%}-{high:.0%}, " if low is not None else ""
    elif kind == "minutes":
        said = f"{value:.0f}"
        bounds = f"{low:.0f}-{high:.0f}, " if low is not None else ""
    else:
        said = f"{value:.2f}"
        bounds = f"{low:.2f}-{high:.2f}, " if low is not None else ""
    return f"{said} ({bounds}n={n})"


def cells(figures: dict) -> list[str]:
    """The four headline cells, then rig misses, in `MEASURES` order."""
    kinds = {"clean": "share", "mutation": "mean", "closed": "ratio", "second_pass": "minutes"}
    return [cell(figures[key], kinds[key]) for key, _, _ in MEASURES] + [str(figures["rig_miss"])]


HEADER = ("| Clean delivery (95% CI) | Locked-suite mutation score | Defects closed | Second-pass minutes "
          "| Rig misses |")


__all__ = ["FEWEST_CONCLUSIVE_MUTANTS", "HEADER", "MEASURES", "cell", "cells", "headline", "mean_interval",
           "measures", "ratio_interval", "share", "t975"]
