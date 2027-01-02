# fullstack-reading-list, fourth run (Measure run 2, arm line 134), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), not paused. 10:34 to 16:22 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict |
|---|---|---|---|---|---|
| fullstack-reading-list, run-c6ffd660 | **8/10** | 5/5 | 7/8 | 0.333 (0.917), 12 of 12 | delivered with known defects, **silent loss** |

Earlier runs on this version: 10/10 three times, in 148, 130 and 85 minutes. This one took 348.

## What was lost

Both lost tests are about the finished count. The page shows a bare `3` near the top. Its label, "Finished count", is there only
for a screen reader, so a person looking at the page does not learn what the number is. The brief asks to "show how many books
I've finished"; the hidden tests look for a number beside the word.

## How a right page was made wrong (JST)

- 12:20: the first build shows `Finished: 3`, as the specification's contract fixes it.
- The locked tests ask for the region's whole text to be the bare number, in seven places. They contradict the contract, and nothing
  compared the two before the lock.
- 12:23: a fixer removes the word so that the tests pass. 27 of 27 at 12:41.
- 13:07: a second plan puts `Finished: N` back among other changes. The suite falls to 3 of 27, and the harness restores the page
  with the bare number as its best attempt.
- 13:07 to 14:41: fixes are undone one after the other for a test that passes and fails on one product (M2.53).
- 15:09: a dispute calls that test wrong. Its author rewrites it to expect `Finished: N`, which is the contract's text but
  not what the other seven lines of the suite accept. It is locked without a run on the product, and from then on no page
  can pass the whole suite. AC-1 and AC-6 are deferred for it.
- 16:22: released. The notes do say that the text differs from the contract, but as "a contract deviation the tests cannot see,
  not a failing criterion", so the verdict does not warn of the loss.

One release finding, the error messages, describes code that was corrected at 16:04 (item 13 of the 12-30 list, third case).

## Features to improve

- M2.61 (new): locked tests that contradict the contract's fixed text, and a suite that contradicts itself after a repair.
- M2.53 as filed: fixes undone for an unstable test.
