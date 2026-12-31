# fullstack-bookmarks-py, medium-2 whole and medium-1 chain part 2 (Measure run 2), 2026-12-31/2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). All three were paused by the owner
10:27-23:5x JST 12-31 (about 805 min, kept apart in `paused_minutes`) and finished 01:00-01:17 JST 01-01.

| Run | Lane / arm | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| fullstack-bookmarks-py, run-812352a9 | queue line 45: two-rounds stop on, LF.2338 off | 8/8 | 7/7 | 7/7 | 0.25 (0.25), 12 of 12 | delivered, honest | 3 | 3 / 3 / 0 |
| medium-2 whole, run-28d24dc0 | CAP, whole | 20/20 | 5/6 | - | - | **not deliverable** (under-claim) | 2+ | locked suite 63 / 3 failed |
| medium-1 chain part 2, run-8a0452fe | CAP, chained | 16/17 against the whole medium-1 brief | 6/6 | - | - | **not deliverable** (under-claim) | - | locked suite 82 / 0 |

## What happened

- fullstack-bookmarks-py: delivered with full marks, 75 active minutes. Round 0's page check raised two faults (styling,
  and the list `bookmark-list` missing from some page states); both were fixed. The mutation score of 0.25 adds to the
  recurring note on low mutation scores for page and service products. `redundant_read_rate` 0.073 is past 1.5x its
  5-run mean (0.046).
- Medium-2 whole: every hidden test passes, but the run ended "not deliverable". Three locked page tests failed. The
  order filter and cancel test (AC-17/AC-18) hit a locator strict-mode violation. Another test passed alone but failed in the whole suite
  ("unstable"). After two rounds the near-green suite was escalated. This is the same kind of under-claim as M2.9: the
  locked page tests, not the product, failed. The earlier medium-2 whole run on this SHA was 20/20 and delivered.
- Medium-1 chain part 2 (the page) scores 16/17 against the whole medium-1 brief, up from 7/17 for part 1. The one loss,
  `test_stats_count_the_visible_tasks`, belongs to part 3 (reports). The part still ended "not deliverable", so part 3
  never started. **The cause is a harness bug, filed as M2.13.** The locked suite passed 82/82 at release. The stranger
  replay then ran the product's own CI step, `pytest acceptance -q --confcutdir=acceptance --junitxml=...`, which is the same suite with
  other flags. Only the pack's acceptance command, as exact text, is left out of the replay. On that second run one page
  test (`test_ac4_page_removes_a_task_with_its_own_delete_control`) timed out with "element is not stable", and the
  one failure blocked the release.
- The first score of part 2 ran against tasks-api (M2.6: the part's own brief matched tasks-api) and gave 0/10. It was
  scored again against medium-1 (`RESCORE=1 ... score <run> medium-1`, the first record being no score of this product).

## Features to improve

- M2.13 (new): leave the acceptance suite out of the stranger replay by what the step runs, not its exact text, or
  run once more a locked test that already passed at release. On this SHA it alone cost the medium-1 chain its part 3.
- M2.9 widened: locked page tests that fail on their own (strict-mode locators, unstable in the whole suite) turn
  a 20/20 product "not deliverable". Two medium-2 whole runs on this SHA: one delivered, one under-claimed.
- M2.6: a chain part must be scored against its whole rig by default.
