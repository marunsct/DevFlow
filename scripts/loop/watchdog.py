"""The harness's watchdog, outside any chat session (combined plan 12-22, item 9).

    scripts/loop/loop.sh watchdog [--dry-run]     one check; a host timer runs it every 5 minutes
                                                  (deploy/watchdog/devflow-watchdog.{service,timer})

Measured at the deep review of 12-22: the 10-minute audit, the watchers and the waits were session crons that ended
with the session; nothing else watched the runs and nothing told the owner. 115 of 300 runs were resumed at least
once, and the gaps before each resume came to a mean of 34 minutes a run.

One check reads, in this order: whether the worker container is up; the model the settings name (the same
`model_ready.py` `loop.sh ready` runs, in the worker); the host's and the containers' disks (`disk_ready.py`); the
host's available memory, and the memory available where the harness and every command's container run (read inside
the worker container: under Docker Desktop that is the Docker VM, which was the limit that killed workers while the
host had 60 GB free); each live run's last activity (its transcript's last write) and each recently failed run. A
memory reading under its floor is taken again `WATCHDOG_READING_GAP_SECONDS` (5) later and counts as low only when
both are (single low samples that recovered within thirty seconds paused runs needlessly).

What it may do, and nothing else:
  * write alerts to `data/loop/alerts.log` (one line each, JST), the same alert at most once an hour
    (`WATCHDOG_REPEAT_MINUTES`), and post each new one to the notification target when the operator declared one
    (`WATCHDOG_NOTIFY_WEBHOOK_URL`, else `NOTIFY_WEBHOOK_URL` from the environment or `.env`); else the file alone;
  * resume a run through the loop's own path (`loop.sh resume <run>`, the operator login in `LOOP_USER` /
    `LOOP_PASSWORD`) - only a run that recovery or the runner left failed for a reason a resume cures (its worker
    stopped, the model server could not be reached or did not serve the model, the task time limit, the endpoint's
    502/503/504), failed in the last `WATCHDOG_WINDOW_HOURS` (12) and at least `WATCHDOG_GRACE_MINUTES` (10) ago - the
    worker's own recovery goes first - started by the operator account, not asked to cancel, not OOM-killed, not held
    (any run named on a line of docs/STATE.md or docs/owner-decisions.md that speaks of the owner or a hold, or in
    `data/loop/watchdog-hold.txt`), at most `WATCHDOG_MAX_RESUMES` (2) times in the window; and never while a deploy,
    build, ship-live, rollback or rewind runs, while the deploy's call gate is held, with the model not ready (busy with
    our own runs counts as ready), the disk under its floor, the host's memory under `WATCHDOG_MIN_MEMORY_GB` (6) or
    the memory where commands run under `WATCHDOG_MIN_VM_MEMORY_GB` (1.5). A paused run
    is someone's decision and is never touched; a `running` run that went quiet is told, never resumed (its worker may
    still hold it: two writers on one thread is the damage recovery exists to prevent);
  * start a model server that stopped answering, only when the operator declared the command
    (`WATCHDOG_MODEL_START_COMMAND`, which must end in the word `start`), only after two checks in a row found it
    unreachable, at most once in 30 minutes. Unset (the default), it alerts only.
It never stops or kills a process, never deploys, never starts a run, and never changes a model or a setting.
"""
from __future__ import annotations

import fcntl
import json
import os
import re
import shlex
import subprocess
import sys
import time
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Iterable, Sequence

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "scripts" / "loop"
STATE_DIR = ROOT / "data" / "loop"
JST = timezone(timedelta(hours=9))

#: The words of the errors a resume cures, as the runner and recovery write them (`app.server.manage`,
#: `app.server.runner`), and an endpoint's own "server unavailable" statuses.
RESUMABLE = (
    "The worker running this stage stopped without finishing",
    "The model server could not be reached at the configured address",
    "The model server would not serve the model this run asked for",
    "This run hit the worker's task time limit",
    "SoftTimeLimitExceeded",
    "Error code: 502",
    "Error code: 503",
    "Error code: 504",
)
#: A run whose worker was OOM-killed repeats the kill when resumed: recovery leaves it failed on purpose.
NEVER_RESUMED = ("OOM-killed",)
#: Commands of the loop during which nothing is resumed: they restart, pause or replace what a resume would touch.
DEPLOYING = frozenset({"deploy", "deploy-app", "ship-live", "build", "rollback", "rewind"})
DEPLOY_SCRIPTS = ("ship_live.sh", "compose_up.sh")
#: What a not-ready line says when the server is not there at all (not busy, not refusing a key).
UNREACHABLE = ("connection refused", "errno 111", "remotedisconnected", "connectionreseterror", "no route to host",
               "name or service not known", "failed to establish", "connection aborted")
RUN_ID = re.compile(r"\brun-[0-9a-f]{8}(?:-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})?\b")
HOLD_WORDS = re.compile(r"owner|\bheld\b|\bhold\b|never touch", re.IGNORECASE)
MODEL_START_EVERY = timedelta(minutes=30)


@dataclass
class Settings:
    stall_minutes: float = 30
    grace_minutes: float = 10
    window_hours: float = 12
    max_resumes: int = 2
    min_memory_gb: float = 6
    min_vm_memory_gb: float = 1.5
    reading_gap_seconds: float = 5
    repeat_minutes: float = 60
    model_start_command: str = ""
    webhook_url: str = ""
    operator: str = ""
    has_password: bool = False

    @classmethod
    def from_env(cls, environ, dotenv: Path | None = None) -> "Settings":
        def number(name: str, default: float) -> float:
            try:
                return float(environ.get(name) or default)
            except ValueError:
                return default

        return cls(
            stall_minutes=number("WATCHDOG_STALL_MINUTES", 30),
            grace_minutes=number("WATCHDOG_GRACE_MINUTES", 10),
            window_hours=number("WATCHDOG_WINDOW_HOURS", 12),
            max_resumes=int(number("WATCHDOG_MAX_RESUMES", 2)),
            min_memory_gb=number("WATCHDOG_MIN_MEMORY_GB", 6),
            min_vm_memory_gb=number("WATCHDOG_MIN_VM_MEMORY_GB", 1.5),
            reading_gap_seconds=number("WATCHDOG_READING_GAP_SECONDS", 5),
            repeat_minutes=number("WATCHDOG_REPEAT_MINUTES", 60),
            model_start_command=(environ.get("WATCHDOG_MODEL_START_COMMAND") or "").strip(),
            webhook_url=notification_target(environ, dotenv),
            operator=(environ.get("LOOP_USER") or "").strip(),
            has_password=bool(environ.get("LOOP_PASSWORD")),
        )


def notification_target(environ, dotenv: Path | None) -> str:
    """The operator's declared webhook: WATCHDOG_NOTIFY_WEBHOOK_URL, else NOTIFY_WEBHOOK_URL (environment, then `.env`).

    Only that one key is read from `.env`; no other value of it is loaded. "" when none is declared.
    """
    for name in ("WATCHDOG_NOTIFY_WEBHOOK_URL", "NOTIFY_WEBHOOK_URL"):
        if (environ.get(name) or "").strip():
            return environ[name].strip()
    if dotenv is not None:
        try:
            for line in dotenv.read_text(encoding="utf-8").splitlines():
                key, _, value = line.strip().partition("=")
                if key.strip() == "NOTIFY_WEBHOOK_URL" and value.strip().strip("\"'"):
                    return value.strip().strip("\"'")
        except OSError:
            pass
    return ""


@dataclass
class Run:
    run_id: str
    status: str
    error: str = ""
    updated_at: datetime | None = None
    cancel_requested: bool = False
    owner: str = ""
    last_activity: datetime | None = None


@dataclass
class Observation:
    now: datetime
    worker_up: bool
    model_ready: bool
    model_lines: list[str]
    disk_code: int
    disk_lines: list[str]
    memory_gb: float | None
    deploying: str
    gate_held: bool
    runs: list[Run]
    held: set[str]
    #: Available where the harness and its command containers run (the worker container's view: the Docker VM's).
    vm_memory_gb: float | None = None


@dataclass
class Decision:
    alerts: list[tuple[str, str]] = field(default_factory=list)  # (key, text)
    resumes: list[str] = field(default_factory=list)
    start_model: bool = False


# --- reading ---------------------------------------------------------------------------------------------------------


def held_runs(texts: Iterable[str], hold_file: str = "") -> set[str]:
    """Run ids the watchdog never touches: those on a line of the owner's documents that speaks of the owner or a
    hold, and every one in the operator's hold file. A short id holds every run it begins."""
    held = set()
    for text in texts:
        for line in text.splitlines():
            if HOLD_WORDS.search(line):
                held.update(RUN_ID.findall(line))
    held.update(RUN_ID.findall(hold_file))
    return held


def is_held(run_id: str, held: set[str]) -> bool:
    return any(run_id.startswith(one) for one in held)


def model_verdict(lines: Sequence[str]) -> tuple[bool, bool]:
    """(ready, unreachable) from `model_ready.py`'s lines. A server busy with our own runs is ready for a resume."""
    if lines and lines[-1].strip() == "ALL READY":
        return True, False
    failing = [line for line in lines if line.startswith("NOTREADY")]
    if failing and all("BUSY:" in line for line in failing):
        return True, False
    # No lines at all is a check that did not run (the worker restarting), not a server that is gone.
    unreachable = bool(failing) and any(word in line.lower() for line in failing for word in UNREACHABLE)
    return False, unreachable


def deploying(processes: Iterable[Sequence[str]]) -> str:
    """The loop command now running that a resume must not cross ("" when none): a deploy, a build, a rewind..."""
    for argv in processes:
        words = [str(word) for word in argv]
        for index, word in enumerate(words):
            if word.endswith("loop.sh") and index + 1 < len(words) and words[index + 1] in DEPLOYING:
                return f"loop.sh {words[index + 1]}"
            if word.endswith(DEPLOY_SCRIPTS):
                return word.rsplit("/", 1)[-1]
    return ""


def processes_from_proc(proc: Path = Path("/proc")) -> list[list[str]]:
    found = []
    for entry in proc.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            raw = (entry / "cmdline").read_bytes()
        except OSError:
            continue
        if raw:
            found.append([part.decode("utf-8", "replace") for part in raw.rstrip(b"\0").split(b"\0")])
    return found


def available_gb(meminfo: str) -> float | None:
    for line in meminfo.splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) / 1048576
    return None


def two_readings(read: Callable[[], float | None], floor: float, sleep: Callable[[float], None],
                 gap: float) -> float | None:
    """One reading, or, when it is under `floor`, the higher of it and a second taken `gap` seconds later: memory is
    low only when two readings in a row are."""
    first = read()
    if first is None or first >= floor:
        return first
    sleep(gap)
    second = read()
    return first if second is None else max(first, second)


def when(value) -> datetime | None:
    if value in (None, ""):
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


# --- deciding --------------------------------------------------------------------------------------------------------


def resumable(run: Run) -> bool:
    error = run.error or ""
    return any(words in error for words in RESUMABLE) and not any(words in error for words in NEVER_RESUMED)


def resumes_in_window(state: dict, run_id: str, now: datetime, hours: float) -> int:
    return sum(1 for at in state.get("resumes", {}).get(run_id, [])
               if (moment := when(at)) is not None and now - moment <= timedelta(hours=hours))


def decide(seen: Observation, settings: Settings, state: dict) -> Decision:
    """Every alert, every resume and whether to start the model server, from one check's observation. Pure."""
    out = Decision()
    now = seen.now
    blocked: list[str] = []
    if not seen.worker_up:
        live = sum(1 for run in seen.runs if run.status == "running")
        out.alerts.append(("worker-down", f"the worker container is not running ({live} run(s) marked running cannot "
                                          "move); its restart policy should bring it back - look before starting it"))
        blocked.append("the worker is down")
    if seen.disk_code != 0:
        out.alerts.append(("disk", "; ".join(seen.disk_lines) or "the disk check failed"))
        blocked.append("the disk is under its floor")
    else:
        warned = [line for line in seen.disk_lines if line.startswith(("DISK LOW", "DISK NOT READ"))]
        if warned:
            out.alerts.append(("disk-low", "; ".join(warned)))
    if seen.memory_gb is not None and seen.memory_gb < settings.min_memory_gb:
        out.alerts.append(("memory", f"{seen.memory_gb:.1f} GB of memory available, under the "
                                     f"{settings.min_memory_gb:g} GB floor: the model server is what the kernel kills"))
        blocked.append("memory is low")
    if seen.vm_memory_gb is not None and seen.vm_memory_gb < settings.min_vm_memory_gb:
        out.alerts.append(("vm-memory", f"{seen.vm_memory_gb:.1f} GB of memory available where the harness and its "
                                        f"commands run (the worker's machine: the Docker VM), under the "
                                        f"{settings.min_vm_memory_gb:g} GB floor: the worker is what the kernel kills"))
        blocked.append("memory where commands run is low")
    ready, unreachable = model_verdict(seen.model_lines)
    if seen.worker_up and not ready:
        said = [line[:220] for line in seen.model_lines if line.startswith("NOTREADY")] or ["no answer"]
        out.alerts.append(("model", "the model is not ready: " + "; ".join(said[:3])))
        blocked.append("the model is not ready")
        out.start_model = _may_start_the_model(seen, settings, state, unreachable, out)
    if seen.deploying:
        blocked.append(f"{seen.deploying} is running")
    if seen.gate_held:
        blocked.append("the deploy's call gate is held")
    if not (settings.operator and settings.has_password):
        blocked.append("no operator login is declared (LOOP_USER, LOOP_PASSWORD)")

    for run in seen.runs:
        if run.status == "running":
            since = run.last_activity or run.updated_at
            if since is not None and now - since >= timedelta(minutes=settings.stall_minutes):
                out.alerts.append((f"stalled:{run.run_id}",
                                   f"{run.run_id} is running and wrote nothing for {int((now - since).total_seconds() // 60)}"
                                   " min; told, not resumed (its worker may still hold it)"))
            continue
        if run.status != "failed" or run.updated_at is None:
            continue
        age = now - run.updated_at
        if age > timedelta(hours=settings.window_hours):
            continue
        if not resumable(run):
            if age <= timedelta(minutes=60):
                out.alerts.append((f"failed:{run.run_id}", f"{run.run_id} failed: {(run.error or '')[:200]}"))
            continue
        if run.cancel_requested or is_held(run.run_id, seen.held):
            continue
        if settings.operator and run.owner and run.owner != settings.operator:
            continue  # the owner's own run: never the watchdog's to resume
        if age < timedelta(minutes=settings.grace_minutes):
            continue  # the worker's own recovery goes first
        if resumes_in_window(state, run.run_id, now, settings.window_hours) >= settings.max_resumes:
            out.alerts.append((f"resume-limit:{run.run_id}",
                               f"{run.run_id} failed again after {settings.max_resumes} resumes by the watchdog: left "
                               f"failed for a look ({(run.error or '')[:160]})"))
            continue
        if blocked:
            out.alerts.append((f"waiting:{run.run_id}", f"{run.run_id} can be resumed but waits: {'; '.join(blocked)}"))
            continue
        out.resumes.append(run.run_id)
    return out


def _may_start_the_model(seen: Observation, settings: Settings, state: dict, unreachable: bool,
                         out: Decision) -> bool:
    command = settings.model_start_command
    if not command or not unreachable:
        return False
    words = shlex.split(command)
    if not words or words[-1] != "start":
        out.alerts.append(("model-start-refused", "WATCHDOG_MODEL_START_COMMAND does not end in `start`: the watchdog "
                                                  "only ever starts a server, so it ran nothing"))
        return False
    since = when(state.get("unreachable_since"))
    if since is None or seen.now - since < timedelta(minutes=4):
        return False  # two checks in a row, about five minutes apart
    last = when(state.get("model_started_at"))
    return last is None or seen.now - last >= MODEL_START_EVERY


# --- acting ----------------------------------------------------------------------------------------------------------


def alert_lines(decision: Decision, state: dict, now: datetime, repeat_minutes: float) -> list[tuple[str, str]]:
    """The alerts to write now: new ones, and old ones last written over `repeat_minutes` ago. Updates `state`."""
    told = state.setdefault("alerts", {})
    fresh = []
    current = {key for key, _ in decision.alerts}
    for key, text in decision.alerts:
        last = when(told.get(key))
        if last is None or now - last >= timedelta(minutes=repeat_minutes):
            fresh.append((key, text))
            told[key] = now.isoformat()
    for key in [key for key in told if key not in current]:
        # A failure is news once; the rest were conditions, and their end is news too.
        if not key.startswith("failed:"):
            fresh.append((key, "cleared"))
        told.pop(key)
    return fresh


def write_alerts(path: Path, lines: Sequence[tuple[str, str]], now: datetime) -> None:
    if not lines:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    stamp = now.astimezone(JST).strftime("%Y-%m-%d %H:%M JST")
    with path.open("a", encoding="utf-8") as log:
        for key, text in lines:
            word = "OK" if text == "cleared" else "DID" if key.startswith(("resumed:", "model-started")) else "ALERT"
            log.write(f"{stamp} {word} {key}: {text}\n")


def post(url: str, lines: Sequence[tuple[str, str]], now: datetime) -> bool:
    """Each new alert to the declared webhook as JSON; False when it did not take them. Never says the address."""
    try:
        for key, text in lines:
            body = json.dumps({"source": "watchdog", "kind": key, "text": text,
                               "at": now.astimezone(JST).isoformat()}).encode("utf-8")
            request = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"},
                                             method="POST")
            with urllib.request.urlopen(request, timeout=5):
                pass
        return True
    except Exception:  # noqa: BLE001 - the file has the alert; the webhook is told it failed next time
        return False


def check(seen: Observation, settings: Settings, state: dict, *, resume: Callable[[str], bool],
          start_model: Callable[[str], bool], alerts: Path, dry_run: bool = False,
          send: Callable[[str, Sequence[tuple[str, str]], datetime], bool] = post) -> Decision:
    """Decide, act, write; returns the decision. `state` is updated in place."""
    now = seen.now
    ready, unreachable = model_verdict(seen.model_lines)
    if seen.worker_up and unreachable:
        state.setdefault("unreachable_since", now.isoformat())
    else:
        state.pop("unreachable_since", None)
    decision = decide(seen, settings, state)
    if dry_run:
        return decision
    # What the watchdog did is news once, written every time; the alerts are conditions, repeated at most hourly.
    news: list[tuple[str, str]] = []
    for run_id in decision.resumes:
        ok = resume(run_id)
        if ok:
            state.setdefault("resumes", {}).setdefault(run_id, []).append(now.isoformat())
        news.append((f"resumed:{run_id}", f"{run_id} {'resumed' if ok else 'NOT resumed: the resume was refused'}"
                                          " by the watchdog"))
    if decision.start_model:
        state["model_started_at"] = now.isoformat()
        ok = start_model(settings.model_start_command)
        news.append(("model-started", "the model server did not answer two checks in a row: the declared start "
                                      f"command {'ran' if ok else 'FAILED'}"))
    lines = alert_lines(decision, state, now, settings.repeat_minutes) + news
    write_alerts(alerts, lines, now)
    if settings.webhook_url and lines:
        if not send(settings.webhook_url, lines, now):
            write_alerts(alerts, [("notify", "the declared webhook did not take these alerts")], now)
    _forget_old_resumes(state, now, settings.window_hours)
    return decision


def _forget_old_resumes(state: dict, now: datetime, hours: float) -> None:
    kept = {}
    for run_id, moments in state.get("resumes", {}).items():
        recent = [at for at in moments if (moment := when(at)) is not None and now - moment <= timedelta(hours=hours)]
        if recent:
            kept[run_id] = recent
    state["resumes"] = kept


# --- the host's side -------------------------------------------------------------------------------------------------


def _run(argv: list[str], *, timeout: float, stdin: Path | None = None) -> subprocess.CompletedProcess:
    try:
        if stdin is not None:
            with stdin.open("rb") as feed:
                return subprocess.run(argv, stdin=feed, capture_output=True, cwd=ROOT, timeout=timeout)
        return subprocess.run(argv, capture_output=True, cwd=ROOT, timeout=timeout)
    except (OSError, subprocess.SubprocessError) as error:
        return subprocess.CompletedProcess(argv, 124, b"", str(error).encode())


def _text(done: subprocess.CompletedProcess) -> str:
    out = done.stdout
    return out.decode("utf-8", "replace") if isinstance(out, bytes) else str(out or "")


def observe(settings: Settings, now: datetime) -> Observation:
    worker_up = bool(_text(_run(["docker", "compose", "ps", "-q", "--status", "running", "worker"], timeout=30)).strip())
    model_lines: list[str] = []
    if worker_up:
        model_lines = _text(_run(["docker", "compose", "exec", "-T", "worker", "python", "-"], timeout=300,
                                 stdin=HERE / "model_ready.py")).splitlines()
    disk = _run([sys.executable, str(HERE / "disk_ready.py")], timeout=300)

    def host_memory() -> float | None:
        try:
            return available_gb(Path("/proc/meminfo").read_text(encoding="utf-8"))
        except OSError:
            return None

    def worker_memory() -> float | None:
        return available_gb(_text(_run(["docker", "compose", "exec", "-T", "worker", "cat", "/proc/meminfo"],
                                       timeout=30)))

    memory = two_readings(host_memory, settings.min_memory_gb, time.sleep, settings.reading_gap_seconds)
    vm_memory = (two_readings(worker_memory, settings.min_vm_memory_gb, time.sleep, settings.reading_gap_seconds)
                 if worker_up else None)
    runs = runs_from_the_run_store(settings.window_hours)
    gate_held, activity = False, {}
    if worker_up:
        gate_held, activity = worker_facts([run.run_id for run in runs if run.status == "running"])
    for run in runs:
        run.last_activity = activity.get(run.run_id)
    texts = []
    for name in ("docs/STATE.md", "docs/owner-decisions.md"):
        try:
            texts.append((ROOT / name).read_text(encoding="utf-8"))
        except OSError:
            pass
    try:
        hold_file = (STATE_DIR / "watchdog-hold.txt").read_text(encoding="utf-8")
    except OSError:
        hold_file = ""
    return Observation(now=now, worker_up=worker_up, model_ready=model_verdict(model_lines)[0], model_lines=model_lines,
                       disk_code=disk.returncode, disk_lines=_text(disk).splitlines(), memory_gb=memory,
                       deploying=deploying(processes_from_proc()), gate_held=gate_held, runs=runs,
                       held=held_runs(texts, hold_file), vm_memory_gb=vm_memory)


def runs_from_the_run_store(hours: float) -> list[Run]:
    container = (_text(_run(["docker", "compose", "ps", "-q", "db"], timeout=30)).split() or ["langchain-db-1"])[0]
    query = ("select coalesce(json_agg(r), '[]') from (select run_id, status, coalesce(error, '') as error, updated_at, "
             "coalesce(cancel_requested, false) as cancel_requested, coalesce(owner, '') as owner from runs "
             f"where status = 'running' or (status = 'failed' and updated_at::timestamptz > now() - interval '{float(hours)} hours')) r")
    done = _run(["docker", "exec", container, "psql", "-U", "postgres", "-d", "langchain", "-tAc", query], timeout=60)
    try:
        rows = json.loads(_text(done).strip() or "[]")
    except ValueError:
        rows = []
    return [Run(run_id=str(r["run_id"]), status=str(r["status"] or ""), error=str(r["error"] or ""),
                updated_at=when(r.get("updated_at")), cancel_requested=bool(r.get("cancel_requested")),
                owner=str(r.get("owner") or "")) for r in rows]


def read_worker_facts(text: str) -> tuple[bool, dict[str, datetime]]:
    """(the call gate is held, run id -> its transcript's last write) from `worker_facts`'s output."""
    held, activity = False, {}
    for line in text.splitlines():
        if line.strip() == "GATE-HOLD":
            held = True
            continue
        name, _, seconds = line.rpartition(" ")
        if name.endswith(".jsonl") and seconds.isdigit():
            activity[name.rsplit("/", 1)[-1][: -len(".jsonl")]] = datetime.fromtimestamp(int(seconds), tz=timezone.utc)
    return held, activity


def worker_facts(run_ids: list[str]) -> tuple[bool, dict[str, datetime]]:
    script = ('test -e /app/data/loop/gate/hold && echo GATE-HOLD; cd /app/data/transcripts 2>/dev/null || exit 0; '
              'for run in "$@"; do [ -f "$run.jsonl" ] && stat -c "%n %Y" "$run.jsonl"; done; true')
    done = _run(["docker", "compose", "exec", "-T", "worker", "sh", "-c", script, "sh", *run_ids], timeout=60)
    return read_worker_facts(_text(done))


def resume_through_the_loop(run_id: str) -> bool:
    done = _run([str(HERE / "loop.sh"), "resume", run_id], timeout=180)
    return done.returncode == 0 and "resumed" in _text(done).lower()


def start_the_model(command: str) -> bool:
    return _run(shlex.split(command), timeout=900).returncode == 0


def main(argv: list[str]) -> int:
    dry_run = "--dry-run" in argv
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    lock = (STATE_DIR / "watchdog.lock").open("w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("watchdog: another check is still running; this one ends")
        return 0
    state_path = STATE_DIR / "watchdog-state.json"
    try:
        state = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        state = {}
    settings = Settings.from_env(os.environ, ROOT / ".env")
    now = datetime.now(timezone.utc)
    seen = observe(settings, now)
    decision = check(seen, settings, state, resume=resume_through_the_loop, start_model=start_the_model,
                     alerts=STATE_DIR / "alerts.log", dry_run=dry_run)
    summary = {"at": now.astimezone(JST).isoformat(timespec="seconds"), "dry_run": dry_run,
               "worker_up": seen.worker_up, "model_ready": seen.model_ready, "disk_code": seen.disk_code,
               "memory_gb": None if seen.memory_gb is None else round(seen.memory_gb, 1),
               "vm_memory_gb": None if seen.vm_memory_gb is None else round(seen.vm_memory_gb, 1),
               "deploying": seen.deploying, "runs_running": sum(1 for r in seen.runs if r.status == "running"),
               "alerts": [key for key, _ in decision.alerts], "resumed": decision.resumes,
               "model_start": decision.start_model,
               "notification": "webhook" if settings.webhook_url else "file only"}
    if not dry_run:
        part = state_path.with_name(state_path.name + ".part")
        part.write_text(json.dumps(state, indent=1, sort_keys=True), encoding="utf-8")
        part.replace(state_path)
        (STATE_DIR / "watchdog-last.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(json.dumps(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
