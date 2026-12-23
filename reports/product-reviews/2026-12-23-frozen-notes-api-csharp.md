# notes-api-csharp (ARM 25), 2026-12-23

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 57de4b64, then 1c95d483 from 19:23 JST (LF.2368;
`mixed_versions`). LF.2338 on. Ran wholly at ten runs at once (16:44-19:47 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| notes-api-csharp, run-257996fc | C, D | 9/9 | 8/8 | 9/9 | 0.583 (0.917) | 183 min |

## What worked

- The service passes every hidden, quality and capability test with full handoff marks; one error shape throughout.
- Arm D checked 2 unit test files at writing and sent both back. With the unit tests the mutation score is 0.917.

## What did not

- **The locked suite alone caught 0.583 of the code changes.** Seven review notes were open at the lock: every refusal
  accepts either 400 or 422, no whitespace-only title, no invalid PUT body, "nothing is stored" shown only by the list
  length, the `DATA_DIR` check passing for any file, and nothing on ids after a delete. Two code changes went unnoticed
  (`Program.cs` line 88, `InMemoryNoteStore.cs` line 92). Item 1 again.
- The start line (`./start.sh`, AC-8) was not checked at release: the testing role may not run a shell script.
- Redundant reads 7.9% (five-run mean 5.0%), identical calls 3.6% (mean 2.2%); one defect left open.

## Added value

A correct C# service. The same shape as most services today: the product is right, and its own suite proves less of
it than the review asked for at the lock.

Note on the record: this run was scored once (19:48-19:50 JST). A second scoring I started by mistake at 19:52 was
stopped before it wrote; the bench, mutation, quality and KPI records are the first scoring's.
