"""A product preview starts each product as its user would, in the image its language's commands run in (LF.2360-2363).

Found on the live app, with previews through the sandbox broker, on three finished runs:

- a page with no server and no start of its own (a proven setup of kind `browser_app`) was started as `node app.js`,
  its browser script, which ended at once: "the product stopped by itself with exit code 0". Its user opens its
  files, so they are served as they are;
- a page-and-service product started by `sh start.sh` ended with exit code 127, its log reading
  `start.sh: 27: exec: node: not found`: the image was chosen by the executable `sh`, a bare Debian, not by the
  product's language;
- the preview of the accepted sprint answered "No sprint has been accepted yet" for runs that released: their sprints
  were accepted at an escalation, which left no `sprint-<n>` tag.

And the port forwarder, copied beside a product whose manifest declares ES modules at the copy's root, was refused by
Node (`require` in an ES module), so such a product was never reached.

Docker is stood in for at its edge: a `docker` program on PATH that records its arguments. What the container would
run is then run here, in the scratch copy the container would see at /workspace, and asked for the page; and where the
host has the Docker command line, the recorded `docker run` goes through the broker to a fake Docker socket.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import socket
import stat
import subprocess
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage

from app.server import preview, preview_worker
from app.stacks import languages
from tests.docker_behind_the_broker import HAS_DOCKER_CLI, load, run_through_the_broker

VOLUME = "langchain_appdata"
#: Node on this machine, to run here what the container would run.
NODE = shutil.which("node")


def _git(root, *args):
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def _proven_setup(root: Path, *, kind: str, project: str) -> None:
    """The contract a proven setup leaves: a stack no pack covers, of `kind`, in JavaScript."""
    setup = {
        "kind": kind, "language": "javascript", "stack_line": "JavaScript", "install": [["npm", "install"]],
        "unit_test": ["npm", "test"], "acceptance_test": ["npm", "run", "test:e2e"],
        "unit_report": "test-results/unit.xml", "acceptance_report": "test-results/acceptance.xml",
        "unit_dir": "tests", "acceptance_dir": "e2e", "unit_pattern": "*.test.js", "acceptance_pattern": "*.spec.ts",
    }
    record = {"pack": "proven-setup", "project": project, "title": "T", "package": "t", "scaffolded": True,
              "product_kind": kind, "setup": setup, **{k: v for k, v in setup.items() if k not in ("kind", "language")}}
    (root / ".harness").mkdir(parents=True, exist_ok=True)
    (root / ".harness" / "stack-pack.json").write_text(json.dumps(record))


def _workspace(root: Path, files: dict[str, str], *, kind: str = "", project: str = "") -> Path:
    root.mkdir(parents=True)
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "h@example.com")
    _git(root, "config", "user.name", "harness")
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    if kind:
        _proven_setup(root, kind=kind, project=project)
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "Sprint 1")
    _git(root, "tag", "sprint-1")
    return root


#: A page and nothing more, set up with a test-only static server and no start of its own, as the live run was.
PAGE = {
    "todo/index.html": "<!DOCTYPE html><html><head><title>Our list</title></head>"
                       "<body><ul id='list'></ul><script type='module' src='app.js'></script></body></html>",
    "todo/app.js": "export function add(list, title) { return [...list, title]; }\n"
                   "if (typeof document !== 'undefined') document.title = 'Our list';\n",
    "todo/package.json": json.dumps({"type": "module", "scripts": {"test": "node --test", "serve": "node server.mjs"}}),
    "todo/server.mjs": "// the suite's own static server, test-only\n",
}


@pytest.fixture
def deployment(tmp_path, monkeypatch):
    """The live layout: previews on, the worker's commands in itself, the data volume named, Docker reached by a
    program on PATH that records each call."""
    data = tmp_path / "data"
    for name, value in {"PRODUCT_PREVIEW": "on", "PRODUCT_PREVIEW_NETWORK": "devflow-preview",
                        "SANDBOX_EXECUTION_MODE": "in-container", "WORKFLOW_WORKSPACE_ROOT": str(data / "workspaces"),
                        "SANDBOX_VOLUME_ROOT": str(data), "SANDBOX_WORKSPACE_VOLUME": VOLUME}.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("PRODUCT_PREVIEW_ORIGIN", raising=False)
    folder = tmp_path / f"bin-{uuid.uuid4().hex[:6]}"
    folder.mkdir()
    calls = folder / "calls.jsonl"
    program = folder / "docker"
    program.write_text(
        "#!/usr/bin/env python3\n"
        "import json, sys\n"
        "if sys.argv[1:2] == ['version']:\n"
        "    print('27.0.0'); sys.exit(0)\n"
        f"open({str(calls)!r}, 'a').write(json.dumps(sys.argv[1:]) + '\\n')\n"
        "print('f' * 64)\n"
    )
    program.chmod(program.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", f"{folder}{os.pathsep}{os.environ['PATH']}")
    from app.server.redis_client import get_redis_client

    get_redis_client().delete("devflow:preview:worker")
    return SimpleNamespace(workspaces=data / "workspaces", calls=calls)


def _the_preview_s_docker_run(deployment, root: Path, source: str = "accepted") -> tuple[list[str], dict]:
    run_id = f"run-{uuid.uuid4().hex[:10]}"
    preview_worker.say_it_serves()
    state = preview.start(run_id, str(root), source)
    preview_worker.start({"run_id": run_id, "instance": state["instance"]})
    after = preview.read(run_id) or {}
    assert deployment.calls.exists(), f"no container was started: {after.get('reason')}"
    return json.loads(deployment.calls.read_text().splitlines()[-1]), after


def _image(argv: list[str]) -> str:
    return argv[argv.index("/bin/sh") - 1]


def _here(path: str, scratch: str) -> str:
    """A path the container sees under /workspace, as it is on this machine: in the scratch copy."""
    return scratch + path[len("/workspace"):] if path.startswith("/workspace") else path


def _a_free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def _get(port: int, path: str) -> tuple[int, str, str]:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=2) as answer:
            return answer.status, answer.headers.get("content-type", ""), answer.read().decode()
    except urllib.error.HTTPError as refused:
        return refused.code, "", ""


def _run_what_the_container_runs(argv: list[str], scratch: str) -> tuple[subprocess.Popen, int]:
    """The product's command of the container (after `/bin/sh -c <script> sh`), started here in its working folder,
    on a port of this machine's: what the container's port forwarder would reach."""
    product = [_here(part, scratch) for part in argv[argv.index("-c") + 3:]]
    port = _a_free_port()
    started = subprocess.Popen(product, cwd=_here(argv[argv.index("-w") + 1], scratch),
                               env={"PATH": os.environ["PATH"], "PORT": str(port), "HOST": "127.0.0.1"},
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    for _ in range(50):
        if started.poll() is not None:
            break
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
            break
        except OSError:
            time.sleep(0.1)
    return started, port


@pytest.mark.skipif(not NODE, reason="needs Node to run what the container runs")
def test_a_page_with_no_start_of_its_own_is_previewed_as_its_files(deployment):
    root = _workspace(deployment.workspaces / "t" / "workspace-run", PAGE, kind="browser_app", project="todo")

    argv, after = _the_preview_s_docker_run(deployment, root)
    started, port = _run_what_the_container_runs(argv, after["scratch"])
    try:
        status, kind, page = _get(port, "/")
        script = _get(port, "/app.js")
        outside = _get(port, "/../../.harness/stack-pack.json")
    finally:
        started.kill()
        output = started.communicate()[0].decode(errors="replace")

    assert status == 200 and "<title>Our list</title>" in page, output
    assert kind.startswith("text/html")
    assert script[0] == 200 and script[1].startswith("text/javascript") and "export function add" in script[2]
    assert outside[0] == 404
    assert "app.js" not in after["command"] and "index.html" in after["command"]


def test_a_service_started_by_its_shell_script_runs_in_its_language_s_image(deployment):
    root = _workspace(deployment.workspaces / "t" / "workspace-run", {
        "bookmarks/start.sh": "exec node \"$(dirname \"$0\")/server.js\"\n",
        "bookmarks/server.js": "// the service\n",
        "bookmarks/package.json": json.dumps({"scripts": {"test": "node --test"}}),
    }, kind="fullstack", project="bookmarks")

    argv, after = _the_preview_s_docker_run(deployment, root)

    assert after["command"] == "sh start.sh"
    assert _image(argv) == languages.image_of(languages.language("javascript"))


@pytest.mark.skipif(not NODE, reason="needs Node to run the forwarder")
def test_the_port_forwarder_runs_beside_a_product_whose_manifest_declares_es_modules_at_the_root(deployment):
    root = _workspace(deployment.workspaces / "t" / "workspace-run", {
        "start.sh": "exec node server.js\n", "server.js": "// the service\n",
        "package.json": json.dumps({"type": "module", "scripts": {"test": "node --test"}}),
    })

    argv, after = _the_preview_s_docker_run(deployment, root)
    script = argv[argv.index("-c") + 1]
    forwarder = re.search(r"node (/workspace/\S+) (\d+) (\d+)", script)
    assert forwarder, script
    # Its public port free on this machine, and no product on the inner one: a forwarder that runs waits for it.
    running = subprocess.Popen([NODE, _here(forwarder.group(1), after["scratch"]), str(_a_free_port()),
                                str(_a_free_port())], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    time.sleep(1.5)
    ended = running.poll()
    running.kill()
    said = running.communicate()[0].decode(errors="replace")

    assert ended is None, said


def test_a_sprint_accepted_at_an_escalation_can_be_previewed_as_the_accepted_sprint(deployment):
    from app.agents.scrum_master import SprintDefinition, SprintPlanOutput
    from app.graph import escalation

    root = deployment.workspaces / "t" / "workspace-run"
    root.mkdir(parents=True)
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "h@example.com")
    _git(root, "config", "user.name", "harness")
    (root / "start.sh").write_text("exec node server.js\n")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "Baseline")
    (root / "server.js").write_text("// sprint 1's work, accepted as it stands\n")

    class _Silent:
        """A model that answers nothing: the review after the escalation reads no finding."""

        def invoke(self, *_args, **_kwargs):
            return AIMessage(content="")

    state = {
        "repository": SimpleNamespace(root_path=str(root)),
        "sprint_plan": SprintPlanOutput(sprints=[SprintDefinition(goal="Notes", user_value="v", criteria=["AC-1"]),
                                                 SprintDefinition(goal="Search", user_value="v", criteria=["AC-2"])]),
        "current_sprint_index": 0,
        "escalation": {"error": "Sprint 'Notes' exhausted its 3 remediation attempts with defects still open."},
    }
    update = escalation.accept(state, {"configurable": {"thread_id": "t"}},
                               SimpleNamespace(judgement_model=_Silent(), model=None))
    assert update["stage"] == "sprint_advance"

    preview_worker.say_it_serves()
    started = preview.start(f"run-{uuid.uuid4().hex[:10]}", str(root), "accepted")

    assert started["label"] == "sprint 1"
    shown = subprocess.run(["git", "-C", str(root), "show", f"{started['commit']}:server.js"], capture_output=True,
                           text=True)
    assert "accepted as it stands" in shown.stdout


# --- the broker's verdict -----------------------------------------------------------------------------------------

validator = load("validator")


def _policy():
    return validator.Policy(workspace_volume=VOLUME, preview_network="devflow-preview", subpath_prefix="workspaces/")


@pytest.mark.skipif(not HAS_DOCKER_CLI, reason="needs the Docker command line")
def test_the_page_s_preview_passes_the_broker_and_reaches_docker(deployment, tmp_path):
    root = _workspace(deployment.workspaces / "t" / "workspace-run", PAGE, kind="browser_app", project="todo")
    argv, _ = _the_preview_s_docker_run(deployment, root)

    done, creates = run_through_the_broker(argv, _policy(), tmp_path)

    assert done.returncode == 0, done.stderr
    assert len(creates) == 1 and creates[0]["Image"] == languages.image_of(languages.language("javascript"))
    assert validator.create_problem(creates[0], _policy(), for_a_preview=True) == ""
