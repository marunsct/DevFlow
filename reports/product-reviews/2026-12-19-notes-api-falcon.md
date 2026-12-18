# notes-api on Python/Falcon, 2026-12-19

run-42771aa6, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed versions** (deploy at 06:49 JST).

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 9/9 | 8/8 | delivered with cuts | 1.0 | none |

## What to improve

1. **The product carries a second entry nothing runs.** The plan's `wsgi.py` was written, but `start.sh` still served
   the setup's placeholder app, so the routes were patched into `main.py`'s app at import. The harness had locked the
   start script (fixed, LF.2282; this run's work orders were made before the fix arrived).
2. **6 unit tests were set aside**, among them three on how the served app and a non-string `body` behave. A set-aside
   test is a behaviour no unit test now holds; the hidden tests did not lose a point on it.
3. **One deliberate code change went unnoticed** by the locked suite (`app.py` line 44).

## Added value

A running service with README, CI file and tests on a framework no ready pack covers. The verdict says what was cut
and what was not checked.
