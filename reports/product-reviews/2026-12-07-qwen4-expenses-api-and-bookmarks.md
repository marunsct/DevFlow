# First qwen4 runs, rc-rc9 harness (6fa78eb), 12-07

| Run | Hidden | Edges | Locked suite | Verdict | Note |
|---|---|---|---|---|---|
| RC expenses-api 1 (run-2ac23b77-3db3-4a82-b0ae-8f116f3d7490) | 10/10 | 6/6 | 23/0 | not_deliverable | false alarm: 17 gaps, none a failing check |
| RC fullstack-bookmarks 1 (run-03ad3062-5be1-4380-b64d-e422b1fcd999) | 7/8 | 6/7 | 35/0 | not_deliverable | lost edge "a title of only spaces is refused"; false acceptance |

## expenses-api
Gaps that made the verdict: 3 locked tests reclassified under dispute; six design-review findings "the specification says
opposite things on X" left open or settled by a dispute; one gating milestone finding (PATCH with a null date answers 500);
two mutation survivors the suite did not notice; one contract line failing at release (DELETE -> 204) and three lines the
probes could not check. Hidden tests all pass, so the product is fine; the verdict is the harness's.

## fullstack-bookmarks
- Lost edge: a title of only spaces is accepted. The edge probe did not run: "no runner on this stack probes it" for the
  write lines (Node full-stack).
- "The project setup was never proven": the harness's own check spec (`harness_failure_report_check.spec.js`) crashed under
  vitest ("failed to find the current suite"). This gap precedes a lost hidden test in 5 of 11 runs.
- 29 contract lines (page lists and links) not checked: "follows none of the contract's three forms".
- README start line fails as written (DATA_DIR not set).
- Design review left open three "specification says opposite things" findings.
