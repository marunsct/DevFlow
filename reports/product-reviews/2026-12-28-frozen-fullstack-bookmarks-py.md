# fullstack-bookmarks-py (frozen week, 12-27 to 12-28): ARM 150

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| fullstack-bookmarks-py, run-f61ce41d | A D E (LF.2338 always on) | 8/8 | 7/7 | 7/7 | 0.75 (0.833) | 1.0 | delivered | 415.2 min |

- Ran 21:05 12-27 to 04:33 12-28 JST, through the 21:52 host reboot (resumed by the harness at 22:23). Every hidden,
  quality and capability test passes; verdict honesty is `ok`, with no silent loss, false acceptance or false alarm.
- One locked test was reclassified under dispute (AC-8, a bookmark without a title or with a non-http URL is not saved).
- Arm A (LF.2347) fired: 12 offered, 5 kept (refused: 4 never ran, 3 noticed no change); its own read rose from 0.3 to
  0.8 over 10 conclusive changes. Eight review notes on the locked suite were still open at lock, for example a fixed
  one-second sleep in place of an assertion (AC-8), and "nothing stored" proofs that compare the whole store and so
  count other tests' records (AC-12, AC-17).
- Arm D (LF.2349) fired: 3 test files checked at writing, 4 sent back, 4 fixed. LF.2338 was not reached.
- Two development-only dependencies carry advisories and do not ship: `parse5` 7.3.0 (high) and `tinypool` 1.1.1
  (critical).
- The scorer flagged identical calls (0.075 against a 5-run mean of 0.026) and the prefill-to-decode ratio (10.3 against
  5.2).
