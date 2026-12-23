# shortlinks-api (ARM 16), notes-api-stale-knowledge (ARM 19), 2026-12-23

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 57de4b64 (one version), LF.2338 on in both. Both ran
wholly at ten runs at once.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| shortlinks-api, run-0df10246 | C, D | 8/8 | 4/4 | 7/7 | 0.667 thin, 3 conclusive (1.0) | 185 min |
| notes-api-stale-knowledge, run-61182c62 | none | 9/9 | 9/9 | 9/9 | 0.75 (0.75) | 144 min |

## What worked

- Both products pass every hidden, quality and capability test with full handoff marks; both locked suites passed in
  full at release (16 of 16, 15 of 15), and both left no defect open.
- shortlinks-api: arm D sent back 2 of 2 unit test files at writing, both fixed there.
- notes-api-stale-knowledge (Java): the fastest run of the ten-run hours, with few wasted calls (identical 0.7%).
  Three design-review contradictions were settled by decision records (DR-8 to DR-10) instead of being left.

## What did not

- **Both suites were locked with the persistence rule weakly proved.** shortlinks-api: four notes open, two about
  "links survive a restart" (only one restart, inside a shared fixture); a flipped `False` in `store.py` went unnoticed.
  stale-knowledge: eleven notes open, among them a restart that never re-opens the same data and a `DATA_DIR` check
  that passes for any file. Item 1 again.
- stale-knowledge: four review findings marked major were recorded below their severity and left open (the store's
  load guards only one failure path; a second corrupt file overwrites the first one set aside; the failed-write 500
  path has no test). The specification also added a rate limit and soft delete the brief never names (escalated, left
  open), and 11 interface-contract lines were not checked at release.
- Redundant reads were about twice the five-run mean in both (4.2%, 4.2% against 2.0-2.3%).

## Added value

Two correct products. The same weak point as the other runs today: what the brief says about surviving a restart is
the claim the locked suites prove least.
