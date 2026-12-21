# accesslog-cli, 2026-12-22 (second run)

run-69f9e6e7, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 07:29 JST, 84 active minutes. Started after the
01:49 deploy and ran on it throughout (not marked mixed).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 4/4 | all present | none |

## What worked

Verdict "delivered". Every hidden and quality test passes and all 31 locked tests pass. The locked suite caught 4 of 5
conclusive deliberate changes (0.8).

## What did not

- Two locked tests were set aside as disputed (the default output's termination, and "top +5").
- Five weaknesses of the locked suite stayed open at lock: the order of the JSON object's keys, which the criterion fixes, is
  never checked; a status code is accepted anywhere in the output; the "top five" test never checks which five; no file
  mixes an empty line with a malformed and well-formed ones.
- One defect raised and left open; two design-review findings settled where the specification contradicted itself about a
  trailing newline in the error text.

## Added value

A complete log summariser with a large locked suite (31) and a short defect list; its tests check counts but not the
order the interface contract fixes, so a later change to the output layout would pass.
