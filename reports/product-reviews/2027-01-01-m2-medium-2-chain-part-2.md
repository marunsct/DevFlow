# medium-2 chained, part 2 of the second chain (Measure run 2, capability lane), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Part 2 ("Orders over the catalogue")
started by itself at 05:15 JST after part 1 was delivered, and ended "not delivered" at about 07:40. Part 3 never started.

| Run | Hidden (whole medium-2 brief) | Quality | Verdict | Locked suite |
|---|---|---|---|---|
| medium-2 chain part 2, run-74fd7916 | 19/20 | 6/6 | not deliverable (an under-claim) | 59 passed / 0 failed |

## What happened

- Against the whole medium-2 brief it scores 19/20, up from 11/20 after part 1. The one loss,
  `test_the_summary_counts_placed_orders_only`, is the sales summary, part 3's scope. Within its own part, it lost no test.
- The release refused it: the stranger replay's `npm test` failed twice (M2.16). Part 2 added a database migration,
  part 1's `tests/db.test.js` still asserted the migrations were `['001_init']`, and the one permitted edit to that
  test was never made. Its new `tests/orders.test.js` also had a `register` helper that could not pass. Both were
  blocking milestone findings still open at release. The failures were not set aside beside the green locked suite.
- With the medium-1 chain stopped by M2.13 at its part 2, both chains tonight reached a product within one part of
  done, and both were stopped by the release's replay of the product's own test commands, not by the product.

## Features to improve

- M2.16: find why these unit failures were not set aside beside the green suite, and have a change part list the
  earlier parts' tests its change makes stale.
- M2.13 and M2.16 together: the release replay is now what decides whether a chain continues. Before the next chain
  measurement, fix both.
