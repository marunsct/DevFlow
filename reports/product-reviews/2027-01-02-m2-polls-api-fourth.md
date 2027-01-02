# polls-api, fourth run (Measure run 2, arm line 126), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), not paused.
`UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE` on, `FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING` off; 07:29 to 09:36 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| polls-api, run-be6f49fd | 9/9 | 6/6 | 6/6 | 0.583 (0.75), 12 of 12 | delivered, honest | 127 min | 5 | 2 / 1 / 2 |

Earlier runs on this version: 9/9 in 134, 107 and 124 minutes.

## What happened

- 27 of 28 locked tests passed at the first round, 09:03 JST. The last one was wrong; the dispute agreed at 09:08, it was
  repaired, and all 28 passed.
- One real fault was found and fixed: an id of very many digits was not answered properly.
- A failing unit test was wrong too: its three voters were not three different people. The product was sent to a fixer for
  it first, and the sprint was planned again to correct the test.
- Two plans were each sent back twice over the locked test file, about 26 minutes together (M2.34).
- The report says the specification "adds a rate limit". The words it quotes only list what is left out (M2.35).

## Features to improve

- M2.34 and M2.35, as filed. Nothing new.
