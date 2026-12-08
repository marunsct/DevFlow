# rc-rc9, notes-api family on qwen4 (12-09)

Short end-of-run review of RC notes-api 6 and RC notes-api-hono 7; both were deployed into mid-run, so neither counts.

## What shipped
- notes-api 6: hidden 9/9, edges 8/8, locked suite 12/0, mutation 0.75, delivered.
- notes-api-hono 7: hidden 9/9, edges 8/8, locked suite 9/0, mutation 0.417 (0.667 with unit tests), delivered with known defects.

## What the product lacks
- hono 7 refuses a request body whose `id` key is not an integer (400), against its own specification ("other keys are ignored"). Hidden tests do not send it; a code review found it and left it open after an escalation.
- Both products' tests are thin on the guards: a flipped constant and an `||` made `&&` went unnoticed by the locked suite.

## Cause, and what changed
Both runs lost time to false edge defects from the example bodies the probe varies: an ignored `extra` key (LF.2099) and a record's `id` taken from a list example (LF.2100). The fix stage rewrote product code for each, and in hono 7 that rewrite became a real defect. Both are fixed and deployed (2783882).

## Added value / how others do it
Contract probes in other harnesses are written by hand per product; this one compiles them from the specification, which is why a spec example can poison them. The check worth adding: before a probe finding opens a fix, test it against the specification's own statements about that key (ignored, server-given), and open no fix when the specification already permits what the probe sent.
