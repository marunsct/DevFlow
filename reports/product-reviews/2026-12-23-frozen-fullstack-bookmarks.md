# fullstack-bookmarks (ARM 22), 2026-12-23

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 57de4b64 (one version), LF.2338 on. Ran wholly at ten
runs at once (15:17-17:47 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| fullstack-bookmarks, run-60c4aa8f | none | 8/8 | 7/7 | 7/7 | 0.417 (0.917) | 149 min |

## What worked

- The page and service pass every hidden, quality and capability test with full handoff marks; the locked suite passed
  21 of 21 at release and no defect was left open.
- A design-review contradiction (when the data file first exists) was settled by a decision record (DR-11), not left.
  LF.2338 kept its one rewrite. Tool failures 1.3%, identical calls 1.3%.

## What did not

- **The locked suite alone caught only 0.417 of the code changes**, the second lowest acceptance-only score today (expenses-api 0.167); with the
  unit tests it is 0.917, so the unit tests carried the product. Ten review notes were open at the lock: the 204 delete
  checked by status only, newest-first checked at index 0 only, the reload test not checking order, no blank-tag filter
  case, `http://` never used, and the brief's persistence rule ("survive a reload") not told apart from a page that
  only remembers locally. With arm A off nothing strengthened it. Item 1 again.
- Redundant reads were 7.6% (five-run mean 2.6%). 5 interface-contract lines were not checked at release.

## Added value

A correct product whose own acceptance suite would let most changes through. It is the clearest case today of the
lock taking a suite the review had already called weak.
