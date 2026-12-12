"""When the product does not start for the suite, the harness starts it the same way and says what it saw (behind `START_PROBE`).

Measured on a small-model run: the suite's web server timed out for 40 minutes and three sprint attempts; the defect said
only "Timed out waiting 60000ms from config.webServer", because Playwright does not pass on the service's output or the
answer its readiness request got. Started by hand the way the suite starts it - the project's `start.sh`, a free `PORT`
and a fresh, empty `DATA_DIR` - the service listened and answered `/health` with 503: its health check required the data
folder to exist. Here the harness does that: it runs the start command the suite's configuration names, with the same
environment, polls the readiness URL for a few seconds, and reports what the service printed and what the URL answered.
Nothing of the model's runs; the product's own processes are stopped after. In container mode the start, the requests
and the route listing all run in a command's own container through the sandbox (deep review 2026-11-18, item E1a).
"""
from __future__ import annotations

import json
import logging
import os
import re
import shutil
import signal
import socket
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

from app.switches import BUILT, declare_switch, is_on

logger = logging.getLogger(__name__)

#: Off in code like every switch; the compose file turns it on.
ON_BY_DEFAULT = False

#: The addresses the readiness URL is asked at: IPv4 loopback, then IPv6 loopback in brackets.
LOOPBACK_HOSTS = ("127.0.0.1", "[::1]")

#: How long the probe waits for the readiness URL to answer.
WAIT_SECONDS = 12.0
#: How much of the service's output goes with the defect.
MOST_OUTPUT = 1_200
#: Characters of the service's output read back from the end, at most: enough to hold the error a long stack trace
#: buried, within what the sandbox returns of a command's output (its JSON line, escapes included, must stay whole).
OUTPUT_READ = 10_000

_READY_URL = re.compile(r"url:\s*`http://127\.0\.0\.1:\$\{port\}([^`]*)`")


def enabled() -> bool:
    return is_on("START_PROBE", ON_BY_DEFAULT)


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def _ready_path(project: Path) -> str | None:
    try:
        text = (project / "playwright.config.js").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    found = _READY_URL.search(text)
    return (found.group(1) or "/") if found else None


#: An address a service prints as the one it listens on, on this machine: `http://localhost:3000`, `127.0.0.1:8080`,
#: `0.0.0.0:5000`, `[::1]:4000`. A host of another machine is not one.
_A_LOCAL_ADDRESS = re.compile(r"(?<![\w.-])(?:localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1?\]):(\d{1,5})(?!\d)", re.I)
#: The most printed ports asked: the few a service names, never a scan.
MOST_PRINTED_PORTS = 3


def printed_ports(output: str, asked: int) -> list[int]:
    """The ports on this machine `output` says the service listens on, other than the port it was `asked` to use, in
    the order printed, at most `MOST_PRINTED_PORTS`."""
    ports: list[int] = []
    for found in _A_LOCAL_ADDRESS.finditer(output or ""):
        port = int(found.group(1))
        if 0 < port < 65536 and port != asked and port not in ports:
            ports.append(port)
    return ports[:MOST_PRINTED_PORTS]


def _ask(port: int | str, ready: str) -> str:
    """How `ready` answered on `port` at either loopback address; "" when nothing answered."""
    # Both loopback addresses: a service that listens on `localhost` may hold only the IPv6 one.
    for host in LOOPBACK_HOSTS:
        try:
            with urllib.request.urlopen(f"http://{host}:{port}{ready}", timeout=2) as answer:
                return f"`GET {ready}` answered {answer.status}"
        except urllib.error.HTTPError as answer:
            return f"`GET {ready}` answered {answer.code}"
        except (urllib.error.URLError, OSError):
            continue
    return ""


def on_the_printed_port(status: str, port: int) -> str:
    return f"{status} on port {port}, the address the service printed (it did not listen on `PORT`)"


def _probe_here(project: Path, env: dict, ready: str, command: str = "",
                wait: float = WAIT_SECONDS, printed: bool = False) -> tuple[str, str]:
    """(how the readiness path answered, what the service printed), the service started as a child of this process.

    Started with `sh start.sh` as the suite starts it, or with `command`, a shell script (the README's own start
    lines, `stranger_replay`); `wait` seconds at most for an answer. With `printed`, a service still running that did
    not answer on `PORT` in that time is asked once more on each port its own output says it listens on
    (`printed_ports`): a stranger opens the address the service prints.
    """
    log = tempfile.NamedTemporaryFile(prefix="start-probe-", suffix=".log", delete=False)
    child = subprocess.Popen(  # noqa: S603 - the project's own start script, as the suite runs it
        ["sh", "-c", command] if command else ["sh", "start.sh"], cwd=project, env=env, stdout=log,
        stderr=subprocess.STDOUT, start_new_session=True,
    )
    status = ""
    started = time.monotonic()
    try:
        while time.monotonic() - started < wait:
            if child.poll() is not None:
                status = f"the service exited with code {child.returncode} before answering"
                break
            status = _ask(env["PORT"], ready)
            if status:
                break
            time.sleep(0.3)
        else:
            status = f"`GET {ready}` got no answer in {wait:.0f} seconds"
            if printed and child.poll() is None:
                said = Path(log.name).read_text(encoding="utf-8", errors="replace")
                for port in printed_ports(said, int(env["PORT"])):
                    answered = _ask(port, ready)
                    if answered:
                        status = on_the_printed_port(answered, port)
                        break
    finally:
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except OSError:
            pass
        child.wait(timeout=5)
        log.close()
    output = Path(log.name).read_text(encoding="utf-8", errors="replace").strip()
    Path(log.name).unlink(missing_ok=True)
    return status, output


#: Where the container probe's runner is copied for a command's container to see it, from the workspace root.
_RUNNER_IN_THE_WORKSPACE = ".harness/start_probe.cjs"
#: The runner's last argument, after a start script: ask the ports the service printed too (`_probe_here`'s `printed`).
PRINTED = "--printed-ports"


def _what_the_sandbox_returns() -> int:
    """Characters of output the container probe asks back: `OUTPUT_READ`, kept a third under the sandbox's cap."""
    from app.tools.sandbox import MAX_OUTPUT_SIZE

    return max(MOST_OUTPUT, min(OUTPUT_READ, int(MAX_OUTPUT_SIZE * 2 / 3)))


def _probe_in_its_container(repo_root: Path, project: Path, env: dict, ready: str, command: str = "",
                            wait: float = WAIT_SECONDS, printed: bool = False) -> tuple[str, str]:
    """`_probe_here` through the sandbox: in container mode none of the product's code runs in the worker (E1a).

    The service and the requests to it share the command's own container (`start_probe.cjs`); its time limit is the
    `start` category's. ("", "") when the sandbox did not run it.
    """
    from app.tools.sandbox import SandboxExecutor

    runner = repo_root / _RUNNER_IN_THE_WORKSPACE
    runner.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(Path(__file__).with_name("start_probe.cjs"), runner)
    try:
        outcome = SandboxExecutor.execute(
            ["node", os.path.relpath(runner, project), ready, f"{wait:.0f}", str(_what_the_sandbox_returns()),
             *([command] if command else []), *([PRINTED] if command and printed else [])],
            repo_root=str(repo_root), role_name="testing_specialist", category="start",
            extra_env=env, working_directory=project.relative_to(repo_root).as_posix() or None, for_the_harness=True,
        ) or {}
    finally:
        runner.unlink(missing_ok=True)
    try:
        said = json.loads(str(outcome.get("stdout") or "").strip().splitlines()[-1])
    except (ValueError, IndexError):
        return "", ""
    if not isinstance(said, dict):
        return "", ""
    if "answered" in said:
        status = f"`GET {ready}` answered {said['answered']}"
        if said.get("printed_port"):
            status = on_the_printed_port(status, int(said["printed_port"]))
    elif "exited" in said:
        status = f"the service exited with code {said['exited']} before answering"
    else:
        status = f"`GET {ready}` got no answer in {wait:.0f} seconds"
    return status, str(said.get("output") or "").strip()


#: How a runtime says a path it needed is not there.
_NOT_THERE = re.compile(r"does not exist|no such file|not found|cannot find|ENOENT|could not be found", re.I)


def _the_data_folder_it_did_not_make(output: str, data_dir: str) -> str:
    """What to do when the service stopped on the fresh `DATA_DIR` the suite gave it not existing yet; "" otherwise.

    Measured on one Java run: the service opened its database file under `DATA_DIR` without making the folder,
    exited at start saying the folder does not exist, and the first fix rewrote the build file.
    """
    if not data_dir or data_dir not in str(output or "") or not _NOT_THERE.search(str(output or "")):
        return ""
    return (f" The folder it names is the `DATA_DIR` the suite handed it, {data_dir}, which does not exist yet - as "
            "it will not when the service is started anywhere new. The service creates that folder itself at start, "
            "before it opens or writes anything in it.")


def what_the_start_shows(repo_root: str | Path) -> str:
    """A paragraph for the start defect: what the service printed and how its readiness URL answered; "" when off or unknown."""
    if not enabled():
        return ""
    try:
        from app.stacks import contract
        from app.tools.sandbox import product_code_runs_in_its_own_container, product_environment

        record = contract.read(repo_root) or {}
        project = Path(repo_root) / str(record.get("project") or "")
        start = project / "start.sh"
        ready = _ready_path(project)
        if not start.is_file() or ready is None:
            return ""
        port = _free_port()
        contained = product_code_runs_in_its_own_container()
        if contained:
            # A folder that does not exist yet, in the command's own container: the suite hands the service one.
            env = {"PORT": str(port), "HOST": "127.0.0.1", "DATA_DIR": f"/tmp/start-probe-{uuid.uuid4().hex[:12]}"}
            status, output = _probe_in_its_container(Path(repo_root), project, env, ready)
            if not status:
                return ""
        else:
            data = tempfile.mkdtemp(prefix="start-probe-")
            os.rmdir(data)  # the suite hands the service a folder that does not exist yet
            # The suite's own start, not the worker's: none of the worker's secrets reach the product.
            env = product_environment(str(repo_root), {"PORT": str(port), "HOST": "127.0.0.1", "DATA_DIR": data})
            status, output = _probe_here(project, env, ready)
        from app.acceptance.what_went_wrong import shown as _as_a_fixer_needs_it

        shown = _as_a_fixer_needs_it(output, MOST_OUTPUT) or "(nothing)"
        hint = ""
        if re.search(r"answered [45]\d\d", status):
            hint = (f" The suite waits for `{ready}` to answer with success before any test runs; a service that "
                    f"answers {status.rsplit(' ', 1)[-1]} there is never considered started. The suite starts it with "
                    "`DATA_DIR` set to a folder that does not exist yet: the service creates what it needs there at "
                    "start, and its readiness answer does not depend on data being present.")
        if re.search(r"answered 404", status):
            hint += _the_routes_it_serves(repo_root, project, env, contained=contained)
        hint += _the_data_folder_it_did_not_make(output, env.get("DATA_DIR", ""))
        return (f"\n\nStarted the way the suite starts it (`sh start.sh`, `PORT` set, `DATA_DIR` a fresh folder), "
                f"{status}. It printed:\n{shown}{hint}")
    except Exception:  # noqa: BLE001 - the defect goes out as it was
        logger.debug("Could not probe the product's start", exc_info=True)
        return ""


def _the_routes_it_serves(repo_root: str | Path, project: Path, env: dict, *, contained: bool = False) -> str:
    """" The application ... serves these routes: ..." from the pack's own listing; "" when it has none. Never raises.

    Measured on one run: a router whose route was `/health`, mounted with `app.route('/health', healthRouter)`,
    served `/health/health`; the defect said the readiness route was not served, never which routes were, and the
    product did not start through two rounds of fixes. The listing imports the product's application, so in container
    mode it runs through the sandbox like the start (E1a).
    """
    try:
        from app.stacks import contract

        found = contract.the_pack(repo_root)
        command = tuple(getattr(found[0], "list_routes", ()) or ()) if found else ()
        if not command:
            return ""
        if contained:
            from app.tools.sandbox import SandboxExecutor

            outcome = SandboxExecutor.execute(
                list(command), repo_root=str(repo_root), role_name="testing_specialist", category="start",
                extra_env=env, working_directory=project.relative_to(Path(repo_root)).as_posix() or None,
                for_the_harness=True,
            ) or {}
            printed = str(outcome.get("stdout") or "")
        else:
            printed = subprocess.run(  # noqa: S603 - the pack's own listing, in the project
                list(command), cwd=project, env=env, capture_output=True, text=True, errors="replace", timeout=20,
            ).stdout
        routes = [line.strip() for line in printed.splitlines() if line.strip()][:40]
        if not routes:
            return ""
        return (" The application the start command runs has these as the routes it serves: "
                + ", ".join(f"`{route}`" for route in routes)
                + ". A route of a router mounted under a path is served at that path followed by its own.")
    except Exception:  # noqa: BLE001 - the probe's report stands without it
        return ""


__all__ = ["ON_BY_DEFAULT", "enabled", "what_the_start_shows"]


declare_switch("START_PROBE", BUILT)
