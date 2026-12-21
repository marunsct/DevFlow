# notes-api-go, 2026-12-22 (second run)

run-88bbdc3b, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 02:05 JST, 91 active minutes. Paused once for the
citron deploy (marked mixed versions).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 8/8 | all present | none |

## What worked

Verdict "delivered". Every hidden and quality test passes and all 11 locked tests pass; two defects raised and none left
open.

## What did not

- The locked suite caught 7 of 12 conclusive deliberate changes (0.58; 15 tried).
- Eight weaknesses of the locked suite were left open at lock: one refusal test sends only an absent title and an empty
  one, no refusal is tried with a malformed body, the restart test never shows data lands under its data folder or that a
  refused write leaves the file untouched, and the error test accepts any non-empty message.

## Added value

A correct, quick Go service with no open defects; the suite behind it is small and loosely worded, so it would catch fewer
than six in ten of the changes a later edit could make.
