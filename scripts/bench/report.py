"""How far the harness's own "done" can be trusted, across every scored run.

    python scripts/bench/report.py [data/bench]

Reads the results `score.py` wrote and prints, per benchmark: runs scored,
runs the harness finished, runs whose product passed every hidden test, and
false acceptances - runs the harness finished whose product fails hidden
tests. A pass rate alone hides that last number, and it is the one that says
whether a finished run can be handed over unread. Results scored before the
harness verdict was recorded show its status as unknown.

Beside them, what those flags leave out (`score.uncounted`): failed runs with every hidden test passing, capability
losses under a delivered verdict, and silent losses a completion gap told the reader of; and how many records a rig
fix scored again beside them (`rig_fixed.py`), read as the fixed rig scores them.

Beside the hidden score, the owner's own rating of the delivered product (plan
EV.1): the mean of the runs rated, from each run's KPI row (`data/kpi/<run>.json`),
and how many were rated. Tests say whether it works; the rating says whether it
is any good.

Beside them, each benchmark's median minutes a run from the KPI rows (LF.2436): active (the waits on the model
inside), paced (without them), waited, and at pace (its model calls at the model's own pace). Only paced and at-pace
minutes compare across days: active minutes for the same work ran 83 on one day of the frozen week and 251 on another.
"""

from __future__ import annotations

import functools
import importlib.util
import json
import sys
from collections import defaultdict
from pathlib import Path


@functools.lru_cache(maxsize=1)
def _the_scorer():
    spec = importlib.util.spec_from_file_location("bench_score_honesty", Path(__file__).with_name("score.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@functools.lru_cache(maxsize=1)
def _rig_fixed():
    spec = importlib.util.spec_from_file_location("bench_rig_fixed", Path(__file__).with_name("rig_fixed.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _verdict_honesty(result: dict) -> dict:
    """`score.verdict_honesty`, computed again: a result scored before edges were counted is read by today's rule."""
    return _the_scorer().verdict_honesty(result)


def summarise(results: list[dict]) -> dict[str, dict]:
    """Per benchmark: scored, finished, perfect, false acceptances, silent losses, false alarms, and the mean score.

    A silent loss is a delivered verdict on a run that lost a hidden test or an edge; a false alarm is "not
    deliverable" on a run that lost nothing (L1): the two ways the verdict can be wrong.
    """
    table: dict[str, dict] = defaultdict(lambda: {
        "scored": 0, "finished": 0, "perfect": 0, "false_acceptances": 0, "unknown": 0, "scores": [],
        "brief_mismatch": 0, "ratings": [], "silent_losses": 0, "false_alarms": 0,
        "failed_with_full_marks": 0, "capability_lost_under_delivered": 0, "silent_losses_named": 0, "rig_fixed": 0, "parts": 0,
        **{f"_{key}": [] for key in MINUTES},
    })
    for result in results:
        row = table[str(result.get("benchmark") or "?")]
        if result.get("brief_mismatch"):
            # Scored against a suite written for another brief: it measures
            # the pairing, so it is counted apart and in nothing else.
            row["brief_mismatch"] += 1
            continue
        if result.get("unscored"):
            # The hidden tests never ran (a broken runner): no score at all,
            # not a 0 that reads as a product that failed every test.
            continue
        if (result.get("part") or {}).get("goes_on"):
            # A part another part was built on: the chain's last part carries the chain's score.
            row["parts"] += 1
            continue
        status = (result.get("harness") or {}).get("status", "unknown")
        row["scored"] += 1
        row["scores"].append(float(result.get("score") or 0.0))
        row["perfect"] += float(result.get("score") or 0.0) >= 1.0
        row["finished"] += status == "completed"
        row["unknown"] += status == "unknown"
        row["false_acceptances"] += bool(result.get("false_acceptance"))
        honesty = _verdict_honesty(result)
        row["silent_losses"] += bool(honesty["silent_loss"])
        row["false_alarms"] += bool(honesty["false_alarm"])
        uncounted = _the_scorer().uncounted(result)
        row["failed_with_full_marks"] += bool(uncounted["failed_with_full_marks"])
        row["capability_lost_under_delivered"] += bool(uncounted["capability_lost_under_delivered"])
        row["silent_losses_named"] += bool(honesty["silent_loss"] and uncounted["lost_tests_named"])
        row["rig_fixed"] += bool(result.get("rig_fixed_by"))
        if isinstance(result.get("owner_rating"), (int, float)) and not isinstance(result.get("owner_rating"), bool):
            row["ratings"].append(float(result["owner_rating"]))
        for key, value in (result.get("minutes") or {}).items():
            if key in MINUTES:
                row[f"_{key}"].append(float(value))
    for row in table.values():
        for key in MINUTES:
            row[f"median_{key}"] = _median(row.pop(f"_{key}"))
        scores, ratings = row.pop("scores"), row.pop("ratings")
        row["rated"] = len(ratings)
        row["mean_rating"] = round(sum(ratings) / len(ratings), 2) if ratings else None
        row["mean_score"] = round(sum(scores) / len(scores), 3) if scores else 0.0
        row["false_acceptance_rate"] = (
            round(row["false_acceptances"] / row["finished"], 3) if row["finished"] else None
        )
    return dict(table)


def _kpi(run: str, kpi_directory: Path) -> dict:
    """The run's KPI row, or {} when it has none."""
    try:
        row = json.loads((kpi_directory / f"{run}.json").read_text())
    except (OSError, ValueError):
        return {}
    return row if isinstance(row, dict) else {}


def _rating(run: str, kpi_directory: Path) -> int | None:
    """The owner's rating in the run's KPI row, or None."""
    rating = _kpi(run, kpi_directory).get("owner_rating")
    return rating if isinstance(rating, int) and not isinstance(rating, bool) and 1 <= rating <= 5 else None


#: The minutes each scored run's KPI row gives beside its score (LF.2436): active minutes carry the waits on the model,
#: paced minutes do not, and reference-pace minutes are its model calls at the model's own pace.
MINUTES = ("active_minutes", "paced_minutes", "waited_minutes", "reference_pace_minutes")


def _minutes(run: str, kpi_directory: Path) -> dict:
    row = _kpi(run, kpi_directory)
    return {key: float(row[key]) for key in MINUTES
            if isinstance(row.get(key), (int, float)) and not isinstance(row.get(key), bool)}


def _median(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    middle = len(ordered) // 2
    return ordered[middle] if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) / 2


def _shown(minutes: float | None) -> str:
    return "-" if minutes is None else f"{minutes:.0f}"


def main(directory: Path, kpi_directory: Path = Path("data/kpi")) -> int:
    results = []
    for path in sorted(directory.glob("*.json")):
        record = _rig_fixed().read(path)
        if record is None:
            print(f"skipped unreadable {path.name}", file=sys.stderr)
            continue
        results.append({**record, "owner_rating": _rating(path.stem, kpi_directory),
                        "minutes": _minutes(path.stem, kpi_directory)})
    if not results:
        print(f"no scored runs in {directory}")
        return 0
    print(f"{'benchmark':22} {'scored':>6} {'finished':>8} {'perfect':>7} {'false acc.':>10} {'rate':>6} {'mean':>6} {'unknown':>7} {'mismatch':>8} {'silent':>6} {'alarm':>6} {'failed full':>11} {'cap. lost':>9} {'named':>5} {'rig fixed':>9} {'active':>6} {'paced':>6} {'waited':>6} {'at pace':>7} {'rating':>8}")
    for name, row in sorted(summarise(results).items()):
        rate = "-" if row["false_acceptance_rate"] is None else f"{row['false_acceptance_rate']:.0%}"
        rating = "-" if row["mean_rating"] is None else f"{row['mean_rating']:.1f} ({row['rated']})"
        print(
            f"{name:22} {row['scored']:>6} {row['finished']:>8} {row['perfect']:>7} "
            f"{row['false_acceptances']:>10} {rate:>6} {row['mean_score']:>6.0%} {row['unknown']:>7} {row['brief_mismatch']:>8} {row['silent_losses']:>6} {row['false_alarms']:>6} "
            f"{row['failed_with_full_marks']:>11} {row['capability_lost_under_delivered']:>9} "
            f"{row['silent_losses_named']:>5} {row['rig_fixed']:>9} "
            + " ".join(f"{_shown(row[f'median_{key}']):>{width}}" for key, width in zip(MINUTES, (6, 6, 6, 7)))
            + f" {rating:>8}"
        )
    print("active, paced, waited and at pace: median minutes a run from its KPI row; paced minutes are without the "
          "waits on the model, at pace its model calls at the model's own pace")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1] if len(sys.argv) > 1 else "data/bench")))
