"""Offline replay of the brief's own examples (combined plan 2026-12-22, item 5, arm B) on stored runs.

For each run id given, from the host:

1. reads its score record (`data/bench/<run>.json`): the family, the product's folder in the worker, the hidden tests
   it lost;
2. writes the family's examples from `benchmarks/<family>/brief.md` alone, and has a second, blind reading confirm each
   result (`brief_examples.confirmed`), with the local model endpoint the operator
   uses (one request at a time; kept per family in the output folder, so a family's runs share one set unless
   `--per-run`);
3. copies the run's workspace inside the worker to a folder of its own under `/tmp` (the stored workspace is only read),
   copies this checkout's `src/` beside it, and runs the examples there through the harness's own runner
   (`app.acceptance.brief_examples.run`), then removes the copy;
4. reports per run: the examples, those that disagree, and whether the run lost a hidden test - a loser with a
   disagreement is "caught", a clean run with one is a "false alarm" - with the words a disagreement shares with each
   lost test, for a reader to judge the match.

    python3 scripts/bench/brief_examples_replay.py <run id> [<run id> ...] [--out DIR] [--per-run]

The gate the plan sets for the arm: caught 8 or more of the 22 real losers with at most 3 false alarms on 50 clean runs.
Inside the worker the same script runs as `--inside <workspace> <examples.json> <brief.md>` and prints the outcomes.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
WORKER_DIR = "/tmp/brief-examples-replay"
WORKER_PYTHON = "/opt/venv/bin/python3"
#: Per-call settings that make a reply an answer with no reasoning first, as the harness sends them
#: (`app.agents.thinking.answering_without_reasoning`): the chat-template flag and the chat-completions field.
NO_REASONING = {"chat_template_kwargs": {"enable_thinking": False}, "reasoning_effort": "none"}
#: Words too common to say a disagreement and a lost test are about the same thing.
_COMMON = frozenset("""a an and the of to in on for with by is are be it its as at or not no from that this test tests
returns return gives give given when then than into each every one two three test_ after before""".split())


# --- inside the worker -----------------------------------------------------------------------------------------------

def inside(workspace: str, examples_file: str, brief_file: str) -> int:
    from app.acceptance import brief_examples

    brief = Path(brief_file).read_text(encoding="utf-8")
    examples = brief_examples.from_dicts(json.loads(Path(examples_file).read_text(encoding="utf-8")), brief)
    outcomes = brief_examples.run(workspace, examples, brief=brief)
    print("BRIEF-EXAMPLES-OUTCOMES " + json.dumps([o.as_dict() for o in outcomes]))
    return 0


# --- on the host -----------------------------------------------------------------------------------------------------

def _sh(argv: list[str], timeout: int = 1800, check: bool = True) -> subprocess.CompletedProcess:
    done = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    if check and done.returncode != 0:
        raise RuntimeError(f"{' '.join(argv[:4])} ... exited {done.returncode}: {(done.stderr or done.stdout)[-600:]}")
    return done


def _into(worker: str, source: Path, target: str, exclude: tuple[str, ...] = ()) -> None:
    """Copy `source` (a folder's contents, or one file) to `target` in the worker as a tar stream, so what lands there
    is the worker's own user's and it can remove it (`docker cp` keeps the host's owner)."""
    if source.is_dir():
        pack = ["tar", "-C", str(source), *(f"--exclude={name}" for name in exclude), "-cf", "-", "."]
        packed = subprocess.run(pack, capture_output=True, check=True, timeout=600).stdout
        unpack = ["docker", "exec", "-i", worker, "tar", "-C", target, "-xf", "-"]
    else:
        packed = source.read_bytes()
        unpack = ["docker", "exec", "-i", worker, "sh", "-c", 'cat > "$1"', "sh", target]
    done = subprocess.run(unpack, input=packed, capture_output=True, timeout=600)
    if done.returncode != 0:
        raise RuntimeError(f"copying {source} into the worker failed: {done.stderr.decode(errors='replace')[-400:]}")


def _the_model(endpoint: str) -> str:
    with urllib.request.urlopen(endpoint.rstrip("/") + "/models", timeout=30) as answer:
        return json.loads(answer.read())["data"][0]["id"]


def _ask(endpoint: str, model: str, text: str, reader, replies: list[str]) -> list:
    """What `reader` reads from the model's reply to `text`: asked as the harness asks (`brief_examples.author_with`),
    once with reasoning and, when that gives nothing, once more answering at once."""
    from app.acceptance import brief_examples

    for extra in ({}, NO_REASONING):
        body = {"model": model, "max_tokens": brief_examples.REPLY_TOKENS, "temperature": 0.2, **extra,
                "messages": [{"role": "system", "content": brief_examples.SYSTEM}, {"role": "user", "content": text}]}
        asked = urllib.request.Request(endpoint.rstrip("/") + "/chat/completions", data=json.dumps(body).encode(),
                                       headers={"content-type": "application/json"}, method="POST")
        with urllib.request.urlopen(asked, timeout=1800) as answer:
            found = json.loads(answer.read())["choices"][0]
        reply = found["message"].get("content") or ""
        replies.append(f"[finish {found.get('finish_reason')}, {'no reasoning' if extra else 'reasoning'}]\n{reply}")
        read = reader(reply)
        if read:
            return read
    return []


def write_examples(brief: str, endpoint: str, model: str) -> tuple[list[dict], list[dict], str]:
    """The examples written from `brief` alone and those a second, blind reading confirms (`brief_examples.confirmed`),
    as kept dicts, and the replies."""
    sys.path.insert(0, str(REPO / "src"))
    from app.acceptance import brief_examples

    replies: list[str] = []
    written = _ask(endpoint, model, brief_examples.request(brief), lambda r: brief_examples.read(r, brief), replies)
    kept = _ask(endpoint, model, brief_examples.verify_request(brief, written),
                lambda r: brief_examples.confirmed(written, r), replies) if written else []
    return [e.as_dict() for e in written], [e.as_dict() for e in kept], "\n\n".join(replies)


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z][a-z']+|\d+(?:\.\d+)?", str(text).lower().replace("_", " "))
            if w not in _COMMON and len(w) > 2}


def replay_one(run_id: str, args: argparse.Namespace, model: str, src_copied: list[bool]) -> dict:
    record = json.loads((Path(args.records) / f"{run_id}.json").read_text())
    family = record["benchmark"]
    brief_path = Path(args.benchmarks) / family / "brief.md"
    brief = brief_path.read_text(encoding="utf-8")
    out = Path(args.out)
    kept = out / (f"{run_id}.examples.json" if args.per_run else f"{family}.examples.json")
    if kept.is_file():
        both = json.loads(kept.read_text())
        if isinstance(both, list):  # kept before the second reading was asked: asked now
            from app.acceptance import brief_examples

            written, replies = brief_examples.from_dicts(both, brief), []
            confirmed = _ask(args.endpoint, model, brief_examples.verify_request(brief, written),
                             lambda r: brief_examples.confirmed(written, r), replies) if written else []
            both = {"written": [e.as_dict() for e in written], "confirmed": [e.as_dict() for e in confirmed]}
            kept.write_text(json.dumps(both, indent=1))
            kept.with_suffix(".confirm.txt").write_text("\n\n".join(replies))
            print(f"  {family}: {len(written)} kept example(s), {len(confirmed)} confirmed", flush=True)
    else:
        started = time.monotonic()
        written, confirmed, reply = write_examples(brief, args.endpoint, model)
        both = {"written": written, "confirmed": confirmed}
        kept.write_text(json.dumps(both, indent=1))
        kept.with_suffix(".reply.txt").write_text(reply)
        print(f"  {family}: {len(written)} example(s) written, {len(confirmed)} confirmed, in "
              f"{time.monotonic() - started:.0f}s", flush=True)
    examples = both["written"] if args.unconfirmed else both["confirmed"]
    lost = [t for t in record.get("tests") or [] if t.get("outcome") == "failed"]
    result = {"run": run_id, "family": family, "hidden": f"{record.get('passed')}/{record.get('total')}",
              "lost": [t["name"] for t in lost], "examples": len(examples)}
    product = str(record.get("product") or "")
    workspace = product.rsplit("/", 1)[0] if "/workspace-" in product else ""
    if not workspace or not examples:
        return {**result, "outcomes": [], "note": "no workspace or no examples"}
    worker, here = args.worker, f"{WORKER_DIR}/{run_id}"
    if not src_copied[0]:
        _sh(["docker", "exec", worker, "rm", "-rf", f"{WORKER_DIR}/src"])
        _sh(["docker", "exec", worker, "mkdir", "-p", WORKER_DIR])
        _sh(["docker", "exec", worker, "mkdir", "-p", f"{WORKER_DIR}/src"])
        _into(worker, Path(args.src), f"{WORKER_DIR}/src", exclude=("__pycache__",))
        _into(worker, Path(__file__).resolve(), f"{WORKER_DIR}/replay.py")
        src_copied[0] = True
    try:
        _sh(["docker", "exec", worker, "rm", "-rf", here])
        _sh(["docker", "exec", worker, "mkdir", "-p", here])
        _sh(["docker", "exec", worker, "cp", "-a", workspace, f"{here}/ws"])
        with tempfile.TemporaryDirectory() as scratch:
            (Path(scratch) / "examples.json").write_text(json.dumps(examples))
            (Path(scratch) / "brief.md").write_text(brief)
            _into(worker, Path(scratch) / "examples.json", f"{here}/examples.json")
            _into(worker, Path(scratch) / "brief.md", f"{here}/brief.md")
        done = _sh(["docker", "exec", "-e", f"PYTHONPATH={WORKER_DIR}/src", "-w", here, worker, WORKER_PYTHON,
                    f"{WORKER_DIR}/replay.py", "--inside", f"{here}/ws", f"{here}/examples.json", f"{here}/brief.md"],
                   timeout=3600, check=False)
        line = next((l for l in done.stdout.splitlines() if l.startswith("BRIEF-EXAMPLES-OUTCOMES ")), "")
        if not line:
            return {**result, "outcomes": [], "note": "no outcomes: " + (done.stderr or done.stdout)[-800:]}
        outcomes = json.loads(line.split(" ", 1)[1])
    finally:
        if not args.keep:
            _sh(["docker", "exec", worker, "rm", "-rf", here], check=False)
    disagree = [o for o in outcomes if o["verdict"] == "disagrees"]
    for outcome in disagree:
        said = _words(json.dumps(outcome["example"])) | _words(outcome["said"])
        outcome["shares_with_lost"] = {t["name"]: sorted(said & (_words(t["name"]) | _words(t.get("message", ""))))
                                       for t in lost}
    return {**result, "outcomes": outcomes,
            "agrees": sum(o["verdict"] == "agrees" for o in outcomes), "disagrees": len(disagree),
            "unchecked": sum(o["verdict"] == "unchecked" for o in outcomes),
            "caught": bool(lost) and bool(disagree), "false_alarm": not lost and bool(disagree)}


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("runs", nargs="*")
    parser.add_argument("--inside", nargs=3, metavar=("WORKSPACE", "EXAMPLES", "BRIEF"))
    parser.add_argument("--out", default=str(REPO / "data" / "brief-examples-replay"))
    parser.add_argument("--records", default=str(REPO / "data" / "bench"))
    parser.add_argument("--benchmarks", default=str(REPO / "benchmarks"))
    parser.add_argument("--src", default=str(REPO / "src"))
    parser.add_argument("--endpoint", default="http://localhost:2001/v1")
    parser.add_argument("--model", default="")
    parser.add_argument("--worker", default="langchain-worker-1")
    parser.add_argument("--per-run", action="store_true", help="write examples for each run, not once per family")
    parser.add_argument("--unconfirmed", action="store_true",
                        help="run every example written, not only those the second reading confirms")
    parser.add_argument("--keep", action="store_true", help="keep the workspace copies in the worker")
    args = parser.parse_args(argv)
    if args.inside:
        return inside(*args.inside)
    if not args.runs:
        parser.error("name at least one run id")
    Path(args.out).mkdir(parents=True, exist_ok=True)
    model = args.model or _the_model(args.endpoint)
    src_copied = [False]
    results = []
    try:
        for run_id in args.runs:
            print(f"{run_id}:", flush=True)
            try:
                found = replay_one(run_id, args, model, src_copied)
            except Exception as error:  # noqa: BLE001 - one run's trouble is reported, the rest go on
                found = {"run": run_id, "outcomes": [], "note": f"failed: {error}"}
            results.append(found)
            print(f"  hidden {found.get('hidden')}, examples {found.get('examples')}: {found.get('agrees', 0)} agree, "
                  f"{found.get('disagrees', 0)} disagree, {found.get('unchecked', 0)} unchecked"
                  + (" - CAUGHT" if found.get("caught") else "") + (" - FALSE ALARM" if found.get("false_alarm") else "")
                  + (f" ({found['note'][:300]})" if found.get("note") else ""), flush=True)
            for outcome in found.get("outcomes") or []:
                if outcome["verdict"] == "disagrees":
                    print(f"    disagrees: {json.dumps(outcome['example'])[:300]}\n      {outcome['said'][:300]}")
    finally:
        if src_copied[0] and not args.keep:
            _sh(["docker", "exec", args.worker, "rm", "-rf", f"{WORKER_DIR}/src", f"{WORKER_DIR}/replay.py"],
                check=False)
    losers = [r for r in results if r.get("lost")]
    clean = [r for r in results if not r.get("lost") and r.get("outcomes")]
    summary = {"runs": len(results), "losers": len(losers), "caught": sum(bool(r.get("caught")) for r in losers),
               "clean": len(clean), "false_alarms": sum(bool(r.get("false_alarm")) for r in clean)}
    summary["gate"] = summary["caught"] >= 8 and summary["false_alarms"] <= 3
    stamp = time.strftime("%Y%m%d-%H%M%S")
    (Path(args.out) / f"replay-{stamp}.json").write_text(json.dumps({"summary": summary, "runs": results}, indent=1))
    print(json.dumps(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
