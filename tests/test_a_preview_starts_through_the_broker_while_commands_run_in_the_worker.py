"""A product preview starts through the sandbox broker while product commands still run in the worker (LF.2357).

Found on the live app: with previews on, a start answered "this deployment's worker runs commands in itself
(SANDBOX_EXECUTION_MODE is not container)". A preview needs Docker, not container mode for every command: a worker
whose commands run in itself, and which reaches Docker through the broker, serves previews. What must hold: the app
accepts the start on that worker's word; the worker's `docker run` puts the product on the preview network with the
sandbox's restrictions and only its scratch copy mounted; and the broker passes exactly that create, while refusing
a preview-named container on another network, a command's container on the preview network, a mount of the
volume's other data, and a listing of every container.

Docker is stood in for at its edge: a `docker` program on PATH that records its arguments; and, where the host has
the real Docker command line, that command line sends the recorded `docker run` to the broker, in front of a fake
Docker socket, so the body the broker judges is the one Docker would get.
"""
from __future__ import annotations

import json
import os
import stat
import subprocess
import uuid
from pathlib import Path

import pytest

from app.server import preview, preview_worker
from tests.docker_behind_the_broker import HAS_DOCKER_CLI, load, run_through_the_broker

VOLUME = "langchain_appdata"


def _git(root, *args):
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def _workspace(root: Path) -> Path:
    root.mkdir(parents=True)
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "h@example.com")
    _git(root, "config", "user.name", "harness")
    (root / "start.sh").write_text("node server.js\n")
    (root / "server.js").write_text("// the product\n")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "Sprint 1")
    _git(root, "tag", "sprint-1")
    return root


def _a_docker_program(folder: Path, answers_version: bool) -> Path:
    """A `docker` on PATH: answers `version` (or not) and records every other call's arguments, one JSON line each."""
    folder.mkdir(parents=True, exist_ok=True)
    calls = folder / "calls.jsonl"
    program = folder / "docker"
    program.write_text(
        "#!/usr/bin/env python3\n"
        "import json, sys\n"
        "if sys.argv[1:2] == ['version']:\n"
        f"    print('27.0.0') if {answers_version!r} else sys.stderr.write('Cannot connect to the Docker daemon\\n')\n"
        f"    sys.exit(0 if {answers_version!r} else 1)\n"
        f"open({str(calls)!r}, 'a').write(json.dumps(sys.argv[1:]) + '\\n')\n"
        "print('f' * 64)\n"
    )
    program.chmod(program.stat().st_mode | stat.S_IXUSR)
    return calls


@pytest.fixture
def deployment(tmp_path, monkeypatch):
    """The live layout: previews on, the worker's commands in itself, the data volume named, Docker reached by a
    program on PATH."""
    data = tmp_path / "data"
    monkeypatch.setenv("PRODUCT_PREVIEW", "on")
    monkeypatch.setenv("PRODUCT_PREVIEW_NETWORK", "devflow-preview")
    monkeypatch.setenv("SANDBOX_EXECUTION_MODE", "in-container")
    monkeypatch.setenv("WORKFLOW_WORKSPACE_ROOT", str(data / "workspaces"))
    monkeypatch.setenv("SANDBOX_VOLUME_ROOT", str(data))
    monkeypatch.setenv("SANDBOX_WORKSPACE_VOLUME", VOLUME)
    monkeypatch.delenv("PRODUCT_PREVIEW_ORIGIN", raising=False)
    from app.server.redis_client import get_redis_client

    get_redis_client().delete("devflow:preview:worker")
    return data


def _with_docker(monkeypatch, tmp_path, answers_version: bool) -> Path:
    calls = _a_docker_program(tmp_path / f"bin-{uuid.uuid4().hex[:6]}", answers_version)
    monkeypatch.setenv("PATH", f"{calls.parent}{os.pathsep}{os.environ['PATH']}")
    return calls


def test_a_worker_running_commands_in_itself_that_reaches_docker_starts_a_preview(deployment, tmp_path, monkeypatch):
    calls = _with_docker(monkeypatch, tmp_path, answers_version=True)
    root = _workspace(deployment / "workspaces" / "t" / "workspace-run")
    run_id = f"run-{uuid.uuid4().hex[:10]}"

    preview_worker.say_it_serves()
    state = preview.start(run_id, str(root), "accepted")
    preview_worker.start({"run_id": run_id, "instance": state["instance"]})

    argv = json.loads(calls.read_text().splitlines()[0])
    assert argv[:2] == ["run", "-d"]
    assert argv[argv.index("--name") + 1] == preview.container_name(run_id, state["instance"])
    assert argv[argv.index("--network") + 1] == "devflow-preview"
    mount = argv[argv.index("--mount") + 1]
    assert mount.startswith(f"type=volume,src={VOLUME},dst=/workspace,volume-subpath=workspaces/.previews/")
    assert "--cap-drop" in argv and "--read-only" in argv
    assert (preview.read(run_id) or {}).get("running") is True


def test_a_worker_that_cannot_reach_docker_is_refused_a_preview_and_says_why(deployment, tmp_path, monkeypatch):
    _with_docker(monkeypatch, tmp_path, answers_version=False)
    root = _workspace(deployment / "workspaces" / "t" / "workspace-run")

    preview_worker.say_it_serves()
    with pytest.raises(preview.PreviewRefused) as refused:
        preview.start(f"run-{uuid.uuid4().hex[:10]}", str(root), "accepted")

    assert refused.value.status == 409 and "Docker" in str(refused.value)


# --- the broker's verdict -----------------------------------------------------------------------------------------

validator = load("validator")


def _policy(**kwargs):
    return validator.Policy(workspace_volume=VOLUME, preview_network="devflow-preview", subpath_prefix="workspaces/",
                            **kwargs)


def _preview_create(**changes) -> dict:
    """The body the Docker command line sends for the preview's `docker run -d` (as captured from it)."""
    body = {
        "User": "1000:1000", "AttachStdout": False, "AttachStderr": False, "Image": "harness-sandbox-python:pw1.64.0",
        "Cmd": ["/bin/sh", "-c", "true"], "Entrypoint": None, "Labels": {"devflow.preview": "1"},
        "HostConfig": {
            "NetworkMode": "devflow-preview", "AutoRemove": True, "CapDrop": ["ALL"], "SecurityOpt": ["no-new-privileges"],
            "ReadonlyRootfs": True, "Tmpfs": {"/tmp": "rw,noexec,nosuid,size=256m"}, "Memory": 1073741824,
            "MemorySwap": 1073741824, "NanoCpus": 2000000000, "PidsLimit": 512,
            "RestartPolicy": {"Name": "no"}, "LogConfig": {"Type": "", "Config": {}},
            "Mounts": [{"Type": "volume", "Source": VOLUME, "Target": "/workspace",
                        "VolumeOptions": {"Subpath": "workspaces/.previews/0123456789ab-89abcdef01234567"}}],
        },
        "NetworkingConfig": {"EndpointsConfig": {"devflow-preview": {}}},
    }
    for path, value in changes.items():
        target = body
        keys = path.split("__")
        for key in keys[:-1]:
            target = target[key]
        target[keys[-1]] = value
    return body


PREVIEW_NAME = "devflow-preview-0123456789ab-89abcdef"


def _decide(body: dict, name: str = PREVIEW_NAME, policy=None):
    return validator.decide("POST", f"/v1.47/containers/create?name={name}", json.dumps(body).encode(),
                            policy or _policy())


def test_the_preview_s_own_create_passes_the_broker():
    assert _decide(_preview_create()).allowed


def test_a_preview_in_any_image_the_language_table_names_passes_the_broker():
    """A preview runs in its pack's language's image when its pack names none (LF.2361): each must pass."""
    from app.stacks import languages

    images = {languages.image_of(row) for row in languages.LANGUAGES} - {None}
    assert images
    for image in sorted(images):
        assert _decide(_preview_create(Image=image)).allowed, image


@pytest.mark.parametrize("changes", [
    {"HostConfig__NetworkMode": "bridge", "NetworkingConfig__EndpointsConfig": {"bridge": {}}},
    {"HostConfig__NetworkMode": "langchain_default", "NetworkingConfig__EndpointsConfig": {"langchain_default": {}}},
    {"HostConfig__Binds": ["/:/host"]},
    {"HostConfig__Privileged": True},
    {"HostConfig__Mounts": [{"Type": "volume", "Source": VOLUME, "Target": "/workspace",
                             "VolumeOptions": {"Subpath": "workspaces/t/workspace-run"}}]},
    {"HostConfig__Mounts": [{"Type": "volume", "Source": VOLUME, "Target": "/workspace",
                             "VolumeOptions": {"Subpath": "transcripts"}}]},
])
def test_a_preview_create_wider_than_a_preview_s_is_refused(changes):
    assert _decide(_preview_create(**changes)).allowed is False


def test_no_preview_passes_where_no_preview_network_is_set():
    assert _decide(_preview_create(), policy=validator.Policy(workspace_volume=VOLUME)).allowed is False


def test_a_command_s_container_never_joins_the_preview_network():
    body = _preview_create(Labels={})
    body["HostConfig"]["Mounts"][0]["VolumeOptions"]["Subpath"] = "workspaces/t/workspace-run"
    policy = _policy(allowed_networks=("none", "bridge", "devflow-preview"))
    assert _decide(body, name="sandbox-0123456789ab", policy=policy).allowed is False
    body["HostConfig"]["NetworkMode"] = "none"
    body["NetworkingConfig"] = {"EndpointsConfig": {"none": {}}}
    assert _decide(body, name="sandbox-0123456789ab", policy=policy).allowed


def test_a_command_s_mount_of_the_volume_s_other_data_is_refused():
    body = _preview_create(Labels={}, HostConfig__NetworkMode="none", NetworkingConfig__EndpointsConfig={"none": {}})
    for subpath, allowed in [("workspaces/t/workspace-run", True), ("workspaces/t/workspace-run/app", True),
                             ("workspaces/t", False), ("uploads/t/a", False), ("workspaces/.previews/x", False)]:
        body["HostConfig"]["Mounts"][0]["VolumeOptions"]["Subpath"] = subpath
        assert _decide(body, name="sandbox-0123456789ab").allowed is allowed, subpath


@pytest.mark.parametrize("filters, allowed", [
    ({"label": {"devflow.preview=1": True}}, True),
    ({"name": {"^sandbox-": True}}, True),
    ({}, False),
    ({"label": {"com.docker.compose.project=langchain": True}}, False),
    ({"name": {"langchain": True}}, False),
])
def test_a_container_listing_passes_only_as_the_worker_s_sweeps_ask_it(filters, allowed):
    target = "/v1.47/containers/json" + (f"?filters={json.dumps(filters)}" if filters else "")
    assert validator.decide("GET", target, b"", _policy()).allowed is allowed


@pytest.mark.parametrize("method, call", [("POST", "kill"), ("GET", "json")])
def test_a_preview_container_may_be_stopped_and_inspected(method, call):
    assert validator.decide(method, f"/v1.47/containers/{PREVIEW_NAME}/{call}", b"", _policy()).allowed


# --- the real command line against the broker ----------------------------------------------------------------------

@pytest.mark.skipif(not HAS_DOCKER_CLI, reason="needs the Docker command line")
def test_the_preview_s_docker_run_passes_the_broker_and_reaches_docker(deployment, tmp_path, monkeypatch):
    calls = _with_docker(monkeypatch, tmp_path, answers_version=True)
    root = _workspace(deployment / "workspaces" / "t" / "workspace-run")
    run_id = f"run-{uuid.uuid4().hex[:10]}"
    preview_worker.say_it_serves()
    state = preview.start(run_id, str(root), "accepted")
    preview_worker.start({"run_id": run_id, "instance": state["instance"]})
    argv = json.loads(calls.read_text().splitlines()[0])

    done, creates = run_through_the_broker(argv, _policy(), tmp_path)

    assert done.returncode == 0, done.stderr
    assert len(creates) == 1 and creates[0]["HostConfig"]["NetworkMode"] == "devflow-preview"
    assert validator.create_problem(creates[0], _policy(), for_a_preview=True) == ""
