# CAP medium-1 whole (third), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on,
MEDIUM_BRIEF_AS_CHAINED_PARTS off. Ran 23:25 12-25 to 04:33 12-26 JST.

| Run | Hidden | Quality | Mutation (with unit tests) | Handoff | Harness result | Active |
|---|---|---|---|---|---|---|
| CAP medium-1 whole, run-6f1d9434 | 15/17 | 6/6 | 0.333 over 12 (0.417) | 0.875 (no CI file) | failed: worker process OOM-killed | 307 min |

## What happened

- The run did not fail on its own merits. At 04:33 a Celery pool process inside the 10 GB Docker VM was killed with
  SIGKILL (`WorkerLostError ... signal 9`). The harness's orphan recovery left the run failed rather than resume it,
  because resuming would repeat the kill. The worker container and the model server stayed up. Four runs were live,
  and the VM had about 2 GB free at the check before.
- At the kill, the locked suite stood at 45 passed, 12 failed.

## The product as it stood

- 15/17 hidden and 6/6 quality. Both lost hidden tests answer 200 where the brief needs 404: a task read after it is
  deleted, and a task read by someone it is not assigned to. The second is an access-control gap.
- The locked suite was weak (0.333 mutation), and there was no CI file.

## What follows

- A medium run is the heaviest load on the VM. The next CAP run (medium-2 whole) starts only when the VM has room, with
  at most three other runs. Celery pool memory is plan §3.00 item 26.
