"""The launch criteria Q1-Q9 over a qualification batch, by starts, with intervals (Fable review 2026-12-16, 3.1, C2).

    scripts/loop/loop.sh qualify <batch.md> [--first-contact FAMILY,..] [--bench data/bench] [--ledger ...]

Reads the batch file's queue - a Markdown table with the columns `# | Family | Pass | Run id | ...` - and, for each row
that names a run (`run-` and at least eight hex digits), that run's record in `data/bench` (matched by prefix) and its
KPI ledger row. Each row is one of:

- **not started**: no run id yet;
- **pending**: started, no record yet and its notes say it ended neither failed nor cancelled;
- **finished**: a record (scored, or a start record of a run that left no product), or no record but its notes say
  it ended `failed` or `cancelled` (a failed start the batch wrote down before its record existed).

The planned starts are the table's rows. Each criterion is judged on the finished rows and says **pass** (met, and no
later run can undo it), **FAIL** (missed, and no later run can mend it), **open** (still depends on runs not finished)
or **by hand** (part of it is read, not computed: a note's honesty, a time budget, a kept workspace). The thresholds
are the review's, as shares of the planned starts: on 40 starts, Q1 needs 34 and Q4 allows 2.

A row whose notes say `disputed` is scored as its record stands; the batch rule is that the stricter score is the
stored one. A row is a first-contact brief when its cells say "first contact" or its family is given with
`--first-contact` or marked `"first_contact": true` in its `bench.json`. Read-only; no model, no network.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import starts  # noqa: E402

_RUN = re.compile(r"\brun-[0-9a-f]{8,}\b")
#: A run that ended failed or cancelled, as a batch row's notes say it - never "3 failed calls of 80".
_ENDED = re.compile(r"(?<!\d )\b(failed|cancelled)\b(?!\s+(?:calls?|tests?|requests?)\b)", re.I)
_DISPUTED = re.compile(r"\bdisputed\b", re.I)
_FIRST_CONTACT = re.compile(r"\bfirst[- ]contact\b", re.I)
_INTERVENTIONS = re.compile(r"(?:\b(no|\d+)\s+)?(?:operator\s+)?interventions?\b", re.I)
_HOURS_MINUTES = re.compile(r"(?:(\d+)\s*h(?:ours?)?\s*)?(\d+)\s*min", re.I)

#: The review's thresholds (3.1), as fractions of the planned starts or of the counted group.
DELIVERED_AT_LEAST = (85, 100)
RIGHT_WHEN_DELIVERED_AT_LEAST = (90, 100)
SILENT_AT_MOST = (10, 100)
HELD_RIGHT_AT_MOST = (5, 100)
PASS_TWICE_AT_LEAST = (75, 100)
FIRST_CONTACT_AT_LEAST = (11, 14)
INTERVENTIONS_AT_MOST = (5, 100)
P90_MINUTES_AT_MOST = 150
NOTES_SHOWN_AT_MOST = 5


@dataclass
class Row:
    number: str
    family: str
    run: str
    notes: str
    record: dict | None = None
    ledger: dict = field(default_factory=dict)
    first_contact: bool = False

    @property
    def outcome(self) -> str:
        """failed, delivered, held, pending or not started."""
        if not self.run:
            return "not started"
        if self.record is not None:
            found = starts.outcome(self.record)
            return "pending" if found == starts.UNFINISHED else found
        return starts.FAILED if _ENDED.search(self.notes) else "pending"

    @property
    def finished(self) -> bool:
        return self.outcome in (starts.FAILED, starts.DELIVERED, starts.HELD)

    @property
    def disputed(self) -> bool:
        return bool(_DISPUTED.search(self.notes)) or bool((self.record or {}).get("disputed"))


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def parse(text: str) -> list[Row]:
    """The queue's rows, from the first Markdown table whose header names a run id column."""
    rows: list[Row] = []
    header: list[str] | None = None
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            if header is not None and rows:
                break
            continue
        cells = _cells(line)
        if header is None:
            lowered = [c.lower() for c in cells]
            if "family" in lowered and any("run" in c for c in lowered):
                header = lowered
            continue
        if all(set(c) <= set("-: ") for c in cells):
            continue
        family_at = header.index("family")
        run_at = next(i for i, c in enumerate(header) if "run" in c)
        family = cells[family_at] if family_at < len(cells) else ""
        found = _RUN.search(cells[run_at]) if run_at < len(cells) else None
        rest = " ".join(c for i, c in enumerate(cells) if i not in (0, family_at, run_at))
        rows.append(Row(number=cells[0], family=family, run=found.group(0) if found else "", notes=rest,
                        first_contact=bool(_FIRST_CONTACT.search(" ".join(cells)))))
    return rows


def ledger_rows(path: Path) -> dict[str, dict]:
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            return {row.get("run", ""): row for row in csv.DictReader(handle) if row.get("run")}
    except OSError:
        return {}


def attach(rows: list[Row], bench: Path, ledger: Path, benchmarks: Path, first_contact: set[str]) -> list[str]:
    """Fill each row's record and ledger row in place; the problems met, one line each."""
    problems: list[str] = []
    kept = ledger_rows(ledger)
    for row in rows:
        marked = benchmarks / row.family / "bench.json"
        try:
            row.first_contact = row.first_contact or row.family in first_contact or bool(
                json.loads(marked.read_text(encoding="utf-8")).get("first_contact"))
        except (OSError, ValueError, AttributeError):
            row.first_contact = row.first_contact or row.family in first_contact
        if not row.run:
            continue
        matches = sorted(bench.glob(f"{row.run}*.json"))
        if len(matches) > 1:
            problems.append(f"row {row.number}: {row.run} matches {len(matches)} records; none is used")
            continue
        if matches:
            try:
                row.record = json.loads(matches[0].read_text(encoding="utf-8"))
            except (OSError, ValueError):
                problems.append(f"row {row.number}: {matches[0].name} cannot be read")
            row.ledger = kept.get(matches[0].stem, {})
            if row.record and row.record.get("benchmark") and row.record["benchmark"] != row.family:
                problems.append(f"row {row.number}: the record was scored against {row.record['benchmark']}, "
                                f"the row says {row.family}")
    return problems


def _at_least(share: tuple[int, int], of: int) -> int:
    return -(-share[0] * of // share[1])


def _at_most(share: tuple[int, int], of: int) -> int:
    return share[0] * of // share[1]


def _judge_at_least(got: int, undecided: int, need: int) -> str:
    if got >= need:
        return "pass"
    return "FAIL" if got + undecided < need else "open"


def _judge_at_most(got: int, undecided: int, cap: int) -> str:
    if got > cap:
        return "FAIL"
    return "open" if undecided else "pass"


def minutes(row: Row) -> float | None:
    """Active minutes from the ledger, else wall minutes, else the minutes the row's notes state."""
    for key in ("active_minutes", "wall_minutes"):
        try:
            return float(row.ledger[key])
        except (KeyError, TypeError, ValueError):
            continue
    found = _HOURS_MINUTES.search(row.notes)
    if found:
        return int(found.group(1) or 0) * 60 + int(found.group(2))
    return None


def interventions(row: Row) -> int:
    """The operator interventions a row's notes count ("1 intervention", "2 operator interventions"; "no
    intervention" is none)."""
    count = 0
    for found in _INTERVENTIONS.finditer(row.notes):
        said = (found.group(1) or "1").lower()
        count += 0 if said == "no" else int(said)
    return count


def criteria(rows: list[Row]) -> list[tuple[str, str, str, str]]:
    """[(id, criterion, verdict, what was counted)] for Q1-Q9."""
    planned = len(rows)
    done = [r for r in rows if r.finished]
    undecided = planned - len(done)
    delivered = [r for r in done if r.outcome == starts.DELIVERED]
    out = []

    need = _at_least(DELIVERED_AT_LEAST, planned)
    out.append(("Q1", "Delivered (any delivered verdict), by starts", _judge_at_least(len(delivered), undecided, need),
                f"{starts.rate(len(delivered), len(done))} of finished starts; needs >= {need} of {planned}"))

    full = [r for r in delivered if starts.full_marks(r.record or {})]
    under_half = [r for r in delivered if (r.record or {}).get("score") is not None
                  and float(r.record["score"]) < 0.5]
    share_met = len(full) * RIGHT_WHEN_DELIVERED_AT_LEAST[1] >= RIGHT_WHEN_DELIVERED_AT_LEAST[0] * len(delivered)
    q2 = "FAIL" if under_half else ("open" if undecided else ("pass" if share_met else "FAIL"))
    out.append(("Q2", "Right when delivered: every hidden test passes", q2,
                f"{starts.rate(len(full), len(delivered))} of delivered; needs >= 90%; under half marks: "
                f"{len(under_half)}" + (f" ({', '.join(r.run for r in under_half)})" if under_half else "")))

    cap = _at_most(SILENT_AT_MOST, planned)
    lost_delivered = [r for r in delivered if starts.lost_something(r.record or {})]
    plain = [r for r in lost_delivered if starts.verdict_of(r.record or {}) == "delivered"]
    if len(plain) > cap:
        q3 = "FAIL"
    elif len(lost_delivered) > cap:
        q3 = "by hand"
    else:
        q3 = "open" if undecided else "pass"
    out.append(("Q3", "Wrong product called delivered, no note naming the loss", q3,
                f"lost a test under plain delivered: {len(plain)}; under any delivered verdict (upper bound, read "
                f"whether a note names it): {starts.rate(len(lost_delivered), len(done))}; "
                f"allowed <= {cap} of {planned}"))

    cap = _at_most(HELD_RIGHT_AT_MOST, planned)
    held_right = [r for r in done if r.outcome == starts.HELD and r.record is not None
                  and starts.full_marks(r.record) and not starts.quality_lost(r.record)]
    out.append(("Q4", "Right product held (not_deliverable, nothing lost)",
                _judge_at_most(len(held_right), undecided, cap),
                f"{starts.rate(len(held_right), len(done))}; allowed <= {cap} of {planned}"))

    briefs: dict[str, list[Row]] = {}
    for row in rows:
        briefs.setdefault(row.family, []).append(row)
    good = sum(len(group) >= 2 and all(r.finished and r.outcome == starts.DELIVERED
                                       and starts.full_marks(r.record or {}) for r in group[:2])
               for group in briefs.values())
    lost = sum(len(group) < 2 or any(r.finished and not (r.outcome == starts.DELIVERED
                                                          and starts.full_marks(r.record or {})) for r in group[:2])
               for group in briefs.values())
    need = _at_least(PASS_TWICE_AT_LEAST, len(briefs))
    out.append(("Q5", "Consistency: pass^2 (both runs delivered, full hidden marks)",
                _judge_at_least(good, len(briefs) - good - lost, need),
                f"{starts.rate(good, good + lost)} of decided briefs; needs >= {need} of {len(briefs)} briefs"))

    first = [r for r in rows if r.first_contact]
    if not first:
        out.append(("Q6", "First-contact briefs alone", "open", "no first-contact row in the batch yet"))
    else:
        done_first = [r for r in first if r.finished]
        fc_delivered = [r for r in done_first if r.outcome == starts.DELIVERED]
        fc_full = [r for r in fc_delivered if starts.full_marks(r.record or {})]
        need = _at_least(FIRST_CONTACT_AT_LEAST, len(first))
        left = len(first) - len(done_first)
        verdicts = {_judge_at_least(len(fc_delivered), left, need), _judge_at_least(len(fc_full), left, need)}
        q6 = "FAIL" if "FAIL" in verdicts else ("open" if "open" in verdicts else "pass")
        out.append(("Q6", "First-contact briefs alone", q6,
                    f"delivered {starts.rate(len(fc_delivered), len(done_first))}, full hidden marks "
                    f"{starts.rate(len(fc_full), len(done_first))}; each needs >= {need} of {len(first)}"))

    ended_badly = [r for r in done if r.outcome in (starts.FAILED, starts.HELD)]
    with_reason = [r for r in ended_badly if (r.record or {}).get("reason") or (r.record or {}).get("completion_gaps")
                   or _ENDED.search(r.notes)]
    cap = _at_most(INTERVENTIONS_AT_MOST, planned)
    count = sum(interventions(r) for r in rows)
    q7 = "FAIL" if count > cap else "by hand"
    out.append(("Q7", "Failure behaviour: inside budget, a reason, workspace kept; interventions", q7,
                f"failed or held: {len(ended_badly)}, with a recorded reason: {len(with_reason)}; operator "
                f"interventions in the notes: {count} (allowed <= {cap} of {planned}); "
                f"budget and workspace by reading"))

    timed = [m for m in (minutes(r) for r in done) if m is not None]
    p90 = starts.percentile(timed, 0.9)
    q8 = "open" if undecided or p90 is None else ("pass" if p90 <= P90_MINUTES_AT_MOST else "FAIL")
    out.append(("Q8", "Time: 90th percentile of active minutes", q8,
                f"p90 {'-' if p90 is None else f'{p90:.0f}'} min over {len(timed)} timed runs; needs <= "
                f"{P90_MINUTES_AT_MOST}"))

    long_notes = [r for r in delivered if len((r.record or {}).get("completion_gaps") or []) > NOTES_SHOWN_AT_MOST]
    out.append(("Q9", "Delivery notes: at most 5 shown, none false (hand sample of 10)", "by hand",
                f"{len(delivered)} delivered runs to sample from; {len(long_notes)} recorded more than "
                f"{NOTES_SHOWN_AT_MOST} gaps (the rest of the notes go to a file)"))
    return out


def render(path: Path, rows: list[Row], problems: list[str]) -> str:
    done = [r for r in rows if r.finished]
    started = [r for r in rows if r.run]
    failed = [r for r in done if r.outcome == starts.FAILED]
    out = [f"# Qualification: {path.name}", "",
           f"Planned starts {len(rows)}; started {len(started)}; finished {len(done)} (failed starts {len(failed)}); "
           f"pending {len(started) - len(done)}; not started {len(rows) - len(started)}. Intervals are 95% Wilson.",
           "", "| # | Criterion | Verdict | Counted |", "|---|---|---|---|"]
    for key, name, verdict, counted in criteria(rows):
        out.append(f"| {key} | {name} | {verdict} | {counted} |")
    notable = [r for r in done if r.outcome != starts.DELIVERED or r.disputed
               or starts.lost_something(r.record or {})]
    if notable:
        out += ["", "Runs behind the counts:", ""]
        for row in notable:
            record = row.record or {}
            hidden = f"{record.get('passed')}/{record.get('total')}" if record.get("score") is not None else "unscored"
            reason = record.get("reason") or ""
            out.append(f"- row {row.number} {row.family} {row.run}: {row.outcome}, hidden {hidden}"
                       + (", quality lost" if starts.quality_lost(record) else "")
                       + (", disputed (scored as stored)" if row.disputed else "")
                       + (f", {reason[:160]}" if reason else ""))
    if problems:
        out += ["", "Problems reading the batch:", "", *[f"- {p}" for p in problems]]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("batch", type=Path)
    parser.add_argument("--bench", type=Path, default=ROOT / "data" / "bench")
    parser.add_argument("--ledger", type=Path, default=ROOT / "data" / "kpi" / "ledger.csv")
    parser.add_argument("--benchmarks", type=Path, default=ROOT / "benchmarks")
    parser.add_argument("--first-contact", default="", help="families that are first-contact briefs, comma separated")
    args = parser.parse_args(argv)
    try:
        rows = parse(args.batch.read_text(encoding="utf-8"))
    except OSError as error:
        print(f"qualify: cannot read {args.batch}: {error}", file=sys.stderr)
        return 2
    if not rows:
        print(f"qualify: {args.batch} holds no table with a Family and a Run id column", file=sys.stderr)
        return 2
    chosen = {name.strip() for name in args.first_contact.split(",") if name.strip()}
    problems = attach(rows, args.bench, args.ledger, args.benchmarks, chosen)
    print(render(args.batch, rows, problems))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
