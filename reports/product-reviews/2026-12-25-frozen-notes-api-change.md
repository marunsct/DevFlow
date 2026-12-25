# notes-api-change (ARM 176, arms C E), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), harness cba9b18e throughout. LF.2338 on; arms C and E on,
arms A and D off. A change request on an existing notes service. Ran 16:55 to 18:32 JST.

| Run | Arms on | Hidden | Quality | Mutation (with unit tests) | Handoff | Active |
|---|---|---|---|---|---|---|
| notes-api-change, run-299ac534 (this run) | C, E | 14/14 | 8/8 | 0.833 (0.833), 12 of 15 conclusive | 0.875 | 97 min |
| notes-api-change, run-5cde9615 | A, C, E | 14/14 | 8/8 | 1.0 (1.0) | - | 111 min |
| notes-api-change, run-1d24d90a | A | 14/14 | 8/8 | 0.917 (0.917) | - | 128 min |
| notes-api-change, run-281e0afb | A, C, D, E | 14/14 | 8/8 | 0.833 | - | 188 min |

## What worked

- All 14 hidden tests and 8 quality edges. The locked suite was 14/0, visible 1.0 against hidden 1.0, and the verdict
  (delivered with known defects) was honest.
- 97 active minutes, the fastest of the week's four runs of this change.
- The acceptance review marked one finding (contract lines with no test) as a suspected false finding instead of
  sending it to a fixer.

## What did not

- **Handoff 0.875: no CI file.** The other parts of the handoff were there.
- Mutation 0.833, below the two arm-A runs (1.0 and 0.917). Arm A was off here. The release named 13 gaps it did not
  prove.
