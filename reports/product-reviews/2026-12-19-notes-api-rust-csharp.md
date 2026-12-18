# notes-api on Rust/axum and on C#/.NET, 2026-12-19

Both ran on `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, started before the 06:49 JST deploy (not mixed).

| Run | Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|---|
| run-78cde5e8 (Rust) | 9/9 | 8/8 | delivered with known defects | 1.0 | none |
| run-cb392cd4 (C#) | 9/9 | 8/8 | delivered | 0.875 | none |

## What to improve

1. **The Rust verdict lists 17 open items on a product that lost no hidden test.** Most are design-review findings an
   escalation left open. One was false: "adds soft delete" quoted a sentence saying soft-delete fields never reach
   the wire. The reader only looked 40 characters back for the "no" that headed the list (fixed, LF.2283). A verdict
   this long hides the item that matters; the next step is to check which of these design items are still true of
   the delivered code before naming them.
2. **The C# handoff miss was the scorer's.** The service reads `configuration["PORT"]`, which the port pattern did not
   know (fixed, LF.2284). The product's handoff is complete.
3. **Rust, a restore removed new unit tests** with the product changes that broke two acceptance tests, then reported
   one as a regression. A fixer put them back in about 3 minutes. Seen once; not changed.

## Added value

Both are runnable services with a README, a CI file and their own tests, delivered on stacks with different
support: C# from a ready pack, Rust from the Rust pack with its kept start script. How other harnesses report open
design items was not re-checked for this review.
