# csvsum-cli, 12-20 (run finished 05:12 JST)

Model: local Qwen4 35B, pinned. Harness d4a48a13, then 72d084db (mixed versions).

## Score
- Hidden tests 9/9; brief's edges 6/6; delivered with cuts; the verdict was honest.
- Locked suite 28/28 at completion; mutation 10 of 12 caught (0.833).

## Weak points
- The specification contradicts itself on empty cells and distinct counts, and the design review left that open. Its
  example has two rows, one empty price and a total of two prices, so two unit tests copied from it cannot pass.
- The fixer spent 14 minutes on those unit tests, mostly reading, and the run was escalated on them alone.
- 4 defects left open (mean 2); failed tool calls 5.1% (mean 0.25%), some of them reads that named the file `path`
  (LF.2308 accepts that).
