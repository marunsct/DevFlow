# notes-api-rust (frozen week, 12-28): ARM 283

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-rust, run-05695e8a | E (LF.2338 always on) | 9/9 | 8/8 | 9/9 | 0.917 (0.917) | 1.0 | delivered | 264.7 min |

- Ran 06:20 to 10:45 JST. Every hidden, quality and capability test passes; verdict honesty is `ok`, with no silent
  loss, false acceptance or false alarm.
- One locked test was reclassified under dispute (AC-15, the service starts on 127.0.0.1 at the `PORT` and `DATA_DIR`
  it was given). Eight review notes on the locked suite were open at lock, most about AC-15 (no test shows `start.sh`
  honours a given `PORT`, nor the failure half of the setting contract) and AC-13/AC-18 (a refused write is not shown
  to leave the file on disk unchanged).
- Two design-review majors were settled by escalation (DR-13, DR-14). A deliberate change (`store.rs` line 111, `+ 1`
  made `- 1`) was noticed by no unit test; the sprint had no fix round to spare.
- Arms A, C and D were off; LF.2338 was not reached. The scorer flagged defects left open (3 against a 5-run mean of
  1.4).
