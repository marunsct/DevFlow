# CAP medium-2 whole (third), fullstack-reading-list (ARM 106), signups-api (ARM 196), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), harness cba9b18e throughout. LF.2338 on. All three lived
through the model server's memory kill at 20:11 to 20:13 JST, and each waited and went on.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Outcome |
|---|---|---|---|---|---|---|---|
| CAP medium-2 whole, run-3b93d371 | built whole | **20/20** | 5/6 | - | 0.25 (0.417) | 0.625 | **failed**, 401 min |
| fullstack-reading-list, run-1cc131b5 | D | 10/10 | 5/5 | 8/8 | 0.167 (0.667) | 1.0 | delivered with cuts, 134 min |
| signups-api, run-f2082d2a | C, E | 10/10 | **5/6** | 10/10 | 0.417 (0.75) | 1.0 | delivered, **silent loss**, 69 min |

## CAP medium-2 whole: the best product of the week on this brief, refused

- **20/20 hidden.** The week's earlier medium-2 runs scored 1/20, 5/20 and 10/20. Before LF.2376 the foundation smoke
  had stopped them; this one built both sprints.
- **The harness failed it** at 23:24, after 6.7 hours. Its second sprint (orders end to end, from the staff page by
  keyboard alone) was planned three times and never accepted. It closed with 11 of 25 criteria passed and the locked
  suite at 54 passed, 11 failed.
- One unit test failed in every round: a second cancel put the stock back twice. The hidden set does not test that
  case; the quality set lost a different edge (a restock of a fractional quantity was accepted).
- **Whether the refusal was right is not settled.** The locked suite holds the product to more than the hidden set
  does, such as the keyboard-only staff page. I have not yet read which 11 locked tests failed. Until I do, this is a
  product that passes every hidden test and was refused, not a proven false refusal.
- The handoff missed a README of its settings, a CI file and a clean data folder (0.625).

## fullstack-reading-list (arm D)

- Full marks on the hidden, quality and capability sets.
- **Arm D fired hard:** 5 unit test files were sent back at writing, and 3 were fixed there.
- **The locked suite is thin:** 9 tests, killing 0.167 of changes (5-run mean 0.45). Arm A was off. The unit tests
  lift it to 0.667.

## signups-api (arms C, E): a silent loss

- 10/10 hidden and 10/10 capability, but it lost one quality edge. Signing up again after cancelling is refused with
  409, where the brief puts the person at the back of the line. The verdict said delivered.
- The 12-22 review of this brief lists the same open point (signing up again after a cancel) as settled at intake.
  This run settled it the other way. That is the brief's own rule read wrongly, not an open point. It is filed with the
  week's other brief-rule misses (plan 3.00).
