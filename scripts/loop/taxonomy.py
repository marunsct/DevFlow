"""The standing failure taxonomy: every finished start coded into one class, ranked by cost (Fable review 2026-12-16,
1.3 and C4).

    scripts/loop/loop.sh taxonomy [--since YYYY-MM-DD | --batch <batch.md>] [--bench data/bench] [--ledger ...]

The loop had a root-cause analysis for each run and no ranked view across runs, so it worked the newest case while the
largest class stayed the largest for six weeks. This prints, over the stored runs, one class per finished start, the
first that applies:

| Class | Severity |
|---|---|
| failed start: the run ended failed or cancelled (its stage and reason listed) | 3, a run lost |
| rig disputed: the batch or the record marks the score disputed, or the rig could not find the product's shape (`rig_miss`) | 1, an audit and fix cycle on the instrument |
| silent loss: a hidden or quality test lost under a plain delivered verdict | 3, a wrong product delivered |
| hidden/quality loss: a test lost under a verdict that warned (cuts, known defects) or held | 1, short, said so |
| false hold: not deliverable, nothing lost | 2, a right product withheld |
| not scored: finished, but the hidden tests gave no score | 1, the instrument failed |
| over time: active minutes past the time budget (150) | 1, a person waits |

Cost is runs times severity; the table is ranked by cost, and the next fix bundle is taken from its top. Runs with
none of these are clean. With `--batch` the runs are the batch file's rows (`qualify.py` reads them: a failed start
the batch wrote down before its record exists counts, pending rows are left out); with `--since` every stored record
started on or after that JST day; with neither, every record that carries its own start time. Operator interventions
are counted from a batch's notes. Read-only; no model, no network.
"""
from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import qualify  # noqa: E402
import scorecard  # noqa: E402
import starts  # noqa: E402

TIME_BUDGET_MINUTES = 150
FAILED_START, RIG_DISPUTED, SILENT_LOSS, LOSS_SAID, FALSE_HOLD, NOT_SCORED, OVER_TIME, CLEAN = (
    "failed start", "rig disputed", "silent loss", "hidden/quality loss", "false hold", "not scored", "over time",
    "clean")
#: (severity, what one run of the class costs), by class.
SEVERITY = {
    FAILED_START: (3, "a run lost"),
    SILENT_LOSS: (3, "a wrong product delivered"),
    FALSE_HOLD: (2, "a right product withheld"),
    RIG_DISPUTED: (1, "an audit and fix cycle on the instrument"),
    LOSS_SAID: (1, "short of the brief, said so"),
    NOT_SCORED: (1, "the instrument failed"),
    OVER_TIME: (1, "a person waits"),
}


def class_of(row: qualify.Row, budget: float = TIME_BUDGET_MINUTES) -> str:
    """The one class of a finished start, the first that applies."""
    record = row.record or {}
    if row.outcome == starts.FAILED:
        return FAILED_START
    if row.disputed or starts.rig_miss(record):
        return RIG_DISPUTED
    lost = starts.lost_something(record)
    verdict = starts.verdict_of(record)
    if lost and row.outcome == starts.DELIVERED and verdict in ("", "delivered"):
        return SILENT_LOSS
    if lost:
        return LOSS_SAID
    scored = not record.get("unscored") and not record.get("brief_mismatch") and record.get("score") is not None
    if row.outcome == starts.HELD and scored:
        return FALSE_HOLD
    if not scored:
        return NOT_SCORED
    took = qualify.minutes(row)
    if took is not None and took > budget:
        return OVER_TIME
    return CLEAN


def reason_of(row: qualify.Row) -> str:
    record = row.record or {}
    stage = record.get("stage") or (record.get("harness") or {}).get("stage") or ""
    reason = record.get("reason") or (record.get("harness") or {}).get("reason") or ""
    if not reason and row.record is None:
        reason = row.notes
    if not reason:
        reason = f"ended {starts.status_of(record) or 'failed'}; the record keeps no reason"
    return (f"in {stage}: " if stage else "") + " ".join(str(reason).split())[:200]


def rows_since(bench: Path, ledger: Path, since: date | None) -> list[qualify.Row]:
    """A row per stored record started on or after `since` (JST); with no day, every record with its own start."""
    kept = qualify.ledger_rows(ledger)
    out = []
    for run in scorecard.load(bench, ledger):
        if since is None and run["dated_by"] != "started_at":
            continue
        if since is not None and run["day"] < since:
            continue
        out.append(qualify.Row(number=run["day"].isoformat(), family=run["family"], run=run["run"], notes="",
                               record=run["record"], ledger=kept.get(run["run"], {})))
    return out


def table(rows: list[qualify.Row], budget: float = TIME_BUDGET_MINUTES) -> tuple[list[tuple], dict[str, list]]:
    """([(class, runs, severity, cost, what one costs)] ranked by cost, {class: rows}) over the finished rows."""
    by_class: dict[str, list[qualify.Row]] = defaultdict(list)
    for row in rows:
        if row.finished:
            by_class[class_of(row, budget)].append(row)
    ranked = [(name, len(by_class[name]), SEVERITY[name][0], len(by_class[name]) * SEVERITY[name][0],
               SEVERITY[name][1]) for name in SEVERITY if by_class.get(name)]
    ranked.sort(key=lambda item: (-item[3], -item[1], item[0]))
    return ranked, by_class


def render(scope: str, rows: list[qualify.Row], budget: float = TIME_BUDGET_MINUTES) -> str:
    finished = [r for r in rows if r.finished]
    ranked, by_class = table(rows, budget)
    clean = len(by_class.get(CLEAN, []))
    out = [f"# Failure taxonomy: {scope}", "",
           f"{len(finished)} finished starts ({len(rows) - len(finished)} not finished, left out); clean "
           f"{starts.rate(clean, len(finished))}. Ranked by cost = runs x severity. Intervals are 95% Wilson.", "",
           "| # | Class | Runs | Share of starts | Severity | Cost | Runs of it (at most 6) |",
           "|---|---|---|---|---|---|---|"]
    for place, (name, runs, severity, cost, meaning) in enumerate(ranked, 1):
        names = ", ".join(f"{r.family} {r.run[:12]}" for r in by_class[name][-6:])
        out.append(f"| {place} | {name} | {runs} | {starts.rate(runs, len(finished))} | {severity}: {meaning} "
                   f"| {cost} | {names} |")
    if not ranked:
        out.append("| - | no failure | 0 | - | - | 0 | - |")
    failed = by_class.get(FAILED_START, [])
    if failed:
        out += ["", "Failed starts:", ""]
        out += [f"- {r.family} {r.run[:12]}: {reason_of(r)}" for r in failed]
    count = sum(qualify.interventions(r) for r in rows)
    if count:
        out += ["", f"Operator interventions counted in the batch notes: {count}."]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    which = parser.add_mutually_exclusive_group()
    which.add_argument("--since", type=date.fromisoformat, help="JST day, YYYY-MM-DD")
    which.add_argument("--batch", type=Path, help="a batch file with a Family and a Run id column")
    parser.add_argument("--bench", type=Path, default=ROOT / "data" / "bench")
    parser.add_argument("--ledger", type=Path, default=ROOT / "data" / "kpi" / "ledger.csv")
    parser.add_argument("--benchmarks", type=Path, default=ROOT / "benchmarks")
    parser.add_argument("--budget", type=float, default=TIME_BUDGET_MINUTES, help="active minutes past which a run "
                        "is over time")
    args = parser.parse_args(argv)
    if args.batch:
        try:
            rows = qualify.parse(args.batch.read_text(encoding="utf-8"))
        except OSError as error:
            print(f"taxonomy: cannot read {args.batch}: {error}", file=sys.stderr)
            return 2
        problems = qualify.attach(rows, args.bench, args.ledger, args.benchmarks, set())
        text = render(f"batch {args.batch.name}", [r for r in rows if r.run], args.budget)
        if problems:
            text += "\n\nProblems reading the batch:\n\n" + "\n".join(f"- {p}" for p in problems)
    else:
        scope = f"runs started since {args.since.isoformat()} (JST)" if args.since else \
            "every record that carries its own start time"
        text = render(scope, rows_since(args.bench, args.ledger, args.since), args.budget)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
