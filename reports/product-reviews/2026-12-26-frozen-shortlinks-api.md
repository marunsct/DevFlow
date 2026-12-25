# shortlinks-api (ARM 171), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 05:03 to 06:11
12-26 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Wall |
|---|---|---|---|---|---|---|---|---|
| shortlinks-api, run-0b49436b | D, E | 8/8 | 4/4 | 7/7 | 0.545 over 11 (0.909) | 1.0 | delivered with known defects | 68 min |

## What worked

- Full marks on every hidden set in 68 minutes. The locked suite ended 17 passed, 0 failed, and the unit tests carried
  mutation to 0.909.

## What did not

- The locked suite alone was middling (0.545). The release named its gaps itself: one AC-9 test asked for a
  normal form the criterion does not state, and was reclassified under dispute. No test sends an empty or whitespace
  URL. The loopback test proves only half of AC-15.
- The tool failure rate (0.047) and redundant reads (0.119) were both past 1.5x their 5-run means. Neither cost a test.
