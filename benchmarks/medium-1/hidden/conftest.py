"""Starts the product the way its brief says: `sh start.sh` with PORT and DATA_DIR."""

import os
import socket
import subprocess
import tempfile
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
    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.port = _free_port()
        self.url = f"http://127.0.0.1:{self.port}"
        self.process = None

    def start(self) -> None:
        env = {**os.environ, "PORT": str(self.port), "DATA_DIR": str(self.data_dir)}
        # Kept in a file: a pipe nothing reads stops a service once it has logged about 64 KB.
        self.log = tempfile.TemporaryFile()
        self.process = subprocess.Popen(
            ["sh", "start.sh"], cwd=PRODUCT, env=env,
            stdout=self.log, stderr=subprocess.STDOUT, start_new_session=True,
        )
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            try:
                if httpx.get(f"{self.url}/health", timeout=1).status_code == 200:
                    return
            except httpx.HTTPError:
                pass
            if self.process.poll() is not None:
                break
            time.sleep(0.3)
        output = self.log.seek(0) or self.log.read().decode(errors="replace") if self.process.poll() is not None else ""
        self.stop()
        pytest.fail(f"The service did not start with start.sh: {output[-1500:]}")

    def stop(self) -> None:
        if self.process and self.process.poll() is None:
            os.killpg(self.process.pid, 15)
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(self.process.pid, 9)

    def restart(self) -> None:
        self.stop()
        self.start()


@pytest.fixture(scope="session")
def service(tmp_path_factory):
    running = Service(tmp_path_factory.mktemp("medium-data"))
    running.start()
    yield running
    running.stop()


@pytest.fixture
def api(service):
    with httpx.Client(base_url=service.url, timeout=10) as client:
        yield client


def register(api, username=None, password="s3cret-pass"):
    """A new account: its username."""
    import uuid

    username = username or f"user{uuid.uuid4().hex[:8]}"
    made = api.post("/auth/register", json={"username": username, "password": password})
    assert made.status_code == 201, made.text
    return username


def log_in(api, username, password="s3cret-pass"):
    """The tokens a login gives."""
    signed = api.post("/auth/login", json={"username": username, "password": password})
    assert signed.status_code == 200, signed.text
    return signed.json()


def sign_up_and_in(api, username=None, password="s3cret-pass"):
    """A new account, signed in: (its username, the headers its requests send)."""
    username = register(api, username, password)
    return username, {"Authorization": f"Bearer {log_in(api, username, password)['access_token']}"}


def make_task(api, who, **fields):
    """A task made by `who` (headers) with `fields`; the title is made up when not given."""
    import uuid

    fields.setdefault("title", f"task {uuid.uuid4().hex[:6]}")
    made = api.post("/tasks", json=fields, headers=who)
    assert made.status_code == 201, made.text
    return made.json()
