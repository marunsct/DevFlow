# pantry-api and wordstats-cli (Measure run 2, queue lines 44 and 42), 2026-12-31/2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Both started on the morning of
12-31, were paused by the owner 10:27-23:5x JST (about 805 min, kept apart in `paused_minutes`), and finished about
00:45 JST 01-01.

| Run | Arm | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / open |
|---|---|---|---|---|---|---|---|---|---|
| pantry-api, run-fd3f19af | LF.2338 on, two-rounds stop off | 10/10 | 6/6 | 9/9 | 0.5 (0.75), 12 of 12 | delivered, honest | 64 min | 3 | 0 / 0 |
| wordstats-cli, run-7d9b2f92 | two-rounds stop on, LF.2338 off | 7/8 | 5/6 | 4/6 | 1.0, 4 of 5 (thin) | delivered with cuts, **silent loss** | 60 min | 3 | 4 / 3 |

## What happened

- pantry-api: clean. The locked suite missed one mutation (`kitchen_stock/models.py` line 37, `True` made `False`).
  This is the same note on low mutation scores for service products that recurs across this Measure run.
- wordstats-cli lost `test_reads_standard_input` (`it's a test` counted as 4 words, not 3) and the quality edge
  `test_apostrophes_stay_inside_a_word_and_punctuation_splits` (7 words, not 5). The harness finished it as delivered
  (with cuts) without warning of the loss. It is the first silent loss and false acceptance on a small brief in this
  Measure run.
- The cause is a wrong oracle in the locked acceptance suite. The suite computes its expected counts with
  `re.compile(r"[^\W_']+")`, and its comment says "the apostrophe is added explicitly". Inside a negated class the
  apostrophe is excluded, so `it's` is two words. Its own case labels contradict the counts it computes: one comment
  calls `don't 42nd` "one word". The product copied the same pattern, so every locked test passed.
- The product's own unit test was right. `test_count_text_treats_an_apostrophe_as_part_of_a_word` failed with
  `(3, 1, 10) == (2, 1, 10)` at release. Because the locked suite was green, the harness marked it skipped ("set aside
  at release") instead of judging it against the brief. The brief's rule is plain: "A word is a run of letters, digits
  and apostrophes."
- KPI flags on wordstats-cli: `identical_call_rate` 0.101 (5-run mean 0.042) and `defects_left_open` 3 (mean 1.4).

## Features to improve

- Filed as M2.12: a unit test that fails beside a green locked suite is set aside unread. When the two disagree on a
  value, the harness should decide which one the brief supports before skipping either. Here it skipped the right
  test and shipped the wrong suite.
- Review item 3, `EXPECTED_VALUES_WORKED_OUT_BLIND` (LF.2449, branch not merged), is aimed at this kind of case: expected values
  worked out by hand from the brief, not computed by an oracle that can share the product's mistake. This run is
  measured evidence for it, beside its narrow replay pass.
- LF.2338 was off in this arm, so this run does not say what a repair beside a green suite would have done. A repair
  that edits the unit test to match the product would make this case worse. The M2.12 fix must judge against the
  brief, not against the suite.
