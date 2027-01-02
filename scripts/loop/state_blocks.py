"""STATE.md's live and last-runs block and its "Live now" table, written from the run database, `data/bench`, the
ledger, `data/loop`, the switch register and the running worker (harness review HR2.O.2; Fable deep review 2026-12-10,
B9).

    scripts/loop/loop.sh state      (rewrites the blocks between the markers in docs/STATE.md)

Hand-kept, the block went stale: its As-of line read 10-29 on 11-08, and its last runs were ten days old. The table
went stale the same way: on 12-10 it named a model, a deployed commit and a release candidate days old. The blocks
between `<!-- state:generated -->` and `<!-- /state:generated -->`, and between `<!-- live:generated -->` and
`<!-- /live:generated -->`, are replaced whole; everything else in STATE.md stays as written. Each line is held under
the file's own line limit. No model, no secrets: run ids, families, scores, commits, counts and the model's name only.
"""
from __future__ import annotations

import csv
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
START, END = "<!-- state:generated -->", "<!-- /state:generated -->"
LIVE_START, LIVE_END = "<!-- live:generated -->", "<!-- /live:generated -->"
#: The longest line a block writes: STATE.md holds no line over 1,000 characters
#: (`tests/test_the_state_file_is_the_one_mandatory_read.py`).
MOST_CHARACTERS_A_LINE = 900
LIVE_STATUSES = ("running", "queued", "pending", "paused", "waiting_for_approval", "waiting_for_review")


def _jst(epoch: float) -> str:
    return time.strftime("%m-%d %H:%M JST", time.gmtime(epoch + 9 * 3600))


def recent_scores(bench: Path, ledger: Path, count: int = 3) -> list[dict]:
    """The last `count` scored runs, newest first, with their ledger's active, paced and waited minutes and mixed
    flag."""
    rows: dict[str, dict] = {}
    try:
        with ledger.open(encoding="utf-8") as handle:
            rows = {r["run"]: r for r in csv.DictReader(handle)}
    except (OSError, KeyError):
        pass
    out = []
    for path in sorted(bench.glob("run-*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:count]:
        try:
            result = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        row = rows.get(path.stem, {})
        out.append({
            "run": path.stem, "family": result.get("benchmark") or "?", "passed": result.get("passed"),
            "total": result.get("total"), "false_acceptance": bool(result.get("false_acceptance")),
            "status": (result.get("harness") or {}).get("status", ""), "scored": _jst(path.stat().st_mtime),
            "active": row.get("active_minutes", ""), "mixed": row.get("mixed_versions", "") == "True",
            # The paced clock's minutes (LF.2436): its own work and its waits on the model, apart.
            "paced": row.get("paced_minutes", ""), "waited": row.get("waited_minutes", ""),
            "handoff": result.get("handoff_score"),
            "part": "part {number} of {of}".format(**result["part"]) if result.get("part") else "",
        })
    return out


def _number(value) -> bool:
    try:
        float(value)
    except (TypeError, ValueError):
        return False
    return True


def render(now: float, head: str, deployed: str, live: list[tuple[str, str, str]], recent: list[dict]) -> list[str]:
    lines = [START,
             f"**As of:** {_jst(now)} (written by `loop.sh state`). Harness {head[:8] or '?'} committed; "
             f"{deployed[:8] or '?'} deployed" + ("" if head[:8] == deployed[:8] else " (not the same)") + "."]
    if live:
        lines.append("**Live, and stopped in the last day:** " + "; ".join(f"{run[:12]} {status} at {stage or '?'}" for run, status, stage in live))
    else:
        lines.append("**Live, and stopped in the last day:** none.")
    lines.append("**Last scored:** " + ("; ".join(
        f"{r['run'][:12]} {r['family']} {r['passed']}/{r['total']} ({r['status'] or '?'}"
        + (f", {r['part']} of its brief" if r.get("part") else "")
        + (", FALSE ACCEPTANCE" if r["false_acceptance"] else "") + (", mixed" if r["mixed"] else "")
        + (f", {float(r['active']):.0f} active min" if r["active"] not in ("", None) else "")
        + (f" ({float(r['paced']):.0f} paced, {float(r['waited']):.0f} waited on the model)"
           if _number(r.get("paced")) and _number(r.get("waited")) else "")
        + (f", handoff {r['handoff']}" if r.get("handoff") is not None else "") + f"; scored {r['scored']})"
        for r in recent) or "none") + ".")
    lines.append(END)
    return lines


def _clipped(line: str) -> str:
    return line if len(line) <= MOST_CHARACTERS_A_LINE else line[:MOST_CHARACTERS_A_LINE - 3] + "..."


def live_table(facts: dict) -> list[str]:
    """The "Live now" table from what the records say: the release candidate, the model, the harness, the runs, the
    switches, the operations limit and the suites. A fact not found is said to be unknown, never guessed."""
    rc = facts.get("rc") or {}
    phase = (f"Release candidate `{rc.get('tag')}` at {str(rc.get('sha') or '?')[:8]}, cut {rc.get('time') or '?'}"
             + (f" (fixes to {rc['fixes']})" if rc.get("fixes") else "") + "."
             if rc.get("tag") else "No release candidate cut (`data/loop/rc.json`).")
    model, endpoint, served = facts.get("model") or "", facts.get("endpoint") or "", facts.get("served") or ""
    models = (f"Last scored run on `{model or '?'}` at `{endpoint or '?'}`"
              + (f"; the server named itself `{served}`" if served and served != model else "") + "."
              if model or endpoint else "Unknown: no scored run names its model.")
    head, deployed = str(facts.get("head") or ""), str(facts.get("deployed") or "")
    harness = (f"{head[:8] or '?'} committed; {deployed[:8] or '?'} deployed"
               + ("" if head[:8] == deployed[:8] else " (not the same)")
               + (f"; the fix log's latest row {facts['latest_fix']}" if facts.get("latest_fix") else "") + ".")
    live = facts.get("live") or []
    runs = (f"{len(live)} live: " + "; ".join(f"{run[:12]} {status} at {stage or '?'}" for run, status, stage in live) + "."
            if live else "None live.")
    switches = facts.get("switches") or {}
    due = switches.get("past_review") or []
    switch_line = (f"{switches.get('built_in', '?')} fixes built in (always on); {switches.get('optional', '?')} "
                   f"optional switches in {switches.get('groups', '?')} groups, {switches.get('on', '?')} on by "
                   "default (`docs/measuring.md`, `loop.sh measuring`); "
                   + (f"{len(due)} past their review day: " + ", ".join(f"`{name}`" for name in due)
                      if due else "none past its review day") + "."
                   if switches else "Unknown: the switch register could not be read.")
    most = facts.get("most_runs")
    operations = (f"At most {most} runs at once (the worker's `MAX_CONCURRENT_RUNS`)." if most
                  else "Unknown: the worker's run limit could not be read.")
    marks = facts.get("suites") or {}
    suites = "; ".join(
        f"`{name}` {'green' if mark.get('green') else 'RED'} on {str(mark.get('sha') or '?')[:8]} "
        f"({mark.get('tree') or '?'} tree, {mark.get('at') or '?'})" for name, mark in sorted(marks.items())
    ) + "." if marks else "No suite marks (`data/loop/suite-marks.json`)."
    rows = [("Phase", phase), ("Models", models), ("Harness", harness), ("Runs", runs), ("Switches", switch_line),
            ("Operations", operations), ("Suites", suites)]
    return [LIVE_START, "| | |", "|---|---|",
            *(_clipped(f"| {name} | {text.replace('|', '/')} |") for name, text in rows), LIVE_END]


def rewrite(state: Path, block: list[str]) -> bool:
    """Replace the block between its own markers (or the first `**As of:**` line, the first time, for the state block);
    True when written."""
    start, end = block[0], block[-1]
    text = state.read_text(encoding="utf-8").splitlines()
    if start in text and end in text:
        a, b = text.index(start), text.index(end)
        text = text[:a] + [_clipped(line) for line in block] + text[b + 1:]
    else:
        at = next((i for i, line in enumerate(text) if line.startswith("**As of:**")), None) if start == START else None
        if at is None:
            return False
        text = text[:at] + [_clipped(line) for line in block] + text[at + 1:]
    state.write_text("\n".join(text) + "\n", encoding="utf-8")
    return True


def _live_runs() -> list[tuple[str, str, str]]:
    # Live now, and stopped (paused or failed) in the last day: an old paused run is history, not state.
    since = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() - 86400))
    query = ("select run_id, status, coalesce(current_stage,'') from runs where status in ("
             + ",".join(f"'{s}'" for s in LIVE_STATUSES if s != "paused") + ") "
             f"or (status in ('paused','failed') and updated_at > '{since}') order by updated_at desc limit 6")
    try:
        out = subprocess.run(["docker", "exec", "langchain-db-1", "psql", "-U", "postgres", "-d", "langchain", "-tAF|", "-c", query],
                             capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    return [tuple((line.split("|") + ["", "", ""])[:3]) for line in out.splitlines() if line.strip()]


def _worker_env() -> dict[str, str]:
    # The running worker container's, not the newest image's: a deploy that did not land left a new image beside the
    # old container, and STATE named the new commit as deployed.
    try:
        env = subprocess.run(["docker", "inspect", "langchain-worker-1", "--format",
                              "{{range .Config.Env}}{{println .}}{{end}}"], capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return {}
    return dict(line.split("=", 1) for line in env.splitlines() if "=" in line)


def _deployed() -> str:
    return _worker_env().get("HARNESS_COMMIT", "")


def _json(path: Path) -> dict:
    try:
        found = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def _latest_fix(fix_log: Path) -> str:
    try:
        numbers = [int(n) for n in re.findall(r"^\| LF\.(\d+) \|", fix_log.read_text(encoding="utf-8"), re.M)]
    except OSError:
        return ""
    return f"LF.{max(numbers)}" if numbers else ""


def _last_model(bench: Path, ledger: Path) -> tuple[str, str, str]:
    """The newest scored run's model and endpoint, and the model the server named in the ledger's newest row."""
    newest = max(bench.glob("run-*.json"), key=lambda p: p.stat().st_mtime, default=None)
    found = _json(newest) if newest else {}
    served = ""
    try:
        with ledger.open(encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                served = row.get("served_model") or served
    except OSError:
        pass
    return str(found.get("model") or ""), str(found.get("endpoint") or ""), served


def _switches() -> dict:
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import switch_register

        found = switch_register._the_switches()
        from app import switches as s
    except Exception:  # noqa: BLE001 - a register that cannot be read is said to be unknown
        return {}
    today = time.strftime("%Y-%m-%d", time.gmtime(time.time() + 9 * 3600))
    return {"built_in": len(s.BUILT_IN), "optional": len(s.EXPERIMENTS), "groups": len(s.GROUPS),
            "on": sum(1 for name in s.EXPERIMENTS if found.get(name, ("", False))[1]),
            "past_review": [name for name, _day in s.past_its_review(today)]}


def facts_now() -> dict:
    """What the live table is written from, read now."""
    head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    env = _worker_env()
    model, endpoint, served = _last_model(ROOT / "data" / "bench", ROOT / "data" / "kpi" / "ledger.csv")
    return {"rc": _json(ROOT / "data" / "loop" / "rc.json"), "head": head, "deployed": env.get("HARNESS_COMMIT", ""),
            "latest_fix": _latest_fix(ROOT / "docs" / "archive" / "plans" / "fix-log.md"), "model": model,
            "endpoint": endpoint, "served": served, "live": _live_runs(), "switches": _switches(),
            "most_runs": env.get("MAX_CONCURRENT_RUNS", ""), "suites": _json(ROOT / "data" / "loop" / "suite-marks.json")}


def main(argv: list[str]) -> int:
    facts = facts_now()
    block = render(time.time(), facts["head"], facts["deployed"], facts["live"],
                   recent_scores(ROOT / "data" / "bench", ROOT / "data" / "kpi" / "ledger.csv"))
    state = ROOT / "docs" / "STATE.md"
    if not rewrite(state, block):
        print("STATE.md has neither the markers nor an As-of line; nothing written", file=sys.stderr)
        return 1
    table = live_table(facts)
    if not rewrite(state, table):
        print("STATE.md has no live-table markers; the Live now table was not written", file=sys.stderr)
        return 1
    print("\n".join([*block[1:-1], *table[3:-1]]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
