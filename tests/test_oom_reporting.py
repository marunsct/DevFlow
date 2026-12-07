"""An OOM-killed worker must say so, not look like an infrastructure fault.

Measured on one run: `npx vitest run` forked one worker per CPU, each
permitted `SANDBOX_MEMORY_LIMIT` (2 GiB) of heap by RLIMIT_DATA. The tree
reached `memory.peak = 4,294,975,488` - exactly the worker container's 4 GiB
limit - and the kernel killed the Celery workers mid-test:

    Process 'ForkPoolWorker-34' pid:22362 exited with 'signal 9 (SIGKILL)'
    Task handler raised error: WorkerLostError('Worker exited prematurely:
      signal 9 (SIGKILL) Job: 0.')

The run row stayed `running` with no error, and the generic recovery message -
"the host or the container went away mid-task" - would have sent an operator
looking for a fault that never happened.

Per-process rlimits do not bound a process tree. The container limit is the
real ceiling, which is why this is worth naming explicitly.
"""

from __future__ import annotations

import pytest


def _manage():
    import os

    os.environ.setdefault("ENV", "development")
    from app.server import manage

    return manage


@pytest.mark.parametrize("events", ["low 0\nhigh 0\nmax 0\noom 0\noom_kill 0\n", None],
                         ids=["healthy-container", "unreadable-cgroup"])
def test_no_oom_kill_or_no_cgroup_to_read_reports_none(tmp_path, monkeypatch, events):
    """oom_kill 0 is the normal state; and a probe must never be the thing that fails a recovery."""
    import builtins

    manage = _manage()
    real_open = builtins.open
    (tmp_path / "memory.events").write_text(events or "")

    def cgroup_open(path, *args, **kwargs):
        if str(path).startswith("/sys/fs/cgroup"):
            return real_open(tmp_path / "memory.events", *args, **kwargs) if events else real_open(tmp_path / "none")
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", cgroup_open)

    assert manage._worker_ran_out_of_memory() is False


@pytest.mark.parametrize("oom_killed", [True, False])
def test_the_recovery_message_names_the_cause_and_the_fix_only_after_an_oom_kill(oom_killed):
    """The operator needs to know it was memory, and what to change."""
    said = " ".join(_manage()._the_words_recovery_writes(oom_killed).split())

    assert ("OOM-killed" in said) is oom_killed
    assert ("per-process rlimits do not bound a process tree" in said) is oom_killed
    assert ("`node --test` rather than vitest or jest" in said) is oom_killed
    assert "resume continues from the last checkpoint" in said


def test_the_sandbox_heap_leaves_room_for_a_fork_pool():
    """Several concurrent children must fit inside the container's limit."""
    import re
    from pathlib import Path

    compose = (Path(__file__).resolve().parent.parent / "docker-compose.yml").read_text()

    sandbox = re.search(r"SANDBOX_MEMORY_LIMIT: \$\{SANDBOX_MEMORY_LIMIT:-(\d+)g\}", compose)
    # Anchored on the worker service itself - a looser pattern matched the
    # app service's block instead, and compared the wrong number.
    worker_block = compose[compose.index("\n  worker:") :]
    worker = re.search(r"memory: (\d+)g", worker_block)

    assert sandbox and worker, "could not read the two limits"
    per_process, container = int(sandbox.group(1)), int(worker.group(1))

    assert per_process * 4 <= container, (
        f"SANDBOX_MEMORY_LIMIT={per_process}g x4 forked workers exceeds the "
        f"worker container's {container}g limit, which is what OOM-killed "
        "a measured run"
    )
