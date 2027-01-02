"""Celery worker entry point for workflow execution.

Three things this module gets deliberately right, having previously got them
wrong:

- **Shared resources live for the worker process, not the task.** A store and an
  event bus are built once per process. Constructing them per task opened a new
  20-connection Postgres pool every time and never closed it, which exhausted the
  database after a few dozen tasks.
- **Time limits exist.** A hung provider call used to pin a worker slot forever.
- **Retries do not repeat side effects.** The workflow writes files and spends
  tokens, so a blanket retry of the whole segment was not safe. Only genuinely
  transient infrastructure failures are retried; anything else marks the run
  failed for a human to resume deliberately.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any, Callable
import os
from datetime import datetime, timezone

from celery import Celery
from celery.signals import (
    after_setup_logger,
    after_setup_task_logger,
    task_failure,
    task_postrun,
    task_prerun,
    worker_process_init,
    worker_process_shutdown,
    worker_ready,
)

logger = logging.getLogger(__name__)

from app.tools.resources import most_a_pool_process_keeps  # noqa: E402 - beside the settings it is one of

REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")

celery_app = Celery("langchain_tasks", broker=REDIS_URL, backend=REDIS_URL)
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    worker_cancel_long_running_tasks_on_connection_loss=True,
    # A workflow segment writes files and calls paid APIs, so it must not be
    # silently re-run when a worker dies mid-task. The run is left in a state a
    # human can inspect and resume instead.
    task_acks_late=False,
    task_reject_on_worker_lost=False,
    # One dispatch runs the graph until it pauses or finishes, and on an
    # unattended run that means the *whole* workflow: a dozen stages, each a
    # sequence of model calls. Against a local model that is hours of work, and
    # the old hour-long ceiling cut it off mid-stage - measured on one run,
    # 54.3 minutes of healthy progress from stack_selector to technical_lead,
    # then SoftTimeLimitExceeded with the specialists still ahead of it.
    #
    # The limit still exists to reclaim a worker from a task that is genuinely
    # wedged; it is sized for the work rather than for an API-latency workload.
    # Nothing is lost when it fires - the graph checkpoints at every node
    # boundary and the run resumes from the last one - but each cut costs a
    # manual resume, so the ceiling should be reached only by a real hang.
    task_time_limit=int(os.environ.get("CELERY_TASK_TIME_LIMIT", "43500")),
    task_soft_time_limit=int(os.environ.get("CELERY_TASK_SOFT_TIME_LIMIT", "43200")),
    worker_max_tasks_per_child=int(os.environ.get("CELERY_MAX_TASKS_PER_CHILD", "50")),
    # A process keeps the most it ever held: measured after a day of runs, ten idle or nearly idle processes held 480 to
    # 590 MB each, 5.5 GB between them, and the kernel killed one (M2.14). One that held more than its share is replaced
    # when its task ends; the pool's size stays as the operator set it.
    worker_max_memory_per_child=most_a_pool_process_keeps() // 1024,
    # A replacement worker process loads the whole application before it reports itself up, and Celery kills one
    # that takes over four seconds (LF.2011). Measured on a worker held to two processors: loading took 3.9 s idle,
    # so after a cancelled run each replacement was killed and started again, every four seconds, without end.
    worker_proc_alive_timeout=float(os.environ.get("CELERY_PROC_ALIVE_TIMEOUT", "120")),
    broker_connection_retry_on_startup=True,
    # A message a worker has reserved but not yet started is unacknowledged, and Redis hands it out again when the
    # visibility timeout passes (Celery's default: one hour). Measured on one run: queued behind two long runs, its
    # message was delivered ten times, an hour apart, and two copies then ran the whole run at once in one
    # workspace. The timeout is above the task's own limit, and a worker reserves one message at a time.
    broker_transport_options={"visibility_timeout": int(os.environ.get("CELERY_TASK_TIME_LIMIT", "43500")) + 3600},
    worker_prefetch_multiplier=1,
)

#: When a segment asks its run to stop at the next stage boundary, so it is resumed in a fresh task before the task's
#: own limit cuts it off (LR.2). Measured: two healthy twelve-hour runs were killed by the limit mid-stage, recorded
#: cancelled then failed, and nothing resumed them.
SEGMENT_PAUSE_AT_SECONDS = int(os.environ.get(
    "RUN_SEGMENT_PAUSE_AT", str(max(600, int(os.environ.get("CELERY_TASK_SOFT_TIME_LIMIT", "43200")) - 7200))))
#: How many segments one run is carried across before it is left paused for a person: the run's total time budget.
MOST_SEGMENTS = int(os.environ.get("RUN_MOST_SEGMENTS", "4"))


def _segments_so_far(run_id: str, client: Any = None) -> int:
    """How many segments this run has been carried across already (counted in Redis, kept a week); 0 when unread."""
    try:
        if client is None:
            from app.server.redis_client import get_redis_client

            client = get_redis_client()
        count = int(client.incr(f"run-segments:{run_id}"))
        client.expire(f"run-segments:{run_id}", 7 * 24 * 3600)
        return count
    except Exception:  # noqa: BLE001
        return 0


def carry_to_a_new_segment(runner: Any, run_id: str, *, client: Any = None) -> bool:
    """After a segment paused its run at its limit: resume it in a new task, within `MOST_SEGMENTS`; whether it did."""
    record = runner.run_store.load(run_id)
    if record is None or record.status != "paused":
        return False
    if _segments_so_far(run_id, client) >= MOST_SEGMENTS:
        logger.warning("Run %s has used its %d segments; left paused for a person", run_id, MOST_SEGMENTS)
        return False
    logger.warning("Run %s reached its segment's limit and stopped at a stage boundary; resumed in a new worker job", run_id)
    asyncio.run(runner.resume_run(run_id, admit=False))
    return True


class _SegmentClock:
    """Asks the run to stop at its next stage boundary `seconds` after the segment starts."""

    def __init__(self, runner: Any, run_id: str, seconds: float):
        import threading

        self.rang = False
        self._timer = threading.Timer(seconds, self._ring, args=(runner, run_id))
        self._timer.daemon = True

    def _ring(self, runner: Any, run_id: str) -> None:
        try:
            if runner.run_store.request_pause(run_id, datetime.now(timezone.utc).isoformat()):
                self.rang = True
                logger.warning("Run %s: segment limit near; it stops at the next stage boundary", run_id)
        except Exception:  # noqa: BLE001 - the task's own limit stands behind it
            logger.debug("Could not ask run %s to stop for its segment's limit", run_id, exc_info=True)

    def __enter__(self) -> "_SegmentClock":
        self._timer.start()
        return self

    def __exit__(self, *exc: Any) -> None:
        self._timer.cancel()


class _NotDiagnosed(Exception):
    """The model's client is not one the diagnosis can call: the run goes on undiagnosed."""


#: How long a delivery is remembered as taken: longer than any redelivery could come.
DELIVERY_REMEMBERED_SECONDS = 3 * 24 * 3600


def first_delivery(task_id: str | None, retries: int, client: Any = None) -> bool:
    """Whether this is the first time this dispatch (task id and retry number) reached a worker.

    A redelivered copy of a message already taken returns False and is dropped; a retry (`self.retry`) has a new
    retry number and is a new dispatch. True when the marker cannot be read, so a run is never held back by it.
    """
    if not task_id:
        return True
    try:
        if client is None:
            from app.server.redis_client import get_redis_client

            client = get_redis_client()
        return bool(client.set(f"delivery-taken:{task_id}:{retries}", "1", nx=True, ex=DELIVERY_REMEMBERED_SECONDS))
    except Exception:  # noqa: BLE001 - the marker never stops a run
        logger.debug("Could not mark delivery %s as taken", task_id, exc_info=True)
        return True

# Failures that are worth retrying: the work never started, or the infrastructure
# blinked. Anything else is a logic or model failure that retrying will reproduce.
_RETRYABLE = (ConnectionError, TimeoutError, OSError)

_runner = None
#: The pid that built `_runner`. See `_get_runner`.
_runner_owner: int | None = None


#: How long the recovery lock is held. Long enough that a second worker
#: starting beside this one does not repeat the work, short enough that a
#: worker killed mid-recovery does not block the next start for long.
_RECOVERY_LOCK_SECONDS = 120


#: When this worker started, for telling its own calls from a dead process's.
_WORKER_STARTED = time.time()


@worker_ready.connect
def _keep_the_main_worker_private(**_kwargs) -> None:
    """The main worker process too: it holds the same environment (`process_privacy`)."""
    from app.server.process_privacy import keep_private

    keep_private()


@worker_ready.connect
def _forget_the_calls_of_a_previous_worker(**_kwargs) -> None:
    """Drop in-flight markers a dead worker left, so a deploy does not wait on them. See `call_gate`."""
    try:
        from app.models.call_gate import forget_calls_from_before

        removed = forget_calls_from_before(_WORKER_STARTED)
        if removed:
            logger.info("Removed %d model-call marker(s) a previous worker left behind", removed)
    except Exception:  # noqa: BLE001 - the deploy's own age limit still applies
        logger.debug("Could not clear old model-call markers", exc_info=True)


@worker_ready.connect
def _lift_a_hold_a_previous_deploy_left(**_kwargs) -> None:
    """Remove a model-call hold set before this worker started, so no call waits on a deploy that is over. See `call_gate`."""
    try:
        from app.models.call_gate import lift_a_hold_from_before

        if lift_a_hold_from_before(_WORKER_STARTED):
            logger.info("Lifted a model-call hold a deploy set before this worker started")
    except Exception:  # noqa: BLE001 - a call still goes ahead once the hold's own limit passes
        logger.debug("Could not lift an old model-call hold", exc_info=True)


@worker_ready.connect
def _serve_product_previews(**_kwargs) -> None:
    """Start and stop the product previews the app asks for, on a thread of the parent (plan WS.4): the pool may be
    busy with runs for hours. Previews a previous worker left running and nobody holds any more are ended first."""
    try:
        from app.server import preview_worker

        preview_worker.end_the_orphans()
        preview_worker.serve_in_the_background()
    except Exception:  # noqa: BLE001 - a worker without previews still takes runs
        logger.warning("Could not start the product preview loop", exc_info=True)


@worker_ready.connect
def _cut_the_histories_of_stopped_runs(**_kwargs) -> None:
    """Cut the event history of every run that is not live, once, in the background. See `event_history.sweep`."""
    try:
        from app.server.event_history import sweep_in_the_background

        sweep_in_the_background()
    except Exception:  # noqa: BLE001 - a worker that cannot sweep still takes runs
        logger.warning("Could not start the sweep of run histories", exc_info=True)


@worker_ready.connect
def _stop_the_commands_a_previous_worker_left(**_kwargs) -> None:
    """Stop the command containers a restarted worker left running. See `sandbox.end_the_commands_nobody_waits_for`."""
    try:
        from app.tools.sandbox import end_the_commands_nobody_waits_for

        end_the_commands_nobody_waits_for()
    except Exception:  # noqa: BLE001 - a worker that cannot sweep still takes runs
        logger.warning("Could not stop the command containers a previous worker left", exc_info=True)


@worker_ready.connect
def _record_whether_commands_can_run(**_kwargs) -> None:
    """Tell the API whether this worker can run commands. See `app.server.execution_readiness`."""
    try:
        from app.server.execution_readiness import record_this_workers_readiness
        from app.server.redis_client import get_redis_client

        record_this_workers_readiness(get_redis_client())
    except Exception:  # noqa: BLE001 - a worker that cannot report still takes tasks
        logger.warning("Could not report whether commands can run", exc_info=True)


@worker_ready.connect
def _recover_runs_their_worker_abandoned(**_kwargs) -> None:
    """Unstick runs whose worker died, once, when a worker comes up.

    A run is handed to one Celery task and the row says `running` for as long
    as that task lives. `task_acks_late=False`, so a worker that dies mid-task
    never has it redelivered: nothing writes a terminal status and the row
    says `running` for ever. `resume_run` compare-and-sets from `failed` and
    refuses; `reconcile-runs` deliberately leaves unattended runs alone. The
    work is all still on disk - the graph checkpoints at every node boundary -
    and nothing can reach it.

    That was already known and already fixed, as a command an operator has to
    remember to type. Nothing called it. Measured on 2026-09-19 against the
    live database: of the forty most recent failed runs, twenty carried "The
    worker running this stage stopped without finishing", and one run had sat
    at `running` since the container was replaced eight hours earlier while
    reporting healthy to every caller that asked.

    A worker restart is not an exceptional event here. It happens on every
    deploy, every OOM and every configuration change, and runs last hours. So
    the repair belongs where the restart is observed rather than in an
    operator's memory.

    Safety is inherited unchanged from `recover_orphaned_runs`: a run is only
    touched when a worker answered the broker and did not claim its task. If
    no worker answers, nothing is judged orphaned. Marking the row `failed` is
    what makes `resume` able to reach it again; it does not discard the work.

    Never raises. A worker that cannot run this must still accept tasks.
    """
    if os.environ.get("RECOVER_ORPHANS_ON_START", "true").strip().lower() in {
        "0", "false", "no", "off",
    }:
        return
    try:
        from app.server.redis_client import get_redis_client

        # One worker per restart does the sweep. `nx` makes this a lock rather
        # than a race: several workers come up together on every deploy.
        client = get_redis_client()
        if not client.set("harness:recover-orphans", "1", nx=True, ex=_RECOVERY_LOCK_SECONDS):
            # The lock may be a dead worker's: measured on one deploy, a worker that came up on a host restart took
            # it and was replaced within the two minutes, its sweep died with it, and the run it should have
            # resumed sat at `running` until the next worker start. So look again once the lock has lapsed.
            logger.info("Another worker is recovering abandoned runs; looking again when its lock lapses")
            import threading

            threading.Thread(
                target=_sweep_when_the_lock_lapses, args=(client,), name="orphan-sweep-later", daemon=True
            ).start()
            return
    except Exception:  # noqa: BLE001 - no lock is a reason to skip, not to crash
        logger.warning("Could not take the orphan-recovery lock; skipping", exc_info=True)
        return

    # Off the startup path, and not immediately.
    #
    # `worker_ready` fires the moment this worker will accept tasks, which is
    # before it can answer a broadcast `inspect.active` about itself. The
    # first version ran the sweep inline and was answered "No worker answered,
    # so nothing can be judged orphaned. Nothing changed." - measured on the
    # deploy at 04:36 - so it never repaired anything. The safety property
    # held; the feature did not exist.
    #
    # A daemon thread, because blocking here delays the worker accepting work,
    # and the sweep is worth seconds of patience rather than none.
    import threading

    threading.Thread(
        target=_sweep_and_keep_sweeping, name="orphan-sweep", daemon=True
    ).start()


#: How often the Celery parent looks again for a running row whose task is gone, after the start-time sweep.
#: Measured on one run: the pool process was OOM-killed mid-stage and the row sat `running` for 14 minutes, until a
#: deploy's restart swept; nothing had looked at running rows between restarts.
_RECURRING_SWEEP_SECONDS = 90
#: How long one sweep pass may take before the loop leaves it and goes on. Measured: the sweep thread sat in a socket
#: read from the worker's start, and no sweep ran again until the next restart. A pass that hangs is left on its own
#: daemon thread; the next pass runs on a new one.
_SWEEP_PASS_DEADLINE_SECONDS = 120
#: The start-time sweep waits for the broker (up to 30 s) and sweeps twice a minute apart: well inside this.
_START_SWEEP_DEADLINE_SECONDS = 300


def _within(work: Callable[[], object], seconds: float, what: str) -> bool:
    """Run `work` on its own daemon thread and wait at most `seconds`. True when it finished. Never raises."""
    import threading

    done = threading.Thread(target=work, name="orphan-sweep-pass", daemon=True)
    done.start()
    done.join(seconds)
    if done.is_alive():
        logger.warning("%s did not finish in %s s; left behind, the next pass runs on its own", what, seconds)
        return False
    return True
_RECURRING_LOCK_KEY = "harness:recover-orphans:recurring"


def _a_quiet_emit(line: str) -> None:
    """The sweep's words, at INFO when it changed something and at DEBUG when it found nothing."""
    loud = "->" in line or "Recovered" in line or "Resum" in line or "OOM" in line
    (logger.info if loud else logger.debug)(line)


def _keep_sweeping(*, sleep: Callable[[float], None] | None = None, stop: Callable[[], bool] = lambda: False) -> None:
    """Sweep for abandoned runs every `_RECURRING_SWEEP_SECONDS` for as long as this worker lives. Never raises.

    The same guarded sweep as at start (`recover_orphaned_runs`: a row is touched only when the broker answers and
    its task is in no worker's active, reserved or scheduled list, and it was not written to in the last minute),
    under a short lock so one worker sweeps at a time.
    """
    from app.server.manage import RECENTLY_TOUCHED_SECONDS, recover_orphaned_runs

    if _RECURRING_SWEEP_SECONDS <= 0:
        return
    pause = sleep or time.sleep
    def one_pass() -> None:
        try:
            from app.server.redis_client import get_redis_client

            client = get_redis_client()
            if not client.set(_RECURRING_LOCK_KEY, "1", nx=True, ex=max(10, _RECURRING_SWEEP_SECONDS - 10)):
                return
            recover_orphaned_runs(dry_run=False, emit=_a_quiet_emit, grace_seconds=RECENTLY_TOUCHED_SECONDS)
        except Exception:  # noqa: BLE001 - a sweep must never take a worker down
            logger.warning("The recurring orphan sweep failed; looking again later", exc_info=True)
            return
        # The next part of a brief built in parts that waited for a run slot (`server.chained_part_runs`); nothing
        # for a run with `MEDIUM_BRIEF_AS_CHAINED_PARTS` off, read as each run has it (a run's own setting included).
        # Never raises.
        try:
            import asyncio

            from app.server.chained_part_runs import start_the_parts_waiting

            asyncio.run(start_the_parts_waiting(_get_runner()))
        except Exception:  # noqa: BLE001 - a sweep must never take a worker down
            logger.warning("Could not start the parts waiting for a run slot; looking again later", exc_info=True)

    while not stop():
        pause(_RECURRING_SWEEP_SECONDS)
        _within(one_pass, _SWEEP_PASS_DEADLINE_SECONDS, "a recurring orphan sweep")


def _sweep_and_keep_sweeping() -> None:
    """The start-time sweep, then the recurring one, on the same daemon thread; neither waits on a pass that hangs."""
    _within(_sweep_for_abandoned_runs, _START_SWEEP_DEADLINE_SECONDS, "the start-time orphan sweep")
    _keep_sweeping()


def _sweep_when_the_lock_lapses(client) -> None:
    """Take the recovery lock once the holder's has lapsed and sweep, unless another worker took it again. Never raises."""
    try:
        time.sleep(_RECOVERY_LOCK_SECONDS + 5)
        if client.set("harness:recover-orphans", "1", nx=True, ex=_RECOVERY_LOCK_SECONDS):
            _sweep_for_abandoned_runs()
        else:
            logger.info("Another worker took the orphan-recovery lock again; leaving the sweep to it")
    except Exception:  # noqa: BLE001 - a worker that cannot run this must still accept tasks
        logger.warning("The second orphan sweep failed", exc_info=True)


#: How long to give this worker to become answerable on the broker before
#: believing "no worker answered". Retried rather than slept once, because the
#: delay that matters is registration, not a fixed duration.
_SWEEP_ATTEMPTS = 6
_SWEEP_INTERVAL_SECONDS = 5

#: How long the sweep waits before looking a second time. Sized to the grace
#: `recover_orphaned_runs` gives a recently-touched run, because that is exactly
#: what the second look is for: a run inside the window on the first pass has to
#: be judged once it leaves it. A module constant so a test can shorten it -
#: blocking a daemon thread for two minutes is free in a worker and is not free
#: in a test suite.
_SECOND_SWEEP_DELAY_SECONDS: float | None = None


def _sweep_for_abandoned_runs() -> None:
    """Run the orphan sweep once the broker can answer. Never raises."""
    import time

    from app.server.manage import (
        RECENTLY_TOUCHED_SECONDS,
        _live_task_ids,
        recover_orphaned_runs,
    )

    for attempt in range(_SWEEP_ATTEMPTS):
        time.sleep(_SWEEP_INTERVAL_SECONDS)
        try:
            if _live_task_ids() is None:
                # Not "nothing is running" - "cannot tell yet". The difference
                # is the whole safety property; see `_live_task_ids`.
                continue
            # `logger.info`, not the default `print`: this runs on a worker
            # startup thread, where Celery's `redirect_stdouts` turns every
            # `print` into a WARNING. The healthy outcome was being logged as a
            # warning on every worker start.
            # The grace belongs here, not in the function's default: this is
            # the caller that guesses, from a broker reply that can be
            # incomplete seconds after a hand-off. See
            # `RECENTLY_TOUCHED_SECONDS`.
            recover_orphaned_runs(
                dry_run=False, emit=logger.info,
                grace_seconds=RECENTLY_TOUCHED_SECONDS,
            )
            # Once more, after the grace window a freshly-dispatched run is
            # protected by. A run that is genuinely gone stops touching its row,
            # so it is still caught; one that is working has moved on and is
            # skipped again. Without this second look, a run abandoned moments
            # before the worker restarted would stay `running` for ever, which
            # is the state this sweep exists to clear.
            delay = (
                RECENTLY_TOUCHED_SECONDS
                if _SECOND_SWEEP_DELAY_SECONDS is None
                else _SECOND_SWEEP_DELAY_SECONDS
            )
            time.sleep(delay)
            try:
                recover_orphaned_runs(
                    dry_run=False, emit=logger.info,
                    grace_seconds=RECENTLY_TOUCHED_SECONDS,
                )
            except Exception:  # noqa: BLE001 - a sweep must never take a worker down
                logger.warning("Second orphan sweep failed", exc_info=True)
            # And a run an earlier recovery left failed whose resume was lost
            # (plan OP.1): no sweep reads failed rows otherwise.
            try:
                from app.server.manage import resume_runs_a_restart_abandoned, runs_a_restart_left_failed
                from app.server.run_store import RunStore

                left = runs_a_restart_left_failed(RunStore.shared().list_all(limit=500))
                if left:
                    logger.info("Resuming %d run(s) a restart left failed: %s", len(left), ", ".join(left))
                    resume_runs_a_restart_abandoned(left)
            except Exception:  # noqa: BLE001 - a sweep must never take a worker down
                logger.warning("Could not resume the runs a restart left failed", exc_info=True)
            return
        except Exception:  # noqa: BLE001 - a sweep must never take a worker down
            logger.warning("Could not recover abandoned runs", exc_info=True)
            return
    logger.warning(
        "No worker answered the broker after %d attempts; abandoned runs were "
        "not swept. Run `manage.py recover-orphans` by hand if a run is stuck "
        "at `running` with nothing executing.",
        _SWEEP_ATTEMPTS,
    )


@worker_process_init.connect
def _init_worker_process(**_kwargs) -> None:
    """Build the per-process runner once, after fork; marked private first (`process_privacy`)."""
    from app.server.process_privacy import keep_private

    keep_private()
    global _runner

    # This process makes every model call, so it is where a proxy origin error
    # shows up. Installing the observer here turns a bare `524` in the log into
    # a sentence naming the cause. See `app.observability.proxy_timeouts`.
    from app.observability.proxy_timeouts import install as _install_proxy_diagnostics

    _install_proxy_diagnostics()
    from app.server.events import EventBus
    from app.server.run_store import RunStore
    from app.server.runner import WorkflowRunner

    global _runner_owner
    _runner = WorkflowRunner(event_bus=EventBus(), run_store=RunStore.shared())
    _runner_owner = os.getpid()
    from app.server import growth_guard

    growth_guard.start()
    logger.info("Worker process initialised")


@after_setup_logger.connect
@after_setup_task_logger.connect
def _name_the_run_on_every_line(logger=None, **_kwargs) -> None:
    """Every log line carries `[run stage]`. See `app.observability.log_context`."""
    try:
        from app.observability.log_context import install

        install(logger)
    except Exception:  # noqa: BLE001 - logging as it was beats no logging
        pass


@task_prerun.connect
def _the_run_this_task_executes(task=None, args=None, kwargs=None, **_other) -> None:
    """Name the task's run on lines logged outside a graph node; cleared after the task."""
    from app.observability import log_context

    run_id = (kwargs or {}).get("run_id") or (args[0] if args else None)
    log_context._TASK_RUN.set(str(run_id) if run_id else None)


@task_postrun.connect
def _no_run_after_the_task(**_kwargs) -> None:
    from app.observability import log_context

    log_context._TASK_RUN.set(None)


@task_prerun.connect
def _install_diagnostics_once_logging_is_up(**_kwargs) -> None:
    """Re-attach the proxy-timeout observer now Celery's handlers exist.

    `worker_process_init` fires before Celery finishes installing its logging
    handlers, so an observer attached there sees the `httpx` logger and no
    handlers at all. `install()` is idempotent per target, so calling it again
    here costs nothing and picks up the handlers that appeared in between.
    Verified on 2026-09-21: attached only at process init, two live `524`
    responses went past without the diagnostic firing.
    """
    try:
        from app.observability.proxy_timeouts import install

        install()
    except Exception:  # noqa: BLE001 - a diagnostic must never fail a task
        logger.debug("Could not install the proxy-timeout observer", exc_info=True)


@worker_process_shutdown.connect
def _shutdown_worker_process(**_kwargs) -> None:
    from app.server.run_store import RunStore

    RunStore.reset_shared()


def _get_runner():
    """Return this process's runner, building it if a signal did not fire.

    One built in another process is never returned. The orphan sweep runs in
    the Celery parent and builds a runner there; a worker forked from it later
    must not drive runs through the parent's connections.
    """
    global _runner
    if _runner is None or _runner_owner != os.getpid():
        _init_worker_process()
    return _runner


@task_failure.connect
def handle_task_failure(sender=None, task_id=None, exception=None, args=None, kwargs=None, **_other):
    """Record a permanently failed task on the dead-letter list."""
    from app.server.redis_client import get_redis_client

    try:
        client = get_redis_client()
        client.lpush(
            "celery_dlq",
            json.dumps(
                {
                    "task_id": task_id,
                    "task_name": getattr(sender, "name", "unknown"),
                    "exception": str(exception),
                    "kwargs": kwargs,
                    "failed_at": datetime.now(timezone.utc).isoformat(),
                }
            ),
        )
        # Bounded, so a persistent failure cannot fill Redis.
        client.ltrim("celery_dlq", 0, 999)
    except Exception:  # noqa: BLE001
        logger.error("Failed to write to the dead-letter queue", exc_info=True)
    _recover_the_run_of_a_lost_worker(sender, task_id, exception, args, kwargs)


def _a_lost_worker(exception: BaseException | None) -> bool:
    """Whether a task failed because its pool process was killed: `WorkerLostError`, or the hard time limit."""
    from celery.exceptions import TimeLimitExceeded, WorkerLostError

    return isinstance(exception, (WorkerLostError, TimeLimitExceeded))


def _recover_the_run_of_a_lost_worker(sender, task_id, exception, args, kwargs) -> None:
    """Mark and resume a workflow run whose pool process was killed, now rather than at the next sweep. Never raises.

    Found in review: a pool process lost to the OOM killer or a SIGKILL left
    its row `running` until the recurring sweep judged it. Celery's parent
    knows at once - it sends this failure with `WorkerLostError` - so the run
    is marked the way recovery marks it and resumed the same way
    (`manage.recover_a_run_whose_worker_was_lost`). On a thread: the resume
    asks the model server and the broker, and this hook runs on the parent's
    own loop.
    """
    try:
        if getattr(sender, "name", "") != "execute_workflow_run" or not _a_lost_worker(exception):
            return
        run_id = (kwargs or {}).get("run_id") or (args[0] if args else None)
        if not run_id:
            return
        import threading

        from app.server.manage import recover_a_run_whose_worker_was_lost

        threading.Thread(
            target=recover_a_run_whose_worker_was_lost, args=(str(run_id), task_id),
            name=f"lost-worker-{str(run_id)[:12]}", daemon=True,
        ).start()
    except Exception:  # noqa: BLE001 - the recurring sweep still finds it
        logger.warning("Could not recover the run of a lost worker process", exc_info=True)


def _mark_failed(run_id: str, message: str) -> None:
    from app.server.run_store import RunStore

    try:
        store = RunStore.shared()
        record = store.load(run_id)
        if record is None:
            return
        record.status = "failed"
        record.error = message[:500]
        record.updated_at = datetime.now(timezone.utc).isoformat()
        store.save(record)
    except Exception:  # noqa: BLE001
        logger.error("Could not mark run %s as failed", run_id, exc_info=True)


# `ignore_result` because nothing reads one. The run's state lives in the run
# store, which is what every caller queries; no `AsyncResult` is constructed
# anywhere in `app.server`. Storing a result was therefore write-only - until a
# cancellation made it worse than useless.
#
# `cancel_run` revokes with `terminate=True, signal="SIGTERM"`, which raises
# `SystemExit` inside the pool child. Celery then tries to store that exception
# as the task's result, and the JSON serializer cannot encode it. Measured on
# 2026-09-20, cancelling one run:
#
#     Pool callback raised exception: EncodeError(
#         TypeError('Object of type SystemExit is not JSON serializable'))
#
# followed by two full tracebacks, for a cancellation that had already been
# recorded correctly in the database. The run was fine; the log said otherwise,
# and a concurrent run on the same worker was left looking like the suspect.
#: Statuses that end a run. Anything else, on a task that is about to return
#: without running, is a row nothing will ever move again.
_TERMINAL_STATUSES = ("completed", "failed", "cancelled")


def _record_a_cancellation_nothing_else_will(runner: Any, run_id: str, status: str) -> None:
    """Mark a cancelled run cancelled when this task is the last thing to see it.

    `cancel_run` leaves a running run to its worker: "which will see the flag
    and record the cancellation itself". That holds while the worker is alive.
    Measured on one run: the worker was killed mid-command, the run was
    cancelled while nothing was executing it, the recovery sweep resumed it,
    and the resumed task found the cancel flag and returned here - having
    recorded nothing. The row read `running` from then on with no task behind
    it, every later sweep saw "a live task", and the next run could not start
    beside it.

    Never raises: a task that cannot record this still must not run the graph.
    """
    if status in _TERMINAL_STATUSES:
        return
    try:
        runner.run_store.compare_and_set_status(
            run_id,
            status,
            "cancelled",
            updated_at=datetime.now(timezone.utc).isoformat(),
        )
    except Exception:  # noqa: BLE001
        logger.warning("Could not record the cancellation of run %s", run_id, exc_info=True)


@celery_app.task(name="fill_model_capabilities", ignore_result=True)
def fill_model_capabilities() -> None:
    """The settings page's "find what is missing" for the model's capabilities (`steering_job`)."""
    from app.models.steering_job import fill_capabilities

    fill_capabilities()


@celery_app.task(name="diagnose_the_model", ignore_result=True)
def diagnose_the_model(full: bool = False) -> None:
    """The settings page's "diagnose this model" action, in the worker that reaches the model (`steering_job`);
    `full` adds the reasoning dose-response's full tier, which starts only from there (owner 2026-11-27)."""
    from app.models.steering_job import run

    run(full=bool(full))


@celery_app.task(name="admission_ping", ignore_result=False)
def admission_ping() -> int:
    """A no-op a free pool process runs at once: the admission check's proof that the pool answers
    (`app.server.admission`)."""
    return os.getpid()


@celery_app.task(
    bind=True, name="execute_workflow_run", max_retries=2, ignore_result=True
)
def execute_workflow_run(
    self,
    run_id: str,
    resume: bool = False,
    decision_payload: dict | None = None,
) -> None:
    """Run one segment of a workflow graph."""
    from app.server.runner import _explain_failure

    if not first_delivery(getattr(self.request, "id", None), int(getattr(self.request, "retries", 0) or 0)):
        logger.warning("Run %s: dropped a second delivery of dispatch %s (already taken)", run_id, self.request.id)
        return
    try:
        runner = _get_runner()
        record = runner.run_store.load(run_id)
        if record is None:
            logger.error("Run %s not found; nothing to execute", run_id)
            return

        from app.observability.transcript import record as note_in_transcript

        # What the build model's server gives each request, read once per
        # segment (a deploy or a model change between segments re-reads it).
        from app.models import server_profile

        profile = server_profile.record()
        # A model not seen before is diagnosed now, while no stage waits for
        # the server - tools, reasoning, reply salvage - and what was measured
        # is kept with the model and used for it (`app.models.diagnostics`).
        try:
            from app.models import build_default_chat_model
            from app.models.diagnostics import diagnose_if_new
            from app.models.reply_salvage import measure_if_new

            served = build_default_chat_model()
            from app.models.diagnostics import speaks_chat_completions

            if not speaks_chat_completions(served):
                # A hosted model's own client (LR.16): the checks call an OpenAI-style client, and on one they failed
                # three times, logged as "the model server does not answer", on a model that answered every stage.
                note_in_transcript(run_id, "", "model_diagnostic", event="skipped",
                                   why="the model's client is not an OpenAI-style one; its checks do not apply")
                raise _NotDiagnosed
            # Said in the transcript (HR2.OB.1): a new model's diagnosis makes dozens of calls before the first
            # stage, and an audit reading only the transcript saw a run "stalled at 0%".
            note_in_transcript(run_id, "", "model_diagnostic", event="start",
                               steps="diagnose, salvage, deep, speed, dose-response, capabilities")
            from app.models.diagnosis_flight import one_at_a_time
            from app.models.reply_salvage import served_name

            # One run at a time diagnoses a model; a run started beside it waits and uses its result (LF.1568).
            with one_at_a_time(served_name(served), waiting=lambda: note_in_transcript(
                    run_id, "", "model_diagnostic", event="waiting",
                    why="another run is diagnosing this model; its result is used")):
                diagnose_if_new(served)
                measure_if_new(served)
                from app.models.model_guidance import deep_if_new

                deep_if_new(served)
                # Speed, cache and concurrency, alone on the server (DX.6).
                from app.models.speed_profile import measure_if_new as speed_if_new

                speed_if_new(served)
                # Effort and budget usability per kind of call, on replayed stage requests (DX.7, the quick tier).
                from app.models.dose_response import measure_if_new as dose_if_new

                dose_if_new(served)
                from app.models.diagnostics import apply, recorded

                apply(served, recorded(served_name(served)))
                from app.models import capabilities

                if not capabilities.found_values(served_name(served)):
                    capabilities.fill(served, served_name(served), str(getattr(served, "model_name", "") or ""))
                from app.models import research_check

                # A model whose capabilities were found before the check existed (plan HK.11).
                research_check.measure_if_new(served, served_name(served))
            note_in_transcript(run_id, "", "model_diagnostic", event="end")
        except _NotDiagnosed:
            pass
        except Exception:  # noqa: BLE001 - salvage is measured at the first reply that needs it instead
            note_in_transcript(run_id, "", "model_diagnostic", event="failed")
        # The reasoning tag from the server this run is served by, which may not be the default setting's - on its
        # own, so a failure in the steps above never skips it.
        try:
            from app.models import capabilities, model_pin

            with model_pin.as_the_run(run_id):
                where = model_pin.destination("default", run_id)
                if where is not None and where.model:
                    capabilities.reasoning_tag_if_missing(where.model, where.base_url, where.key)
        except Exception:  # noqa: BLE001 - the salvage works as before without it
            logger.debug("Could not read the serving model's reasoning tag", exc_info=True)
        # What this segment runs on (plan MF.1): every deploy restarts the
        # worker, so a run on more than one harness version is seen as one.
        from app.observability.provenance import record_the_segment

        record_the_segment(run_id, record, profile)

        if runner.run_store.is_cancel_requested(run_id):
            logger.info("Run %s was cancelled before execution started", run_id)
            _record_a_cancellation_nothing_else_will(runner, run_id, record.status)
            return

        # A person handed the turn back (plan UX.15): the unit and locked acceptance checks run once now, before any
        # stage works, so a test the person's change broke is recorded as theirs.
        if resume and record.repo_root:
            from app.server.edit_session import take_the_pending_checks

            take_the_pending_checks(run_id, record.repo_root)

        if decision_payload:
            record.pending_decision_payload = decision_payload

        document = None
        if record.document_paths and not resume:
            from app.documents import read_document

            try:
                document = read_document(record.document_paths)
            except Exception as exc:  # noqa: BLE001
                _mark_failed(run_id, _explain_failure(exc))
                return

        repository = None
        if record.repo_root:
            from app.tools.repository import build_repository_context

            try:
                repository = build_repository_context(record.repo_root, allow_subdirectories=True)
            except Exception as exc:  # noqa: BLE001
                _mark_failed(run_id, _explain_failure(exc))
                return

        # asyncio.run gives each task its own loop and closes it afterwards.
        # get_event_loop() was deprecated in this position and raises outright
        # under the threads and gevent worker pools.
        # In the run's own delivery mode, whatever the deployment's is now.
        # And on the models it was started with: the frontier model or not.
        from app import delivery
        from app.models.roles import on_the_build_model_only

        from app.server.driving import driving

        # Held while this task drives the run, so a rewind waits for the step in flight (harness review R1).
        with driving(run_id), delivery.for_the_run(getattr(record, "delivery_mode", "")), \
                on_the_build_model_only(bool(getattr(record, "local_only", False))), \
                _SegmentClock(runner, run_id, SEGMENT_PAUSE_AT_SECONDS) as clock:
            asyncio.run(runner._run_loop(record, document, repository, resume=resume))
        if clock.rang:
            carry_to_a_new_segment(runner, run_id)
    except _RETRYABLE as exc:
        if self.request.retries < self.max_retries:
            countdown = 5 * (2**self.request.retries)
            logger.warning(
                "Transient failure on run %s (attempt %s); retrying in %ss",
                run_id, self.request.retries + 1, countdown,
            )
            raise self.retry(exc=exc, countdown=countdown)
        _mark_failed(run_id, f"Infrastructure failure after retries: {exc}")
        raise
    except Exception as exc:  # noqa: BLE001
        # _run_loop already records the failure; this catches anything raised
        # outside it. Not retried: re-running would duplicate file writes and
        # model spend.
        logger.exception("Run %s failed permanently", run_id)
        _mark_failed(run_id, _explain_failure(exc))
        raise


__all__ = ["admission_ping", "celery_app", "execute_workflow_run"]
