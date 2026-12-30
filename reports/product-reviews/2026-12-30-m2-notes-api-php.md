# notes-api-php (Measure run 2, queue line 3), 2026-12-30

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Arms: LF.2338
(`UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE`) off, `FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING` off: the both-off cell.
Ran 13:14 to 14:48 JST, alongside five other runs.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active (paced / waited) |
|---|---|---|---|---|---|---|---|
| notes-api-php, run-1de664e5 | 9/9 | 8/8 | 9/9 | 0.667 (0.75), 12 of 12 conclusive | 1.0 | delivered, honest | 94 min (74 / 20) |

## What happened

- Every hidden, quality and capability test passes; the verdict is honest and the visible and hidden scores agree.
- Clean fixing: 3 test rounds, one defect raised and fixed, none left open, no fix reverted.
- 7.9M input tokens, 77% served from cache; 175 model calls; tool failure rate 2%.
- 20 of the 94 minutes were waiting for the shared model (six runs on four slots), now recorded apart (item 6/10).
- The registry lookup before drafting `composer.json` found 2 of 8 names on packagist. The other six are most
  likely platform entries (`php`, `ext-*`), which no registry lists; not yet confirmed, as the note does not name them.

## Gaps the release named

- Four lock-time notes stayed open, the sharpest: one deferral reason ("no spec file exists") no longer held when the
  suite was locked, and the persistence rule ("notes survive a restart") is tested without the suite's own product
  being closed and opened again.
- Two code mutations survived (`NoteStore.php` line 18 `false` to `true`; `Service.php` line 186 `||` to `&&`).
- Five interface-contract lines were not checked at release (non-numeric, zero and negative ids on `GET /notes/{id}`).
- None of these cost a hidden test in this run.

## Features to improve

- The registry lookup note could name the names it did not find, so a low hit rate can be told apart from a lookup
  fault without opening the request.
- A deferral whose stated reason no longer holds at the lock could be re-opened rather than locked as deferred.
