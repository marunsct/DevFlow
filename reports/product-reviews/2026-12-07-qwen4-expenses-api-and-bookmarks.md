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

## Cause of the three blocking gaps (found 12-07, fixed in LF.2088-2089, merged, not yet deployed)
- expenses-api DELETE -> 204 contract line: harness fault. The contract reader knew route parameters written `{id}` or
  `:id` only; `/expenses/<int:expense_id>` was sent literally (a Flask product rightly answers 404) with no record made
  first. Now read as `{expense_id}` and asked on a made record; the gap names what was asked and what came back.
- bookmarks "setup never proven": harness fault. The failure-report check picked vitest from the unit script and gave its
  file to the e2e command's other runner. Now the runner is chosen from the command and the script it runs first.
- bookmarks README `sh start.sh`: correct (the product exits without DATA_DIR and the README line sets none). Likely root
  cause, not built: agent-written (custom) setups get no harness-kept start file with the `${DATA_DIR:-data}` default
  (LF.2062 lives only in the stack packs). Filed.

## RC fullstack-reading-list 1 (run-277acdb9-b9d6-4b5a-9745-7ca3b9d0916c)
Hidden 6/10 (0.6), edges 4/5, locked suite 13/0 (false acceptance), not_deliverable. Lost edge: filtering to "want to read"
leaves out the books being read and the finished ones - the page has no filter control for it. A real product loss, not a
verdict artefact.
