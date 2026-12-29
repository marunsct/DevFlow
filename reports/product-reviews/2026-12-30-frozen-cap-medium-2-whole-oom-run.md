# CAP medium-2 whole, the run killed by memory on 12-26 (scored 12-30)

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on,
MEDIUM_BRIEF_AS_CHAINED_PARTS off. Ran 05:39 to 13:26 JST 12-26. It was left failed after the worker was
out-of-memory killed (plan item 44), and scored on 12-30 07:10 JST after the week's last run, with nothing else
running. This is its first score, not a rescore.

| Run | Hidden | Quality | Mutation (with unit tests) | Handoff | Harness result | Active (KPI) |
|---|---|---|---|---|---|---|
| CAP medium-2 whole, run-b9ecaa82 | 20/20 | 5/6 | 0.5 over 12 (0.667) | 0.75 (no CI file, shipped data) | failed: worker killed by memory | 370 min (17 paused) |

## What happened

- Even as a killed run, the product it left passes every hidden test, with the locked suite at 52 passed and 4 failed
  when it stopped. The lost quality edge is the same as in the 12-30 medium-2 run: a fractional restock quantity is
  accepted (201).
- The scorer had to rebuild the product's environment, because its `.venv` was built for another interpreter.
- Because the run was killed, it never reached a verdict, and the handoff misses the CI file and ships data.
- With this score, three of the eight medium-2 runs scored reach 20/20 hidden, two of them this week. None was
  accepted whole by the harness.
