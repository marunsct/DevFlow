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


#: Where `app` is, for the verdict's own split of gaps when this runs on the host.
_SOURCE = Path(__file__).resolve().parents[2] / "src"
#: A blocking gap's escalation prefix: the same kind of gap, left open at an escalation.
_ESCALATION = re.compile(r"^An escalation left this open(?: \(DR-\d+\))?: ")
#: Blocking gaps whose kind is told apart by the clause after their opening: the stranger replay fails in several
#: ways, and one of them (the CI file's test command) predicted a loss far less often than the others.
SPLIT_BY_THEIR_CLAUSE = ("At release the stranger replay fails",)
#: The runs a recent window counts: a kind that stops predicting is seen there first.
RECENT_RUNS = 50


def blocking_kind(gap: str) -> str:
    """A blocking gap's kind: its opening up to the first colon or the end of its first sentence, the escalation prefix
    taken out and numbers, quoted and backticked names made N; for the stranger replay, its failing step too."""
    text = _ESCALATION.sub("", str(gap).strip())
    head, colon, rest = text.partition(": ")
    sentence = re.split(r"(?<=[a-z)])\.\s+", head, maxsplit=1)
    if len(sentence) > 1:
        head, colon = sentence[0], ""
    if head in SPLIT_BY_THEIR_CLAUSE and colon and rest:
        head = f"{head}: {re.split(r'[:,]', rest, maxsplit=1)[0].strip()}"
    plain = re.sub(r"`[^`]*`|\"[^\"]*\"|\d+", "N", head)
    return " ".join(plain.split())


def lost_something(result: dict) -> bool:
    """Whether a scored run lost a hidden test or an edge (a quality test)."""
    hidden = int(result.get("failed") or 0) > 0 or float(result.get("score") or 0) < 1
    edges = int(result.get("quality_total") or 0) > int(result.get("quality_passed") or 0)
    return hidden or edges


def _blocking_split():
    if str(_SOURCE) not in sys.path:
        sys.path.insert(0, str(_SOURCE))
    from app.completion_verdict import split

    return split


def blocking_table(results: list[dict]) -> tuple[dict[str, tuple[int, int]], int, int]:
    """Over scored runs' results, oldest first: ({blocking kind: (runs it blocked that lost something, runs it
    blocked)}, runs that lost something, runs). The gaps are split by the verdict as it is now, so a run scored
    before a kind became a note no longer counts for it."""
    split = _blocking_split()
    carried: collections.Counter = collections.Counter()
    lost: collections.Counter = collections.Counter()
    losing = 0
    for result in results:
        lost_here = lost_something(result)
        losing += lost_here
        for kind in {blocking_kind(gap) for gap in split(result.get("completion_gaps") or [])[0]}:
            carried[kind] += 1
            lost[kind] += lost_here
    return {kind: (lost[kind], n) for kind, n in carried.items()}, losing, len(results)


def scored_results(bench: Path) -> list[dict]:
    """Every scored run's result in `bench`, oldest first by when it was scored: a score, not marked unscored."""
    found = []
    for path in bench.glob("run-*.json"):
        try:
            result = json.loads(path.read_text(encoding="utf-8"))
            float(result["score"])
        except (OSError, ValueError, TypeError, KeyError):
            continue
        if not result.get("unscored"):
            found.append((path.stat().st_mtime, path.name, result))
    return [result for _, _, result in sorted(found, key=lambda item: item[:2])]


def blocking_lines(results: list[dict], recent: int = RECENT_RUNS) -> list[str]:
    """The standing audit figure (external review verification 2026-12-04, claim 3): for each kind of gap that blocks
    the verdict, how often a run it blocked really lost a hidden test or an edge, over every scored run and over the
    latest `recent`, beside the share of all runs that lost one. A blocking kind below that share predicts nothing."""
    every, losing, runs = blocking_table(results)
    latest, latest_losing, latest_runs = blocking_table(results[-recent:])
    if not runs:
        return ["blocking gaps: no scored run"]
    out = [f"blocking gaps: runs each blocked, and how many of them really lost a hidden test or an edge "
           f"(all {runs} scored runs lost one in {losing / runs:.0%}; the latest {latest_runs} in "
           f"{latest_losing / latest_runs:.0%})"]
    for kind, (lost, n) in sorted(every.items(), key=lambda item: (-item[1][1], item[0])):
        recent_lost, recent_n = latest.get(kind, (0, 0))
        out.append(f"  {lost:>3}/{n:<3} {lost / n:>4.0%}  latest {recent_lost}/{recent_n}  {kind}"
                   + ("  (too few to say)" if n < LEAST_RUNS else ""))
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
    if len(argv) > 1 and argv[1] == "--blocking":
        # `loop.sh audit`: the blocking kinds' precision, a standing figure.
        print("\n".join(blocking_lines(scored_results(Path(argv[2]) if len(argv) > 2 else Path("data/bench")))))
        return 0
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
