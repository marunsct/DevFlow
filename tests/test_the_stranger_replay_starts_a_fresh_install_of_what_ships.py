"""At release the README's start runs on a fresh checkout of what ships, installed by its own install commands (LF.2075).

Measured on a delivered Python service: the start was replayed in the run's own workspace, on the packages installed
at the start of the run, and passed. A package its framework brings had published a breaking release minutes before
the release; every fresh install took it, and every request a user made answered 500. The product was delivered.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from app import completion_verdict
from app.acceptance import stranger_replay
from app.stacks import contract, pack_named

#: A service that answers with success on the release the run installed ("1") and 500 on a newer one ("2").
_SERVER = """\
import http.server, os
resolved = open(os.path.join(".venv", "resolved.txt")).read().strip()
class Answer(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200 if resolved == "1" else 500); self.end_headers(); self.wfile.write(b"ok")
http.server.HTTPServer(("127.0.0.1", int(os.environ["PORT"])), Answer).serve_forever()
"""

_README = "# Notes\n\nStart it:\n\n```sh\nsh start.sh\n```\n"


@pytest.fixture
def started_here(monkeypatch):
    """The product's start runs as a child of this process (in-container mode), for real."""
    monkeypatch.setenv("SANDBOX_EXECUTION_MODE", "in-container")


def _a_service_installed_by_the_run(root: Path) -> Path:
    contract.write(root, pack_named("python-http-api"), "notes", "Notes")
    project = root / "notes"
    project.mkdir()
    (project / "server.py").write_text(_SERVER)
    (project / "start.sh").write_text("#!/bin/sh\nexec python3 server.py\n")
    (project / "README.md").write_text(_README)
    (project / "requirements.txt").write_text("framework>=1\n")
    (project / ".venv").mkdir()
    (project / ".venv" / "resolved.txt").write_text("1\n")
    return project


class _Registry:
    """The install edge: each install command run, and what it resolves into the folder it ran in."""

    def __init__(self, root: Path, resolves: str = "2", answer: dict | None = None):
        self.root, self.resolves, self.answer, self.ran = root, resolves, answer, []

    def __call__(self, argv, category, where):
        self.ran.append((list(argv), category, where))
        if self.answer is not None:
            return self.answer
        venv = self.root / where / ".venv"
        venv.mkdir(parents=True, exist_ok=True)
        (venv / "resolved.txt").write_text(self.resolves + "\n")
        return {"returncode": 0, "stdout": "", "stderr": ""}


def test_a_product_that_breaks_on_what_a_fresh_install_resolves_today_is_a_gap_that_blocks(tmp_path, started_here):
    _a_service_installed_by_the_run(tmp_path)
    registry = _Registry(tmp_path)

    gaps = stranger_replay.what_a_stranger_finds(tmp_path, runner=registry)

    assert len(gaps) == 1, gaps
    assert gaps[0].startswith(stranger_replay.STRANGER_REPLAY_FAILS + stranger_replay.README_START_FAILS)
    assert "answered 500" in gaps[0] and "fresh checkout" in gaps[0]
    assert completion_verdict.is_blocking(gaps[0])
    # The product's own install commands ran, with an install's network, in a checkout without the run's installs.
    assert [argv[:3] for argv, _, _ in registry.ran][-1] == [".venv/bin/python", "-m", "pip"]
    assert {category for _, category, _ in registry.ran} == {"install"}
    # Nothing of the checkout is left in the workspace to ship.
    assert list(tmp_path.rglob("server.py")) == [tmp_path / "notes" / "server.py"]


def test_a_product_that_serves_on_a_fresh_install_adds_no_gap(tmp_path, started_here):
    _a_service_installed_by_the_run(tmp_path)

    assert stranger_replay.what_a_stranger_finds(tmp_path, runner=_Registry(tmp_path, resolves="1")) == []


def test_an_install_that_fails_on_a_fresh_checkout_is_a_gap_that_blocks(tmp_path, started_here):
    _a_service_installed_by_the_run(tmp_path)
    refused = {"returncode": 1, "stdout": "",
               "stderr": "ERROR: No matching distribution found for framework==9.9"}

    gaps = stranger_replay.what_a_stranger_finds(tmp_path, runner=_Registry(tmp_path, answer=refused))

    assert len(gaps) == 1, gaps
    assert gaps[0].startswith(stranger_replay.STRANGER_REPLAY_FAILS + stranger_replay.FRESH_INSTALL_FAILS)
    assert "No matching distribution found for framework==9.9" in gaps[0]
    assert completion_verdict.is_blocking(gaps[0])


def test_a_fresh_install_the_sandbox_did_not_run_leaves_the_start_to_the_workspace(tmp_path, started_here):
    _a_service_installed_by_the_run(tmp_path)
    answer = {"error": "Command execution is disabled."}

    assert stranger_replay.what_a_stranger_finds(tmp_path, runner=_Registry(tmp_path, answer=answer)) == []


#: What installs printed when the replay's own network cut a fetch off: a native module's build fetching its runtime's
#: headers through the egress proxy (recorded on a guestbook service, 9 of 9 hidden tests, "not deliverable"), a
#: package index behind a proxy that refused the tunnel, a toolchain's download, and a host that could not be resolved.
_CUT_OFF = {
    "a native build's fetch cancelled": (
        "npm error gyp http GET https://nodejs.org/download/release/v24.21.0/node-v24.21.0-headers.tar.gz\n"
        "npm error gyp WARN install got an error, rolling back install\n"
        "npm error gyp ERR! configure error\n"
        "npm error gyp ERR! stack Error: Request was cancelled.\n"
        "npm error gyp ERR! stack at makeAppropriateNetworkError (/usr/lib/node_modules/npm/node_modules/undici/lib/"
        "web/fetch/response.js:450:38)\n"
        "npm error gyp ERR! not ok\n"),
    "a proxy refused the tunnel": (
        "WARNING: Retrying (Retry(total=0)) after connection broken by 'ProxyError('Cannot connect to proxy.', "
        "OSError('Tunnel connection failed: 403 Forbidden'))': /simple/framework/\n"
        "ERROR: Could not find a version that satisfies the requirement framework>=1\n"),
    "a download could not connect": (
        "error: failed to download from `https://static.example.org/dist/channel.toml`\n"
        "Caused by: curl: (7) Failed to connect to static.example.org port 443 after 3 ms: Connection refused\n"),
    "a host not resolved": "WARNING: Retrying ... Temporary failure in name resolution\n",
}


@pytest.mark.parametrize("printed", list(_CUT_OFF.values()), ids=list(_CUT_OFF))
def test_an_install_the_replay_s_own_network_cut_off_is_not_checked_and_blocks_nothing(tmp_path, started_here,
                                                                                         printed):
    """The fresh install failed only because the replay's network refused a fetch it needed, so the release ruled a
    product that passed every hidden test "not deliverable". A fetch cut off by the network says nothing about the
    product: the start is replayed in the workspace, and the reader is told the fresh install was not checked."""
    _a_service_installed_by_the_run(tmp_path)
    answer = {"returncode": 1, "stdout": "", "network": "bridge", "stderr": printed}

    gaps = stranger_replay.what_a_stranger_finds(tmp_path, runner=_Registry(tmp_path, answer=answer))

    assert len(gaps) == 1, gaps
    assert gaps[0].startswith("Not checked whether the product installs on a fresh checkout of what ships")
    assert "network" in gaps[0]
    assert not completion_verdict.is_blocking(gaps[0])
    assert completion_verdict.verdict(gaps) == completion_verdict.DELIVERED


def test_a_native_build_s_cut_off_fetch_names_what_it_was_fetching(tmp_path, started_here):
    _a_service_installed_by_the_run(tmp_path)
    answer = {"returncode": 1, "stdout": "", "network": "bridge", "stderr": _CUT_OFF["a native build's fetch cancelled"]}

    [note] = stranger_replay.what_a_stranger_finds(tmp_path, runner=_Registry(tmp_path, answer=answer))

    assert note.startswith("Not checked whether the product installs")
    assert "while fetching https://nodejs.org/download/release/v24.21.0/node-v24.21.0-headers.tar.gz" in note


@pytest.mark.parametrize("printed", [
    "ERROR: No matching distribution found for framework==9.9",
    "Error: connect ECONNREFUSED 127.0.0.1:5432\n    at TCPConnectWrap.afterConnect\nnpm error code 1",
], ids=["no such release", "the product's own install script reached for this machine"])
def test_an_install_that_fails_for_the_product_still_blocks(tmp_path, started_here, printed):
    _a_service_installed_by_the_run(tmp_path)
    answer = {"returncode": 1, "stdout": "", "network": "bridge", "stderr": printed}

    gaps = stranger_replay.what_a_stranger_finds(tmp_path, runner=_Registry(tmp_path, answer=answer))

    assert len(gaps) == 1 and gaps[0].startswith(stranger_replay.STRANGER_REPLAY_FAILS + stranger_replay.FRESH_INSTALL_FAILS)
    assert completion_verdict.is_blocking(gaps[0])
