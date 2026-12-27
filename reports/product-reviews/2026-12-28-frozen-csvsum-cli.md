# csvsum-cli (frozen week, 12-28): ARM 218

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| csvsum-cli, run-8b59ed22 | A C (LF.2338 always on) | 9/9 | 6/6 | 6/6 | 0.917 (1.0) | 1.0 | delivered | 238.6 min |

- Ran 02:27 to 06:25 JST. Every hidden, quality and capability test passes; verdict honesty is `ok`, with no silent
  loss, false acceptance or false alarm.
- One locked test was reclassified under dispute (`test_ac2_empty_cell_counts_per_column`); the hidden tests pass
  regardless.
- Seven specification contradictions were left open by escalation, all about the summary's fields (distinct and most
  frequent values, what counts as a numeric column, min/max/total/average).
- Arm A (LF.2347) reached its step but offered nothing: its read stayed 0.8 over 10 conclusive changes. The release-time
  read of the locked suite is 0.917. LF.2338 rewrote 2 failing unit test files on their own, both kept. Arm D was off.
- The scorer flagged identical calls (0.072 against a 5-run mean of 0.031).
