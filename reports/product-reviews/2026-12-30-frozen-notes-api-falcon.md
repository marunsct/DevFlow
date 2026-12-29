# notes-api-falcon (ARM 151), 2026-12-30

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 30c00827 throughout (not mixed). LF.2338 on. Ran 00:51
to 03:20 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-falcon, run-ef55604e | A, C, E | 0/9 | 0/8 | 0/9 | 0.417 (0.5), 12 of 12 conclusive | 1.0 | delivered | 149 min |

The previous run of this family (12-29, arms C E) was 9/9 8/8 9/9, delivered with known defects.

## What happened

- **The service never started under the scorer, so every hidden, quality and capability test failed at setup.** The
  harness released it as "delivered" with the locked suite at 17 passed, 0 failed. The scorer marks a silent loss and
  a false acceptance.
- **The cause is in `start.sh`.**
  - The preflight runs the project's own interpreter (`.venv/bin/python`).
  - But the server line is `command -v gunicorn && exec gunicorn ...`, which runs whatever `gunicorn` comes first on
    the PATH.
  - Inside the harness's sandbox that was the project's own. On the scorer's machine it was another environment's
    `gunicorn`, which cannot import `falcon`, so every worker failed to boot (`HaltServer ... WORKER_BOOT_ERROR`).
  - A user with a global gunicorn would hit the same.
  - I checked that this was not the memory dip at 03:22: the scorer's `gunicorn` really does lack `falcon`.
- **Nothing in the run tried the start line outside the project's own environment.** The release's stranger replay
  passed, and the locked suite starts the service in the sandbox, where the PATH leads to the project's tools.
- Two locked tests were reclassified under dispute, the two about the service on its port and data surviving a
  restart. The sprint was re-planned once. A design-review major finding stayed open: the interface contract's
  criterion identifiers collide with the acceptance criteria's.
- Arm A offered nothing before the lock (score 0.7 over 10 conclusive). LF.2338 and arm D were not reached.

## To improve (after the week)

- Filed as plan item 65: a start command that runs a tool by bare name from the PATH, when the project has its own
  environment, should be a release finding. It is language-agnostic: the stranger replay runs the start line with a
  PATH that holds a different copy of the same tool, or the check reads the start line for a bare tool name next to
  a project environment.
