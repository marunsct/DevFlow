# notes-api-go (ARM 236), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), **cba9b18e** (the first queue run after the 09:01 deploy of
LF.2371-2376). Arm E on (`SPECIFICATION_SIZED_TO_THE_BRIEF`), arms A, C and D off, LF.2338 on. Ran beside up to four
other runs (09:23-10:57 JST).

| Run | Hidden | Quality | Mutation (with unit tests) | Visible | Active |
|---|---|---|---|---|---|
| run-d05291ab | 9/9 | 8/8 | 0.667 (0.75) | 1.0 (suite 11 passed / 0 failed) | 93 min |

## What happened

- **A clean delivery.** Full hidden marks, every edge of the brief held, verdict honest, handoff 1.0, no gap between
  the visible and hidden scores.
- **A major review finding was still open at release.** The milestone review found that the JSON file store changes
  its in-memory document before the durable write and never rolls it back when the write fails. It was released
  open. No hidden test fails a write, so it cost no score; it is the kind of finding the scorer reports as preceding
  a lost hidden test in 9 of 79 runs.
- **The arms A, C and D effects were not reached** (they were off); LF.2338 was not needed, since the suite was green
  with no unit test failing beside it.

Nothing new to file.
