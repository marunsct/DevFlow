# textkit-lib (Measure run 2, queue line 68), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). LF.2338 on, the two-rounds stop off.
08:55-10:1x JST. The RAM guard paused it 09:05-09:10 (4.4 min in `paused_minutes`) during the medium-1 mutation.

| Run | Hidden | Quality | Capability | Mutation | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| textkit-lib, run-b43ae0ae | 8/8 | 7/7 | 7/7 | 1.0, 2 of 2 - thin | delivered with cuts, honest | 58 min | 6 | 4 / 0 / 5 |

## What happened

- Full marks. AC-2 (word count) failed in rounds 0 and 1, but here the locked test was the one in the wrong. The
  dispute judged the test `test_ac2_ac7_word_count_non_whitespace_runs_and_edges[\n\ta\n-2]` unable to pass whatever
  is built. It and two truncation tests were reclassified, and AC-2 and AC-7 shipped deferred. The product passes the
  hidden word-count tests.
- This is the other side of M2.12 (wordstats-cli), where a wrong locked oracle went unnoticed and the right unit test
  was set aside. Here the dispute caught the wrong locked test. What the two cases have in common is a locked
  expectation the brief does not support. Judging it against the brief is what settled it.
- The scorer tried only 2 mutations, too few to compare.

## Features to improve

- M2.12: the dispute that settled this run judged a locked test against the brief. The same judgement, applied when
  a unit test and the locked suite disagree, would have caught wordstats-cli.
