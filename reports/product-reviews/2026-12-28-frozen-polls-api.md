# polls-api (frozen week, 12-27 to 12-28): ARM 125

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| polls-api, run-2a0c7fb1 | A C E (LF.2338 always on) | 9/9 | 6/6 | 6/6 | 0.833 (0.917) | 1.0 | delivered_with_cuts | 400.7 min |

- Ran 20:50 12-27 to 04:03 12-28 JST, through the 21:52 host reboot (resumed by the harness at 22:23). Every hidden,
  quality and capability test passes; verdict honesty is `ok`, with no silent loss, false acceptance or false alarm.
- The cuts: three locked tests were reclassified under dispute (an invalid create answers 400 and saves nothing; a poll
  created after a restart is listed; data kept in the `DATA_DIR` folder). The hidden tests pass regardless. Six unit
  tests were set aside, not raised as defects: they failed in 2 measurements while the locked suite passed in full.
- Four specification contradictions were settled by escalation (DR-9 to DR-12); two more (CORS headers, request bodies
  in logs) were left open.
- A deliberate change the release check made (`or` made `and` in `app.py` line 57) went unnoticed by every unit test;
  the sprint had no fix round to spare.
- Arm A (LF.2347) fired: 2 offered, 2 kept; its own read rose from 0.8 to 1.0 over 10 conclusive changes. LF.2338
  rewrote failing unit test files 6 times (2 kept, 4 put back). Arm D was off.
- The scorer flagged defects left open (10 against a 5-run mean of 3.8), fixes reverted (3 against 0.8), identical calls
  (0.062 against 0.033) and the prefill-to-decode ratio (7.6 against 4.6).
