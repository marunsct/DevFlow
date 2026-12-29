# recipescale-cli (ARM 309), 2026-12-30

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 30c00827 throughout (not mixed). LF.2338 on. Ran 05:04
to 05:59 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| recipescale-cli, run-2848a3c9 | E | 9/9 | 4/4 | 5/5 | 0.857 (1.0), 7 of 8 conclusive | 1.0 | delivered | 54 min |

The previous run of this family (12-28, arms D E) was 9/9 4/4 5/5, delivered, mutation 0.5 (0.833), in 169 min.

## What happened

- A clean run in 54 minutes: every hidden, quality and capability test passes, and the verdict "delivered" is honest.
  The scorer flags no KPI regression.
- Arm E kept the specification to the brief. Design review settled four contradictions (DR-10 to DR-13); two
  wording clashes about the test module were left open.
- LF.2338 rewrote one failing unit test file beside the green suite and kept it. Arms A and D were off.
- Four review notes were open at the lock. Among them: the error-message test requires exactly one line on stderr,
  and the quantity tolerance the brief describes (`1.5`, `1/2`) has no locked test telling the cases apart. The hidden
  sets pass on all of them.
