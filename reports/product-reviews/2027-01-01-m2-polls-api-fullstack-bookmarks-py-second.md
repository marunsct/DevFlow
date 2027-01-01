# polls-api and fullstack-bookmarks-py (Measure run 2, arm lines 97 and 95), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Not paused. In both runs the two-rounds
stop was on and LF.2338 off.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| polls-api, run-b8b9aa86 | 9/9 | 6/6 | 6/6 | 0.583 (1.0), 12 of 12 | delivered with known defects, honest | 124 min | 6 | 4 / 4 / 0 |
| fullstack-bookmarks-py, run-51d183ba | 8/8 | 7/7 | 7/7 | 0.25 (0.667), 12 of 12 | delivered, honest | 192 min | 5 | 3 / 1 / 1 |

Times: polls-api 20:32-22:36 JST, fullstack-bookmarks-py 19:01-22:13 JST.

## What happened

- **polls-api** did not start at the first test round; one rewrite fixed it. It was first accepted at 22:17 JST, then held
  because a vote could be refused for the wrong reason first (someone voting twice, with an option that does not exist).
  That was fixed, and the review at 22:34 confirmed it.
- Its release still lists that finding as open, and the verdict says "known defects" because of it (M2.18).
- Its release also skipped a unit test, which asserts that no `data` folder exists in the product. I did not look into
  why it failed there.
- **fullstack-bookmarks-py** passed its locked suite by 21:22 JST, after a dispute corrected one page test. It then spent
  about 50 minutes more on a second attempt, started by an accessibility fault in the page's list (a real one, fixed).
- Its locked suite caught only 3 of 12 deliberate changes. Earlier runs of this brief scored between 0.0 and 0.75, mostly
  at 0.33 or lower. This is the clearest case of the recurring low score on page products.

## Features to improve

- M2.18, sixth case. A finding closed by a later review must not reach the release.
- Low mutation scores on page products: look at this brief first when the recurring notes are totalled.
