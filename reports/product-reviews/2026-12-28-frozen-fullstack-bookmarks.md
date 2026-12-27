# fullstack-bookmarks (frozen week, 12-27 to 12-28): ARM 197

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| fullstack-bookmarks, run-f5b677ef | C E (LF.2338 always on) | 8/8 | 7/7 | 7/7 | 0.583 (0.667) | 1.0 | delivered_with_cuts | 143.7 min |

- Ran 22:38 12-27 to 01:02 12-28 JST, after the host reboot. Every hidden, quality and capability test passes; verdict
  honesty is `ok`, with no silent loss, false acceptance or false alarm.
- The cuts: three locked tests were reclassified under dispute: the saved bookmark's answer and an empty tag stored as
  "" (AC-12), extra fields in a POST body ignored (AC-12), and the list's exact element shape, newest first (AC-2, AC-11,
  AC-16). The hidden and capability tests on the same points pass.
- An escalation (DR-12) closed the one sprint after 3 of 3 remediation rounds (5, 2, then 1 defect found): every
  acceptance test due passed and only unit tests failed.
- Arms A and D were off, and LF.2338 was not reached. No KPI went past 1.5 times its 5-run mean.
