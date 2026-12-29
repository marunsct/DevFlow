# dupes-cli (ARM 76), 2026-12-30

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 30c00827 throughout (not mixed). LF.2338 on. Ran 23:48
12-29 to 03:03 12-30 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| dupes-cli, run-7e5d37c0 | A, C, D, E | 1/10 | 1/5 | 0/10 | 0.5 (0.667), 12 of 12 conclusive | 1.0 | failed (not deliverable) | 195 min |

The previous run of this family (12-29 20:32 JST, arms C E) was 10/10 5/5 10/10, delivered with cuts, in 62 min.

## What happened

- **The run failed honestly.** The sprint was re-planned once and ran out of its three remediation attempts, with the
  unit tests still failing. The harness then refused to re-plan a near-green suite a second time and marked the
  product not deliverable. There is no false acceptance and no silent loss.
- **Every lost hidden test fails the same way:** the product prints its usage line and exits 2 before reading the
  folder. The cause is how `main()` finds its arguments.
  - The product does not read `sys.argv[1:]`. It has its own rule for whether `sys.argv[0]` is a program path to
    drop, about 60 lines with a long docstring, built to stop the unit tests from picking up pytest's own arguments.
  - The scorer starts the console entry point with `python -c`, which sets `sys.argv[0]` to `-c`. `-c` is neither
    `__main__.py`, nor this module, nor an existing file, so the rule keeps it as an argument, and the parse refuses
    it.
  - A product that reads `sys.argv[1:]` is unaffected: the previous run of this family passed every one of these tests.
- Five fixes were reverted and 13 defects left open (against means of 0.8 and 6.8). The unit test files include two
  "regression" files about this argv rule. The fixers went round the same rule rather than replacing it with
  `argv = sys.argv[1:] if argv is None`.
- Every arm was on. Arm D (LF.2349) checked 5 test files at writing and sent none back. Arm A was not reached. The
  locked suite measured 0.5 on mutation.

## To improve (after the week)

- A fix that grows a hand-written rule for reading the command line, instead of the language's standard argument
  list, is a sign the unit tests leak their runner's arguments into the program. The general repair is for the tests
  to pass their arguments explicitly (`main([...])`), not for the program to guess. This is a candidate rule for the
  fixer's guidance after the week. It fits no single plan item, so it is filed as item 63.
