# wordstats-cli (ARM 141), 2026-12-30

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 30c00827 throughout (not mixed). LF.2338 on. Ran 00:19
to 02:24 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| wordstats-cli, run-ef74e429 | D | 7/8 | 5/6 | 4/6 | 0.667 (1.0), 6 of 6 conclusive | 1.0 | delivered with cuts | 125 min |

The previous run of this family (12-29 15:13 JST, arms C D E) was 8/8 6/6 6/6, delivered with known defects.

## What happened

- **This is the first hidden loss among the queue runs finished since the 12-29 18:47 deploy.** The scorer marks it
  a silent loss and a false acceptance.
- **Every lost test has one cause: the product splits words at the apostrophe.** The brief says "a word is a run of
  letters, digits and apostrophes", so `it's a test` is 3 words; the product counts 4.
  - The product's pattern is `[^\W_\x27]+`, which takes the apostrophe out of the class. The file's own comment
    calls that "the defect this file carries".
  - The unit tests pin the wrong behaviour: they assert `don't` is `["don", "t"]` and `it's` is `["it", "s"]`.
  - The fourth lost test, the capability test `test_underscores_and_other_symbols_end_a_word`, fails the same way:
    `rock'n'roll` is split, giving 16 words where 14 are due.
- **The locked suite held the right rule, and the dispute set it aside.** The acceptance test said `it's` is one word.
  - The dispute called that test and one other AC-7 test wrong, and sent both for repair.
  - The repair ran out of rounds, and the writers changed neither test.
  - Both were reclassified, and AC-7 shipped deferred.
  - A code review's major finding (the unit tests' apostrophe cases) was still open after the escalation.
  - This is plan item 45 again: a correct locked test set aside under dispute, the product shipping the defect it
    guarded. The case is added to that item.
- The verdict names AC-7 as deferred. But the hidden losses sit in standard input and word splitting, and the release
  says "delivered with cuts" without naming that the counts themselves are wrong. So the scorer counts them silent.
- Arm D (LF.2349) checked 2 test files at writing: 3 send-backs and 2 fixed at writing. It made the unit tests run,
  not right: they pass because they pin the defect. LF.2338 was not reached.
- The scorer flags five regressions: quality, mutation, redundant reads, 2 reverted fixes and 4 defects left open.

## To improve (after the week)

- Item 45: a dispute may not set aside a locked test whose expected value follows from a rule the brief states word
  for word; the ruling must name the brief line, and a test that matches it stays locked.
