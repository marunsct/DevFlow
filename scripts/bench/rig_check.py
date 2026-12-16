"""Check a benchmark's rig in both directions: a right product passes it, a wrong one and an empty one do not.

A rig scored only against right products can hold a test that cannot fail (too loose); one scored only against wrong
ones can hold a test no right product passes (too strict). Both happened (Fable review 2026-12-16, C5). Each product is
scored the way the loop scores a run, by `score.py`'s own `score()`, so the check reads what a batch would read.

    python scripts/bench/rig_check.py <benchmark> <product dir>     # one product: every test's outcome
    python scripts/bench/rig_check.py <benchmark> --check [<dir>]   # the two-directional check

`--check` reads `<dir>` (default `.rig-check/<benchmark>`): `reference/` must pass every hidden and quality test;
`broken/` must fail exactly the tests `expect.json` names (`{"broken": {"hidden": [...], "quality": [...]}}`, at least
one of each); `empty/` (made empty when missing) must fail every test. It exits 0 only when all three hold. A family
whose product `score.py` starts before any test (a page with its own service) ships its own `empty/`: a `start.sh` that
serves nothing, since a folder with no `start.sh` at all leaves the run unscored and so proves nothing about the tests.

Runs where `score.py` runs (the worker), or on a host with Python, Node and, for a page, a Playwright runner under
`$BENCH_RUNNERS/node` and its browser (`PLAYWRIGHT_BROWSERS_PATH`).
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import score  # noqa: E402

WORK = Path("/tmp/bench-work")


def outcomes(bench: Path, product: Path) -> dict:
    """Every hidden and quality test's outcome on `product`, scored as `score.py` scores a run."""
    before = set(WORK.glob(f"{bench.name}-*")) if WORK.is_dir() else set()
    # `score()` names its work folder by the second; two products of one benchmark in one second would share it.
    while WORK.is_dir() and (WORK / f"{bench.name}-{int(time.time())}").exists():
        time.sleep(0.2)
    with tempfile.TemporaryDirectory() as scratch:
        result = score.score(product, bench, Path(scratch) / "result.json")
    for made in (set(WORK.glob(f"{bench.name}-*")) if WORK.is_dir() else set()) - before:
        shutil.rmtree(made, ignore_errors=True)
    return {
        "hidden": {t["name"]: t["outcome"] for t in result.get("tests", [])},
        "quality": {t["name"]: t["outcome"] for t in result.get("quality_tests") or []},
        "messages": {t["name"]: t["message"] for t in [*result.get("tests", []), *(result.get("quality_tests") or [])]
                     if t["outcome"] != "passed"},
        "notes": result.get("notes", []),
    }


def failed(found: dict, part: str) -> set[str]:
    return {name for name, outcome in found[part].items() if outcome != "passed"}


def check(bench: Path, rig: Path) -> dict:
    """The reference passes everything, the broken product fails exactly what it should, the empty one fails all."""
    expect = json.loads((rig / "expect.json").read_text())["broken"]
    empty = rig / "empty"
    empty.mkdir(exist_ok=True)
    found = {name: outcomes(bench, rig / name) for name in ("reference", "broken", "empty")}
    spec = json.loads((bench / "bench.json").read_text())
    problems = []
    ref = found["reference"]
    if len(ref["hidden"]) != int(spec.get("tests", len(ref["hidden"]))):
        problems.append(f"the reference ran {len(ref['hidden'])} hidden tests, bench.json says {spec.get('tests')}")
    if not ref["quality"]:
        problems.append("no quality test ran")
    for part in ("hidden", "quality"):
        if failed(ref, part):
            problems.append(f"the reference fails {part}: {sorted(failed(ref, part))}")
        wanted = set(expect.get(part, []))
        if not wanted:
            problems.append(f"expect.json names no {part} test the broken product must fail")
        if failed(found["broken"], part) != wanted:
            problems.append(f"the broken product fails {part} {sorted(failed(found['broken'], part))}, "
                            f"expected {sorted(wanted)}")
        passed_empty = set(found["empty"][part]) - failed(found["empty"], part)
        if passed_empty or not found["empty"][part]:
            problems.append(f"the empty product passes {part}: {sorted(passed_empty) or 'no test ran'}")
    return {"benchmark": bench.name, "ok": not problems, "problems": problems, **found}


def _table(found: dict) -> str:
    lines = ["| test | set | reference | broken | empty |", "|---|---|---|---|---|"]
    for part in ("hidden", "quality"):
        for name in found["reference"][part]:
            lines.append(f"| `{name}` | {part} | " + " | ".join(
                found[product][part].get(name, "not run") for product in ("reference", "broken", "empty")) + " |")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("benchmark")
    parser.add_argument("product", nargs="?")
    parser.add_argument("--check", nargs="?", const="", default=None, metavar="RIG_DIR")
    parser.add_argument("--json", type=Path, help="write the full result here")
    args = parser.parse_args(argv)
    bench = Path(args.benchmark)
    if not (bench / "bench.json").is_file():
        bench = ROOT / "benchmarks" / args.benchmark
    if args.check is not None:
        found = check(bench, Path(args.check) if args.check else ROOT / ".rig-check" / bench.name)
        print(_table(found))
        print("\n".join(["", "OK: reference passes, broken fails what it should, empty fails all"] if found["ok"]
                        else ["", "NOT OK:", *found["problems"]]))
    elif args.product:
        found = outcomes(bench, Path(args.product))
        for part in ("hidden", "quality"):
            for name, outcome in found[part].items():
                print(f"{part:8} {outcome:8} {name}")
        for name, message in found["messages"].items():
            print(f"--- {name}: {message[:300]}")
        found["ok"] = not (failed(found, "hidden") or failed(found, "quality"))
    else:
        parser.error("name a product directory or --check")
    if args.json:
        args.json.write_text(json.dumps(found, indent=2))
    return 0 if found["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
