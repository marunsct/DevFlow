# notes-api-csharp (ARM 163), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Started 01:14 JST,
paused by me at 02:31 for the Docker VM's memory (plan item 26), resumed 05:38 as the only live run, completed about
06:43 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Active |
|---|---|---|---|---|---|---|---|
| notes-api-csharp, run-be3dbd36 | D, E | 9/9 | 8/8 | 9/9 | 0.667 (0.833) | 1.0 | 107 min |

The week's other three: 0.583 (0.917) with C, D; 0.6 (1.0) with A, E; 0.75 (0.75) with E; all 9/9.

## What worked

- Delivered clean: every hidden, quality and capability test passes, handoff 1.0, verdict honest.
- **The pause and resume held:** the run went on from its checkpoint after three hours paused and finished.
- Arm D checked 4 unit test files as they were written: 1 did not load and 2 were sent back.

## What did not

- One change went unnoticed (`src/App/Notes/NoteValidation.cs` line 42); locked suite 10 tests.
- 8.5% of tool calls failed at the peak, most of them edits whose search text appeared more than once in
  `Program.cs`; each was refused and told to quote more of the file.
- An escalation left open a major finding: the specification adds a rate limit the brief never names (as in the
  week's rust runs).

## Added value

A correct C# service that resumed from a three-hour pause and delivered.
