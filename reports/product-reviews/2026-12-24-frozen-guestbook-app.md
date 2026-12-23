# guestbook-app (ARM 42), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 1c95d483, then b8430861 from 00:35 JST (LF.2369;
`mixed_versions`). LF.2338 on. Ran at ten runs at once (22:30-02:06 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| guestbook-app, run-97d004a2 | C, D | 9/9 | 4/4 | 7/7 | 0.167 (0.5) | 216 min |

## What worked

- Every hidden, quality and capability test passes, and handoff scored 1.0.
- Arm D checked 3 test files when they were written and sent 2 back; both were fixed there.

## What did not

- The suite that guarded the product was thin. Two locked tests were moved under dispute: AC-1 (a second guest signs
  without reloading the page) and AC-4 (a blank name or message adds no entry). The suite caught a sixth of the seeded changes on
  its own (0.167), and half with the unit tests.
- LF.2338 rewrote 7 failing unit test files on their own: 1 rewrite was kept and 6 were put back. A unit test that
  refuses a body that is not a plain JSON object was set aside, not raised as a defect.
- Design review left four findings open: three contradictions in the specification and a rate limit that the
  brief never asks for.
- A stated start check (`PORT=3000 sh start.sh`) could not run for the testing role, which has no shell. The
  contract line went unchecked.
- 216 minutes is long for a one-page app.

## Added value

A correct small app whose suite is too weak to defend it. This adds to the evidence on item 1 (suite strength).
