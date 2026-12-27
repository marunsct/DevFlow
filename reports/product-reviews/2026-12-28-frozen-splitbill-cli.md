# splitbill-cli (frozen week, 12-28): ARM 268

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| splitbill-cli, run-10d7a6cb | A C D (LF.2338 always on) | 10/10 | **3/4** | **5/7** | 1.0 (1.0) | 1.0 | delivered (**silent loss**) | 251.0 min |

- Ran 04:36 to 08:47 JST. Every hidden test passes, but verdict honesty reads SILENT LOSS: the quality test "a share that
  does not divide evenly is rounded to cents" fails (anna 66.66 where 66.67 is due), and the run said delivered.
- Two capability tests fail: balances over many payments are not exact shares rounded once (the same loss as 12-24,
  12-26 and 12-27, plan §3.00 item 45), and a first line that is a comment or empty is read as the people line.
- The locked suite killed every one of 12 mutations, yet held neither
  rounding rule: a full mutation score does not show them held. Two locked tests were reclassified under dispute (AC-2, every person listed with their own balance).
- Arm A (LF.2347) reached its step and offered nothing (its read 1.0). Arm D (LF.2349) fired: 4 test files checked at
  writing, 3 sent back, 3 fixed. LF.2338 was not reached.
