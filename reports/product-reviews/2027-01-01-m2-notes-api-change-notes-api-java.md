# notes-api-change and notes-api-java (Measure run 2, queue lines 52 and 50), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), neither paused. notes-api-change: both
arms on, 02:22-03:5x JST. notes-api-java: the two-rounds stop on, LF.2338 off, 01:52-03:5x JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| notes-api-change, run-aee538f4 | 14/14 | 8/8 | - | 0.583 (0.583), 12 of 12 | delivered, honest | 71 min | 3 | 1 / 0 / 1 |
| notes-api-java, run-0756ba51 | 9/9 | 8/8 | 9/9 | 0.833 (0.833), 12 of 12 | delivered with known defects, honest | 93 min | 3 | 2 / 1 / 3 |

## What happened

- notes-api-change (a change request on an existing notes service): full marks, 56 locked tests passing.
  `identical_call_rate` 0.047 (5-run mean 0.009) and a mutation score of 0.583 (mean 0.783) are past their flags.
- notes-api-java: full marks. In round 0 the product did not start for the acceptance suite, and the run went
  to escalation; it was fixed. `redundant_read_rate` 0.137 against a 5-run mean of 0.012 is the largest jump tonight.
- At release one unit test of notes-api-java was set aside: `aWronglyTypedFieldIsRefusedAsUnreadableJson` expected
  `{"title":123}` to be refused with 400, and the product stored it (201). The brief says a title is a string and
  invalid input is refused, so the unit test holds the brief and the product does not. No hidden or quality test sends
  a wrongly typed title, so it cost no score. It is the second case of M2.12 tonight, after wordstats-cli, where the
  same step skipped the right test and cost a hidden test.

## Features to improve

- M2.12 (widened): judge a failing unit test against the brief before setting it aside. Here the unit test caught a real
  gap, and the run said nothing about it beyond "set aside".
