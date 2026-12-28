# notes-api-ruby (ARM 127), 2026-12-28

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 06:26 to 15:45
12-28 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-ruby, run-0710da6c | D | 9/9 | 8/8 | 9/9 | 0.5 (0.75) | 1.0 | delivered with known defects | 559 min |

## What happened

- The product passes every hidden, quality and capability test. The run took 559 active minutes. Its 12 defects left
  open stand against a 5-run mean of 5.2.
- From about 10:37 JST the locked suite stood at 14 passed, 2 failed through every round. The failing test read the
  new note's id from the raw response (`created.id`), so it asked for `/notes/undefined` and got 404 (plan item 52).
  - The run escalated, then went from release to a fix round and back five times, then re-planned.
  - AC-11 and AC-12 shipped "deferred, unproven by the suite".
- The milestone review named the cause, a defect in the locked acceptance file, as a major finding. It was recorded
  as minor and stayed open at release.
- Arm D (LF.2349) checked 3 test files as they were written and sent 2 back.
- The security review found that `app.rb` runs Sinatra in development mode unless `APP_ENV` is set. The finding was
  rated major, recorded as medium, and is still open.
- The scorer flags three regressions: defects left open (12 against 5.2), the redundant read rate and the identical
  call rate.

## Filed

- Plan §3.00 item 52 now records this outcome.
