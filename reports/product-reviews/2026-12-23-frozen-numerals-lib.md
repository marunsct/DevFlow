# numerals-lib (ARM 20), 2026-12-23

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 57de4b64 (one version), LF.2338 on. Ran wholly at ten
runs at once (14:25-16:58 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| numerals-lib, run-783372b0 | C, D | 8/8 | 6/6 | 6/6 | 0.833 (0.833) | 154 min |

## What worked

- The library passes every hidden, quality and capability test with full handoff marks; the locked suite passed 111
  of 111 at release.
- **The cleanest run of the day so far:** no review note was open at the lock, no design-review contradiction was
  escalated and left, and no review finding was filed below its severity. Redundant reads 0%, no reply lost to length.
- Arm D checked 3 unit test files at writing and sent back 4 times; 2 were fixed there.

## What did not

- One code change went unnoticed (`==` made `!=` on `conversion.py` line 251); one defect was left open.
- 4 interface-contract lines were not checked at release (results described rather than given, such as "standard
  subtractive notation for any int in 1..3999"). The audit also saw 3 contract lines naming an unrelated criterion
  (for example `from_roman("MMMM")` filed under AC-6).

## Added value

A correct library, with a suite that matches it. A small pure library with a closed input range is where the harness
works with least friction; the weak points seen in the services today (persistence, contradictions left open) have
nothing to catch on here.
