# notes-api-java, 2026-12-22 (second run)

run-e7d20161, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 04:47 JST, 148 active minutes. Started after the
01:49 deploy and ran on it throughout (not marked mixed).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 8/8 | all present | none |

## What worked

Verdict "delivered". Every hidden and quality test passes and all 14 locked tests pass. The locked suite caught 7 of 9
conclusive deliberate changes (0.78), the best detection among this stretch's notes services.

## What did not

- Six weaknesses of the locked suite stayed open at lock: the data-folder check accepts any non-empty file under the
  folder, the loopback check accepts any connection failure (even a timeout) as proof, the list test proves only its own
  two records, and the JSON content type is checked only on the create reply.
- Both defects raised were left open, and a [major] design-review escalation stayed open: the specification holds the title
  to a maximum length the brief never sets (the same finding appeared in the bookmarks run).
- The storage format (a JSON file or SQLite under the data folder) was settled by assumption.

## Added value

A correct Java notes service with the best detection score of the family this stretch. The harness's own check for an
invented maximum length (it files the [major] finding) fired here and in the bookmarks run, so the specification stage still
adds such limits now and then (20 of the stored runs carry the finding) and the check is what catches them.
