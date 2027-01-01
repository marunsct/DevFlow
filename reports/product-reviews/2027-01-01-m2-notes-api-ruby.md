# notes-api-ruby, second run (Measure run 2, queue line 65), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Both arms off. 08:04-08:52 JST, not
paused.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| notes-api-ruby, run-38da7cb0 | 9/9 | 8/8 | 9/9 | 0.75 (0.75), 12 of 12 | delivered with cuts, honest | 48 min | 3 | 1 / 1 / 0 |

## What happened

- Full marks in 48 active minutes. The round-0 mutation defect (`&&` made `||` in `app.rb` line 106, unnoticed) was
  fixed.
- Two criteria shipped deferred: AC-6 and AC-17, both needing a restart. The harness starts one service for the suite
  and gives a test no restart, and a test may not start the product itself. The product passes the hidden restart
  tests. AC-15 (the start line) was proven by the harness's own start. This is the M2.9 family: restart-persistence
  criteria the locked suite cannot prove. Here they were deferred honestly, not left as failing tests.
- `redundant_read_rate` 0.108 (5-run mean 0.025).

## Features to improve

- M2.9: give the locked suite a harness-run restart, so restart criteria are proven and not deferred.
