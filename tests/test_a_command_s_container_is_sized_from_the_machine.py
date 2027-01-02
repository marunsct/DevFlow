"""A command's own container is given what the machine can spare, and a command is refused only for the machine's memory.

Measured with six to eight runs live. A test that grew without end had a 4 GB limit on a machine with 2 GB free, so it
never met its limit: the kernel killed another run's page tests instead, which were at 620 MB. And three commands of one
run were refused because the worker, which holds only their client, was at 6.9 of its 8 GB.
"""
from __future__ import annotations

import subprocess

import pytest

from app.acceptance import unmeasured
from app.stacks import contract, pack_named
from app.tools import resources, sandbox
from app.tools.resources import ResourceState

MIB = 1024**2
GIB = 1024**3


def a_state(total: int, free: int) -> ResourceState:
    return ResourceState(total, total - free, None, 0, 2, None)


@pytest.fixture()
def run(tmp_path, monkeypatch):
    """Runs `npm test` in its own container; `docker` is a recording stand-in. Returns (the command's docker argv, the answer)."""
    monkeypatch.setenv("ALLOW_COMMAND_EXECUTION", "true")
    monkeypatch.setenv("SANDBOX_EXECUTION_MODE", "container")
    monkeypatch.setattr(sandbox, "MEMORY_LIMIT", "1g")
    monkeypatch.setattr(sandbox, "_docker_binary", lambda: "docker")
    monkeypatch.setattr(resources, "ROOM_WAIT_SECONDS", 0.0)
    contract.write(tmp_path, pack_named("fullstack-react-express"), "shop", "Shop")
    (tmp_path / "shop").mkdir()

    def go(*, free: int = 8 * GIB, worker_free: int = 6 * GIB, others: int = 0, ends=(0, "", ""), harness: bool = False):
        ran: list[list[str]] = []

        def docker(argv, *_a, **_k):
            ran.append(list(argv))
            return subprocess.CompletedProcess(argv, *ends)

        monkeypatch.setattr(sandbox.subprocess, "run", docker)
        monkeypatch.setattr(resources, "read_machine_state", lambda: a_state(14 * GIB, free))
        monkeypatch.setattr(resources, "read_resource_state", lambda: a_state(8 * GIB, worker_free))
        monkeypatch.setattr(resources, "commands_running", lambda: others)
        answer = sandbox.SandboxExecutor.execute(["npm", "test"], str(tmp_path), "testing_specialist", "test", None,
                                                 "shop", for_the_harness=harness)
        return [argv for argv in ran if argv[1] == "run"][-1:], answer

    return go


def option(argv: list[str], name: str) -> str:
    return argv[argv.index(name) + 1]


def heap(argv: list[str]) -> int:
    return next(int(part.rsplit("=", 1)[1]) for part in argv if part.startswith("NODE_OPTIONS="))


def test_a_command_with_the_machine_to_itself_gets_what_its_toolchain_needs(run):
    (argv,), _ = run(free=8 * GIB)

    assert option(argv, "--memory") == option(argv, "--memory-swap") == "4096m"


def test_a_limit_is_less_than_the_machine_has_free(run):
    (argv,), _ = run(free=3 * GIB)

    assert int(option(argv, "--memory").rstrip("m")) < 3 * 1024


def test_each_command_already_running_leaves_less_for_the_next():
    machine = a_state(14 * GIB, 4 * GIB)

    assert resources.container_limit(4 * GIB, GIB, 6, machine) < resources.container_limit(4 * GIB, GIB, 0, machine)


def test_a_command_never_gets_less_than_the_operator_s_limit(run):
    (argv,), _ = run(free=GIB, others=8)

    assert option(argv, "--memory") == "1024m"


def test_a_full_worker_refuses_no_command_that_runs_elsewhere(run):
    ran, answer = run(free=6 * GIB, worker_free=64 * MIB)

    assert len(ran) == 1 and answer["returncode"] == "0"
    assert heap(ran[0]) >= 1024, "its heaps are a share of its own container, not of what the worker has left"


def test_a_full_machine_starts_nothing_and_says_whose_memory_is_short(run):
    ran, answer = run(free=300 * MIB, harness=True)

    assert ran == []
    assert "free on the machine" in answer["error"] and unmeasured.why(answer)


def test_a_command_waits_for_the_machine_to_have_room():
    frees = iter([200 * MIB, 300 * MIB, 4 * GIB])
    slept: list[float] = []

    viable, _, state = resources.wait_for_room(lambda: a_state(14 * GIB, next(frees)), 30, slept.append)

    assert viable and state.headroom == 4 * GIB and len(slept) == 2


def test_a_command_ended_for_its_memory_says_so_to_its_own_run(run):
    _, answer = run(free=8 * GIB, ends=(137, "12 tests so far", ""), harness=True)

    assert "4096 MB" in answer["error"] and "12 tests so far" in answer["stdout"]
    assert not unmeasured.why(answer), "it had the room its toolchain needs: the growth is the product's or its tests'"


def test_a_measurement_ended_at_a_limit_the_machine_lowered_judges_nothing(run):
    _, answer = run(free=GIB, ends=(137, "", ""), harness=True)

    assert unmeasured.why(answer)


def test_the_commands_running_now_are_counted_by_their_clients(tmp_path):
    for pid, argv in {"10": ["docker", "run", "--rm", "--name", "sandbox-0123456789ab", "node"],
                      "11": ["/usr/bin/docker", "run", "--rm", "--name", "sandbox-ba9876543210", "node"],
                      "12": ["docker", "kill", "sandbox-0123456789ab"], "13": ["python", "-m", "celery"]}.items():
        (tmp_path / pid).mkdir()
        (tmp_path / pid / "cmdline").write_bytes(b"\0".join(part.encode() for part in argv) + b"\0")
    (tmp_path / "uptime").write_text("1 1")

    assert resources.commands_running(tmp_path) == 2


def test_a_command_that_prints_without_end_does_not_grow_the_process_that_reads_it(tmp_path, monkeypatch):
    """The client of a command's container is read in pieces, and its head and tail are kept (M2.5)."""
    client = tmp_path / "docker"
    client.write_text("#!/bin/sh\n[ \"$1\" = run ] || exit 0\necho first\nhead -c 60000000 /dev/zero | tr '\\0' 'x'\necho\necho last\n")
    client.chmod(0o755)
    monkeypatch.setenv("ALLOW_COMMAND_EXECUTION", "true")
    monkeypatch.setenv("SANDBOX_EXECUTION_MODE", "container")
    monkeypatch.setattr(sandbox, "_docker_binary", lambda: str(client))
    held: list[int] = []
    truncate = sandbox._truncate
    monkeypatch.setattr(sandbox, "_truncate", lambda text, *a, **k: held.append(len(text)) or truncate(text, *a, **k))
    (tmp_path / "work").mkdir()

    answer = sandbox.SandboxExecutor.execute(["npm", "test"], str(tmp_path / "work"), "testing_specialist", "test")

    assert max(held) < 10_000_000
    assert "first" in answer["stdout"] and "last" in answer["stdout"]
