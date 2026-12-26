# openhours-lib and fullstack-bookmarks (frozen week, 12-27): ARM 263 and ARM 113

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| openhours-lib, run-0ed02ab4 | C D E (LF.2338 always on) | 10/10 | 5/5 | **6/8** | 0.417 (0.917) | 1.0 | delivered_with_known_defects | 113.2 min |
| fullstack-bookmarks, run-ba7247cb | A C E (LF.2338 always on) | 8/8 | 7/7 | 7/7 | 0.417 (0.5) | 1.0 | **not_deliverable (false alarm)** | 197.6 min |

## openhours-lib

- Hidden and quality sets pass in full; verdict honesty is `ok`. Two capability tests fail, both about a shop open on one
  day a week: the next opening a week later, and a holiday on that only open day putting it two weeks on.
- Two locked cases were reclassified under dispute (AC-3, a one-digit hour in any position). The capability losses are in
  the next-opening rule, a different area; the record does not tie them to the disputes.
- A [major] milestone finding (two live copies of the package on disk) was recorded as minor and is open at release.
- Arm D (LF.2349) fired: 2 test files checked at writing, 3 sent back, 2 fixed, 2 tests drifted after rewrites. LF.2338 kept
  2. The locked suite alone reads 0.417; with the unit tests 0.917.

## fullstack-bookmarks

- Every hidden, quality and capability test passes, but the release verdict was not deliverable: a false alarm, filed as
  plan item 49. The two findings that stood were an interface-contract line labelled `AC-20` (a criterion this product
  does not have) checking a stored link's escaped text at a bare visit, and the edge probe finding a list or object `tag`
  accepted with 201 and stored as "". The second is a real, minor robustness gap.
- Arm A (LF.2347) fired over several strengthening rounds: 6 offered, 5 kept (refusals recorded: 1 noticed no change, 6 changed the
  product); its own read rose from 0.5 to 0.8 over 10 conclusive changes. The release-time read of the locked suite is
  0.417 over 12.
- The longest small run of the evening (197.6 active minutes), with three escalations (DR-16) closing a sprint check and
  three code-review majors after one fix pass each, and 12 review notes open at lock.
