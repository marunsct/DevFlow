# hours-cli, notes-api and web-todo (ARM 246, 243, 172), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e, LF.2338 on. Three queue runs that finished within
a minute of each other (14:53-14:54 JST), each beside four to six other runs.

| Family, run | Arms | Hidden | Quality | Mutation (with unit tests) | Visible | Active |
|---|---|---|---|---|---|---|
| hours-cli, run-02b91105 | C, D, E | 9/9 | 6/6 | 0.667 (0.917) | 1.0 (20/0) | 45 min |
| notes-api, run-776e1d47 | A, C, D | 9/9 | 8/8 | 0.667 (0.833) | 1.0 (31/0) | 120 min |
| web-todo, run-5022efb1 | A, D | 10/10 | 6/6 | 0.833 (0.917) | 1.0 (16/0) | 124 min |

## What happened

- **All three delivered at full hidden marks**, every edge held, verdicts honest, no visible-hidden gap.
- **Arm A on notes-api:** 15 stronger tests offered, 8 kept (7 refused for noticing no change), the suite's own
  reading 0.4 -> 0.7; the scorer reads 0.667, so here the two agree. **On web-todo** it offered 7 and kept none (all
  noticed no change), 0.8 to 0.8; the scorer reads 0.833.
- **Arm D:** notes-api checked 2 unit test files as written, both sent back and fixed then; hours-cli and web-todo
  checked one each with nothing sent back.
- **hours-cli's release left 7 contract lines unchecked**: each names `hours.txt`, a file only the locked tests make,
  so run without it the command exited 1; the byte-order-mark check could not run for the same reason. No hidden test
  was lost. Two suite-review notes were locked open on web-todo (the filter test only checks the three filter controls
  exist, not that pressing one filters; one contract line proven nowhere); none cost a test.
