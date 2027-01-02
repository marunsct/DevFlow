# medium-2 whole, third run (Measure run 2, capability lane), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), not paused. 03:48 to 15:59 JST.

| Run | Hidden | Quality | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open | Own locked suite |
|---|---|---|---|---|---|---|---|---|
| medium-2 whole, run-196a04c3 | 20/20 | 6/6 | 0.333 (0.333), 12 of 16 | **not deliverable** (honest: under-claims) | 731 min | 14 | 14 / 4 / 16 | 55 passed / 2 failed |

Earlier whole runs on this version: 20/20 twice (one in 347 minutes). All three have every hidden test; the chained runs of this
brief ended at 19/20 and 17/20.

## Where twelve hours went (JST)

| Time | What |
|---|---|
| 03:48 - 05:38 | specification (one revision), setup, first sprint's tests locked |
| 05:38 - 06:38 | first sprint built and accepted, 33 of 33 |
| 06:38 - 07:37 | second sprint's tests written and locked |
| 07:37 - 09:22 | second sprint built |
| 09:22 - 10:55 | **tests sent back twice by the harness's own dry run, for a fault they do not have** |
| 10:55 - 13:32 | 33 to 54 of 57 tests |
| 13:32 - 15:59 | two release holds and two more plans for one more test, 55 of 57 |

## What happened

- **The dry run was wrong about a test.** The suite runs once against a stand-in that answers every request the same way. The
  test for two orders at the same moment looks for the one that was refused; the stand-in refuses none, so there is nothing
  to read and the test stops. The harness concluded that "it fails the same way on every product". The author ended by writing
  code into the shared helper only to satisfy the dry run. 93 minutes.
- **Two locked tests are wrong, and neither was corrected.**
  - AC-24 expects a product to be unchanged after an order took one unit of it. No product can pass. The milestone review says so
    in full, and it still was not put to a dispute (M2.49).
  - AC-4/AC-5 presses "Sign in" and goes to "Take order" without waiting; the answer then opens the products view and hides the
    form. Nobody works that fast, though a page that moves a person away from where they went is also a small fault.
- **The customer filter was bent to fit a third test.** The brief says "filtered by `customer` (ignoring case)". The test
  wanted `<base> smith` to match `<base> Alice Smith`. The product now matches word by word, which the brief allows.
- One source file with its own copy of the product queries ships unused.

## Features to improve

- M2.60 (new): a fault the dry run finds is called the test's own only when a real product shows it as well.
- M2.49: a test that the review shows to be impossible goes to the dispute by name.
- Three wrong tests and a false dry-run finding make a 20/20 product "not deliverable".
