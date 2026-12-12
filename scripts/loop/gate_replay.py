"""Replay the release gate over every scored run: per gap kind, how often it was right (root-cause review 2026-12-12, T1).

    scripts/loop/gate_replay.py [--from-dir DIR] [--without KIND]... [--by gap|blocking] [--top N]

Each scored record (default `data/bench/*.json`) keeps the completion gaps the release checks wrote for that run and
what the hidden and quality tests then found. The replay classifies those recorded gaps with today's verdict
(`app.completion_verdict`: which gap blocks, which is a note, a cut or a known defect) and prints:

- the verdict each run got against the one it would get today;
- per gap kind (by default `gap_precision.kind_of`, the normaliser the score prints its "gap kinds" with; `--by
  blocking` uses the audit's blocking-kind names, which tell the stranger replay's failing steps apart): the runs it
  fired on, how many of them lost a hidden or quality test (right) and how many lost nothing (wrong), the runs it
  blocks today, the runs where it is the only blocking kind, and how many of its runs were not deliverable then and
  are today.

`--without KIND` (repeatable; a kind's full name or the start of it) demotes the gaps of that kind to notes and derives
every verdict again: the change in blocked runs, in blocked runs that lost nothing (false alarms removed) and the runs
that lost something and would now ship (recall lost). A gate change is replayed here on every stored run before it
ships, instead of being proven on one run and tried on the next live one.

Only runs the verdict speaks for are replayed: finished (`completed`), scored, and scored against their own brief. A
record with no gaps field at all (scored before gaps were kept) is left out rather than read as a run with none. No
model, no container, nothing written; the records are read in name order, so the output is the same every time.
"""
from __future__ import annotations

import argparse
import collections
import importlib.util
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable

_HERE = Path(__file__).resolve().parent
_SOURCE = _HERE.parents[1] / "src"
if str(_SOURCE) not in sys.path:
    sys.path.insert(0, str(_SOURCE))

from app import completion_verdict as cv  # noqa: E402


def _gap_precision():
    spec = importlib.util.spec_from_file_location("loop_gap_precision_for_replay", _HERE / "gap_precision.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_GP = _gap_precision()
#: The kind normalisers `--by` chooses between.
NORMALISERS: dict[str, Callable[[str], str]] = {"gap": _GP.kind_of, "blocking": _GP.blocking_kind}
NOT_DELIVERABLE = cv.NOT_DELIVERABLE
#: The verdicts in the order they are printed, worst first; anything else recorded follows by name.
VERDICTS = (cv.NOT_DELIVERABLE, cv.DELIVERED_WITH_KNOWN_DEFECTS, cv.DELIVERED_WITH_CUTS, cv.DELIVERED)
NO_VERDICT = "(none recorded)"


@dataclass
class Run:
    """One replayable record: its name, the recorded gaps and verdict, and whether it lost a hidden or quality test."""
    name: str
    gaps: list[str]
    recorded: str
    lost: bool


@dataclass
class Corpus:
    runs: list[Run] = field(default_factory=list)
    records: int = 0
    skipped: collections.Counter = field(default_factory=collections.Counter)


def _gaps_of(record: dict) -> list[str] | None:
    """The record's completion gaps, top level or under `harness`; None when neither field is there."""
    for holder in (record, record.get("harness") if isinstance(record.get("harness"), dict) else {}):
        if isinstance(holder.get("completion_gaps"), list):
            return [str(gap) for gap in holder["completion_gaps"]]
    return None


def replayable(record: object, name: str) -> tuple[Run | None, str]:
    """(the run, "") when the verdict speaks for this record, else (None, why it is left out)."""
    if not isinstance(record, dict):
        return None, "not a record"
    try:
        float(record["score"])
    except (KeyError, TypeError, ValueError):
        return None, "no score"
    if record.get("unscored"):
        return None, "unscored"
    if record.get("brief_mismatch"):
        return None, "scored against another brief"
    harness = record.get("harness") if isinstance(record.get("harness"), dict) else {}
    if harness.get("status") != "completed":
        return None, "not completed"
    gaps = _gaps_of(record)
    if gaps is None:
        return None, "no gaps recorded"
    recorded = str(record.get("verdict") or harness.get("verdict") or "") or NO_VERDICT
    run_name = str(record.get("run") or name)
    return Run(run_name, gaps, recorded, bool(_GP.lost_something(record))), ""


def load(directory: Path) -> Corpus:
    corpus = Corpus()
    for path in sorted(directory.glob("*.json")):
        corpus.records += 1
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            corpus.skipped["unreadable"] += 1
            continue
        run, why = replayable(record, path.stem)
        if run is None:
            corpus.skipped[why] += 1
        else:
            corpus.runs.append(run)
    return corpus


def verdict_without(gaps: Iterable[str], demoted: Callable[[str], bool]) -> str:
    """Today's verdict once every gap `demoted` picks is a note: it is taken out of what the verdict reads."""
    return cv.verdict([gap for gap in gaps if not demoted(gap)])


def blocking_kinds(gaps: Iterable[str], kind_of: Callable[[str], str]) -> set[str]:
    return {kind_of(gap) for gap in gaps if cv.is_blocking(gap)}


@dataclass
class KindRow:
    fired: int = 0
    right: int = 0
    blocks: int = 0
    sole: int = 0
    nd_then: int = 0
    nd_today: int = 0

    @property
    def wrong(self) -> int:
        return self.fired - self.right


def kind_table(runs: list[Run], kind_of: Callable[[str], str]) -> dict[str, KindRow]:
    rows: dict[str, KindRow] = collections.defaultdict(KindRow)
    for run in runs:
        blockers = blocking_kinds(run.gaps, kind_of)
        today = cv.verdict(run.gaps)
        for kind in {kind_of(gap) for gap in run.gaps}:
            row = rows[kind]
            row.fired += 1
            row.right += run.lost
            row.blocks += kind in blockers
            row.sole += blockers == {kind}
            row.nd_then += run.recorded == NOT_DELIVERABLE
            row.nd_today += today == NOT_DELIVERABLE
    return dict(rows)


def _verdict_order(verdict: str) -> tuple[int, str]:
    return (VERDICTS.index(verdict) if verdict in VERDICTS else len(VERDICTS) + (verdict == NO_VERDICT), verdict)


def verdict_lines(runs: list[Run]) -> list[str]:
    pairs: collections.Counter = collections.Counter()
    losing: collections.Counter = collections.Counter()
    for run in runs:
        pair = (run.recorded, cv.verdict(run.gaps))
        pairs[pair] += 1
        losing[pair] += run.lost
    out = ["verdict recorded -> verdict today: runs (lost something)"]
    for then, now in sorted(pairs, key=lambda pair: (_verdict_order(pair[0]), _verdict_order(pair[1]))):
        mark = "" if then in (now, NO_VERDICT) else "  changed"
        out.append(f"  {then:<29} -> {now:<29} {pairs[then, now]:>4} ({losing[then, now]}){mark}")
    return out


def gate_counts(runs: list[Run], verdict_of: Callable[[Run], str]) -> dict[str, int]:
    blocked = [run for run in runs if verdict_of(run) == NOT_DELIVERABLE]
    shipped = [run for run in runs if verdict_of(run) != NOT_DELIVERABLE]
    return {"blocked": len(blocked), "blocked_lost": sum(run.lost for run in blocked),
            "false_alarms": sum(not run.lost for run in blocked),
            "shipped": len(shipped), "missed": sum(run.lost for run in shipped)}


def gate_line(counts: dict[str, int]) -> str:
    return (f"today: blocks {counts['blocked']} runs ({counts['blocked_lost']} lost something, {counts['false_alarms']} "
            f"lost nothing: false alarms); ships {counts['shipped']} ({counts['missed']} lost something: missed)")


def kind_lines(rows: dict[str, KindRow], top: int = 0) -> list[str]:
    ordered = sorted(rows.items(), key=lambda item: (-item[1].fired, item[0]))
    if top > 0:
        ordered = ordered[:top]
    out = [f"{'fired':>5} {'right':>5} {'wrong':>5} {'right%':>6} {'blocks':>6} {'sole':>4}  {'ND then/today':<13}  kind"]
    for kind, row in ordered:
        out.append(f"{row.fired:>5} {row.right:>5} {row.wrong:>5} {row.right / row.fired:>6.0%} {row.blocks:>6} "
                   f"{row.sole:>4}  {f'{row.nd_then}/{row.nd_today}':<13}  {kind}")
    return out


def matching_kinds(asked: list[str], known: Iterable[str]) -> dict[str, list[str]]:
    """Each asked name with the kinds it means: the kind of that exact name, or else every kind that starts with it."""
    known = sorted(set(known))
    return {name: ([name] if name in known else [kind for kind in known if kind.startswith(name)]) for name in asked}


def without_lines(runs: list[Run], kinds: set[str], kind_of: Callable[[str], str]) -> list[str]:
    """What demoting `kinds` to notes changes, against today's verdict."""
    demoted = lambda gap: kind_of(gap) in kinds  # noqa: E731
    before = gate_counts(runs, lambda run: cv.verdict(run.gaps))
    after = gate_counts(runs, lambda run: verdict_without(run.gaps, demoted))
    flips: collections.Counter = collections.Counter()
    recall_lost: list[tuple[str, str]] = []
    for run in runs:
        now, then = verdict_without(run.gaps, demoted), cv.verdict(run.gaps)
        if now != then:
            flips[then, now] += 1
            if run.lost and then == NOT_DELIVERABLE:
                recall_lost.append((run.name, now))
    out = [f"without {', '.join(sorted(kinds))} (demoted to a note):",
           f"  blocked runs: {before['blocked']} -> {after['blocked']} ({after['blocked'] - before['blocked']:+d})",
           f"  false alarms (blocked, lost nothing): {before['false_alarms']} -> {after['false_alarms']} "
           f"({before['false_alarms'] - after['false_alarms']} removed)",
           f"  recall lost (lost something, would now ship): {len(recall_lost)}"]
    out += [f"    {name} -> {now}" for name, now in sorted(recall_lost)]
    out += [f"  verdict changes: {then} -> {now}: {n}" for (then, now), n in
            sorted(flips.items(), key=lambda item: (_verdict_order(item[0][0]), _verdict_order(item[0][1])))]
    out.append("  " + gate_line(after).replace("today:", "after:", 1))
    return out


def report(corpus: Corpus, directory: Path, by: str = "gap", without: list[str] | None = None,
           top: int = 0) -> tuple[list[str], int]:
    """(the lines printed, the exit status): 2 when a `--without` name means no kind."""
    kind_of = NORMALISERS[by]
    runs = corpus.runs
    skipped = ", ".join(f"{n} {why}" for why, n in sorted(corpus.skipped.items()))
    out = [f"gate replay over {directory}: {corpus.records} records, {len(runs)} replayed"
           + (f"; left out: {skipped}" if skipped else "")]
    if not runs:
        return out + ["nothing to replay"], 0
    losing = sum(run.lost for run in runs)
    out.append(f"base rate: {losing} of {len(runs)} runs ({losing / len(runs):.0%}) lost a hidden or quality test")
    out += verdict_lines(runs)
    out.append(gate_line(gate_counts(runs, lambda run: cv.verdict(run.gaps))))
    rows = kind_table(runs, kind_of)
    out.append(f"gap kinds ({by}), {len(rows)} in all" + (f", the {top} seen most" if 0 < top < len(rows) else "")
               + ": right = runs it fired on that lost something; blocks = runs it blocks today; sole = runs where it "
               "is the only blocking kind; ND = not deliverable, recorded/today, of the runs it fired on")
    out += kind_lines(rows, top)
    if without:
        matched = matching_kinds(without, rows)
        unknown = [name for name, kinds in matched.items() if not kinds]
        if unknown:
            return out + [f"--without matches no kind: {name!r}" for name in unknown], 2
        out += without_lines(runs, {kind for kinds in matched.values() for kind in kinds}, kind_of)
    return out, 0


def _default_dir() -> Path:
    here = Path("data/bench")
    return here if here.is_dir() else _HERE.parents[1] / "data" / "bench"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--from-dir", type=Path, default=None, help="a directory of scored records (default data/bench)")
    parser.add_argument("--without", action="append", default=[], metavar="KIND",
                        help="demote this kind (its full name or the start of it) to a note; repeatable")
    parser.add_argument("--by", choices=sorted(NORMALISERS), default="gap", help="how gaps are grouped into kinds")
    parser.add_argument("--top", type=int, default=0, help="print only the N kinds seen most (default: all)")
    args = parser.parse_args(argv)
    directory = args.from_dir or _default_dir()
    if not directory.is_dir():
        print(f"no such directory: {directory}", file=sys.stderr)
        return 2
    lines, status = report(load(directory), directory, args.by, args.without, args.top)
    print("\n".join(lines))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
