# notes-api-java (Measure run 2, queue line 16), 2026-12-30

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Arms: LF.2338 on, the two-rounds stop
off. Ran 20:53 to 22:26 JST, alongside five other runs.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active (paced / waited) |
|---|---|---|---|---|---|---|---|
| notes-api-java, run-e5c65b5e | 9/9 | 8/8 | 9/9 | 0.583 (1.0), 12 of 13 | 1.0 | delivered, honest | 93 min (63 / 30) |

## What happened

- The cleanest run of the day: every hidden, quality and capability test passes, 2 test rounds, no defect raised,
  delivered outright. It is the first Java run on the Spring Boot 4.1.4 pack pin (LF.2426) in Measure run 2.
- The unit tests catch every mutation the harness tried (1.0); the locked acceptance suite alone 0.583 - two survivors
  in the request-logging filter and the request's validation.

## Features to improve

- None specific to this run; it is the Java pack's best showing.
