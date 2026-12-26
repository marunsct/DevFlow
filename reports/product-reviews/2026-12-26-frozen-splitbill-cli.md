# splitbill-cli (ARM 298), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 17:45 to 18:33
12-26 JST, one of four live runs.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| splitbill-cli, run-ee2b367a | E | 10/10 | 3/4 | 6/7 | 1.0 over 12 (1.0) | 1.0 | delivered_with_known_defects (silent loss) | 47.7 min |

## What worked

- All hidden tests in 48 minutes; the locked suite ended 18 passed, 0 failed, and caught every conclusive change.

## What did not

- One rounding defect cost a quality edge and a capability test: the product rounds each share to cents before adding
  them, not the balance once. Quality: anna pays 100 shared three ways, expected 66.67, got 66.66. Capability: over many
  payments every balance was off by up to about 0.1.
- The locked suite had a test for exactly this (AC-2, "rounds each balance to cents", with a 10.005-shared-three-ways
  example), and it was one of 4 locked tests reclassified under dispute. With it set aside, the suite went green on a
  product that rounds wrongly, and the scorer marked the verdict a silent loss. Filed as plan 3.00 item 45.
- A gating review finding was still open at release: two of the four planned unit-test files were never written.
