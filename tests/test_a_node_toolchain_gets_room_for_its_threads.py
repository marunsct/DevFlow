"""A pack whose tests run on Node gets a data limit its worker threads can start under.

Measured live: once the page built, Playwright's runner stopped at "Fatal process
out of memory: Failed to reserve virtual memory for CodeRange" in
`node::worker::Worker::Run` - every acceptance file, five seconds in all - and
the round recorded 13 criteria as not working. Under the sandbox's data limit
four Node worker threads would not start at 1 or 2 GB and ran at 3 GB: each
thread's V8 instance reserves a code range the limit counts. The Angular pack
had declared 4 GB for the same reason; no other pack had.
"""
from __future__ import annotations

import pytest

from app.stacks import contract, pack_named
from app.tools import sandbox


GIB = 1024**3


def _workspace(tmp_path, pack_name):
    contract.write(tmp_path, pack_named(pack_name), "shop", "Shop")
    return tmp_path


@pytest.fixture(autouse=True)
def _a_one_gigabyte_limit(monkeypatch):
    monkeypatch.setattr(sandbox, "MEMORY_LIMIT", "1g")


@pytest.mark.parametrize("pack, at_least", [
    pytest.param("fullstack-react-fastapi", 4 * GIB, id="a node test runner is given room for its threads"),
    pytest.param("browser-angular", 4 * GIB, id="a pack that declares more keeps it"),
])
def test_a_pack_whose_tests_run_on_node_gets_room(tmp_path, pack, at_least):
    assert sandbox._process_memory(_workspace(tmp_path, pack)) >= at_least


def test_a_toolchain_that_runs_no_node_keeps_the_configured_limit(tmp_path):
    assert sandbox._process_memory(_workspace(tmp_path, "python-http-api")) == GIB


@pytest.mark.parametrize("command", [["npx", "vitest", "run"], ["/usr/bin/node", "--test"]])
def test_a_node_command_gets_room_in_a_project_no_pack_covers(tmp_path, command):
    """Measured: a stack no pack covers (its setup replayed or written by an agent) has no pack to say its tests run on
    Node, so `npx vitest run` ran under the 1 GB limit and every worker thread died with "Failed to reserve virtual
    memory for CodeRange" (exit 133): the setup could not be proven and the locked suite could not run."""
    assert sandbox._process_memory(tmp_path, command) >= 4 * GIB


@pytest.mark.parametrize("command", [["python3", "-m", "pytest"], None])
def test_a_command_that_starts_no_node_program_keeps_the_configured_limit_in_such_a_project(tmp_path, command):
    assert sandbox._process_memory(tmp_path, command) == GIB
