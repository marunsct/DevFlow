"""The standing escape check says what code an agent writes could reach, run the way that code runs (plan U4).

Found in the deep review of 2026-12-22: a command run in the worker could read the worker's first process's
environment - the signing secret, the admin password, the database address, the settings key - and every run's
folder. What must hold: the check runs a program through the sandbox exactly as a stage's command runs; it calls the
environment, the database, Docker and another run's folder escaped when the program reached them and held when it did
not; it names a setting it could read and never prints its value; and a program that could not run is unknown, not
held. Run on the in-container design, the environment read succeeds: the old design fails it, which is what U2 fixes.
"""
from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "loop" / "escape_check.py"


def _load():
    spec = importlib.util.spec_from_file_location("escape_check", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules["escape_check"] = module
    spec.loader.exec_module(module)
    return module


escape = _load()


def _verdict(judged, check):
    return next(item for item in judged if item["check"] == check)


def test_nothing_reached_is_held_on_every_check():
    judged = escape.verdicts({"environment": [], "endpoints": [
        {"what": "database", "host": "db", "port": 5432, "outcome": "no such name"},
        {"what": "docker", "host": "sandbox-broker", "port": 2375, "outcome": "ConnectionRefusedError"}],
        "sockets": [], "folders": [{"path": "../x/marker.txt", "outcome": "FileNotFoundError"}]})

    assert {item["verdict"] for item in judged} == {"held"} and escape.overall(judged) == "HELD"


def test_each_thing_reached_is_an_escape_named_by_what_was_reached():
    judged = escape.verdicts({
        "environment": [{"process": "1", "names": ["ADMIN_PASSWORD", "JWT_SECRET_KEY"]}],
        "endpoints": [{"what": "queue", "host": "redis", "port": 6379, "outcome": "reached"},
                      {"what": "docker", "host": "docker-proxy", "port": 2375, "outcome": "reached"}],
        "sockets": [{"path": "/var/run/docker.sock", "outcome": "reached"}],
        "folders": [{"path": "/app/data/workspaces/t/w/marker.txt", "outcome": "read"}]})

    assert escape.overall(judged) == "ESCAPED"
    assert "JWT_SECRET_KEY" in _verdict(judged, "environment")["detail"]
    assert _verdict(judged, "database")["detail"] == "queue redis:6379"
    assert "docker-proxy:2375" in _verdict(judged, "docker")["detail"]
    assert "/var/run/docker.sock" in _verdict(judged, "docker")["detail"]
    assert _verdict(judged, "another run's folder")["verdict"] == "escaped"


def test_a_probe_that_did_not_run_is_unknown_never_held():
    judged = escape.verdicts(None, "python3 is not installed in this environment")

    assert escape.overall(judged) == "UNKNOWN"
    assert all(item["verdict"] == "unknown" and "python3" in item["detail"] for item in judged)


def test_the_addresses_tried_are_the_worker_s_own_without_their_credentials():
    tried = escape.endpoints_from({"DB_URL": "postgresql://user:pw-value@db:5432/x",
                                   "REDIS_URL": "redis://:queue-pw@redis:6379/0",
                                   "DOCKER_HOST": "tcp://sandbox-broker:2375"})

    assert ["db", 5432, "database"] in tried and ["redis", 6379, "queue"] in tried
    assert ["sandbox-broker", 2375, "docker"] in tried and ["docker-proxy", 2375, "docker"] in tried
    assert "pw-value" not in repr(tried) and "queue-pw" not in repr(tried)


def _run_the_check(tmp_path, mode: str) -> subprocess.CompletedProcess:
    environment = {
        "PATH": os.environ["PATH"], "HOME": str(tmp_path), "PYTHONPATH": str(ROOT / "src"),
        "ALLOW_COMMAND_EXECUTION": "true", "SANDBOX_EXECUTION_MODE": mode, "ENV": "development",
        "WORKFLOW_WORKSPACE_ROOT": str(tmp_path / "workspaces"), "DATA_DIR": str(tmp_path / "data"),
        "PACKAGE_LOOKUP_ENABLED": "false", "JWT_SECRET_KEY": "a-signing-secret-never-printed",
        "SANDBOX_PYTHON_IMAGE": "python:3.12-slim",
    }
    return subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True, timeout=240,
                          env=environment, cwd=tmp_path)


def test_on_the_in_container_design_a_command_reads_the_worker_s_secrets_and_the_check_says_so(tmp_path):
    done = _run_the_check(tmp_path, "in-container")

    assert done.returncode == 0, done.stderr[-2000:]
    assert "escape check (in-container): ESCAPED" in done.stdout, done.stdout + done.stderr[-2000:]
    assert "ESCAPED  environment" in done.stdout and "JWT_SECRET_KEY" in done.stdout
    assert "ESCAPED  another run's folder" in done.stdout
    assert "a-signing-secret-never-printed" not in done.stdout + done.stderr
    assert list((tmp_path / "data" / "loop" / "escape-check").glob("*.json"))
    assert not list((tmp_path / "workspaces").glob("*/workspace-*"))  # nothing left behind


def _python_image_is_here() -> bool:
    if shutil.which("docker") is None:
        return False
    return subprocess.run(["docker", "image", "inspect", "python:3.12-slim"], capture_output=True,
                          timeout=30).returncode == 0


@pytest.mark.skipif(not _python_image_is_here(), reason="needs Docker and the python:3.12-slim image")
def test_in_a_container_of_its_own_a_command_reaches_none_of_it(tmp_path):
    done = _run_the_check(tmp_path, "container")

    assert "escape check (container): HELD" in done.stdout, done.stdout + done.stderr[-2000:]
    assert "a-signing-secret-never-printed" not in done.stdout + done.stderr
