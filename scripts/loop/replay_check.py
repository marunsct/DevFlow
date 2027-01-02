#!/usr/bin/env python3
"""Run one check over stored products twice, with the old code and with the new, and say which findings changed.

    scripts/loop/loop.sh replay-check MODULE:FUNCTION [--old COMMIT] [--new SRC] [--runs FILE | --last N]
                                      [--adapter FILE] [--env NAME=VALUE].. [--shards N] [--memory MB] [--dry-run]

An always-on check that raises findings is replayed here before it ships. It prints every finding only the old code makes,
every finding only the new code makes, the products each could not read and why, and the count of products compared.

- The old code is the one inside `--image` (default langchain-worker:latest, what the last deploy built), or a commit
  (`--old`). The new code is this checkout's `src`, or `--new`. Both run with the image's own packages. A check the old
  code does not have makes no old finding.
- The products are the newest `--last` runs (default 200) or the run ids in `--runs`, one a line; loop.sh gives the list
  and each run's brief from the run database.
- The function is called once a product with the arguments its parameters name: `root` (also repo_root, project_root,
  workspace, workspace_root), `files` (the files the cross-file checks read), `brief`, `run_id`, and `stack` (always
  None). What it returns is its findings: nothing, a text, or a list of anything.
- A function called another way gets `--adapter FILE`: Python defining `replay(check, ...)`, which takes the function and
  any of the names above and returns the findings. For every cross-file check at once, `app.analysis.integration_checks:_CHECKS`
  with

        def replay(check, files, root, brief):
            return [(entry[0], said) for entry in check for said in entry[1](files, root, None, brief)]

- A switch is off unless `--env NAME=on` sets it, for both sides.

It runs in throwaway containers: no network, a read-only root, the worker's volumes read-only, a memory limit each, the
first to be stopped when memory runs out, and none is started while the machine they run on has too little memory free. It
starts nothing in a running container and writes nothing to a stored product. A product that changed between the two
readings (a live run's) is left out of the comparison and said.

Exit 0: compared; 1: a side could not run, or no product was read by both; 2: asked wrongly.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

#: Not used inside a container, which is given this program as text (`python -c`).
REPO = Path(__file__).resolve().parents[2] if "__file__" in globals() else Path()
#: Left free beside the containers' own limits on the machine they run on, where live runs have their commands.
MEMORY_LEFT_MB = 1024
#: Where the code under test is mounted in a container.
MOUNTED = "/replay/src"
ROOT_NAMES = ("root", "repo_root", "project_root", "workspace", "workspace_root")
#: Not read when telling whether a product changed: large, and no check's subject.
NOT_WATCHED = {"node_modules", ".git", ".venv", "venv", "__pycache__"}
MOST_PRINTED = 1200


# --- inside a container: one side, one share of the products --------------------------------------------------------


class CannotCall(Exception):
    """The function needs an argument this cannot give."""


class TooLong(BaseException):
    """One product's time is up; not an `Exception`, so a check that catches those cannot swallow it."""


def arguments(function: Callable, values: dict[str, Callable[[], Any]]) -> tuple[list, dict]:
    """The arguments `function`'s parameters name, from `values`; a parameter with a default and no value is left out."""
    import inspect

    placed: list = []
    named: dict = {}
    for name, parameter in inspect.signature(function).parameters.items():
        if parameter.kind in (parameter.VAR_POSITIONAL, parameter.VAR_KEYWORD):
            continue
        if name not in values:
            if parameter.default is not parameter.empty:
                continue
            raise CannotCall(f"the parameter '{name}' is none of {', '.join(sorted(values))}: give an --adapter")
        if parameter.kind is parameter.POSITIONAL_ONLY:
            placed.append(values[name]())
        else:
            named[name] = values[name]()
    return placed, named


def as_findings(result: Any) -> list[str]:
    """What a check returned, as texts that compare equal across two processes."""
    if result is None or isinstance(result, bool) or result == "":
        return ["True"] if result is True else []
    if isinstance(result, str):
        return [result]
    if isinstance(result, dict):
        result = list(result.items())
    try:
        items = list(result)
    except TypeError:
        items = [result]
    texts = [item if isinstance(item, str) else repr(item) for item in items]
    return [re.sub(r" at 0x[0-9a-fA-F]+", "", text) for text in texts]


def fingerprint(root: Path) -> str:
    """Every file's path, size and time in one value: the same when nothing was written between two readings."""
    import hashlib

    seen = hashlib.sha256()
    for folder, folders, names in os.walk(root):
        folders[:] = sorted(name for name in folders if name not in NOT_WATCHED)
        for name in sorted(names):
            path = os.path.join(folder, name)
            try:
                held = os.lstat(path)
            except OSError:
                continue
            seen.update(f"{path}\0{held.st_size}\0{held.st_mtime_ns}\n".encode("utf-8", "surrogateescape"))
    return seen.hexdigest()


def load_check(name: str) -> Any:
    """The object `module:function` names, or None when this code has no such module or name."""
    import importlib

    module_name, _, attribute = name.partition(":")
    try:
        module = importlib.import_module(module_name)
    except ModuleNotFoundError as missing:
        if missing.name and (module_name == missing.name or module_name.startswith(missing.name + ".")):
            return None
        raise
    return getattr(module, attribute, None)


def _read_brief(paths: list[str]) -> str | None:
    texts = []
    for path in paths:
        try:
            texts.append(Path(path).read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
    return "\n\n".join(texts) if texts else None


def _one_product(call: Callable, run: str, root: Path, documents: list[str]) -> list[str]:
    def files() -> list[Path]:
        from app.analysis.integration_checks import _source_files

        return _source_files(root)

    def brief() -> str:
        text = _read_brief(documents)
        if text is None:
            raise LookupError("no brief is stored for this run")
        return text

    values: dict[str, Callable[[], Any]] = {
        **{name: lambda: root for name in ROOT_NAMES}, "files": files, "brief": brief, "run_id": lambda: run, "stack": lambda: None}
    placed, named = arguments(call, values)
    found = call(*placed, **named)
    if hasattr(found, "__await__"):
        import asyncio

        found = asyncio.run(found)
    return as_findings(found)


def memory_short(meminfo: str, needed_mb: int) -> str:
    """Why the containers must not work now, or "": the memory available where they run is under what they may take."""
    held = re.search(r"^MemAvailable:\s+(\d+) kB", meminfo, re.M)
    if not held or int(held.group(1)) // 1024 >= needed_mb:
        return ""
    return f"{int(held.group(1)) // 1024} MB of memory available where containers run, {needed_mb} MB wanted"


def inside(job: dict, say: Callable[[dict], None]) -> None:
    """One container's work: the start line, then one line a product, as they are read."""
    import functools
    import importlib
    import logging
    import signal

    logging.disable(logging.CRITICAL)
    try:
        short = memory_short(Path("/proc/meminfo").read_text(encoding="utf-8"), job["needs_mb"])
    except OSError:
        short = ""
    if short:
        say({"fatal": short})
        return
    try:
        source = str(Path(importlib.import_module("app").__file__ or "").parent)
        check = load_check(job["check"])
        if job.get("adapter"):
            space: dict[str, Any] = {"__name__": "replay_adapter"}
            exec(compile(job["adapter"], "adapter", "exec"), space)  # noqa: S102 - the operator's own file
            call = functools.partial(space["replay"], check)
        else:
            call = check
        if check is not None and not callable(call):
            raise CannotCall(f"{job['check']} is not a function: give an --adapter")
    except Exception as error:  # noqa: BLE001 - said to the host, which prints it
        say({"fatal": f"{type(error).__name__}: {error}"})
        return
    base = Path(os.environ.get("DATA_DIR") or "/app/data") / "workspaces" / "default"
    stored = [run for run in job["runs"] if (base / f"workspace-{run}").is_dir()]
    say({"source": source, "absent": check is None, "products": stored})
    if check is None:
        return

    def up(*_: Any) -> None:
        raise TooLong

    signal.signal(signal.SIGALRM, up)
    for run in stored:
        root = (base / f"workspace-{run}").resolve()
        line: dict[str, Any] = {"run": run, "before": fingerprint(root)}
        try:
            signal.alarm(job["seconds"])
            line["findings"] = _one_product(call, run, root, job["runs"][run])
        except CannotCall as error:
            say({"fatal": str(error)})
            return
        except TooLong:
            line["error"] = f"no answer in {job['seconds']} s"
        except (Exception, SystemExit) as error:  # noqa: BLE001 - one product's failure is its own
            line["error"] = f"{type(error).__name__}: {error}"[:300]
        finally:
            signal.alarm(0)
        line["after"] = fingerprint(root)
        say(line)


def _main_inside() -> int:
    # A check, or a program it starts, may print: its words go to stderr and only this script's lines to stdout.
    lines = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.dup2(2, 1)
    inside(json.load(sys.stdin), lambda line: print(json.dumps(line), file=lines, flush=True))
    return 0


# --- on the host: the two sides and what differs --------------------------------------------------------------------


@dataclass
class Side:
    """What one version of the code answered."""

    absent: bool = False
    source: str = ""
    lines: dict[str, dict] = field(default_factory=dict)
    unread: dict[str, str] = field(default_factory=dict)
    fatal: list[str] = field(default_factory=list)


def _why_it_ended(code: int) -> str:
    why = {137: "out of its memory limit, or killed", 124: "out of time"}.get(code)
    return f"its container ended first (exit {code}{': ' + why if why else ''})"


def read_side(answers: list[tuple[str, str, int]]) -> Side:
    """One version's answer from its containers' (stdout, stderr, exit code)."""
    side = Side()
    for out, err, code in answers:
        products: list[str] | None = None
        for raw in out.splitlines():
            try:
                line = json.loads(raw)
            except ValueError:
                continue  # the line a killed container was writing
            if "fatal" in line:
                side.fatal.append(line["fatal"])
            elif "products" in line:
                products = line["products"]
                side.absent, side.source = bool(line["absent"]), line["source"]
            elif "error" in line:
                side.unread[line["run"]] = line["error"]
            else:
                side.lines[line["run"]] = line
        if products is None:
            if not side.fatal:
                side.fatal.append(f"{_why_it_ended(code)}: {' | '.join(err.strip().splitlines()[-3:])}")
        elif not side.absent:
            for run in products:
                if run not in side.lines and run not in side.unread:
                    side.unread[run] = _why_it_ended(code)
    return side


@dataclass
class Difference:
    compared: int = 0
    the_same: int = 0
    only_old: list[tuple[str, str]] = field(default_factory=list)
    only_new: list[tuple[str, str]] = field(default_factory=list)
    unread: dict[str, str] = field(default_factory=dict)
    changed: list[str] = field(default_factory=list)


def compare(old: Side, new: Side) -> Difference:
    """The findings of the products both versions read; a product one of them could not read is no difference."""
    said = Difference()
    runs = sorted({*old.lines, *old.unread, *new.lines, *new.unread})
    for run in runs:
        reasons = [f"{name} code: {side.unread[run]}" for name, side in (("old", old), ("new", new)) if run in side.unread]
        for name, side in (("old", old), ("new", new)):
            if not side.absent and run not in side.lines and run not in side.unread:
                reasons.append(f"{name} code: not seen")
        if reasons:
            said.unread[run] = "; ".join(reasons)
            continue
        read = [side.lines[run] for side in (old, new) if run in side.lines]
        if read[0]["before"] != read[-1]["after"]:
            said.changed.append(run)
            continue
        before = Counter(old.lines[run]["findings"] if run in old.lines else [])
        after = Counter(new.lines[run]["findings"] if run in new.lines else [])
        said.compared += 1
        said.the_same += sum((before & after).values())
        said.only_old.extend((run, text) for text in (before - after).elements())
        said.only_new.extend((run, text) for text in (after - before).elements())
    return said


def report(check: str, old: Side, new: Side, said: Difference, asked: int) -> str:
    lines = [f"Replay of {check}"]
    for name, side in (("old", old), ("new", new)):
        if side.absent:
            lines.append(f"The {name} code has no such check: it makes no finding.")
    for title, found in (("ONLY IN THE OLD", said.only_old), ("ONLY IN THE NEW", said.only_new)):
        lines += ["", f"{title}: {len(found)} finding(s) on {len({run for run, _ in found})} product(s)"]
        lines += [f"  {run}: {text[:MOST_PRINTED]}" for run, text in found]
    if said.unread:
        lines += ["", f"NOT READ: {len(said.unread)} product(s), left out of the comparison"]
        lines += [f"  {run}: {why}" for run, why in sorted(said.unread.items())]
    if said.changed:
        lines += ["", f"CHANGED WHILE BEING READ, left out: {', '.join(said.changed)}"]
    stored = said.compared + len(said.unread) + len(said.changed)
    lines += ["", f"{said.compared} product(s) read by both, {len(said.unread)} failed to read, {len(said.changed)} changed "
                  f"meanwhile, {asked - stored} of {asked} asked for with no stored workspace. {said.the_same} finding(s) the same."]
    return "\n".join(lines)


def container(name: str, args: argparse.Namespace, source: Path | None) -> list[str]:
    """The `docker run` of one throwaway container; `source` is mounted read-only as the code, None runs the image's own."""
    code = ["-v", f"{source}:{MOUNTED}:ro", "-e", f"PYTHONPATH={MOUNTED}"] if source else []
    settings = [part for pair in args.env for part in ("-e", pair)]
    return [
        "docker", "run", "--rm", "-i", "--name", name, "--network", "none", "--read-only",
        "--tmpfs", "/tmp:rw,exec,size=256m", "--memory", f"{args.memory}m", "--memory-swap", f"{args.memory}m",
        "--oom-score-adj", "1000", "--cpus", "1", "--pids-limit", "256", "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges", "--volumes-from", f"{args.worker}:ro", *code,
        "-e", "DATA_DIR=/app/data", "-e", "HOME=/tmp", "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "PYTHONHASHSEED=0", *settings,
        "--entrypoint", "timeout", args.image, "-k", "5", str(args.minutes * 60),
        "python", "-c", Path(__file__).read_text(encoding="utf-8"), "--inside"]


def run_side(name: str, args: argparse.Namespace, source: Path | None, runs: dict[str, list[str]], adapter: str) -> Side:
    """Every product read by one version, in `--shards` containers at once."""
    shares = [share for share in (dict(list(runs.items())[i::args.shards]) for i in range(args.shards)) if share]
    names = [f"replay-check-{os.getpid()}-{name}-{i}" for i in range(len(shares))]

    def one(i: int) -> tuple[str, str, int]:
        job = {"check": args.check, "adapter": adapter, "runs": shares[i], "seconds": args.seconds,
               "needs_mb": args.memory * len(shares) + MEMORY_LEFT_MB}
        done = subprocess.run(container(names[i], args, source), input=json.dumps(job), capture_output=True, text=True,
                              errors="replace")
        return done.stdout, done.stderr, done.returncode

    try:
        with ThreadPoolExecutor(len(shares)) as pool:
            return read_side(list(pool.map(one, range(len(shares)))))
    except BaseException:
        subprocess.run(["docker", "rm", "-f", *names], capture_output=True)  # only the ones started here
        raise


def asked_runs(listing: str, wanted: list[str] | None, last: int) -> dict[str, list[str]]:
    """Run id -> its documents' paths, from the database's `run_id|[paths]` lines, newest first."""
    documents: dict[str, list[str]] = {}
    for line in listing.splitlines():
        run, bar, paths = line.strip().partition("|")
        if not bar or not run:
            continue
        try:
            documents[run] = [str(path) for path in json.loads(paths or "[]")]
        except (ValueError, TypeError):
            documents[run] = []
    if wanted is not None:
        return {run: documents.get(run, []) for run in wanted}
    return dict(list(documents.items())[:last])


def export(commit: str, folder: Path) -> Path:
    """`src` as `commit` has it, written under `folder`."""
    packed = folder / "src.tar"
    subprocess.run(["git", "-C", str(REPO), "archive", "-o", str(packed), commit, "src"], check=True)
    with tarfile.open(packed) as held:
        held.extractall(folder, filter="data")
    packed.unlink()
    return folder / "src"


def _positive(text: str) -> int:
    if int(text) < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return int(text)


def _options(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="loop.sh replay-check", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("check", help="module:function")
    parser.add_argument("--old", metavar="COMMIT", help="the old code (default: the code inside --image)")
    parser.add_argument("--new", metavar="SRC", type=Path, default=REPO / "src", help="the new code's src folder")
    parser.add_argument("--image", default="langchain-worker:latest")
    parser.add_argument("--worker", default="langchain-worker-1", help="the container whose volumes hold the products")
    parser.add_argument("--runs", metavar="FILE", type=Path, help="run ids, one a line")
    parser.add_argument("--last", type=_positive, default=200)
    parser.add_argument("--adapter", metavar="FILE", type=Path)
    parser.add_argument("--env", metavar="NAME=VALUE", action="append", default=[])
    parser.add_argument("--shards", type=_positive, default=2, help="containers at once")
    parser.add_argument("--memory", type=_positive, default=900, help="MB a container")
    parser.add_argument("--seconds", type=_positive, default=100, help="the longest one product may take")
    parser.add_argument("--minutes", type=_positive, default=30, help="the longest a container may take")
    parser.add_argument("--dry-run", action="store_true", help="print the containers' commands and start none")
    args = parser.parse_args(argv)
    if not re.fullmatch(r"[\w.]+:\w+", args.check):
        parser.error("name the check as module:function")
    if any(not re.match(r"\w+=", pair) for pair in args.env):
        parser.error("--env takes NAME=VALUE")
    args.new = args.new.resolve()
    if not (args.new / "app").is_dir():
        parser.error(f"{args.new} holds no app package")
    for path in (args.runs, args.adapter):
        if path and not path.is_file():
            parser.error(f"{path} is not a file")
    return args


def main(argv: list[str]) -> int:
    if argv == ["--inside"]:
        return _main_inside()
    args = _options(argv)
    wanted = args.runs.read_text(encoding="utf-8").split() if args.runs else None
    runs = asked_runs("" if sys.stdin.isatty() else sys.stdin.read(), wanted, args.last)
    if not runs:
        print("replay-check: no run to read (is the database up? --runs FILE names them)", file=sys.stderr)
        return 1
    adapter = args.adapter.read_text(encoding="utf-8") if args.adapter else ""
    if args.dry_run:
        for name, source in (("old", Path(f"<src of {args.old}>") if args.old else None), ("new", args.new)):
            shown = container(f"replay-check-{name}", args, source)
            shown[shown.index("-c") + 1] = "<this script>"
            print(f"{name}, {args.shards} at once over {len(runs)} run(s): {' '.join(shown)}")
        return 0
    # Under the checkout, not /tmp: a Docker that runs in its own machine may share only the home folder.
    held = REPO / "data" / "loop"
    held.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="replay-", dir=held))
    try:
        folder.chmod(0o755)  # the container's user is another one
        try:
            source = export(args.old, folder) if args.old else None
        except subprocess.CalledProcessError:
            print(f"replay-check: {args.old} is no commit with a src folder", file=sys.stderr)
            return 2
        sides = []
        for name, code in (("old", source), ("new", args.new)):
            side = run_side(name, args, code, runs, adapter)
            if code and side.source and not side.source.startswith(MOUNTED):
                side.fatal.append(f"it ran {side.source}, not the code mounted for it")
            if side.fatal:
                print(f"replay-check: the {name} code did not run: {'; '.join(sorted(set(side.fatal)))}", file=sys.stderr)
                return 1
            sides.append(side)
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    old, new = sides
    if old.absent and new.absent:
        print(f"replay-check: neither the old nor the new code has {args.check}", file=sys.stderr)
        return 2
    said = compare(old, new)
    print(report(args.check, old, new, said, len(runs)))
    return 0 if said.compared else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
