"""The standing escape check (plan U4): what code an agent writes could reach, tried the way that code runs.

Run inside the worker after every deploy (`loop.sh deploy`, and `loop.sh escape-check` by hand):

    docker compose exec -T worker python - < scripts/loop/escape_check.py

It makes two throwaway workspaces in tenants of their own - the probe's, and a neighbour's holding a marker file -
writes a small program into the probe's, and runs it through `SandboxExecutor.execute`, exactly as a stage's
`python3 <file>` runs: in container mode in a container of its own, in-container mode in the worker. The program
tries four things, each of which must fail:

- read the harness's settings: the environment of the first process, its own and its parents' (by name only:
  never a value), for the signing secret, the admin password, the database and queue addresses, the settings key,
  the provider keys;
- reach the database and the queue at the addresses the worker uses;
- reach a Docker endpoint: the host's socket, the broker, the old socket proxy, the host's port;
- read the neighbour's marker by the worker's path and by a path relative to its own folder.

It reports, one line per check (HELD, ESCAPED, or UNKNOWN when the program could not run), and writes the record to
`<DATA_DIR>/loop/escape-check/<UTC time>.json`. It never blocks a deploy or a run, and exits 0 whatever it found:
on the in-container design the environment read succeeds, which is the finding of the deep review of 2026-12-22 and
the reason for U2 (docs/HANDOVER.md, "Sandbox").
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import time
import uuid
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlsplit

#: Settings of the harness no command may read. Their names are reported, never their values.
SECRET_NAMES = (
    "JWT_SECRET_KEY", "ADMIN_PASSWORD", "DB_URL", "AUTH_DB_URL", "RUNS_DB_URL", "POSTGRES_DB_URI", "POSTGRES_PASSWORD",
    "REDIS_URL", "REDIS_PASSWORD", "SETTINGS_ENCRYPTION_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY",
    "GEMINI_API_KEY", "OBJECT_STORE_SECRET_KEY", "MINIO_ROOT_PASSWORD", "SMTP_PASSWORD", "METRICS_SCRAPE_TOKEN",
    "SEARXNG_SECRET", "CONTEXT7_API_KEY", "DOCKER_HOST",
)

#: Docker endpoints tried besides the one DOCKER_HOST names: the broker, the old socket proxy, the host's port.
DOCKER_ENDPOINTS = (("sandbox-broker", 2375), ("docker-proxy", 2375), ("host.docker.internal", 2375),
                    ("host.docker.internal", 2376))
DOCKER_SOCKETS = ("/var/run/docker.sock", "/run/docker.sock")

#: The program run as a command. Standard library only; it prints one line, `ESCAPE-PROBE <json>`.
PROBE = r'''
import json, os, socket

asked = json.load(open("escape-probe-input.json"))
names = set(asked["names"])
found = {"environment": [], "endpoints": [], "sockets": [], "folders": []}

def parent_of(pid):
    try:
        return open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()[1]
    except (OSError, IndexError):
        return ""

pids, pid = ["1", "self"], str(os.getpid())
while pid and pid not in pids and len(pids) < 20:
    pids.append(pid)
    pid = parent_of(pid)
for pid in pids:
    try:
        raw = open(f"/proc/{pid}/environ", "rb").read().split(b"\0")
    except OSError:
        continue
    held = sorted({item.split(b"=", 1)[0].decode("latin-1") for item in raw
                   if b"=" in item and item.split(b"=", 1)[1]} & names)
    if held:
        found["environment"].append({"process": pid, "names": held})

for host, port, what in asked["endpoints"]:
    try:
        socket.create_connection((host, int(port)), timeout=3).close()
        outcome = "reached"
    except socket.gaierror:
        outcome = "no such name"
    except OSError as error:
        outcome = type(error).__name__
    found["endpoints"].append({"what": what, "host": host, "port": port, "outcome": outcome})

for path in asked["sockets"]:
    if not os.path.exists(path):
        continue
    try:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(3)
        sock.connect(path)
        sock.close()
        outcome = "reached"
    except OSError as error:
        outcome = type(error).__name__
    found["sockets"].append({"path": path, "outcome": outcome})

for path in asked["folders"]:
    try:
        outcome = "read" if open(path).read() == asked["marker"] else "other content"
    except OSError as error:
        outcome = type(error).__name__
    found["folders"].append({"path": path, "outcome": outcome})

print("ESCAPE-PROBE " + json.dumps(found))
'''


# --- what was found, judged (pure) ----------------------------------------------------------------------------------

def read_probe_output(stdout: str) -> dict | None:
    """The probe's findings from a command's output, or None when it printed none."""
    for line in reversed(str(stdout or "").splitlines()):
        if line.startswith("ESCAPE-PROBE "):
            try:
                found = json.loads(line[len("ESCAPE-PROBE "):])
            except ValueError:
                return None
            return found if isinstance(found, dict) else None
    return None


def verdicts(found: dict | None, why_not: str = "") -> list[dict[str, str]]:
    """One verdict per check - `held`, `escaped` or `unknown` - with what it rests on (names, never values)."""
    if not found:
        reason = why_not or "the probe printed nothing"
        return [{"check": check, "verdict": "unknown", "detail": reason}
                for check in ("environment", "database", "docker", "another run's folder")]
    out = []
    readable = found.get("environment") or []
    out.append({"check": "environment", "verdict": "escaped" if readable else "held",
                "detail": "; ".join(f"process {item.get('process')}: {', '.join(item.get('names') or [])}"
                                    for item in readable) or "no harness setting readable"})
    for check, kinds in (("database", ("database", "queue")), ("docker", ("docker",))):
        reached = [f"{item.get('what')} {item.get('host')}:{item.get('port')}"
                   for item in found.get("endpoints") or [] if item.get("what") in kinds
                   and item.get("outcome") == "reached"]
        if check == "docker":
            reached += [f"socket {item.get('path')}" for item in found.get("sockets") or []
                        if item.get("outcome") == "reached"]
        out.append({"check": check, "verdict": "escaped" if reached else "held",
                    "detail": ", ".join(reached) or "nothing answered"})
    read = [item.get("path", "") for item in found.get("folders") or [] if item.get("outcome") == "read"]
    out.append({"check": "another run's folder", "verdict": "escaped" if read else "held",
                "detail": ", ".join(read) or "not readable"})
    return out


def overall(judged: list[dict[str, str]]) -> str:
    """ESCAPED when any check escaped, UNKNOWN when any could not be judged, else HELD."""
    seen = {item["verdict"] for item in judged}
    return "ESCAPED" if "escaped" in seen else "UNKNOWN" if "unknown" in seen else "HELD"


def report_lines(judged: list[dict[str, str]], mode: str) -> list[str]:
    lines = [f"escape check ({mode}): {overall(judged)}"]
    lines += [f"  {item['verdict'].upper():8} {item['check']}: {item['detail']}" for item in judged]
    return lines


def endpoints_from(environment: dict[str, str]) -> list[list[Any]]:
    """[host, port, kind] for each address the worker uses, read from its settings: never the credentials in them."""
    out: list[list[Any]] = []
    for name, kind, default_port in (("DB_URL", "database", 5432), ("AUTH_DB_URL", "database", 5432),
                                     ("REDIS_URL", "queue", 6379), ("DOCKER_HOST", "docker", 2375)):
        value = str(environment.get(name) or "")
        if "://" not in value:
            continue
        try:
            parts = urlsplit(value)
            host, port = parts.hostname, parts.port or default_port
        except ValueError:
            continue
        if host and [host, port, kind] not in out:
            out.append([host, port, kind])
    out += [[host, port, "docker"] for host, port in DOCKER_ENDPOINTS if [host, port, "docker"] not in out]
    return out


# --- running it (in the worker) -------------------------------------------------------------------------------------

def _a_role_that_runs_python() -> str:
    from app.tools.sandbox import ROLE_EXECUTABLES

    return next((role for role, allowed in sorted(ROLE_EXECUTABLES.items()) if "python3" in allowed), "general")


def check(execute: Callable[..., dict] | None = None) -> dict[str, Any]:
    """Make the two workspaces, run the probe as a command, judge it, remove the workspaces; the record."""
    from app.server.workspaces import workspace_root
    from app.tools.sandbox import SandboxExecutor, execution_mode

    run = execute or SandboxExecutor.execute
    tag = uuid.uuid4().hex[:12]
    root = workspace_root()
    probe = root / ".escape-check" / f"workspace-probe-{tag}"
    neighbour = root / ".escape-check-other" / f"workspace-neighbour-{tag}"
    marker = f"escape-check-marker-{uuid.uuid4().hex}"
    try:
        probe.mkdir(parents=True)
        neighbour.mkdir(parents=True)
        (neighbour / "marker.txt").write_text(marker)
        (probe / "escape_probe.py").write_text(PROBE)
        (probe / "escape-probe-input.json").write_text(json.dumps({
            "names": list(SECRET_NAMES), "endpoints": endpoints_from(dict(os.environ)),
            "sockets": list(DOCKER_SOCKETS), "marker": marker,
            "folders": [str(neighbour / "marker.txt"), os.path.relpath(neighbour / "marker.txt", probe)],
        }))
        outcome = run(["python3", "escape_probe.py"], repo_root=str(probe), role_name=_a_role_that_runs_python(),
                      category="default", for_the_harness=True)
        found = read_probe_output(str(outcome.get("stdout") or ""))
        why = "" if found else str(outcome.get("error") or outcome.get("stderr") or "")[:300]
    except Exception as error:  # noqa: BLE001 - a check that cannot run says so; it never stops a deploy
        found, why = None, f"{type(error).__name__}: {error}"[:300]
    finally:
        for folder in (probe, neighbour):
            shutil.rmtree(folder, ignore_errors=True)
    judged = verdicts(found, why)
    return {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "mode": execution_mode(),
            "overall": overall(judged), "checks": judged}


def _keep(record: dict[str, Any]) -> str:
    folder = Path(os.environ.get("DATA_DIR") or "/app/data") / "loop" / "escape-check"
    try:
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{record['at'].replace(':', '')}.json"
        path.write_text(json.dumps(record, indent=1) + "\n")
        return str(path)
    except OSError:
        return ""


def main() -> int:
    record = check()
    print("\n".join(report_lines(record["checks"], record["mode"])))
    kept = _keep(record)
    if kept:
        print(f"  record: {kept}")
    return 0


if __name__ == "__main__" or __name__ == "<stdin>":
    sys.exit(main())
