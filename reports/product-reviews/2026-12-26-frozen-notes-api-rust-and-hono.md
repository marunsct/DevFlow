# notes-api-rust (ARM 215) and notes-api-hono (ARM 191), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Both started about
15:06-15:12 12-26 JST, were paused by the RAM guard during the afternoon's host memory dips (another project's tests in
`/tmp`), resumed, and finished at 17:44.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-rust, run-a1c7e09a | A, C | 9/9 | 8/8 | 9/9 | 0.909 over 11 (1.0) | 1.0 | delivered_with_cuts | 114.2 min |
| notes-api-hono, run-f0d232b3 | A, D | 9/9 | 8/8 | 9/9 | 0.75 over 12 (0.75) | 1.0 | delivered_with_cuts | 128.0 min |

## What worked

- Both full marks on every hidden set, through pauses and resumes.
- Arm A fired in both and helped: the suite's read before its last lock went 0.7 to 0.9 in each (rust: 6 offered, 2 kept;
  hono: 3 offered, 2 kept; the rest refused as noticing no change or never run).
- On hono, arm D sent back 3 of 4 test files at writing and all 3 were fixed there.

## What did not

- Both verdicts were "delivered with cuts". On hono one locked test was reclassified under dispute (a PUT with a missing,
  empty or non-string title, or unparseable JSON, is refused). The hidden, quality and capability sets found nothing
  missing in either.
- Hono's tool failures were 0.089 of calls (5-run mean 0.0088): one testing stage repeated a failing edit to one
  TypeScript test file past the repeat note (plan 3.00 item 11, updated today). It also left 6 defects open (mean 0.8).
- On rust, LF.2338 rewrote two failing unit test files and both were put back.
