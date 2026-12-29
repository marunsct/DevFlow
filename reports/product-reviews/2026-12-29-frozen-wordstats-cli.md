# wordstats-cli (ARM 308), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 13:57 to 15:13 JST
(paused by the RAM guard 14:43-14:44 JST and resumed when memory recovered).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| wordstats-cli, run-a7e7664c | C, D, E | 8/8 | 6/6 | 6/6 | 0.8 (1.0), 5 of 5 conclusive | 1.0 | delivered with known defects | 75 min |

## What happened

- Every hidden, quality and capability test passes, with every handoff check. No silent loss, no false alarm.
- Four locked tests were reclassified under dispute (`--top N` output, its JSON form, ties, and a non-integer `--top`);
  none cost a hidden test.
- A milestone review [major] was recorded minor and is open at release: standard input is line-ending-normalised
  while a file is not, so the same content can count differently (item 23's shape).
- Arm D (LF.2349) checked 1 test file at writing and sent it back. LF.2338 was not reached.
- The release found the product's `.venv` built for another interpreter and rebuilt it from its requirements.
- The one-sample RAM dip paused this run for about a minute; it resumed and finished normally.

## Filed

Nothing new (item 23 covers a finding recorded below its severity).
