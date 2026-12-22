"""Check a benchmark's capability set (its added hidden tests) in both directions, and that each test quotes its brief.

Combined plan 2026-12-22, item 6: each added test holds one rule the brief states in one sentence. A test written from
the brief can still be wrong two ways: too strict (a right product fails it) or too loose (it cannot fail). So each
family's `capability/` set is proven here:

1. **It quotes its brief.** Every test carries a line `Brief: "<the sentence it holds>"` - in its docstring (pytest)
   or in the `//` comment right above its `test(` (Playwright). The quote must be in `brief.md` word for word
   (whitespace and `**` emphasis aside; `...` joins parts that appear in that order).
2. **It passes on the reference.** The family's reference product - `bench.json`'s `capability.reference` (a path from
   the repository root), else `<bench>/reference`, else `.rig-check/<bench>/reference`, else the reference of the
   family named by `tests_from` - passes every capability test, run exactly as `score.py` runs the set.
3. **It fails on the rule broken.** `<bench>/capability-breaks.json` lists broken copies of that reference, each as
   exact text edits (the format of `mutants.json`) with the tests that must catch it (`caught_by`). Every test is
   named by at least one break, and each break fails every test it names.

A family whose tests come from another (`tests_from`, or `capability.from` for a sibling with hidden tests of its own
copied) must hold the source's capability files unchanged; it is
checked on its own reference where it has one (step 2), and its breaks are the source's.
A family with no reference product (a medium brief too large for one) names a review note in `bench.json`
(`capability.review_note`), which replaces steps 2 and 3; the check says so.

    python scripts/bench/check_added_tests.py <benchmark> [<benchmark> ...]
    python scripts/bench/check_added_tests.py --all
    python scripts/bench/check_added_tests.py --all --static      # steps 1 and the counts only: no product is run

Exits 0 only when every family checked holds. Runs where `score.py` runs: Python, and Node with a Playwright runner
for the browser families (`$BENCH_RUNNERS/node`).
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BENCHMARKS = ROOT / "benchmarks"
sys.path.insert(0, str(Path(__file__).resolve().parent))

import score  # noqa: E402

WORK = Path("/tmp/bench-work")
_TEST_CALL = re.compile(r"""^\s*test(?:\.\w+)?\(\s*(['"`])(.+?)\1""")
_ELLIPSIS = re.compile(r"\s*(?:\.\.\.|…)\s*")


def _spec(bench: Path) -> dict:
    return json.loads((bench / "bench.json").read_text())


def _entry(spec: dict) -> dict:
    return spec.get("capability") if isinstance(spec.get("capability"), dict) else {}


def _plain(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("**", "")).strip()


def _brief_quote(comment: str) -> str:
    """The text after `Brief:` up to a blank line, its outer double quotes taken off; "" when there is none."""
    found = re.search(r"Brief:\s*(.+?)(?:\n\s*\n|\Z)", comment, re.S)
    if not found:
        return ""
    quote = _plain(found.group(1))
    if len(quote) >= 2 and quote[0] == '"' and quote[-1] == '"':
        quote = quote[1:-1]
    return quote.strip()


def quoted_tests(folder: Path) -> dict[str, str]:
    """Test name -> the brief sentence it quotes ("" when it quotes none), for every test of a capability set."""
    found: dict[str, str] = {}
    for path in sorted(folder.glob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
                found[node.name] = _brief_quote(ast.get_docstring(node) or "")
    for path in sorted(folder.glob("*.spec.mjs")):
        comment: list[str] = []
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            call = _TEST_CALL.match(line)
            if call:
                found[call.group(2)] = _brief_quote("\n".join(comment))
                comment = []
            elif stripped.startswith("//"):
                comment.append(stripped[2:].strip())
            elif stripped:
                comment = []
    return found


def quote_in_brief(quote: str, brief: str) -> bool:
    """Whether every part of `quote` (parts joined by `...`) is in `brief`, in that order."""
    if not quote:
        return False
    text, at = _plain(brief), 0
    for part in (p for p in _ELLIPSIS.split(quote) if p):
        where = text.find(part, at)
        if where < 0:
            return False
        at = where + len(part)
    return True


def source_of(spec: dict) -> str:
    """The family whose capability set this one holds unchanged: `capability.from`, else `tests_from`; "" for its own."""
    return str(_entry(spec).get("from") or spec.get("tests_from") or "")


def reference_of(bench: Path, spec: dict | None = None) -> Path | None:
    spec = spec if spec is not None else _spec(bench)
    named = _entry(spec).get("reference")
    candidates = [ROOT / named] if named else []
    candidates += [bench / "reference", ROOT / ".rig-check" / bench.name / "reference"]
    if source_of(spec):
        source = BENCHMARKS / source_of(spec)
        candidates += [source / "reference", ROOT / ".rig-check" / source.name / "reference"]
    return next((c for c in candidates if c.is_dir() and any(c.iterdir())), None)


def breaks_of(bench: Path, spec: dict | None = None) -> list[dict]:
    spec = spec if spec is not None else _spec(bench)
    home = BENCHMARKS / source_of(spec) if source_of(spec) else bench
    path = home / "capability-breaks.json"
    return json.loads(path.read_text()) if path.is_file() else []


def build_break(reference: Path, broken: dict, dest: Path) -> Path:
    """`reference` copied to `dest` with the break's edits made; each edit's text must be there exactly once."""
    shutil.copytree(reference, dest, symlinks=True)
    for edit in broken["edits"]:
        target = dest / edit["file"]
        text = target.read_text(encoding="utf-8")
        count = text.count(edit["old"])
        if count != 1:
            raise ValueError(f"{broken['name']}: the text to change is in {edit['file']} {count} times, not once")
        target.write_text(text.replace(edit["old"], edit["new"]), encoding="utf-8")
    return dest


def run_set(bench: Path, product: Path) -> tuple[dict[str, tuple[str, str]], list[str]]:
    """Every capability test's (outcome, message) on `product`, run as `score.py` runs the set; and its notes."""
    WORK.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix=f"check-{bench.name}-", dir=WORK))
    try:
        shutil.copytree(product, work / "product", symlinks=True)
        notes: list[str] = []
        found = score._the_capability_set(bench, work, _spec(bench), notes) or []
        return {t["name"]: (t["outcome"], t["message"]) for t in found}, notes
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _named(outcomes: dict[str, tuple[str, str]], test: str) -> list[str]:
    """The reported names that are `test` (a Playwright report may prefix a title with its file or describe)."""
    return [name for name in outcomes if name == test or name.endswith(" " + test) or name.endswith(test)]


def static_problems(bench: Path) -> list[str]:
    """What is wrong with a family's capability set without running anything: counts, quotes, sibling copies."""
    spec, problems = _spec(bench), []
    folder = bench / "capability"
    quoted = quoted_tests(folder)
    brief = (bench / "brief.md").read_text(encoding="utf-8")
    entry = _entry(spec)
    if not entry:
        problems.append('bench.json has no "capability" entry ({"runner": ..., "tests": n})')
    elif int(entry.get("tests") or 0) != len(quoted):
        problems.append(f"bench.json says {entry.get('tests')} capability tests; the set has {len(quoted)}")
    if not 5 <= len(quoted) <= 10 and not entry.get("any_size"):
        problems.append(f"{len(quoted)} capability tests: a set holds 5 to 10")
    for name, quote in quoted.items():
        if not quote:
            problems.append(f"{name} quotes no brief sentence (a 'Brief: \"...\"' line)")
        elif not quote_in_brief(quote, brief):
            problems.append(f"{name} quotes words that are not in brief.md: {quote[:120]!r}")
    if source_of(spec):
        source = BENCHMARKS / source_of(spec) / "capability"
        # The files a person wrote, not what an interpreter left beside them (`__pycache__` differs by run and host).
        for path in sorted(p for p in source.rglob("*") if p.is_file() and "__pycache__" not in p.parts):
            mine = folder / path.relative_to(source)
            if not mine.is_file() or mine.read_bytes() != path.read_bytes():
                problems.append(f"{mine.relative_to(ROOT)} is not {path.relative_to(ROOT)} unchanged")
    else:
        named = {test for broken in breaks_of(bench, spec) for test in broken.get("caught_by", [])}
        if not entry.get("review_note"):
            for name in quoted:
                if name not in named:
                    problems.append(f"{name} is named by no break in capability-breaks.json")
        for test in sorted(named - set(quoted)):
            problems.append(f"capability-breaks.json names {test}, which is not in the set")
    return problems


def check(bench: Path, say=print) -> list[str]:
    """Every problem with one family's capability set, running its reference and breaks; [] when it holds."""
    spec = _spec(bench)
    problems = static_problems(bench)
    reference = reference_of(bench, spec)
    entry = _entry(spec)
    if reference is None:
        note = entry.get("review_note")
        if note and (bench / note).is_file():
            say(f"  {bench.name}: no reference product; the review note {note} replaces the both-direction check")
        else:
            problems.append("no reference product and no review note (capability.review_note)")
        return problems
    outcomes, notes = run_set(bench, reference)
    if not outcomes:
        problems.append(f"the set produced no report on the reference {reference.relative_to(ROOT)}: {' '.join(notes)[-600:]}")
        return problems
    lost = {name: message for name, (outcome, message) in outcomes.items() if outcome != "passed"}
    for name, message in lost.items():
        problems.append(f"the reference fails {name}: {message[:200]}")
    say(f"  {bench.name}: reference {reference.relative_to(ROOT)} passes {len(outcomes) - len(lost)}/{len(outcomes)}")
    own_breaks = not source_of(spec)
    for broken in breaks_of(bench, spec) if own_breaks else []:
        with tempfile.TemporaryDirectory() as scratch:
            try:
                product = build_break(reference, broken, Path(scratch) / broken["name"])
            except (ValueError, OSError) as error:
                problems.append(str(error))
                continue
            found, notes = run_set(bench, product)
        if not found:
            problems.append(f"break {broken['name']}: the set produced no report: {' '.join(notes)[-400:]}")
            continue
        failed = sorted(name for name, (outcome, _) in found.items() if outcome != "passed")
        for test in broken.get("caught_by", []):
            names = _named(found, test)
            if not names or all(found[n][0] == "passed" for n in names):
                problems.append(f"break {broken['name']} ({broken.get('bug', '')}) does not fail {test}")
        say(f"    break {broken['name']}: fails {len(failed)} ({', '.join(failed)})")
    return problems


def families() -> list[Path]:
    return sorted(p for p in BENCHMARKS.iterdir() if (p / "capability").is_dir() and (p / "bench.json").is_file())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("benchmarks", nargs="*")
    parser.add_argument("--all", action="store_true", help="every family with a capability set")
    parser.add_argument("--static", action="store_true", help="counts, quotes and sibling copies only")
    args = parser.parse_args(argv)
    chosen = families() if args.all else [BENCHMARKS / name for name in args.benchmarks]
    if not chosen:
        parser.error("name a benchmark or pass --all")
    failing = 0
    for bench in chosen:
        if not (bench / "capability").is_dir():
            print(f"{bench.name}: no capability set")
            failing += 1
            continue
        problems = static_problems(bench) if args.static else check(bench)
        print(f"{bench.name}: {'OK' if not problems else 'FAILS'}")
        for problem in problems:
            print(f"  - {problem}")
        failing += bool(problems)
    print(f"{len(chosen) - failing} of {len(chosen)} capability sets hold")
    return 1 if failing else 0


if __name__ == "__main__":
    sys.exit(main())
