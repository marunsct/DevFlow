# notes-api-ruby, 2026-12-22 (second run)

run-0caeacd4, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 05:55 JST, 156 active minutes. Started after the
01:49 deploy and ran on it throughout (not marked mixed).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 8/8 | all present | none |

## What worked

Every hidden and quality test passes and all 15 locked tests pass.

## What did not

- Verdict "delivered with known defects". The locked suite caught only 3 of 12 conclusive deliberate changes (0.25): the
  third notes service this stretch at that level (with stale-knowledge and PHP).
- Seven weaknesses of the locked suite stayed open: the validation tests accept either refusal code, no test sends a title
  that is not a string or a malformed JSON body, a whitespace-padded real title is not tried, the update refusals do not
  check the refused value did not leak, the delete test never checks the list, and nothing shows the service binds only to
  loopback.
- Twelve defects raised, four left open.

## Added value

A working Ruby notes service. Across the notes family this stretch the same untested edges recur (either refusal code
accepted, no malformed body, no loopback proof) whatever the language, and the weakest suites (0.25) leave all of them out;
whether the suite-writing stage is asked to cover them is worth checking.
