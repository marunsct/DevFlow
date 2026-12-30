"""Offline replay of two checks on stored runs (frozen-week review 2026-12-30, section 6 items 3 and 7).

- `blind`: the expected values of each run's first locked suite (`.harness/acceptance-locks/v1`) worked out again
  from the brief alone (`app.acceptance.expected_values_blind`), two calls a test file;
- `open-points`: each open point of the intake checked against the run's specification and decisions
  (`app.graph.open_points`), one call a point.

Nothing in the worker is written: the stored files are read with `docker exec ... tar -c` (or `cat`), and the model
is asked from the host, at most `--parallel` requests at once (2 by default), each asked with reasoning and asked once
more answering at once when its reply holds no JSON object. Each reply is kept in `--out`/cache by its request, so a
second pass asks nothing again.

    python3 scripts/bench/items_3_7_replay.py blind <run id> [...] [--out DIR]
    python3 scripts/bench/items_3_7_replay.py open-points <run id> [...] [--out DIR]

Prints one line a run and writes `--out/<check>-<stamp>.json` with every run's findings.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
os.environ.setdefault("ENV", "development")
import logging  # noqa: E402

logging.disable(logging.CRITICAL)  # the harness's own settings reader logs each missing database; nothing here needs it

#: Per-call settings that make a reply an answer with no reasoning first, as the harness sends them.
NO_REASONING = {"chat_template_kwargs": {"enable_thinking": False}, "reasoning_effort": "none"}
WORKSPACES = "/app/data/workspaces/default"
#: Suite files read at most, and their size.
MOST_FILE_BYTES = 60_000
TEXT_SUFFIXES = {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".java", ".cs", ".go", ".rs", ".rb", ".php",
                 ".kt", ".json", ".sh", ".feature", ".txt", ".md", ".yaml", ".yml", ".toml", ".csv", ".http"}


class Model:
    """The local model, asked over HTTP; each reply kept by its request."""

    def __init__(self, endpoint: str, name: str, cache: Path, parallel: int) -> None:
        self.endpoint, self.name, self.cache = endpoint.rstrip("/"), name, cache
        self.cache.mkdir(parents=True, exist_ok=True)
        self.gate = threading.Semaphore(parallel)
        self.asked = 0

    def _post(self, body: dict) -> dict:
        asked = urllib.request.Request(self.endpoint + "/chat/completions", data=json.dumps(body).encode(),
                                       headers={"content-type": "application/json"}, method="POST")
        with self.gate, urllib.request.urlopen(asked, timeout=1800) as answer:
            self.asked += 1
            return json.loads(answer.read())

    def ask(self, system: str, text: str, most_tokens: int) -> str:
        from app.agents.text_tool_calls import _json_objects

        key = hashlib.sha256(json.dumps([self.name, system, text, most_tokens]).encode()).hexdigest()[:32]
        kept = self.cache / f"{key}.json"
        if kept.is_file():
            return json.loads(kept.read_text())["reply"]
        from app.acceptance.expected_values_blind import SYSTEM_MARK

        reply = ""
        # As the harness asks: where the values are written is answered at once, everything else reasoned first.
        for extra in (({}, NO_REASONING) if system != SYSTEM_MARK else (NO_REASONING, {})):
            body = {"model": self.name, "max_tokens": most_tokens, "temperature": 0.2, **extra,
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": text}]}
            for attempt in range(3):
                try:
                    found = self._post(body)["choices"][0]
                    break
                except Exception as error:  # noqa: BLE001 - asked again after a pause
                    if attempt == 2:
                        raise
                    print(f"    (model call failed: {error}; again)", flush=True)
                    time.sleep(20)
            reply = found["message"].get("content") or ""
            if list(_json_objects(reply)):
                break
        kept.write_text(json.dumps({"reply": reply, "request": text[:4000]}))
        return reply


def _the_model(endpoint: str) -> str:
    with urllib.request.urlopen(endpoint.rstrip("/") + "/models", timeout=30) as answer:
        return json.loads(answer.read())["data"][0]["id"]


def _tar_of(worker: str, folder: str) -> dict[str, bytes]:
    """{relative path: bytes} of every file under `folder` in the worker, read without writing anything there."""
    done = subprocess.run(["docker", "exec", worker, "tar", "-C", folder, "-cf", "-", "."], capture_output=True,
                          timeout=600)
    if done.returncode != 0:
        raise RuntimeError(f"reading {folder}: {done.stderr.decode(errors='replace')[-300:]}")
    files = {}
    with tarfile.open(fileobj=io.BytesIO(done.stdout)) as tar:
        for member in tar.getmembers():
            if member.isfile() and member.size <= MOST_FILE_BYTES:
                handle = tar.extractfile(member)
                if handle is not None:
                    files[member.name.removeprefix("./")] = handle.read()
    return files


def _cat(worker: str, path: str) -> str:
    done = subprocess.run(["docker", "exec", worker, "cat", path], capture_output=True, timeout=120)
    return done.stdout.decode("utf-8", errors="replace") if done.returncode == 0 else ""


def _record(args: argparse.Namespace, run_id: str) -> dict:
    found = sorted(Path(args.records).glob(f"{run_id}*.json"))
    if not found:
        raise FileNotFoundError(f"no score record for {run_id}")
    return {**json.loads(found[0].read_text()), "id": found[0].stem}


def _workspace(record: dict) -> str:
    return f"{WORKSPACES}/workspace-{record['id']}"


def _brief(args: argparse.Namespace, record: dict) -> str:
    return (Path(args.benchmarks) / record["benchmark"] / "brief.md").read_text(encoding="utf-8")


def _lost(record: dict) -> list[str]:
    return [t["name"] for t in (record.get("tests") or []) + (record.get("quality_tests") or [])
            if t.get("outcome") == "failed"]


def replay_blind(args: argparse.Namespace, model: Model, run_id: str) -> dict:
    from app.acceptance import expected_values_blind as blind

    record = _record(args, run_id)
    brief = _brief(args, record)
    files = _tar_of(args.worker, f"{_workspace(record)}/.harness/acceptance-locks/v1")
    texts = {name: data.decode("utf-8", errors="replace") for name, data in sorted(files.items())
             if Path(name).suffix.lower() in TEXT_SUFFIXES and b"\0" not in data}
    texts = dict(list(texts.items())[:blind.MOST_FILES])
    results = {}

    def one(name: str):
        return name, blind.file_differences(name, texts[name], brief, model.ask)

    with ThreadPoolExecutor(max_workers=args.parallel) as pool:
        for name, (found, asked) in pool.map(one, texts):
            results[name] = {"differences": [d.as_dict() for d in found], "asked": asked}
    differences = [d for r in results.values() for d in r["differences"]]
    return {"run": record["id"], "family": record["benchmark"], "hidden": f"{record.get('passed')}/{record.get('total')}",
            "quality": f"{record.get('quality_passed')}/{record.get('quality_total')}", "lost": _lost(record),
            "files": len(texts), "blanks": sum(r["asked"].get("blanks", 0) for r in results.values()),
            "differences": differences, "flagged": bool(differences),
            "lines": [blind.line_for(blind.Difference(**d)) for d in differences][: blind.MOST_LINES],
            "per_file": results}


def replay_open_points(args: argparse.Namespace, model: Model, run_id: str) -> dict:
    from app.graph import open_points

    record = _record(args, run_id)
    brief = _brief(args, record)
    root = _workspace(record)
    try:
        decisions = json.loads(_cat(args.worker, f"{root}/.harness/decisions.json") or "[]")
    except ValueError:
        decisions = []
    specification = _cat(args.worker, f"{root}/docs/technical_specification.md")
    points = open_points.open_points(decisions)
    texts = [specification, *open_points.decision_texts(decisions)]

    def one(point):
        return point, open_points.read_point(point, brief, texts, model.ask), len(open_points.on_the_point(point, texts))

    held, per_point = [], []
    with ThreadPoolExecutor(max_workers=args.parallel) as pool:
        for point, found, shown in pool.map(one, points):
            held.extend(found)
            per_point.append({"point": point.id, "question": point.question, "answer": point.answer,
                              "statements_shown": shown, "held": [h.as_dict() for h in found]})
    return {"run": record["id"], "family": record["benchmark"], "hidden": f"{record.get('passed')}/{record.get('total')}",
            "quality": f"{record.get('quality_passed')}/{record.get('quality_total')}", "lost": _lost(record),
            "specification_chars": len(specification), "points": len(points), "held": [h.as_dict() for h in held],
            "flagged": bool(held), "per_point": per_point}


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("check", choices=("blind", "open-points"))
    parser.add_argument("runs", nargs="+")
    parser.add_argument("--out", default=str(REPO / "data" / "items-3-7-replay"))
    parser.add_argument("--records", default=str(REPO / "data" / "bench"))
    parser.add_argument("--benchmarks", default=str(REPO / "benchmarks"))
    parser.add_argument("--endpoint", default="http://localhost:2001/v1")
    parser.add_argument("--model", default="")
    parser.add_argument("--worker", default="langchain-worker-1")
    parser.add_argument("--parallel", type=int, default=2, help="model requests at once (at most 2)")
    args = parser.parse_args(argv)
    args.parallel = max(1, min(args.parallel, 2))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    model = Model(args.endpoint, args.model or _the_model(args.endpoint), out / "cache", args.parallel)
    replay = replay_blind if args.check == "blind" else replay_open_points
    results = []
    for run_id in args.runs:
        started = time.monotonic()
        try:
            found = replay(args, model, run_id)
        except Exception as error:  # noqa: BLE001 - one run's trouble is reported, the rest go on
            found = {"run": run_id, "note": f"failed: {error}", "flagged": False}
        results.append(found)
        print(f"{found['run'][:12]} {found.get('family', '?'):24} hidden {found.get('hidden', '?'):6} "
              f"{'FLAGGED' if found['flagged'] else 'clean  '} {time.monotonic() - started:5.0f}s "
              f"(calls so far {model.asked}){' ' + found['note'] if found.get('note') else ''}", flush=True)
        for item in found.get("differences") or found.get("held") or []:
            print("    " + json.dumps(item)[:400], flush=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    (out / f"{args.check}-{stamp}.json").write_text(json.dumps(results, indent=1))
    print(f"written {out / f'{args.check}-{stamp}.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
