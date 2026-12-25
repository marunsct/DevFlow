# shortlinks-api (ARM 259, arm E), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), harness cba9b18e throughout. LF.2338 on; arm E
(SPECIFICATION_SIZED_TO_THE_BRIEF) on, arms A, C and D off. Ran 14:53 to 16:21 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|---|
| shortlinks-api, run-4e4c3ee0 (this run) | E | 8/8 | 4/4 | 7/7 | 0.429 (0.857), 7 of 8 conclusive | 89 min |
| shortlinks-api, run-5b1f7976 (12-24) | A, E | 8/8 | 4/4 | 7/7 | 0.417 (0.667) | 270 min |
| shortlinks-api, run-a326c472 (12-24) | C | 8/8 | 4/4 | 7/7 | 0.25, thin: 4 conclusive (1.0) | 251 min |

## What it shows

- Full marks again on every hidden set. Handoff 1.0, locked suite 35/0, visible 1.0 against hidden 1.0. The verdict
  (delivered with cuts) was honest.
- 89 active minutes, against 251 and 270 for the week's two earlier runs of this brief.
- LF.2338 rewrote 2 failing unit test files beside the green suite. It kept 1 and put 1 back.

## The scorer bug it found (LF.2378)

The first score came back **unscored**. Another score was running in the worker at the same time. The first of the two
to finish removed all of `/tmp/bench-work` and `/tmp/bench-src`, so this run's hidden tests lost their folder and
pytest failed on `os.chdir`. Now each score removes only its own folders. This run, whose record held no score, was
scored again: 8/8.

## What did not

- The locked suite kills only 3 of the 7 conclusive changes; with the unit tests it kills 6. The reviewer named 13 gaps
  that were still open when the suite was locked. Among them: refusals accepted as 400 or 422 without proving the
  body, no `http://` create, and no check that a lookup leaves the visit count alone.
