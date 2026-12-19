# textkit-lib, 2026-12-19

run-c29bca7d, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed versions** (paused 11:43, resumed on 60c0ce2b
about 15:10 JST). Completed 15:43 JST.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 7/8 | 5/7 | not deliverable | 1.0 | none (the run said so) |

## What went wrong

The brief says `word_count("")` is 0. The product raises `ValueError`, and that costs the hidden word-count test and
two quality tests.

1. The harness's own rule, that a required value which is empty is refused, was applied to a library's function
   arguments. The specification refused empty text in all four functions.
2. A ruling made the brief's `word_count("") -> 0` give way to it. The architecture review's blocking finding that this
   contradicts the brief was refused in the rule's name.
3. The suite's writers locked a test of the refusal. The check that reads the suite against the brief sends back at
   most twice; it named other faults both times, and first named this contradiction at its third read, so the suite
   locked with it open.

## What to improve

The brief's own result must beat the harness's rule (being built as LF.2295). Also: a contradiction the two texts bear
out, first found after the last send-back, is only noted; consider one more send-back for that kind alone.

## Added value

`slugify`, `truncate` and `title_case` work as the brief says, and the run reported the open contradiction instead of
claiming the product was done.
