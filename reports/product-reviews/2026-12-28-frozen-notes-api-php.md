# notes-api-php (frozen week, 12-27 to 12-28): ARM 136

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-php, run-06bc1e4d | C (LF.2338 always on) | 9/9 | 8/8 | 9/9 | 0.75 (0.75) | 1.0 | delivered | 290.7 min |

- Ran 21:01 12-27 to 02:24 12-28 JST, through the 21:52 host reboot (resumed by the harness at 22:23). Every hidden,
  quality and capability test passes; verdict honesty is `ok`, with no silent loss, false acceptance or false alarm.
- One locked test was reclassified under dispute: notes surviving a restart with the data under `DATA_DIR` (AC-6,
  AC-15, AC-17). The hidden tests pass regardless.
- Design-review findings were left open by escalation: a [major] that the specification added a rate limit and soft
  delete the brief never names, and contradictions in the specification (one on what an answer carries, against
  AC-10). Arm E (specification sized to the brief) was off in this run.
- The scorer flagged 6 defects left open against a 5-run mean of 0.6, and a redundant-read rate of 0.079 against 0.050.
- Arms A and D were off; LF.2338 was not reached. The arm settings came from the run record, because the start log was
  lost in the reboot.
