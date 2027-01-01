# medium-2 whole, second run (Measure run 2, CAP lane), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). run-1ceeb155, 08:58-14:09 JST.
An out-of-memory kill failed it at 12:09 and I resumed it at 12:11. It was paused 12:20-12:26 for the Docker memory
change, which also lost one line of its test history and one transcript record. Neither held product code.

| Hidden | Quality | Verdict | Locked suite |
|---|---|---|---|
| 20/20 | 6/6 | not deliverable | 38 passed / 3 failed |

KPI ledger: 303.8 min active, 9 test rounds, defects 14 raised / 5 fixed / 11 open. Mutation 0.583 (1.0 with the unit
tests), 12 of 12.

## Full marks, held back by three wrong tests (M2.21)

This is the second medium-2 whole run in this Measure run to score 20/20 and be judged not deliverable. I read the
three failing tests against the brief and the page's code; I did not run the page by hand.

- **AC-2, "Create product":** the test fills in SKU, name, price, stock and reorder level, but never the category. The
  brief gives every product a category, and both the page and the service refuse a product without one. The test cannot
  pass on this product.
- **AC-6, "Add line":** the test counts list items that each hold their own "Quantity" field. The page shows order
  lines as table rows. The brief says nothing about how the lines are laid out.
- **AC-17, "Cancel order":** the test names its customer "Cancelled-..." and then waits for the text "cancelled" in
  that row. The name already matches, so the test reads the order before the cancel has finished. It passed in the
  previous suite run and failed after a release step that changed only the README, the Docker files and the
  requirements pins.

A dispute at 12:40 JST was shown the AC-2 and AC-6 tests among six and called only an AC-5 test wrong. Both kept failing
through the remaining fix rounds, and the sprint was accepted at an escalation.

## Also open

- The code review found `handleRefresh` in `main.js` with nothing that calls it. The summary has its own refresh
  control, which works through another function.
- `parse5` and `tinypool` have known advisories. They are development-only and do not ship.

## Features to improve

- M2.21: see the plan. Three checks a script can make would have caught these tests before they were locked.
