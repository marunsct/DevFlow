"""The deployment's compose files, read together by Docker Compose, lay the stack out as intended (U2, U6, LF.2357).

Found in the deep review of 2026-12-22 and on the live app: the worker reached Docker through a socket proxy that
passed any create, product previews could not start while commands ran in the worker, and the production file left
the app trusting no proxy, so behind Caddy everyone shared one address and one sign-in limit. What must hold, read
from `docker compose config` (the files as Docker will run them):

- default stack: the worker reaches Docker only through the sandbox broker, which enforces, knows the preview network
  and the workspace folder, sits on an internal network with only the worker, and mounts the socket nowhere else;
- with docker-compose.sandbox.yml: commands run in containers, a fetching command's network is internal with only the
  egress proxy on it, and the broker passes no command container on the open `bridge`;
- with docker-compose.prod.yml: nothing but Caddy is published, on 80 and 443; Caddy and the app share a network of
  their own and the app trusts forwarded addresses from that subnet alone; app and worker run in production mode.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

pytestmark = pytest.mark.skipif(shutil.which("docker") is None, reason="needs Docker Compose to read the files")


def _config(*files: str) -> dict:
    arguments = [part for name in files for part in ("-f", name)]
    environment = {key: value for key, value in os.environ.items() if not key.startswith("COMPOSE_")}
    environment.update({"REDIS_PASSWORD": "a-test-value", "COMPOSE_PROJECT_NAME": "langchain"})
    done = subprocess.run(["docker", "compose", "--env-file", os.devnull, *arguments, "config", "--format", "json"],
                          cwd=ROOT, capture_output=True, text=True, timeout=60, env=environment)
    assert done.returncode == 0, done.stderr[-1000:]
    return json.loads(done.stdout)


def _socket_mounts(service: dict) -> list:
    return [v for v in service.get("volumes") or [] if "docker.sock" in str(v.get("source", ""))]


def test_the_default_stack_reaches_docker_only_through_the_broker():
    config = _config("docker-compose.yml")
    services, worker, broker = config["services"], config["services"]["worker"], config["services"]["sandbox-broker"]

    assert worker["environment"]["DOCKER_HOST"] == "tcp://sandbox-broker:2375"
    assert worker["environment"]["SANDBOX_WORKSPACE_VOLUME"] == "langchain_appdata"
    assert [name for name, service in services.items() if _socket_mounts(service)] == ["sandbox-broker"]
    assert broker["environment"]["BROKER_ENFORCE"] == "1"
    assert broker["environment"]["BROKER_PREVIEW_NETWORK"] == config["networks"]["preview"]["name"]
    assert broker["environment"]["BROKER_SUBPATH_PREFIX"] == "workspaces/"
    assert broker["read_only"] is True and broker["cap_drop"] == ["ALL"]
    assert set(broker["networks"]) == {"sandbox-broker"} and config["networks"]["sandbox-broker"]["internal"] is True
    assert [name for name, service in services.items() if "sandbox-broker" in (service.get("networks") or {})] \
        == ["sandbox-broker", "worker"]
    assert "preview" in services["app"]["networks"]  # the app proxies to a preview on its network


def test_the_sandbox_file_runs_commands_in_containers_and_fetches_only_through_the_egress_proxy():
    config = _config("docker-compose.yml", "docker-compose.sandbox.yml")
    services, worker = config["services"], config["services"]["worker"]

    assert worker["environment"]["SANDBOX_EXECUTION_MODE"] == "container"
    network = worker["environment"]["SANDBOX_INSTALL_NETWORK"]
    assert worker["environment"]["SANDBOX_INSTALL_PROXY"] == "http://sandbox-egress:3128"
    internal = next(key for key, value in config["networks"].items() if value.get("name") == network)
    assert config["networks"][internal]["internal"] is True
    assert [name for name, service in services.items() if internal in (service.get("networks") or {})] \
        == ["sandbox-egress"]
    assert "default" not in services["sandbox-egress"]["networks"]  # never beside the database and the queue
    assert services["sandbox-broker"]["environment"]["BROKER_ALLOWED_NETWORKS"].split(",") == ["none", network]
    assert "docker-proxy" not in services


def test_the_production_file_publishes_only_tls_and_trusts_only_its_own_proxy():
    config = _config("docker-compose.yml", "docker-compose.prod.yml")
    services = config["services"]

    published = {name: sorted({p["published"] for p in service.get("ports") or []})
                 for name, service in services.items() if service.get("ports")}
    assert published == {"proxy": ["443", "80"]}
    edge = config["networks"]["edge"]["ipam"]["config"][0]["subnet"]
    assert services["app"]["environment"]["TRUSTED_PROXIES"] == edge
    assert set(services["proxy"]["networks"]) == {"edge"} and "edge" in services["app"]["networks"]
    assert [name for name, service in services.items() if "edge" in (service.get("networks") or {})] \
        == ["app", "proxy"]
    assert services["app"]["environment"]["ENV"] == services["worker"]["environment"]["ENV"] == "production"
    assert services["proxy"]["cap_drop"] == ["ALL"] and services["proxy"]["cap_add"] == ["NET_BIND_SERVICE"]
    assert "reverse_proxy app:8000" in (ROOT / "deploy" / "Caddyfile").read_text()
