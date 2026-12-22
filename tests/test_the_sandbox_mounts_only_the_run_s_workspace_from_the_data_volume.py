"""Container mode mounts only the run's workspace, as a sub-path of the data volume (LR.30).

Found in the launch review: the workspace lives in the worker's named data volume, a path the host's Docker does not
have, so container mode could not mount it and every command ran inside the worker, beside its secrets and data.
"""
from __future__ import annotations

from app.tools import sandbox

WS = "/app/data/workspaces/default/workspace-run-x"


def test_a_named_volume_is_mounted_by_its_sub_path(monkeypatch):
    monkeypatch.setenv("SANDBOX_WORKSPACE_VOLUME", "langchain_appdata")
    monkeypatch.setenv("DATA_DIR", "/app/data")
    assert sandbox._workspace_mount(WS) == [
        "--mount", "type=volume,src=langchain_appdata,dst=/workspace,volume-subpath=workspaces/default/workspace-run-x"]


def test_without_a_volume_or_outside_it_the_host_path_is_bound_as_before(monkeypatch):
    monkeypatch.delenv("SANDBOX_WORKSPACE_VOLUME", raising=False)
    assert sandbox._workspace_mount(WS) == ["-v", f"{WS}:/workspace"]
    monkeypatch.setenv("SANDBOX_WORKSPACE_VOLUME", "langchain_appdata")
    assert sandbox._workspace_mount("/elsewhere/ws") == ["-v", "/elsewhere/ws:/workspace"]


def test_the_shared_deployment_file_runs_commands_in_containers_through_the_broker():
    """The socket proxy that passed any create by endpoint is gone (deep review 12-22, U1/U2): the worker's only way to
    Docker is the body-checking broker, which mounts no socket in the worker."""
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    sandbox_file = (root / "docker-compose.sandbox.yml").read_text()
    base = (root / "docker-compose.yml").read_text()
    assert "SANDBOX_EXECUTION_MODE: container" in sandbox_file
    assert "docker-proxy" not in sandbox_file and "docker-socket-proxy" not in base + sandbox_file
    assert "DOCKER_HOST: tcp://sandbox-broker:2375" in base and "SANDBOX_WORKSPACE_VOLUME:" in base
    assert "docker-cli" in (root / "Dockerfile").read_text()
