"""The weekly scorecard: is the loop moving, from the scored records alone (root-cause review 2026-12-12, item T2).

    scripts/loop/loop.sh scorecard [--write] [--bench data/bench] [--ledger data/kpi/ledger.csv]

Reads every scored run in `data/bench/run-*.json` and the KPI ledger (wall minutes, and the harness commits of runs
scored before the record named its own) and prints Markdown tables:

- the headline first (combined plan 2026-12-22, item 1): clean delivery, the locked suite's mutation score, defects
  closed and second-pass minutes, each with a 95% interval, per week and per arm switch (`--arm NAME`, else the
  switches of `reports/arms/arm-queue.json`), rig misses counted apart (`headline.py`);

- per week from Tuesday 2026-10-20: runs, hidden marks, the verdicts, the not-deliverable runs that passed every hidden
  test (false alarms), median wall minutes, harness versions and runs on mixed versions;
- per family: its last five runs;
- per harness version: runs, mixed, full hidden marks, not deliverable, delivered by starts with its 95% Wilson
  interval, and pass^2 (briefs whose two runs were both delivered with full hidden marks);
- per blocking check: the runs it blocked and how many of them really lost a hidden or quality test, beside the base
  rate. The kinds are `gap_precision.blocking_kind` over the verdict's own split of the gaps, as `loop.sh audit` uses.

Every started run counts (Fable review 2026-12-16, C2): a run that ended failed or cancelled is a start that delivered
nothing, whether `loop.sh score` scored its product or, having none, wrote a start record (`outcome`, `stage`,
`reason`; `scripts/bench/start_record.py`). Rates by starts are `starts.py`'s, the same reading `loop.sh qualify` and
`loop.sh taxonomy` use.

A run is dated by its record's `started_at` (written by `loop.sh score` since the scorecard existed); an older record
falls back to its file's time, which moves when a run is rescored, and the scorecard says how many it dated so.
Weeks and days are JST. With `--write` the same text goes to `reports/scorecard/<JST date>.md`. No model, no network.
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
#: The first week's start: a Tuesday, the review's first week.
ORIGIN = date(2026, 10, 20)
JST = timezone(timedelta(hours=9))
LAST_PER_FAMILY = 5
MOST_VERSIONS = 20
#: Fewer runs blocked than this and a check's precision says nothing.
LEAST_BLOCKED = 3
CUTS = ("delivered_with_cuts", "delivered_with_known_defects")


# --- reading ---------------------------------------------------------------------------------------------------------

def _ledger(path: Path) -> dict[str, dict]:
    """The KPI ledger's rows by run; {} when there is none."""
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            return {row.get("run", ""): row for row in csv.DictReader(handle) if row.get("run")}
    except OSError:
        return {}


def _float(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _day_of(started_at) -> date | None:
    """The JST day of an ISO time, None when absent or unreadable."""
    try:
        when = datetime.fromisoformat(str(started_at).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return when.astimezone(JST).date()


def run_of(name: str, record: dict, mtime: float, ledger_row: dict | None = None) -> dict:
    """One scored record, flattened to what the tables need. Every field the record lacks is None, never an error."""
    row = ledger_row or {}
    day = _day_of(record.get("started_at"))
    dated_by = "started_at"
    if day is None:
        day, dated_by = datetime.fromtimestamp(mtime, JST).date(), "file time"
    harness = record.get("harness") if isinstance(record.get("harness"), dict) else {}
    score = None if record.get("unscored") or record.get("brief_mismatch") else _float(record.get("score"))
    quality_total = int(record.get("quality_total") or 0)
    sha = record.get("harness_sha")
    if not sha:
        commits = [c for c in str(row.get("harness_commits") or "").split() if c != "unknown"]
        sha = commits[0] if commits else None
    mixed = record.get("mixed_versions")
    if mixed is None and row.get("mixed_versions") in ("True", "False"):
        mixed = row["mixed_versions"] == "True"
    return {
        "run": name,
        "family": str(record.get("benchmark") or "?"),
        "day": day,
        "dated_by": dated_by,
        "score": score,
        "passed": record.get("passed"),
        "total": record.get("total"),
        "quality_passed": int(record.get("quality_passed") or 0),
        "quality_total": quality_total,
        "verdict": str(record.get("verdict") or harness.get("verdict") or ""),
        "status": str(harness.get("status") or ""),
        "gaps": [str(g) for g in record.get("completion_gaps") or []],
        "harness_sha": sha,
        "mixed_versions": mixed,
        "model": record.get("model"),
        "wall_minutes": _float(row.get("wall_minutes")),
        "switches_on": set(str(row.get("switches_on") or "").split()),
        "ledger": row,
        "record": record,
    }


def load(bench: Path, ledger: Path) -> list[dict]:
    """Every readable `run-*.json` in `bench`, oldest first by day."""
    rows = _ledger(ledger)
    found = []
    for path in sorted(bench.glob("run-*.json")):
        try:
            # A rig fix's side record laid over the record (`starts.read_record`): it counts as the fixed rig scored it.
            record = _starts().read_record(path)
            mtime = path.stat().st_mtime
        except (OSError, ValueError):
            continue
        if isinstance(record, dict):
            found.append(run_of(path.stem, record, mtime, rows.get(path.stem)))
    return sorted(found, key=lambda run: (run["day"], run["run"]))


# --- measuring -------------------------------------------------------------------------------------------------------

def week_of(day: date, origin: date = ORIGIN) -> date | None:
    """The start of `day`'s week, weeks counted in sevens from `origin`; None before it."""
    if day < origin:
        return None
    return origin + timedelta(days=(day - origin).days // 7 * 7)


def full_marks(run: dict) -> bool:
    return run["score"] is not None and run["score"] >= 1


def quality_lost(run: dict) -> bool:
    return run["quality_total"] > run["quality_passed"]


def false_alarm(run: dict) -> bool:
    """A not-deliverable verdict on a run that passed every hidden test (the review's upper bound on false alarms)."""
    return run["verdict"] == "not_deliverable" and full_marks(run)


def strict_false_alarm(run: dict) -> bool:
    """A false alarm whose quality tests all passed too."""
    return false_alarm(run) and not quality_lost(run)


def _median(values: list[float]) -> float | None:
    return statistics.median(values) if values else None


def summary(runs: list[dict]) -> dict:
    """The figures of one group of runs."""
    scored = [r for r in runs if r["score"] is not None]
    verdicts = Counter(r["verdict"] for r in runs)
    not_deliverable = verdicts["not_deliverable"]
    starts = _starts()
    outcomes = Counter(starts.outcome(r["record"]) for r in runs)
    return {
        "starts": len(runs) - outcomes[starts.UNFINISHED],
        "failed_starts": outcomes[starts.FAILED],
        "delivered_by_starts": outcomes[starts.DELIVERED],
        "pass_twice": starts.pass_twice([(r["family"], r["record"]) for r in runs]),
        "runs": len(runs),
        "scored": len(scored),
        "full": sum(full_marks(r) for r in scored),
        "mean": statistics.fmean(r["score"] for r in scored) if scored else None,
        "delivered": verdicts["delivered"],
        "cuts": sum(verdicts[v] for v in CUTS),
        "not_deliverable": not_deliverable,
        "no_verdict": verdicts[""],
        "false_alarms": sum(false_alarm(r) for r in runs),
        "strict_false_alarms": sum(strict_false_alarm(r) for r in runs),
        "wall": _median([r["wall_minutes"] for r in runs if r["wall_minutes"] is not None]),
        "versions": len({r["harness_sha"] for r in runs if r["harness_sha"]}),
        "mixed": sum(r["mixed_versions"] is True for r in runs),
    }


def weekly(runs: list[dict], origin: date = ORIGIN) -> list[tuple[date, dict]]:
    """[(week start, summary)], oldest first; runs before `origin` are left out."""
    weeks: dict[date, list[dict]] = defaultdict(list)
    for run in runs:
        week = week_of(run["day"], origin)
        if week is not None:
            weeks[week].append(run)
    return [(week, summary(weeks[week])) for week in sorted(weeks)]


def by_version(runs: list[dict]) -> list[tuple[str, date, dict]]:
    """[(harness sha, first day, summary)], newest first; runs with no known version are left out."""
    versions: dict[str, list[dict]] = defaultdict(list)
    for run in runs:
        if run["harness_sha"]:
            versions[run["harness_sha"]].append(run)
    found = [(sha, min(r["day"] for r in group), summary(group)) for sha, group in versions.items()]
    return sorted(found, key=lambda item: (item[1], item[0]), reverse=True)


def last_per_family(runs: list[dict], last: int = LAST_PER_FAMILY) -> dict[str, list[dict]]:
    """{family: its newest `last` runs, newest first}, families by name."""
    families: dict[str, list[dict]] = defaultdict(list)
    for run in runs:
        families[run["family"]].append(run)
    return {name: sorted(group, key=lambda r: (r["day"], r["run"]), reverse=True)[:last]
            for name, group in sorted(families.items())}


def _starts():
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    import starts

    return starts


def _gap_precision():
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    import gap_precision

    return gap_precision


def precision(runs: list[dict]) -> tuple[dict[str, tuple[int, int]], int, int]:
    """Over runs with a verdict and a hidden score: ({blocking kind: (runs it blocked that lost a hidden or quality
    test, runs it blocked)}, runs that lost one, runs). `gap_precision.blocking_table`, the audit's own figure."""
    judged = [r["record"] for r in runs if r["verdict"] and r["score"] is not None]
    return _gap_precision().blocking_table(judged)


def reading(lost: int, blocked: int, base: float) -> str:
    """Whether a blocking check predicts a loss better than the base rate does."""
    if blocked < LEAST_BLOCKED:
        return "too few"
    share = lost / blocked
    if base <= 0:
        return "signal" if share > 0 else "none"
    if share >= 2 * base:
        return "signal"
    if share >= 1.25 * base:
        return "weak"
    return "none: the base rate"


# --- writing ---------------------------------------------------------------------------------------------------------

def _pct(n: int, d: int) -> str:
    return f"{n / d:.0%}" if d else "-"


def _num(value: float | None, digits: int = 0) -> str:
    return "-" if value is None else f"{value:.{digits}f}"


def _short(sha) -> str:
    return str(sha)[:8] if sha else "-"


def weekly_lines(runs: list[dict], origin: date = ORIGIN) -> list[str]:
    out = [
        f"## Per week (from {origin.isoformat()}, JST)", "",
        "| Week from | Runs | Hidden scored | Full hidden marks | Mean hidden | Delivered | Cuts / known defects "
        "| Not deliverable | No verdict | False alarms (of not deliverable) | Strict false alarms | Median wall min "
        "| Versions | Mixed versions | Starts | Failed | Delivered by starts (95% CI) |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for week, s in weekly(runs, origin):
        out.append(
            f"| {week.isoformat()} | {s['runs']} | {s['scored']} | {_pct(s['full'], s['scored'])} | {_num(s['mean'], 2)} "
            f"| {s['delivered']} | {s['cuts']} | {s['not_deliverable']} | {s['no_verdict']} "
            f"| {s['false_alarms']} ({_pct(s['false_alarms'], s['not_deliverable'])}) "
            f"| {s['strict_false_alarms']} ({_pct(s['strict_false_alarms'], s['not_deliverable'])}) "
            f"| {_num(s['wall'])} | {s['versions']} | {s['mixed']} | {s['starts']} | {s['failed_starts']} "
            f"| {_starts().rate(s['delivered_by_starts'], s['starts'])} |"
        )
    before = sum(week_of(r["day"], origin) is None for r in runs)
    if before:
        out += ["", f"{before} run(s) dated before {origin.isoformat()} are not in this table."]
    return out


def family_lines(runs: list[dict], last: int = LAST_PER_FAMILY) -> list[str]:
    out = [f"## Per family: the last {last} runs, newest first", "",
           "| Family | Day | Run | Hidden | Quality | Verdict | Gaps | Wall min | Harness |",
           "|---|---|---|---|---|---|---|---|---|"]
    for family, group in last_per_family(runs, last).items():
        for run in group:
            hidden = f"{run['passed']}/{run['total']}" if run["score"] is not None else "unscored"
            quality = f"{run['quality_passed']}/{run['quality_total']}" if run["quality_total"] else "-"
            out.append(f"| {family} | {run['day'].isoformat()} | {run['run'][:12]} | {hidden} | {quality} "
                       f"| {run['verdict'] or '-'} | {len(run['gaps'])} | {_num(run['wall_minutes'])} "
                       f"| {_short(run['harness_sha'])}{' (mixed)' if run['mixed_versions'] else ''} |")
    return out


def version_lines(runs: list[dict], most: int = MOST_VERSIONS) -> list[str]:
    versions = by_version(runs)
    out = [f"## Per harness version (newest first, at most {most})", "",
           "| Harness | First day | Runs | Mixed versions | Full hidden marks | Not deliverable | False alarms "
           "| Starts | Failed | Delivered by starts (95% CI) | pass^2 (briefs) |",
           "|---|---|---|---|---|---|---|---|---|---|---|"]
    for sha, first, s in versions[:most]:
        good, briefs = s["pass_twice"]
        out.append(f"| {_short(sha)} | {first.isoformat()} | {s['runs']} | {s['mixed']} | {s['full']}/{s['scored']} "
                   f"| {s['not_deliverable']} | {s['false_alarms']} | {s['starts']} | {s['failed_starts']} "
                   f"| {_starts().rate(s['delivered_by_starts'], s['starts'])} | {good}/{briefs} |")
    unknown = sum(not r["harness_sha"] for r in runs)
    notes = []
    if len(versions) > most:
        notes.append(f"{len(versions) - most} older version(s) not shown.")
    if unknown:
        notes.append(f"{unknown} run(s) name no harness version (scored before the record or the ledger kept one).")
    return out + ([""] + notes if notes else [])


def precision_lines(runs: list[dict]) -> list[str]:
    out = ["## Blocking checks: do they predict a loss?", ""]
    try:
        table, losing, judged = precision(runs)
    except Exception as error:  # noqa: BLE001 - the other tables stand without it
        return out + [f"The verdict's split of gaps could not be read here ({type(error).__name__}); no table."]
    if not judged:
        return out + ["No run with a verdict and a hidden score."]
    base = losing / judged
    out += [f"Over {judged} runs with a verdict and a hidden score, {losing} ({base:.0%}) lost a hidden or quality "
            f"test: the base rate. A check that blocks runs which lose no more often than that predicts nothing.", "",
            "| Blocking check | Runs blocked | Lost a hidden or quality test | Precision | Reading |",
            "|---|---|---|---|---|"]
    for kind, (lost, blocked) in sorted(table.items(), key=lambda item: (-item[1][1], item[0])):
        out.append(f"| {kind.replace('|', '/')[:120]} | {blocked} | {lost} | {_pct(lost, blocked)} "
                   f"| {reading(lost, blocked, base)} |")
    return out


def _headline():
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    import headline

    return headline


def headline_lines(runs: list[dict], origin: date = ORIGIN, arms: tuple[str, ...] = ()) -> list[str]:
    """The headline (combined plan 2026-12-22, item 1): clean delivery, the locked suite's mutation score, defects
    closed and second-pass minutes, each with its 95% interval, per week and, for each arm switch, on against off."""
    h = _headline()
    each = {r["run"]: h.measures(r["record"], r["ledger"]) for r in runs}
    out = ["## Headline", "",
           "Clean delivery: plain `delivered` and every hidden and quality test passed, over finished starts (a failed "
           "start counts, a rig miss is counted apart). Mutation score: the locked suite's, runs resting on fewer than "
           f"{h.FEWEST_CONCLUSIVE_MUTANTS} conclusive changes left out. Defects closed: fixed of raised, the run the "
           "unit. 95% intervals: Wilson, Student's t, delta method.", "",
           "| Week from | Runs " + h.HEADER, "|---|---|---|---|---|---|---|"]
    weeks: dict[date, list[dict]] = defaultdict(list)
    for run in runs:
        week = week_of(run["day"], origin)
        if week is not None:
            weeks[week].append(each[run["run"]])
    for week in sorted(weeks):
        out.append(f"| {week.isoformat()} | {len(weeks[week])} | " + " | ".join(h.cells(h.headline(weeks[week])))
                   + " |")
    if arms:
        out += ["", "### Per arm (every run that recorded its switches; the paired reading is `loop.sh arms`)", "",
                "| Switch | Arm | Runs " + h.HEADER, "|---|---|---|---|---|---|---|---|"]
        recorded = [r for r in runs if r["switches_on"]]
        for name in arms:
            for label, state in (("on", True), ("off", False)):
                group = [each[r["run"]] for r in recorded if (name in r["switches_on"]) == state]
                out.append(f"| `{name}` | {label} | {len(group)} | " + " | ".join(h.cells(h.headline(group))) + " |")
    return out


def render(runs: list[dict], today: date, origin: date = ORIGIN, arms: tuple[str, ...] = ()) -> str:
    by_file = sum(r["dated_by"] == "file time" for r in runs)
    starts = _starts()
    unproduced = sum(r["record"].get("outcome") in ("failed", "cancelled") and r["score"] is None for r in runs)
    out = [f"# Scorecard {today.isoformat()}", "",
           f"{len(runs)} records, {unproduced} of them runs that ended with no product to score. Generated by "
           f"`scripts/loop/scorecard.py` from `data/bench` and the KPI ledger. Rates by starts count every started "
           f"run, failed ones included, with a 95% Wilson interval."]
    unfinished = sum(starts.outcome(r["record"]) == starts.UNFINISHED for r in runs)
    if unfinished:
        out.append(f"{unfinished} record(s) name no finished status (scored while running, or before statuses were "
                   f"kept) and are not counted as starts.")
    if by_file:
        out.append(f"{by_file} of them carry no `started_at` and are dated by their file's time instead, which moves "
                   f"when a run is rescored: their weeks are approximate.")
    out.append("")
    for block in (headline_lines(runs, origin, arms), weekly_lines(runs, origin), family_lines(runs),
                  version_lines(runs), precision_lines(runs)):
        out += block + [""]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bench", type=Path, default=ROOT / "data" / "bench")
    parser.add_argument("--ledger", type=Path, default=ROOT / "data" / "kpi" / "ledger.csv")
    parser.add_argument("--write", action="store_true", help="also write reports/scorecard/<JST date>.md")
    parser.add_argument("--out-dir", type=Path, default=ROOT / "reports" / "scorecard")
    parser.add_argument("--arm", action="append", default=[],
                        help="a switch to show on against off (default: the arm queue's switches, when there is one)")
    parser.add_argument("--queue", type=Path, default=ROOT / "reports" / "arms" / "arm-queue.json")
    args = parser.parse_args(argv)
    today = datetime.now(JST).date()
    arms = tuple(args.arm)
    if not arms:
        try:
            arms = tuple(json.loads(args.queue.read_text(encoding="utf-8")).get("switches") or ())
        except (OSError, ValueError, AttributeError):
            arms = ()
    text = render(load(args.bench, args.ledger), today, arms=arms)
    print(text)
    if args.write:
        args.out_dir.mkdir(parents=True, exist_ok=True)
        target = args.out_dir / f"{today.isoformat()}.md"
        target.write_text(text + "\n", encoding="utf-8")
        print(f"written: {target}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
