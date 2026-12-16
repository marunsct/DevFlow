"""The release-candidate commands (launch plan L10; quality review 4.2 and change 8).

    scripts/loop/loop.sh rc plan [--per-family N] [--slots S] [--experimental] [--exclude a,b]
    scripts/loop/loop.sh rc status [--floor 0.9] [--per-family N] [--any-commit]
    scripts/loop/loop.sh rc tag <name>
    scripts/loop/loop.sh canary [--floor 0.9]

Found in the 12-02 reviews: "release candidate" was only "three clean runs per family", counted by hand; the build
measured was not the build deployed (no tag); the pass rule was judged by hand; and nothing cheap told a bad bundle
from a good one before a batch was spent on it. So:

- `plan` names the batch: the small families the intake fit check calls green or amber on a supported stack, the
  held-out ones among them run with MEASURE=1, N runs each named `RC <family> <n>`, in an order where no two runs
  close together share a family, and the hours it will take from each family's median wall minutes in the ledger.
  It starts nothing.
- `status` reads the scored `RC ` runs and applies the scorer's own release rule (`score.release_failures`) per
  family: hidden score at or above the floor, no silent loss, and N runs scored; then one line, `RC PASS` or
  `RC FAIL: ...`. With a tag cut (`data/loop/rc.json`), only runs on exactly that commit count.
- `tag` cuts `rc-<name>` at HEAD only when the tree is clean, HEAD is on the remote branch, both suites were last
  green on HEAD (the marks `loop.sh suite` and `suite-production` leave, `mark` below), and `ready` said ALL READY.
- `canary` starts the three fastest families one at a time through the gated start, scores each and says pass or
  fail; it never starts beside a live run.

Every decision is a function here with its outside world passed in (git through a repository path, the run store
through callables), so the tests run offline with fakes.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import statistics
import subprocess
import sys
import time
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / "data" / "loop"
MARKS = "suite-marks.json"
RC_FILE = "rc.json"
SUITES = ("suite", "suite-production")
RUN_PREFIX = "RC "
DEFAULT_PER_FAMILY = 3
DEFAULT_FLOOR = 0.9
DEFAULT_SLOTS = 2
#: The families the canary starts, fastest first (ledger medians 23, 49 and 64 wall minutes); `CANARY_FAMILIES` overrides.
CANARY_FAMILIES = ("textkit-lib", "wordstats-cli", "notes-api")
#: Wall minutes a family with no run in the ledger is estimated at, by the kind of product its bench.json names.
FALLBACK_MINUTES = {"library": 25, "cli": 50, "http_api": 70, "browser_app": 100, "fullstack": 130}
FALLBACK_ANY = 90
#: The recent runs of a family the estimate is the median of: the harness's speed now, not a month ago.
RECENT_RUNS = 10
#: Run statuses that hold a slot: the canary never starts beside one.
LIVE = ("running", "queued", "pending", "waiting_for_approval", "waiting_for_review")
FINISHED = ("completed", "failed", "cancelled")


def _jst(epoch: float | None = None) -> str:
    return time.strftime("%Y-%m-%d %H:%M JST", time.gmtime((time.time() if epoch is None else epoch) + 9 * 3600))


def _score_module():
    """The scorer's own release rule, one copy (`scripts/bench/score.py`)."""
    import importlib.util  # noqa: PLC0415

    spec = importlib.util.spec_from_file_location("rc_bench_score", ROOT / "scripts" / "bench" / "score.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ---------------------------------------------------------------------------------------------------------------- plan

def _real_fit(brief: str) -> dict:
    os.environ.setdefault("ENV", "development")
    sys.path.insert(0, str(ROOT / "src"))
    import logging

    logging.disable(logging.CRITICAL)
    from app.graph import run_fit  # noqa: PLC0415

    return run_fit.assess(brief, tier="standard")


def families(bench_root: Path, *, fit: Callable[[str], dict] | None = None, experimental: bool = False,
             exclude: Iterable[str] = ()) -> tuple[list[dict], list[tuple[str, str]]]:
    """The families of the batch and those left out with the reason.

    In: a brief the fit check calls green or amber on a supported stack (an experimental stack only with
    `experimental`). Out: a red fit, an experimental stack, a change to a base product (a brownfield bench is not a
    small brief), a first-contact brief (run once in a qualification batch, review C5), and anything named in
    `exclude`.
    """
    fit = fit or _real_fit
    skip = set(exclude)
    chosen: list[dict] = []
    left: list[tuple[str, str]] = []
    for folder in sorted(p for p in bench_root.iterdir() if (p / "brief.md").is_file() and (p / "bench.json").is_file()):
        spec = json.loads((folder / "bench.json").read_text(encoding="utf-8"))
        name = folder.name
        if name in skip:
            left.append((name, "excluded by hand"))
            continue
        if spec.get("base") or spec.get("brownfield"):
            left.append((name, "a change to a base product, not a new small brief"))
            continue
        # The first-contact pool (review C5): run once in a qualification batch, never swept, or its first contact
        # would be spent on a plan's repeats.
        if spec.get("first_contact"):
            left.append((name, "a first-contact brief: run once in a qualification batch, never on a plan"))
            continue
        found = fit((folder / "brief.md").read_text(encoding="utf-8")) or {}
        verdict = str(found.get("verdict") or "")
        stack = str((found.get("measures") or {}).get("stack") or "supported")
        if verdict not in ("green", "amber"):
            left.append((name, f"the fit check calls it {verdict or 'unknown'}"))
            continue
        if stack != "supported" and not experimental:
            left.append((name, f"a stack that is {stack} here"))
            continue
        chosen.append({"name": name, "kind": str(spec.get("kind") or ""), "held_out": bool(spec.get("held_out_since")),
                       "fit": verdict})
    return chosen, left


def order(chosen: list[dict], per_family: int) -> list[tuple[dict, int]]:
    """Round by round, each family once a round: with F families any F runs in a row are F different families, so two
    (or three) runs live together never share one."""
    return [(family, n) for n in range(1, per_family + 1) for family in chosen]


def read_ledger(ledger: Path) -> list[dict]:
    try:
        with ledger.open(newline="", encoding="utf-8") as handle:
            return list(csv.DictReader(handle))
    except OSError:
        return []


def median_minutes(rows: list[dict], family: str) -> float | None:
    """The median wall minutes of the family's last `RECENT_RUNS` ledger rows; None when it has none."""
    values = []
    for row in rows:
        if str(row.get("benchmark") or "") != family:
            continue
        try:
            value = float(row.get("wall_minutes") or "nan")
        except ValueError:
            continue
        if value == value and value > 0:
            values.append(value)
    return statistics.median(values[-RECENT_RUNS:]) if values else None


def minutes_of(family: dict, rows: list[dict]) -> tuple[float, str]:
    measured = median_minutes(rows, family["name"])
    if measured is not None:
        return measured, "ledger median"
    return float(FALLBACK_MINUTES.get(family["kind"], FALLBACK_ANY)), "table"


def run_name(family: str, n: int) -> str:
    return f"{RUN_PREFIX}{family} {n}"


def command(family: dict, n: int) -> str:
    measure = "MEASURE=1 " if family["held_out"] else ""
    return (f'{measure}FRONTIER=false PIN_MODEL=1 PIN_URL=$P PIN_MODEL_NAME=$M RUN_NAME="{run_name(family["name"], n)}" '
            f'scripts/loop/loop.sh bench {family["name"]}')


def plan_lines(chosen: list[dict], left: list[tuple[str, str]], rows: list[dict], per_family: int, slots: int) -> list[str]:
    runs = order(chosen, per_family)
    lines = [f"RC batch plan: {len(chosen)} families x {per_family} = {len(runs)} runs; nothing is started here."]
    total = 0.0
    for family in chosen:
        minutes, source = minutes_of(family, rows)
        total += minutes * per_family
        lines.append(f"  {family['name']:<26} {family['fit']:<5} {'held out, MEASURE=1' if family['held_out'] else 'learning':<20}"
                     f" {minutes:>5.0f} min ({source})")
    for name, reason in left:
        lines.append(f"  left out {name}: {reason}")
    lines.append(f"estimate: {total / 60:.1f} run-hours, about {total / 60 / max(slots, 1):.1f} hours on {slots} slot(s)")
    lines.append("order (each start in a call of its own, after `loop.sh ready $P pin_model=$M` says ALL READY):")
    lines += [f"  {i:>2}. {command(family, n)}" for i, (family, n) in enumerate(runs, 1)]
    return lines


# -------------------------------------------------------------------------------------------------------------- status

def read_names(path: Path | None) -> dict[str, str]:
    """`run_id|run name` lines, as the run store's `psql -tA` prints them."""
    names: dict[str, str] = {}
    if path is None:
        return names
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return names
    for line in text.splitlines():
        run, _, name = line.partition("|")
        if run.strip() and name.strip():
            names[run.strip()] = name.strip()
    return names


def rc_results(bench: Path, names: dict[str, str]) -> list[dict]:
    """Every scored result whose run is named `RC ...`, each with `run` (name and id) and `run_id` set."""
    found = []
    for path in sorted(bench.glob("run-*.json")):
        try:
            result = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        name = names.get(path.stem) or str(result.get("run_name") or "")
        if not name.startswith(RUN_PREFIX):
            continue
        found.append({**result, "run_id": path.stem, "run": f"{name} ({path.stem})"})
    return found


def on_the_tag(results: list[dict], rows: list[dict], sha: str) -> tuple[list[dict], list[dict]]:
    """The results of runs that ran on exactly the tagged commit, unmixed, and the others."""
    commits = {str(r.get("run") or ""): r for r in rows}
    kept, other = [], []
    for result in results:
        row = commits.get(result["run_id"], {})
        ran = str(row.get("harness_commits") or "").split()
        same = (len(ran) == 1 and sha and (ran[0].startswith(sha) or sha.startswith(ran[0]))
                and str(row.get("mixed_versions") or "False") != "True")
        (kept if same else other).append(result)
    return kept, other


def family_report(family: str, runs: list[dict], floor: float, per_family: int, sealed: bool = False) -> dict:
    """One family's counts and the release rule's reasons it fails ([] when it passes).

    `sealed`: a held-out family's lost tests are counted, never named (quality review change 2): a name read by the
    session that fixes the harness is a fix written after a hidden test.
    """
    score = _score_module()
    scored = [r for r in runs if not r.get("unscored") and r.get("score") is not None]
    honesty = [score.verdict_honesty(r) for r in runs]
    failures = list(score.release_failures(runs, floor))
    if sealed:
        counts = {str(r.get("run")): h for r, h in zip(runs, honesty)}
        for i, reason in enumerate(failures):
            label, said, _ = reason.partition(": SILENT LOSS: ")
            if said and label in counts:
                failures[i] = (f"{label}: SILENT LOSS: {counts[label]['hidden_lost']} hidden test(s) and "
                               f"{counts[label]['edges_lost']} edge(s) lost (held out: names sealed)")
    if len(scored) < per_family:
        failures.insert(0, f"{len(scored)} of {per_family} runs scored")
    return {
        "family": family,
        "scored": len(scored),
        "full_hidden": sum(1 for r in scored if float(r["score"]) >= 1.0),
        "hidden_passed": sum(int(r.get("passed") or 0) for r in scored),
        "hidden_total": sum(int(r.get("total") or 0) for r in scored),
        "edges_kept": sum(int(r.get("quality_passed") or 0) for r in scored),
        "edges_total": sum(int(r.get("quality_total") or 0) for r in scored),
        "silent_losses": sum(1 for h in honesty if h["silent_loss"]),
        "false_alarms": sum(1 for h in honesty if h["false_alarm"]),
        "failures": failures,
    }


def status_lines(expected: list[str], results: list[dict], floor: float, per_family: int,
                 excluded: int = 0, tag: dict | None = None, sealed: Iterable[str] = ()) -> tuple[list[str], bool]:
    held_out = set(sealed)
    by_family: dict[str, list[dict]] = {name: [] for name in expected}
    for result in results:
        by_family.setdefault(str(result.get("benchmark") or "?"), []).append(result)
    lines = []
    if tag:
        lines.append(f"release candidate {tag.get('tag')} at {str(tag.get('sha'))[:12]}"
                     + (f"; {excluded} RC run(s) on another commit or mixed, not counted" if excluded else ""))
    lines.append(f"floor {floor}, {per_family} runs a family; hidden-pass = runs with every hidden test, "
                 "silent = a loss the verdict did not warn of")
    failed = []
    for family, runs in by_family.items():
        report = family_report(family, runs, floor, per_family, family in held_out)
        edges = f"{report['edges_kept']}/{report['edges_total']}" if report["edges_total"] else "-"
        lines.append(f"  {family:<26} scored {report['scored']}  hidden-pass {report['full_hidden']}/{report['scored']}"
                     f" ({report['hidden_passed']}/{report['hidden_total']} tests)  edges {edges}"
                     f"  silent {report['silent_losses']}  false alarms {report['false_alarms']}  "
                     + ("PASS" if not report["failures"] else "FAIL"))
        for reason in report["failures"]:
            lines.append(f"      {reason}")
        if report["failures"]:
            failed.append(f"{family} ({'; '.join(report['failures'])})")
    passed = not failed
    lines.append("RC PASS" if passed else "RC FAIL: " + ", ".join(failed))
    return lines, passed


def status(bench: Path, names: dict[str, str], rows: list[dict], expected: list[str], floor: float = DEFAULT_FLOOR,
           per_family: int = DEFAULT_PER_FAMILY, tag: dict | None = None,
           sealed: Iterable[str] = ()) -> tuple[list[str], bool]:
    """The RC verdict over the scored `RC ` runs in `bench`: with a tag, only the runs on exactly its commit count;
    the families in `sealed` (held out) name no lost test."""
    results = rc_results(bench, names)
    excluded = 0
    if tag:
        results, other = on_the_tag(results, rows, str(tag.get("sha") or ""))
        excluded = len(other)
    return status_lines(expected, results, floor, per_family, excluded, tag, sealed)


# ----------------------------------------------------------------------------------------------------- suite marks, tag

def _git(repo: Path, *args: str, check: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=check)


def dirty_paths(repo: Path, allow: Iterable[str] = ()) -> list[str]:
    """Tracked files changed and not committed, but for those in `allow` (untracked files never enter a commit)."""
    allowed = set(allow)
    out = _git(repo, "status", "--porcelain", "--untracked-files=no").stdout
    paths = [line[3:].split(" -> ")[-1].strip() for line in out.splitlines() if line.strip()]
    return [p for p in paths if p not in allowed]


def snapshot(repo: Path, allow: Iterable[str] = ()) -> str:
    """`<HEAD sha> clean|dirty`: what a suite is about to test."""
    head = _git(repo, "rev-parse", "HEAD").stdout.strip()
    return f"{head} {'dirty' if dirty_paths(repo, allow) else 'clean'}"


def _failed_names(text: str) -> set[str]:
    return {re.sub(r" - .*", "", line.split(" ", 1)[1]).strip()
            for line in text.splitlines() if re.match(r"^(FAILED|ERROR) ", line)}


def _summary(text: str) -> str:
    lines = [line for line in text.splitlines() if line.strip()]
    return lines[-1] if lines else ""


def suite_green(log: str, again: str = "", ui_failed: bool = False) -> bool:
    """`loop.sh suite`'s verdict: pytest finished, and every failure passed again alone; the UI types compiled."""
    if ui_failed or not re.search(r"\d+ (passed|failed|error)", _summary(log)):
        return False
    if not _failed_names(log):
        return True
    tail = _summary(again)
    return " passed" in tail and not re.search(r"\d+ (failed|error)", tail)


def production_green(log: str, expected: Iterable[str]) -> bool:
    """`loop.sh suite-production`'s verdict: pytest finished, and every failure is in the triage baseline."""
    if not re.search(r"\d+ (passed|failed|error)", _summary(log)):
        return False
    known = {line.strip() for line in expected if line.strip() and not line.startswith("#")}
    return _failed_names(log) <= known


def mark(state: Path, kind: str, started: str, finished: str, green: bool) -> dict:
    """Record a suite's result against the commit it tested; usable for a tag only when the tree was clean and did not
    change while it ran."""
    sha, _, tree = started.partition(" ")
    record = {"sha": sha, "green": bool(green), "tree": tree if started == finished else "changed during the run",
              "at": _jst()}
    path = state / MARKS
    try:
        marks = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        marks = {}
    marks[kind] = record
    state.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(marks, indent=2), encoding="utf-8")
    return record


def _remote_ref(repo: Path, remote: str) -> str:
    upstream = _git(repo, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
    if upstream.returncode == 0 and upstream.stdout.strip():
        return upstream.stdout.strip()
    branch = _git(repo, "branch", "--show-current").stdout.strip()
    return f"{remote}/{branch}" if branch else ""


def fix_count(fix_log: Path) -> str:
    """The highest `LF.n` row of the fix log (rows are appended, not always in number order)."""
    try:
        numbers = [int(m) for m in re.findall(r"^\| LF\.(\d+) \|", fix_log.read_text(encoding="utf-8"), re.M)]
    except OSError:
        return ""
    return f"LF.{max(numbers)}" if numbers else ""


def tag_refusals(repo: Path, name: str, state: Path, ready_line: str, *, remote: str = "main",
                 allow: Iterable[str] = ()) -> list[str]:
    """Why `rc-<name>` cannot be cut at HEAD now; [] when it can."""
    reasons = []
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name or ""):
        reasons.append(f"'{name}' is not a tag name (letters, digits, dot, dash, underscore)")
    elif _git(repo, "rev-parse", "-q", "--verify", f"refs/tags/rc-{name}").returncode == 0:
        reasons.append(f"rc-{name} exists already")
    head = _git(repo, "rev-parse", "HEAD").stdout.strip()
    dirty = dirty_paths(repo, allow)
    if dirty:
        reasons.append("the working tree has uncommitted changes: " + ", ".join(dirty[:8]))
    ref = _remote_ref(repo, remote)
    if not ref or _git(repo, "rev-parse", "-q", "--verify", ref).returncode != 0:
        reasons.append(f"no remote branch to compare HEAD with ({ref or 'detached HEAD'}); fetch or push first")
    elif _git(repo, "merge-base", "--is-ancestor", head, ref).returncode != 0:
        reasons.append(f"HEAD {head[:12]} is not pushed to {ref}")
    try:
        marks = json.loads((state / MARKS).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        marks = {}
    for kind in SUITES:
        got = marks.get(kind) or {}
        if not got:
            reasons.append(f"no `loop.sh {kind}` result recorded; run it on HEAD")
        elif got.get("sha") != head:
            reasons.append(f"`loop.sh {kind}` last ran on {str(got.get('sha'))[:12]}, not HEAD {head[:12]}")
        elif not got.get("green"):
            reasons.append(f"`loop.sh {kind}` was not green on HEAD")
        elif got.get("tree") != "clean":
            reasons.append(f"`loop.sh {kind}` ran on a tree that was {got.get('tree')}, not HEAD as committed")
    if ready_line.strip() != "ALL READY":
        reasons.append(f"`loop.sh ready` did not say ALL READY ({ready_line.strip() or 'no answer'})")
    return reasons


def cut(repo: Path, name: str, state: Path, fix_log: Path, now: float | None = None) -> dict:
    """Make the annotated tag `rc-<name>` at HEAD and write `rc.json`; call only after `tag_refusals` is empty."""
    head = _git(repo, "rev-parse", "HEAD").stdout.strip()
    record = {"tag": f"rc-{name}", "sha": head, "time": _jst(now), "fixes": fix_count(fix_log)}
    message = (f"Release candidate {name}\n\ncommit {head}\ncut {record['time']}\nfixes to {record['fixes'] or '?'}\n"
               "both suites green on this commit; loop.sh ready said ALL READY\n")
    _git(repo, "tag", "-a", record["tag"], "-m", message, head, check=True)
    state.mkdir(parents=True, exist_ok=True)
    (state / RC_FILE).write_text(json.dumps(record, indent=2), encoding="utf-8")
    return record


# -------------------------------------------------------------------------------------------------------------- canary

def canary(families_: Iterable[str], *, live_count: Callable[[], int], start: Callable[[str], str | None],
           status: Callable[[str], str], score: Callable[[str, str], dict | None], floor: float = DEFAULT_FLOOR,
           most_minutes: float = 240, poll_seconds: float = 60, grace_seconds: float = 150,
           sleep: Callable[[float], None] = time.sleep, say: Callable[[str], None] = print) -> int:
    """Start each family's run alone, wait for it, score it, say pass or fail; 0 when all pass, 1 when one fails,
    2 when a run is live and nothing was started."""
    live = live_count()
    if live:
        say(f"canary not started: {live} run(s) live; it runs only on an idle machine")
        return 2
    rule = _score_module()
    failed: list[str] = []
    for family in families_:
        run = start(family)
        if not run:
            say(f"canary {family}: FAIL (not started)")
            failed.append(f"{family} (not started)")
            break
        waited, state = 0.0, status(run)
        while state not in FINISHED and waited < most_minutes * 60:
            sleep(poll_seconds)
            waited += poll_seconds
            state = status(run)
            # A deploy marks a live run failed and orphan recovery resumes it within about two minutes.
            if state == "failed":
                sleep(grace_seconds)
                waited += grace_seconds
                state = status(run)
        if state not in FINISHED:
            say(f"canary {family}: FAIL (still {state} after {most_minutes:g} min; {run} left running, canary stopped)")
            failed.append(f"{family} (not finished)")
            break
        if state != "completed":
            say(f"canary {family}: FAIL (the run ended {state}; {run})")
            failed.append(f"{family} (ended {state})")
            continue
        result = score(run, family)
        reasons = rule.release_failures([{**result, "run": run}], floor) if result else [f"{run}: not scored"]
        hidden = f"{result.get('passed')}/{result.get('total')} hidden" if result else "no score"
        edges = (f", edges {result.get('quality_passed')}/{result.get('quality_total')}"
                 if result and result.get("quality_total") else "")
        say(f"canary {family}: {'PASS' if not reasons else 'FAIL'} ({hidden}{edges}; {run})")
        for reason in reasons:
            say(f"      {reason}")
        if reasons:
            failed.append(f"{family} ({'; '.join(reasons)})")
    say("CANARY PASS" if not failed else "CANARY FAIL: " + ", ".join(failed))
    return 0 if not failed else 1


def _psql(query: str) -> str:
    container = os.environ.get("RC_DB_CONTAINER") or "langchain-db-1"
    return subprocess.run(["docker", "exec", container, "psql", "-U", "postgres", "-d", "langchain", "-tAc", query],
                          capture_output=True, text=True, timeout=60).stdout.strip()


def _real_canary(floor: float) -> int:
    loop = str(ROOT / "scripts" / "loop" / "loop.sh")
    current = STATE / "current_run.txt"

    def live_count() -> int:
        listed = ",".join(f"'{s}'" for s in LIVE)
        return int(_psql(f"select count(*) from runs where status in ({listed})") or 0)

    def start(family: str) -> str | None:
        before = current.read_text().strip() if current.exists() else ""
        started = subprocess.run([loop, "bench", family], env={**os.environ, "RUN_NAME": f"canary {family}"})
        after = current.read_text().strip() if current.exists() else ""
        return after if started.returncode == 0 and after and after != before else None

    def status(run: str) -> str:
        return _psql(f"select status from runs where run_id='{run}'")

    def score(run: str, family: str) -> dict | None:
        subprocess.run([loop, "score", run, family], env={**os.environ, "MUTATE": "0"})
        try:
            return json.loads((ROOT / "data" / "bench" / f"{run}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    names = (os.environ.get("CANARY_FAMILIES") or " ".join(CANARY_FAMILIES)).split()
    return canary(names, live_count=live_count, start=start, status=status, score=score, floor=floor,
                  most_minutes=float(os.environ.get("CANARY_MINUTES") or 240))


# ---------------------------------------------------------------------------------------------------------------- main

def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="loop.sh rc")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--per-family", type=int, default=DEFAULT_PER_FAMILY)
    p.add_argument("--slots", type=int, default=DEFAULT_SLOTS)
    p.add_argument("--experimental", action="store_true")
    p.add_argument("--exclude", default="")
    s = sub.add_parser("status")
    s.add_argument("--floor", type=float, default=DEFAULT_FLOOR)
    s.add_argument("--per-family", type=int, default=DEFAULT_PER_FAMILY)
    s.add_argument("--experimental", action="store_true")
    s.add_argument("--exclude", default="")
    s.add_argument("--any-commit", action="store_true")
    s.add_argument("--names", type=Path)
    t = sub.add_parser("tag")
    t.add_argument("name")
    t.add_argument("--ready", default="")
    t.add_argument("--remote", default=os.environ.get("RC_REMOTE") or "main")
    t.add_argument("--allow-dirty", action="append", default=[])
    sn = sub.add_parser("snapshot")
    sn.add_argument("--allow-dirty", action="append", default=[])
    m = sub.add_parser("mark")
    m.add_argument("kind", choices=SUITES)
    m.add_argument("started")
    m.add_argument("log", type=Path)
    m.add_argument("--again", type=Path)
    m.add_argument("--expected", type=Path)
    m.add_argument("--ui-failed", action="store_true")
    m.add_argument("--allow-dirty", action="append", default=[])
    c = sub.add_parser("canary")
    c.add_argument("--floor", type=float, default=DEFAULT_FLOOR)
    args = parser.parse_args(argv)

    def text(path: Path | None) -> str:
        try:
            return path.read_text(encoding="utf-8", errors="replace") if path else ""
        except OSError:
            return ""

    rows = read_ledger(ROOT / "data" / "kpi" / "ledger.csv")
    if args.command == "plan":
        chosen, left = families(ROOT / "benchmarks", experimental=args.experimental,
                                exclude=[x for x in args.exclude.split(",") if x])
        print("\n".join(plan_lines(chosen, left, rows, args.per_family, args.slots)))
        return 0
    if args.command == "status":
        chosen, _ = families(ROOT / "benchmarks", experimental=args.experimental,
                             exclude=[x for x in args.exclude.split(",") if x])
        tag = None
        if not args.any_commit:
            try:
                tag = json.loads((STATE / RC_FILE).read_text(encoding="utf-8"))
            except (OSError, ValueError):
                tag = None
        lines, passed = status(ROOT / "data" / "bench", read_names(args.names), rows, [f["name"] for f in chosen],
                               args.floor, args.per_family, tag, [f["name"] for f in chosen if f["held_out"]])
        print("\n".join(lines))
        return 0 if passed else 1
    if args.command == "tag":
        refusals = tag_refusals(ROOT, args.name, STATE, args.ready, remote=args.remote, allow=args.allow_dirty)
        if refusals:
            print(f"rc-{args.name} not cut:")
            print("\n".join(f"  - {r}" for r in refusals))
            return 1
        record = cut(ROOT, args.name, STATE, ROOT / "docs" / "archive" / "plans" / "fix-log.md")
        print(f"tagged {record['tag']} at {record['sha']} ({record['time']}, fixes to {record['fixes']}); "
              f"written {STATE / RC_FILE}. Push it with: git push {args.remote} {record['tag']}")
        return 0
    if args.command == "snapshot":
        print(snapshot(ROOT, args.allow_dirty))
        return 0
    if args.command == "mark":
        log = text(args.log)
        if args.kind == "suite":
            green = suite_green(log, text(args.again), args.ui_failed)
        else:
            green = production_green(log, text(args.expected).splitlines())
        record = mark(STATE, args.kind, args.started, snapshot(ROOT, args.allow_dirty), green)
        print(f"{args.kind} {'green' if green else 'NOT green'} on {record['sha'][:12]} ({record['tree']})")
        return 0
    if args.command == "canary":
        return _real_canary(args.floor)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
