"""Cancelling a run must not leave an unserializable result behind.

`cancel_run` revokes the worker task with `terminate=True, signal="SIGTERM"`,
which raises `SystemExit` inside the pool child. If the task stores a result,
Celery tries to encode that exception as JSON and cannot:

    Pool callback raised exception: EncodeError(
        TypeError('Object of type SystemExit is not JSON serializable'))

Measured on 2026-09-20 cancelling one run, which produced that line and two
full tracebacks for a cancellation the database had already recorded correctly.
A concurrent run on the same worker was still healthy and looked like the cause.

Nothing reads a result: the run store is what every caller queries, and no
`AsyncResult` is constructed anywhere in `app.server`.
"""

from __future__ import annotations


def test_the_workflow_task_stores_no_result():
    from app.server.tasks import execute_workflow_run

    assert execute_workflow_run.ignore_result is True, (
        "a terminated task will try to store SystemExit and fail to encode it"
    )

