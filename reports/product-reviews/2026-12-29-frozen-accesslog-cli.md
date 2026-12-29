# accesslog-cli (ARM 137), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 12:48 to 13:56 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| accesslog-cli, run-d4104935 | D | 9/9 | 4/4 | 6/7 | 0.6 (1.0), 5 of 7 conclusive | 1.0 | delivered | 68 min |

## What happened

- Every hidden and quality test passes, with every handoff check.
- Lost one capability test: "a line whose status or size is not a number is skipped and counts for nothing". The
  product counted the line as skipped but still added its size to `bytes` (310 where 10 was due).
- Arm D (LF.2349) checked 3 test files at writing, sent 2 back, and both were fixed. LF.2338 was not reached.
- One locked test (`--top` caps the list and defaults to five) was reclassified under dispute; no hidden test lost.
- The release found the product's `.venv` built for another interpreter and rebuilt it from its requirements.
- 11 contract lines were not checked at release.

## Filed

Nothing new: one capability loss, no hidden test lost.
