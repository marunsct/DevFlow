# openhours-lib (frozen week, 12-28): ARM 294

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| openhours-lib, run-9d4228b2 | A (LF.2338 always on) | 10/10 | 5/5 | 8/8 | 0.833 (0.833) | 1.0 | delivered_with_known_defects | 255.7 min |

- Ran 04:16 to 08:33 JST. Every hidden, quality and capability test passes, including the capability tests on a shop
  open one day a week that the 12-27 run lost. Verdict honesty is `ok`, with no silent loss, false acceptance or false
  alarm.
- Two locked cases were reclassified under dispute (AC-3, hand-typed variants of the same week). The suite's repair ran
  out of rounds and kept its best measured version.
- The known defects: a milestone-review [major] recorded as minor (the repeated-day error message prints the pattern
  rather than the day), and a design-review [major] left open by escalation (`next_close_at`'s same-day check is
  specified without the holiday test). The release check found one change no test noticed (`hours.py` line 20).
- Arm A (LF.2347) reached its step and offered nothing; its read stayed 0.9. Arms C, D and E were off; LF.2338 was not
  reached. The scorer flagged the prefill-to-decode ratio (7.2 against a 5-run mean of 4.7).
