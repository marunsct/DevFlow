"""Starts the service the way its brief says (`sh start.sh` with `PORT` and `DATA_DIR`) and talks to it over HTTP.

The same file is in `hidden/` and `quality/`. The brief names every route, field and status code, so the tests use
them as written. The service's output goes to a file, never to a pipe nobody reads (a pipe that fills stops a chatty
service answering: benchmarks/README.md, "Rig hazard"). The service counts as up once it answers anything on its port;
a product without `start.sh`, or one that never answers, fails every test with "rig could not ...".
"""

from __future__ import annotations

import os
import socket
import subprocess
import time
from pathlib import Path

import httpx
import pytest

PRODUCT = Path(os.environ["PRODUCT_DIR"])


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class Service:
    def __init__(self, data_dir: Path, log: Path) -> None:
        self.data_dir = data_dir
        self.log = log
        self.port = _free_port()
        self.url = f"http://127.0.0.1:{self.port}"
        self.process = None

    def start(self) -> None:
        if not (PRODUCT / "start.sh").is_file():
            pytest.fail(f"rig could not find start.sh in {PRODUCT}")
        env = {**os.environ, "PORT": str(self.port), "HOST": "127.0.0.1", "DATA_DIR": str(self.data_dir)}
        with self.log.open("ab") as out:
            self.process = subprocess.Popen(["sh", "start.sh"], cwd=PRODUCT, env=env, stdout=out,
                                            stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            try:
                httpx.get(self.url + "/", timeout=1)
                return
            except httpx.HTTPError:
                pass
            if self.process.poll() is not None:
                break
            time.sleep(0.3)
        self.stop()
        output = self.log.read_text(errors="replace")[-1500:] if self.log.is_file() else ""
        pytest.fail(f"rig could not reach the service started by start.sh: {output}")

    def stop(self) -> None:
        if self.process and self.process.poll() is None:
            os.killpg(self.process.pid, 15)
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(self.process.pid, 9)
                self.process.wait(timeout=10)

    def restart(self) -> None:
        self.stop()
        self.start()


@pytest.fixture(scope="session")
def service(tmp_path_factory):
    data = tmp_path_factory.mktemp("service-data")
    running = Service(data, data.parent / "service-output.log")
    running.start()
    yield running
    running.stop()


@pytest.fixture
def api(service):
    with httpx.Client(base_url=service.url, timeout=10) as client:
        yield client
