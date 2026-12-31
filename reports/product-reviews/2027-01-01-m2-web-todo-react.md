# web-todo-react (Measure run 2, queue line 60), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). The two-rounds stop on, LF.2338 off.
05:55-07:4x JST. The RAM guard paused it 06:15-06:19 (2.3 min in `paused_minutes`) after the worker's memory kill.

| Run | Hidden | Quality | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|
| web-todo-react, run-2390df7b | 10/10 | 6/6 | 0.75 (0.833), 12 of 12 | delivered, honest | 86 min | 6 | 3 / 0 / 5 |

## What happened

- Full marks after a memory pause; the resume from the stage boundary worked.
- AC-2/AC-9 (marking items done and not done) and AC-16 (responsive layout) failed in round 0 and passed by release.
  The ledger counts 5 defects left open (5-run mean 2.4), and none cost a test.
- Two sandbox containers were killed for memory at 07:55 JST, while this run and two others were being scored; which
  sandboxes they were is not recorded. Its mutation score still covers 12 conclusive changes of 12 tried.

## Features to improve

- None new.
