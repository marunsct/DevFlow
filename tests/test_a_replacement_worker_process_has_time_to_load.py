"""A worker process that replaces one that ended loads the whole application before it reports itself up.

Celery kills one that has not reported within `worker_proc_alive_timeout`, four seconds by default, and starts
another. On a worker held to two processors, loading took about four seconds idle: after a cancelled run every
replacement was killed, a new one started, and the slot never came back while the loop used a processor."""

#: Many times the measured load time, so a busy, processor-limited host still reports in.
SECONDS_A_LOADED_HOST_MAY_NEED = 60


def test_a_replacement_worker_process_is_not_killed_while_it_loads() -> None:
    # Imported here, not at the top: importing at collection configured the queue before the suite stood one in.
    from app.server.tasks import celery_app

    assert celery_app.conf.worker_proc_alive_timeout >= SECONDS_A_LOADED_HOST_MAY_NEED
