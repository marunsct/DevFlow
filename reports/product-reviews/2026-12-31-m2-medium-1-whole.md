# medium-1, chained cut refused so built whole (Measure run 2, capability lane), 2026-12-30/31

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). It was started with chained parts on
(`RUN_NAME="CAP medium-1 chained"`). The cut was refused: part 1 had 25 numbered criteria, past the 21 of the largest brief
measured to deliver (M2.7). So it ran whole. 19:21 to about 02:45 JST, alongside five other runs.

| Run | Hidden | Quality | Mutation (with unit tests) | Handoff | Verdict | Active (paced / waited) | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| medium-1 whole, run-b1cbffdb | 17/17 | 6/6 | 0.25 (0.333), 12 of 12 | 1.0 | delivered with known defects, honest | 427 min (295 / 132) | 15 | 16 / 4 / 17 |

## What happened

- Every hidden and quality test passes. With medium-2 whole (20/20), both medium briefs have now been delivered whole
  with full hidden marks on this SHA. The two chained attempts did not get there: medium-1 part 1 scored 12/17 and part 2
  was killed for lack of memory, and medium-2 part 1 stopped on AC-7.
- The handoff is honest about what it did not prove: 38 gaps, among them AC-17 and AC-19, which shipped deferred and
  unproven by the suite. The locked suite ended 48 passed and 2 failed, and the hidden tests pass anyway.
- Long-standing defects: 9 acceptance tests answered 401 for most of the run, and deleting a task twice did not read
  back right. 17 defects were left open and 3 fixes reverted.
- The mutation score of 0.25 (5-run mean 0.417) is the weak spot: the locked suite kills 3 of 12 changes.

## Features to improve

- The chained-versus-whole question: on this SHA, whole builds lead on both medium briefs. A new medium-1 chained run started
  at 02:52 JST; if its cut is accepted, it is the next comparison point. Keep M2.6-M2.8 filed. Do not drop the
  chained approach on two failed attempts: one was a memory kill and one a stuck defect (owner: chained parts kept).
- Mutation strength on large briefs (0.25 here, 0.333 on medium-2 whole) is the clearest weakness across both mediums.
