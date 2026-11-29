"""How often each kind of completion gap preceded a lost hidden test (harness review HR2.G.3, the measurement G1 asked for).

    scripts/loop/gap_precision.py [data/bench] [run.json]

A gap's kind is its first six words with numbers, quoted names and backticked names taken out ("N line(s) of the
interface contract"). Over every scored run in `data/bench`, each kind's precision is the share of runs that carried
it and lost at least one hidden test, beside the share of all scored runs that lost one. Given a run's own result
file, it prints that run's gap kinds with their precision instead of the whole table: `loop.sh score` does, so a
reader of a score sees what each of its gaps has meant before. Report only.

The whole table ends with the verdict's precision (deep review 2026-11-29 item 12): per week a run was scored, the
runs that passed every hidden test by the verdict the run gave itself, and the gap kinds behind each such run that was
not plainly delivered. Measured: 9 of 38 full-hidden runs were not plainly delivered, and nothing tracked it.
"""
from __future__ import annotations

import collections
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Iterable

LEAST_RUNS = 3


def kind_of(gap: str) -> str:
    plain = re.sub(r"`[^`]*`|\"[^\"]*\"|\d+", "N", str(gap))
    return " ".join(plain.split()[:6])


def _scored(path: Path) -> tuple[float, list[str]] | None:
    try:
        result = json.loads(path.read_text(encoding="utf-8"))
        return float(result.get("score")), [str(g) for g in result.get("completion_gaps") or []]
    except (OSError, ValueError, TypeError):
        return None


def table(bench: Path) -> tuple[dict[str, tuple[int, int]], float, int]:
    """({kind: (runs that lost a hidden test, runs that carried it)}, the share of all runs that lost one, runs)."""
    carried: collections.Counter = collections.Counter()
    lost: collections.Counter = collections.Counter()
    runs = losing = 0
    for path in sorted(bench.glob("run-*.json")):
        found = _scored(path)
        if found is None:
            continue
        score, gaps = found
        runs += 1
        losing += score < 1
        for kind in {kind_of(gap) for gap in gaps}:
            carried[kind] += 1
            lost[kind] += score < 1
    return {kind: (lost[kind], n) for kind, n in carried.items()}, (losing / runs if runs else 0.0), runs


def lines_for(gaps: list[str], precision: dict[str, tuple[int, int]], base: float) -> list[str]:
    out = []
    for kind in dict.fromkeys(kind_of(gap) for gap in gaps):
        lost, n = precision.get(kind, (0, 0))
        out.append(f"  {kind[:60]:<60} " + (f"preceded a lost hidden test in {lost} of {n} runs ({lost / n:.0%})"
                                             if n >= LEAST_RUNS else f"too few runs to say ({n})"))
    if out:
        out.insert(0, f"gap kinds (runs that lost a hidden test: {base:.0%} of all scored runs):")
    return out


#: The verdict of a run delivered with nothing held back (`completion_verdict`).
PLAINLY_DELIVERED = "delivered"
#: Gap kinds named for each week's runs not plainly delivered.
MOST_KINDS = 5


def week_of(day: date) -> str:
    """The Monday that starts `day`'s week, as a period name."""
    return (day - timedelta(days=day.weekday())).isoformat()


def verdicts_by_week(scored: Iterable[tuple[date, float, str, list[str]]]) -> list[dict]:
    """Per week, oldest first, of runs (scored on, hidden score, verdict, gaps) that passed every hidden test and
    recorded a verdict: {"week", "full", "plain", "verdicts": {verdict: runs}, "kinds": {gap kind: runs not plainly
    delivered that carried it}}. A run with no verdict recorded (scored before verdicts were kept) is left out."""
    weeks: dict[str, dict] = {}
    for day, score, verdict, gaps in scored:
        if score < 1 or not verdict:
            continue
        week = weeks.setdefault(week_of(day), {"week": week_of(day), "full": 0, "plain": 0,
                                                "verdicts": collections.Counter(), "kinds": collections.Counter()})
        week["full"] += 1
        week["verdicts"][verdict] += 1
        if verdict == PLAINLY_DELIVERED:
            week["plain"] += 1
        else:
            week["kinds"].update({kind_of(gap) for gap in gaps})
    return [weeks[name] for name in sorted(weeks)]


def verdict_lines(weeks: list[dict]) -> list[str]:
    out = ["verdict precision: runs with every hidden test passed, by the verdict they gave themselves, per week"]
    for week in weeks:
        others = ", ".join(f"{verdict} {n}" for verdict, n in week["verdicts"].most_common() if verdict != PLAINLY_DELIVERED)
        out.append(f"  {week['week']}  {week['plain']}/{week['full']} plainly delivered ({week['plain'] / week['full']:.0%})"
                   + (f"; {others}" if others else ""))
        for kind, n in week["kinds"].most_common(MOST_KINDS):
            out.append(f"      {n:>3}  {kind}")
    return out


def _scored_with_day(path: Path) -> tuple[date, float, str, list[str]] | None:
    found = _scored(path)
    if found is None:
        return None
    try:
        verdict = str(json.loads(path.read_text(encoding="utf-8")).get("verdict") or "")
        return date.fromtimestamp(path.stat().st_mtime), found[0], verdict, found[1]
    except (OSError, ValueError, TypeError):
        return None


def main(argv: list[str]) -> int:
    bench = Path(argv[1]) if len(argv) > 1 else Path("data/bench")
    precision, base, runs = table(bench)
    if len(argv) > 2:
        found = _scored(Path(argv[2]))
        print("\n".join(lines_for(found[1] if found else [], precision, base)))
        return 0
    print(f"{runs} scored runs; {base:.0%} lost at least one hidden test")
    for kind, (lost, n) in sorted(precision.items(), key=lambda item: -item[1][1]):
        if n >= LEAST_RUNS:
            print(f"{lost:>4}/{n:<4} {lost / n:>4.0%}  {kind}")
    scored = [found for path in sorted(bench.glob("run-*.json")) if (found := _scored_with_day(path))]
    print("\n".join(verdict_lines(verdicts_by_week(scored))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
