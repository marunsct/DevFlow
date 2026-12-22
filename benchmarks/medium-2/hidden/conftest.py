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
    running = Service(tmp_path_factory.mktemp("shop-data"))
    running.start()
    yield running
    running.stop()


@pytest.fixture
def api(service):
    with httpx.Client(base_url=service.url, timeout=10) as client:
        yield client


@pytest.fixture
def fresh_api(tmp_path):
    """A service of its own with no data in it, for a test that reads shop-wide totals."""
    running = Service(tmp_path / "fresh-data")
    running.data_dir.mkdir()
    running.start()
    try:
        with httpx.Client(base_url=running.url, timeout=10) as client:
            yield client
    finally:
        running.stop()


def register(api, role, username=None, password="s3cret-pass"):
    """A new account with `role`: its username."""
    import uuid

    username = username or f"user{uuid.uuid4().hex[:8]}"
    made = api.post("/auth/register", json={"username": username, "password": password, "role": role})
    assert made.status_code == 201, made.text
    return username


def log_in(api, username, password="s3cret-pass"):
    """The tokens a login gives."""
    signed = api.post("/auth/login", json={"username": username, "password": password})
    assert signed.status_code == 200, signed.text
    return signed.json()


def sign_up_and_in(api, role="manager", username=None, password="s3cret-pass"):
    """A new account, signed in: (its username, the headers its requests send)."""
    username = register(api, role, username, password)
    return username, {"Authorization": f"Bearer {log_in(api, username, password)['access_token']}"}


def make_product(api, manager, **fields):
    """A product a manager adds; SKU and name made up when not given."""
    import uuid

    code = uuid.uuid4().hex[:8]
    body = {"sku": f"SKU-{code}", "name": f"product {code}", "category": "general", "price_cents": 250,
            "stock": 10, "reorder_level": 2, **fields}
    made = api.post("/products", json=body, headers=manager)
    assert made.status_code == 201, made.text
    return made.json()


def place_order(api, who, lines, customer="Ada Shopper"):
    """The answer to placing an order of `lines`, given as (product, quantity) pairs."""
    body = {"customer": customer, "lines": [{"product_id": p["id"], "quantity": q} for p, q in lines]}
    return api.post("/orders", json=body, headers=who)


def product(api, who, product_id):
    """The product as the catalogue lists it now."""
    found = [p for p in api.get("/products", headers=who).json() if p["id"] == product_id]
    assert len(found) == 1, found
    return found[0]
