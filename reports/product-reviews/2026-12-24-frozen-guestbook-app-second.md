# guestbook-app (third frozen run, ARM 94), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891. LF.2338 on. Ran at ten runs at once
(15:00-21:04 JST). The file is named "-second" because it is the second guestbook-app review dated 12-24.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active (paced) |
|---|---|---|---|---|---|---|
| guestbook-app, run-ba809399 | A, D, E | 9/9 | 4/4 | 7/7 | 0.333 (0.333) | 364 (264) min |

## What happened

- **The product is correct, and the run failed on its budget.** Its first sprint released, with handoff 1.0 and the
  interface contract 0 of 8 failed. When release handed on to the technical lead for more work, the run had used
  364 active minutes against 360 for an amber brief. So no new work was started and the run was marked failed. The
  hidden tests agree with the product: 9/9, 4/4 and 7/7.
- **The paced clock would have let it go on.** The replay counts 100 of the 364 minutes as waiting on the shared
  model, which leaves 264 paced minutes. This is the sixth budget stop this week with a correct product (item 20).
- **Arm A worked hardest here.** It ran four rounds at the last lock and offered ten tests. It kept three and
  refused six that changed the product, six that noticed no change, and one that never ran. By its own measure that
  raised the suite from 0.5 to 0.8. The scored mutation is still low (0.333), and the unit tests add nothing to it.
- Arm D (LF.2349) sent two of three unit test files back as they were written, and both were fixed at writing.
  LF.2338 rewrote three failing unit test files; one rewrite was kept and two were put back.

## Against the other frozen guestbook-app runs

run-f6129170 (arms A and E, 123 min) scored 0.667 (0.75), and run-97d004a2 (arms C and D, 216 min) scored 0.167 (0.5).
All three are 9/9, 4/4 and 7/7. This run took far longer than the other two, mostly in its four arm-A rounds and a
second sprint.
