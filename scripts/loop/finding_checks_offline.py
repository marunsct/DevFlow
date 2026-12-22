"""Offline: of the gating review findings of stored runs, the share that could carry a failing check (plan item 3, LF.2348).

Run inside the worker, where the transcripts, workspaces and bench records are:

    docker compose exec -T worker python - [--runs 50] [--briefs DIR] [--json OUT] < scripts/loop/finding_checks_offline.py

or on the host with `--transcripts`, `--bench` and `--briefs` pointing at copies. Read-only; runs nothing.

Before `FINDINGS_CLOSE_ON_A_FAILING_CHECK` enters the frozen week, this says how much of the review's output it would
touch. Every blocking or major finding the code and milestone reviewers answered (their answer tool's arguments in the
run's transcript) is read and sorted by what a check could be built from, with no model and no product run:

- `test`: it names a criterion or test case (AC-n, CR-n, TC-...) - a test command could show it;
- `request`: it names a route (`GET /path`) - an HTTP request could show it;
- `command`: it names a command in backticks (a program and its arguments) - running it could show it;
- `brief`: a quoted or backticked span of four or more words in it is the brief's own words;
- `order`: it says a work order was not performed - the work-order proof answers it, not a check;
- `none`: none of these - it would become a note with the switch on.

"Could carry a check" is any of test, request or command; "could carry a check on the brief's words" also quotes the
brief. These are upper bounds: whether such a check FAILS on the product can only be measured live, which the switch
records per run (`loop.sh defects`: "findings judged by their checks"). Code-review findings that became defects (the
defect ledger's "raised" events with source "code review") are counted too: those a test or check already showed.

The brief: `--briefs DIR/<family>/brief.md` when given, else the copy the workspace's acceptance state keeps, else none
(the `brief` share is then over the runs with a brief only).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

TRANSCRIPTS = Path("/app/data/transcripts")
BENCH = Path("/app/data/bench")
GATING = {"blocking", "major"}
REVIEW_STAGES = ("milestone_review", "code_review")

_A_MEASURE = re.compile(r"\b(?:AC|CR)-\d+\b|\bTC-[\w-]+")
_A_REQUEST = re.compile(r"\b(?:GET|POST|PUT|PATCH|DELETE)\s+/\S*")
_A_COMMAND = re.compile(r"`([a-z][\w.-]*(?:\s+[^`\s]+)+)`")
_QUOTED = re.compile(r"\"([^\"]{12,400})\"|“([^”]{12,400})”|`([^`]{12,400})`")
_NOT_PERFORMED = re.compile(r"work order\b[^.]{0,80}\b(?:not|never)\s+(?:performed|carried out|implemented|done|made)",
                            re.I)


def _plain(text: object) -> str:
    return " ".join(re.sub(r"[^0-9a-z]+", " ", str(text or "").lower()).split())


def quotes_the_brief(text: str, brief: str) -> bool:
    """Whether a quoted or backticked span of four or more words in `text` is in `brief`. Pure."""
    plain_brief = _plain(brief)
    if not plain_brief:
        return False
    for match in _QUOTED.finditer(text or ""):
        span = _plain(next(group for group in match.groups() if group))
        if len(span.split()) >= 4 and span in plain_brief:
            return True
    return False


def kinds_of(text: str, brief: str) -> set[str]:
    """What a check could be built from for one finding's text. Pure."""
    kinds = set()
    if _A_MEASURE.search(text):
        kinds.add("test")
    if _A_REQUEST.search(text):
        kinds.add("request")
    if _A_COMMAND.search(text):
        kinds.add("command")
    if quotes_the_brief(text, brief):
        kinds.add("brief")
    if _NOT_PERFORMED.search(text):
        kinds.add("order")
    return kinds or {"none"}


def gating_findings(records: list[dict]) -> list[tuple[str, str]]:
    """(review, text) of each distinct blocking or major finding the reviewers answered in a run's records. Pure."""
    found: dict[tuple[str, str], None] = {}
    for record in records:
        stage = str(record.get("stage") or "")
        review = next((name for name in REVIEW_STAGES if stage.startswith(name)), "")
        if record.get("kind") != "model_response" or not review:
            continue
        for call in record.get("tool_calls") or []:
            args = call.get("args") if isinstance(call, dict) else None
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except ValueError:
                    continue
            for finding in (args.get("findings") or []) if isinstance(args, dict) else []:
                if not isinstance(finding, dict) or str(finding.get("severity") or "").lower() not in GATING:
                    continue
                text = " ".join(str(finding.get(key) or "") for key in (
                    "description", "problem", "required_remediation", "fix", "evidence", "file"))
                found.setdefault((review, " ".join(text.split())), None)
    return list(found)


def code_review_defects(records: list[dict]) -> int:
    """How many defects the code review raised in a run (a test or check showed them). Pure."""
    return sum(1 for r in records if r.get("kind") == "defect" and r.get("event") == "raised"
               and str(r.get("source") or "") == "code review")


def summary(runs: list[tuple[str, list[dict], str]]) -> dict:
    """The counts over `runs` - (run id, transcript records, brief) - as one record. Pure."""
    kinds: Counter = Counter()
    by_review: Counter = Counter()
    total = checkable = on_the_brief = with_brief = shown = 0
    for _, records, brief in runs:
        shown += code_review_defects(records)
        for review, text in gating_findings(records):
            found = kinds_of(text, brief)
            total += 1
            by_review[review] += 1
            kinds.update(found)
            runnable = bool(found & {"test", "request", "command"})
            checkable += runnable
            if brief:
                with_brief += 1
                on_the_brief += runnable and "brief" in found
    share = (lambda n, d: round(n / d, 3) if d else None)
    return {"runs": len(runs), "gating findings": total, "by review": dict(by_review), "kinds": dict(kinds),
            "could carry a check": share(checkable, total),
            "could carry a check on the brief's words": share(on_the_brief, with_brief),
            "findings with a brief to read": with_brief,
            "work orders said not performed": kinds.get("order", 0),
            "code review defects a test or check showed": shown}


def _records(path: Path) -> list[dict]:
    rows = []
    for line in path.open(errors="replace"):
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    return rows


def _brief(row: dict, briefs: Path | None) -> str:
    family = str(row.get("benchmark") or "")
    if briefs and family and (briefs / family / "brief.md").is_file():
        return (briefs / family / "brief.md").read_text(errors="replace")
    product = Path(str(row.get("product") or ""))
    for folder in [product, *product.parents]:
        state = folder / ".harness" / "acceptance.json"
        if state.is_file():
            try:
                return str(json.loads(state.read_text(errors="replace")).get("interface_contract_kept_empty_brief")
                           or "")
            except ValueError:
                return ""
    return ""


def main(argv: list[str]) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=50, help="the most recent scored runs read")
    parser.add_argument("--transcripts", type=Path, default=TRANSCRIPTS)
    parser.add_argument("--bench", type=Path, default=BENCH)
    parser.add_argument("--briefs", type=Path, default=None, help="a folder of <family>/brief.md")
    parser.add_argument("--json", type=Path, default=None, help="also write the summary here")
    args = parser.parse_args(argv)
    rows = sorted(args.bench.glob("run-*.json"), key=lambda p: p.stat().st_mtime)[-args.runs:]
    runs = []
    for path in rows:
        transcript = args.transcripts / f"{path.stem}.jsonl"
        if not transcript.is_file():
            continue
        try:
            row = json.loads(path.read_text(errors="replace"))
        except ValueError:
            row = {}
        runs.append((path.stem, _records(transcript), _brief(row, args.briefs)))
    result = summary(runs)
    for run, records, brief in runs:
        found = gating_findings(records)
        none = sum(1 for _, text in found if kinds_of(text, brief) == {"none"})
        print(f"  {run}: {len(found)} gating finding(s), {none} with nothing a check could be built from")
    print(json.dumps(result, indent=2))
    if args.json:
        args.json.write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    main(sys.argv[1:])
