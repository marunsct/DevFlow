"""Keep one run's KPIs beside the runs before it, and say which got worse (Initiative W.4).

    python scripts/loop/kpi_ledger.py data/kpi/<run>.json [data/kpi/ledger.csv]

Appends the run's row to the ledger (a run already there is replaced) and
prints each KPI more than 1.5x its average over the five runs before it.
Higher is worse for every KPI flagged here; the ones where higher is better
(cached-token share, model busy share, defects fixed) and plain sizes (wall
time, tokens, calls) are kept in the ledger but never flagged.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

#: Rates and counts where more is worse.
WORSE_WHEN_HIGHER = (
    "tool_failure_rate",
    "redundant_read_rate",
    "identical_call_rate",
    "unknown_tool_name_rate",
    "replies_lost_to_length",
    "model_errors",
    "fixes_reverted",
    "defects_left_open",
    "prefill_decode_ratio",
)
WINDOW = 5
FACTOR = 1.5
#: The least a KPI must reach to be flagged, so a rate moving from 0.1% to 0.2%
#: is not a regression and a count going from 0 to 3 is (Initiative AN).
FLOOR = {
    "tool_failure_rate": 0.02, "redundant_read_rate": 0.02, "identical_call_rate": 0.02,
    "unknown_tool_name_rate": 0.01, "replies_lost_to_length": 1, "model_errors": 1,
    "fixes_reverted": 1, "defects_left_open": 1, "prefill_decode_ratio": 1.0,
    "lost_reply_output_share": 0.02, "invalid_tool_call_rate": 0.01,
}
WORSE_WHEN_HIGHER = (*WORSE_WHEN_HIGHER, "lost_reply_output_share", "invalid_tool_call_rate")


#: Quality measures, each a share in [0, 1]: a drop of this much below the recent mean is a regression.
WORSE_WHEN_LOWER = ("hidden_score", "quality_score", "mutation_score", "handoff_score")
DROP = 0.15


def regressions(earlier: list[dict], row: dict) -> list[str]:
    """Each KPI of `row` past FACTOR x its mean over the last WINDOW rows of `earlier`, and each quality score DROP below its mean."""
    flagged = []
    recent = earlier[-WINDOW:]
    for key in WORSE_WHEN_LOWER:
        # A mutation score over a handful of conclusive changes is left out on both sides (review item 5): a 0.0 or a
        # 1.0 from 2 changes says nothing about the suite.
        thin = _a_thin_mutation_score if key == "mutation_score" else (lambda r: False)
        values = [float(r[key]) for r in recent if str(r.get(key, "")).strip() not in ("", "None") and not thin(r)]
        if not values or row.get(key) in (None, "") or thin(row):
            continue
        mean = sum(values) / len(values)
        if float(row[key]) < mean - DROP:
            over = (f" over {row['mutation_conclusive']} conclusive change(s)"
                    if key == "mutation_score" and row.get("mutation_conclusive") not in (None, "") else "")
            flagged.append(f"{key}: {float(row[key]):g}{over} against a {len(values)}-run mean of {mean:.3g}")
    for key in WORSE_WHEN_HIGHER:
        values = [float(r[key]) for r in recent if str(r.get(key, "")).strip() not in ("", "None")]
        if not values or key not in row:
            continue
        mean = sum(values) / len(values)
        now = float(row[key])
        if now >= FLOOR.get(key, 0) and now > FACTOR * mean:
            flagged.append(f"{key}: {now:g} against a {len(values)}-run mean of {mean:.3g}")
    return flagged


def append(ledger: Path, row: dict) -> list[dict]:
    """The ledger's rows before this run's, after writing this run's in."""
    rows: list[dict] = []
    if ledger.exists():
        with ledger.open(newline="") as handle:
            rows = list(csv.DictReader(handle))
    # Scalars only: the per-stage block stays in the run's own JSON.
    row = {k: v for k, v in row.items() if not isinstance(v, (list, dict))}
    earlier = [r for r in rows if r.get("run") != row.get("run")]
    columns = list(dict.fromkeys([*row, *(k for r in earlier for k in r)]))
    ledger.parent.mkdir(parents=True, exist_ok=True)
    # Written beside the ledger and moved over it, so a worker that dies
    # mid-write leaves the old ledger and not half of a new one.
    temporary = ledger.with_name(ledger.name + ".tmp")
    with temporary.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, restval="")
        writer.writeheader()
        writer.writerows([*earlier, row])
    temporary.replace(ledger)
    # Compared with runs of the same benchmark only: a bench and a real brief
    # have different shapes, and a mixed window flags nothing useful.
    kind = str(row.get("benchmark") or "")
    return [r for r in earlier if str(r.get("benchmark") or "") == kind]


def compare(a: dict, b: dict) -> list[str]:
    """Each numeric KPI of run `a` beside run `b`, with the change (Initiative U.3)."""
    out = []
    for key in sorted(set(a) | set(b)):
        try:
            x, y = float(a.get(key, "nan")), float(b.get(key, "nan"))
        except (TypeError, ValueError):
            continue
        change = "" if x != x or y != y or x == 0 else f" ({(y - x) / abs(x):+.0%})"
        out.append(f"{key:<28} {x:>14g} {y:>14g}{change}")
    return out


#: Runs each arm needs before two harness versions are compared (plan MF.5, Part 20's two-run rule).
MINIMUM_RUNS_PER_ARM = 2


def _numbers(rows: list[dict], key: str) -> list[float]:
    values = []
    for r in rows:
        try:
            value = float(r.get(key, "nan"))
        except (TypeError, ValueError):
            continue
        if value == value:
            values.append(value)
    return values


def the_arm(rows: list[dict], commit: str, benchmark: str = "", switch: str = "", state: bool | None = None) -> list[dict]:
    """The ledger's runs on exactly one harness commit, a mixed run left out (plans MF.1, MF.5).

    `commit` may be the short form the docs and the deploy use: the ledger
    keeps the full one, and an exact match found no run of either arm.
    With `switch` and `state`, only the runs that had that switch on (True) or off (False): two arms on one
    commit, each run's own switch settings deciding which (harness review HR2.E.1).
    """
    wanted = str(commit).strip().lower()
    return [
        r for r in rows
        if len(commits := str(r.get("harness_commits") or "").split()) == 1
        and wanted and commits[0].lower().startswith(wanted)
        and str(r.get("mixed_versions") or "False") != "True"
        and (not benchmark or str(r.get("benchmark") or "") == benchmark)
        and (not switch or state is None or (switch in str(r.get("switches_on") or "").split()) == state)
    ]


def compare_arms(a: list[dict], b: list[dict], minimum: int = MINIMUM_RUNS_PER_ARM) -> list[str]:
    """Each numeric KPI's mean and spread (min-max) on two arms of runs; refused below `minimum` runs an arm."""
    if len(a) < minimum or len(b) < minimum:
        return [f"not compared: {len(a)} and {len(b)} run(s); each arm needs at least {minimum}"]
    # The counts first (HR2.E.3): with 34 of 40 runs at a hidden score of 1.0, a mean says "equal" where one arm lost
    # a hidden test or falsely accepted a product.
    def total(rows: list[dict], key: str) -> str:
        values = _numbers(rows, key)
        return f"{sum(values):g} in {len(values)} run(s)" if values else "not recorded"

    out = [f"hidden tests lost: arm A {total(a, 'hidden_tests_failed')}, arm B {total(b, 'hidden_tests_failed')}",
           f"false acceptances: arm A {total(a, 'false_acceptance')}, arm B {total(b, 'false_acceptance')}",
           f"defects left open: arm A {total(a, 'defects_left_open')}, arm B {total(b, 'defects_left_open')}",
           f"{'kpi':<34} {'arm A (n=' + str(len(a)) + ')':>24} {'arm B (n=' + str(len(b)) + ')':>24}"]
    for key in sorted({k for r in [*a, *b] for k in r}):
        x, y = _numbers(a, key), _numbers(b, key)
        if len(x) < minimum or len(y) < minimum:
            continue
        mx, my = sum(x) / len(x), sum(y) / len(y)
        change = "" if mx == 0 else f" ({(my - mx) / abs(mx):+.0%})"
        out.append(f"{key:<34} {mx:>12.4g} [{min(x):g}-{max(x):g}] {my:>12.4g} [{min(y):g}-{max(y):g}]{change}")
    return out


def with_the_scores(row: dict, bench: Path = Path("data/bench")) -> dict:
    """`row` with the run's quality measures, where they were taken (owner, 2026-10-22: the quality of what is built, not only its cost).

    - `hidden_score`: the benchmark's hidden tests (`loop.sh score`);
    - `quality_score`: the benchmark's quality set - the brief at its edges;
    - `mutation_score`: the share of small changes to the product its own locked suite noticed (`loop.sh mutate`);
    - `mutation_score_with_unit_tests`: the same, noticed by the suite or the product's unit tests.
    """
    run = str(row.get("run") or "")
    try:
        scored = json.loads((bench / f"{run}.json").read_text())
        row["hidden_score"] = scored.get("score")
        if scored.get("benchmark"):
            # The family the run was scored against. The brief last started is the other port's run
            # whenever two runs are live, and filed a run under the wrong family.
            row["benchmark"] = scored["benchmark"]
        # Counts the hidden score hides at its ceiling (HR2.E.3): two runs an arm scoring 1.0 and 0.9 read "0.95";
        # "one hidden test lost" is what the arm comparison needs.
        if isinstance(scored.get("total"), int) and isinstance(scored.get("passed"), int) \
                and not (scored.get("part") or {}).get("goes_on"):
            row["hidden_tests_failed"] = scored["total"] - scored["passed"]
        if "false_acceptance" in scored:
            row["false_acceptance"] = 1 if scored.get("false_acceptance") else 0
        if scored.get("handoff_score") is not None:
            row["handoff_score"] = scored["handoff_score"]
        # The run's own delivery verdict (deep review 2026-11-29 item 12): 9 of 38 full-hidden runs were not plainly
        # delivered and nothing tracked it; `gap_precision.py` reports it per week.
        if scored.get("verdict"):
            row["verdict"] = scored["verdict"]
        # A loss the verdict did not warn of, hidden or edge (L1): the release rule allows none.
        if "silent_loss" in scored:
            row["silent_loss"] = 1 if scored.get("silent_loss") else 0
        if isinstance(scored.get("edges_lost"), int):
            row["edges_lost"] = scored["edges_lost"]
        # The rig could not find the product's shape (combined plan 2026-12-22, item 1): no loss, counted apart.
        if "rig_miss" in scored:
            row["rig_miss"] = 1 if scored.get("rig_miss") else 0
        if scored.get("quality_total"):
            row["quality_score"] = round(scored["quality_passed"] / scored["quality_total"], 3)
    except (OSError, ValueError, TypeError, ZeroDivisionError):
        pass
    try:
        mutated = json.loads((bench / "mutation" / f"{run}.json").read_text())
        row["mutation_score"] = mutated.get("score")
        # What the score rests on (review item 5). A result written before the count was kept: tried less broken.
        tried = mutated.get("tried")
        if isinstance(tried, int):
            row["mutation_tried"] = tried
            row["mutation_conclusive"] = mutated.get("conclusive", tried - int(mutated.get("inconclusive") or 0))
        with_unit = mutation_score_with_unit_tests(mutated)
        if with_unit is not None:
            row["mutation_score_with_unit_tests"] = with_unit
    except (OSError, ValueError, TypeError):
        pass
    return row


def mutation_score_with_unit_tests(mutated: dict) -> float | None:
    """The share of conclusive changes a specific suite test or a unit test noticed - `mutation_score`'s own base.

    LF.1724: the mutation-guided tests of a run (`MUTATION_GUIDED_TESTS`) are unit tests; the locked suite never
    changes after it is locked, so `mutation_score` cannot show them. Read from the stored changes, so a result written
    before LF.1723 (which divided by every change tried and counted one that broke everything as caught) reads on the
    same base as a new one. Measured over 60 runs: 0.66 for the suite alone, 0.76 with the unit tests.
    """
    changes = mutated.get("mutants")
    if not isinstance(changes, list):
        return None
    conclusive = [m for m in changes if isinstance(m, dict) and not m.get("everything_failed")]
    if not conclusive:
        return None
    held = sum(bool(m.get("caught") or m.get("unit_tests_turned_red")) for m in conclusive)
    return round(held / len(conclusive), 3)


#: A mutation score over fewer conclusive changes than this is thin: kept, said, never compared (review item 5).
FEWEST_CONCLUSIVE_MUTANTS = 6


def _a_thin_mutation_score(row: dict) -> bool:
    try:
        return int(float(row.get("mutation_conclusive"))) < FEWEST_CONCLUSIVE_MUTANTS
    except (TypeError, ValueError):
        return False  # not recorded: a row from before the count was kept


def mutation_base(row: dict) -> str:
    """The run's mutation score with what it rests on, or "" when it has none."""
    if str(row.get("mutation_score", "")).strip() in ("", "None"):
        return ""
    said = f"mutation_score {float(row['mutation_score']):g}"
    if str(row.get("mutation_conclusive", "")).strip() in ("", "None"):
        return said + " (its base was not recorded)"
    thin = " - thin, not compared" if _a_thin_mutation_score(row) else ""
    with_unit = str(row.get("mutation_score_with_unit_tests", "")).strip()
    also = f" (with the unit tests {float(with_unit):g})" if with_unit not in ("", "None") else ""
    return (f"{said} over {row['mutation_conclusive']} conclusive change(s) of {row.get('mutation_tried')} "
            f"tried{thin}{also}")


def main(path: str, ledger: str = "data/kpi/ledger.csv", benchmark: str = "") -> int:
    row = with_the_scores(json.loads(Path(path).read_text()))
    if benchmark and not row.get("benchmark"):
        row["benchmark"] = benchmark
    earlier = append(Path(ledger), row)
    flagged = regressions(earlier, row)
    if mutation_base(row):
        print(mutation_base(row))
    for line in flagged:
        print("REGRESSION " + line)
    if not flagged:
        print(f"no KPI past {FACTOR}x its {WINDOW}-run mean ({len(earlier)} earlier run(s) in {ledger})")
    return 0


if __name__ == "__main__" and len(sys.argv) > 1:
    if sys.argv[1] == "compare" and len(sys.argv) == 4:
        # python kpi_ledger.py compare data/kpi/<A>.json data/kpi/<B>.json
        print("\n".join(compare(*(json.loads(Path(f).read_text()) for f in sys.argv[2:4]))))
        raise SystemExit(0)
    if sys.argv[1] == "switch-arms" and len(sys.argv) >= 5:
        # python kpi_ledger.py switch-arms data/kpi/ledger.csv <commit> <SWITCH> [benchmark]: on (A) against off (B)
        with open(sys.argv[2], newline="") as handle:
            rows = list(csv.DictReader(handle))
        kind = sys.argv[5] if len(sys.argv) > 5 else ""
        print("\n".join(compare_arms(the_arm(rows, sys.argv[3], kind, sys.argv[4], True),
                                     the_arm(rows, sys.argv[3], kind, sys.argv[4], False))))
        raise SystemExit(0)
    if sys.argv[1] == "arms" and len(sys.argv) >= 5:
        # python kpi_ledger.py arms data/kpi/ledger.csv <commit-a> <commit-b> [benchmark]
        with open(sys.argv[2], newline="") as handle:
            rows = list(csv.DictReader(handle))
        kind = sys.argv[5] if len(sys.argv) > 5 else ""
        print("\n".join(compare_arms(the_arm(rows, sys.argv[3], kind), the_arm(rows, sys.argv[4], kind))))
        raise SystemExit(0)
    raise SystemExit(main(*sys.argv[1:4]))
