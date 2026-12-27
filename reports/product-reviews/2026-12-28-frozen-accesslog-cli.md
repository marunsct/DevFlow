# accesslog-cli (frozen week, 12-28): ARM 271

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| accesslog-cli, run-a400b712 | C D E (LF.2338 always on) | 9/9 | 4/4 | 7/7 | 0.625 over 8 (1.0) | 1.0 | delivered_with_known_defects | 140.3 min |

- Ran 03:57 to 06:18 JST. Every hidden, quality and capability test passes; verdict honesty is `ok`, with no silent
  loss, false acceptance or false alarm.
- The known defect: a milestone-review [major], recorded as minor, open at release: `parse_line` can raise on a line it
  accepts, because the size group has no length bound. One specification contradiction ("file written") was left open
  by escalation.
- The locked suite alone reads 0.625 over 8 conclusive changes (scorer: against a 3-run mean of 0.861); with the unit
  tests, 1.0. The release check found one change no test noticed (`parser.py` line 12, `True` made `False`). Five review
  notes on the locked suite were open at lock, for example `--top 3` checked only by length (AC-3).
- Arm D (LF.2349) fired: 4 test files checked at writing, 1 sent back, 1 fixed. Arm A was off; LF.2338 was not reached.
- The scorer also flagged tool failures (0.025 against 0.013) and the prefill-to-decode ratio (7.4 against 3.9).
