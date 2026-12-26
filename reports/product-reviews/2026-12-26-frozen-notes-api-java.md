# notes-api-java (ARM 250), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Started 07:43 JST. It
failed at 09:42 because the model server was unreachable: the host had OOM-killed it at 08:32. It was resumed at
10:33 after the owner restarted inference, and finished at 12:24.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-java, run-b3151de7 | A, C, D | 9/9 | 8/8 | 9/9 | 0.75 over 12 (0.75) | 1.0 | delivered with known defects | 162 min |

## What worked

- The resume worked: the run lost nothing to the outage, and it scored full marks on every hidden set. The locked
  suite ended 19 passed, 0 failed.
- Arm D was the busiest tonight: it checked 2 test files when they were written, and 1 did not load. It sent 3 back
  and fixed 1 at writing.

## What did not

- The release named 24 gaps. Most are suite findings still open at the lock:
  - refusals are asserted only as 400, though the brief allows 400 or 422;
  - no test sends a refused PUT;
  - nothing proves the service listens on loopback only.
- Arm A offered nothing: by its own read, the suite already killed all 10 of its changes.
- One reply was lost to the length cap (3.5% of output). Tool failures (0.052) and identical calls (0.055) were past
  1.5x their 5-run means. LF.2338 fired once and its rewrite was put back.
