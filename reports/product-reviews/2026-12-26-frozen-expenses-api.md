# expenses-api (ARM 265), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran with four runs at
once (01:07 to 02:19 12-26 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Wall |
|---|---|---|---|---|---|---|---|---|
| expenses-api, run-805cd450 | E | 10/10 (first scored 0/10, a rig bug) | 6/6 | 7/7 | 0.833 over 12 (0.917) | 1.0 | delivered | 72 min |

## The rig bug (LF.2380, scoring only)

- The first score was 0/10, 0/6, 0/7, read as a rig miss, for a product whose locked suite passed 60/0.
- The product names the day `spent_on` (the brief says "the date it was spent") and refuses any field it does not know.
  The rig's probe always sent the day as `date`, so every probe got 422 and the rig found no collection. The rig only
  tried its other spellings of the day after it had found the collection.
- Fixed in the rig: the probe tries the day under each spelling the rig already knows, then with no day, and the three rig
  sets are held to one file. The fix has a test that fails on the old rig. Rescored: 10/10, 6/6, 7/7. No harness change and no deploy.

## The product

- Full marks once read properly, in 72 minutes. No KPI was past 1.5x its 5-run mean. The locked suite is strong: 0.833
  mutation over 12 conclusive changes, and 0.917 with the unit tests.
- The release named its own gaps honestly. Two locked tests (an infinite or NaN amount) were reclassified under dispute.
  One design review finding was left open (the specification holds `note` to a length the brief never sets). One line of
  the interface contract (PATCH on a missing expense) was not checked at release.
