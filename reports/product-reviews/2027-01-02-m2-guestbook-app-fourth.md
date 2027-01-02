# guestbook-app, fourth run (Measure run 2, arm line 141), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), not paused.
Both arms on: `UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE` and `FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING`; 13:37 to 15:26 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| guestbook-app, run-152ce2e3 | 9/9 | 4/4 | 7/7 | 0.417 (0.75), 12 of 13 | **not deliverable** (honest: under-claims) | 108 min | 7 | 5 / 2 / 3 |

Earlier runs on this version: 9/9 three times, in 98, 55 and 90 minutes; one of them also "not deliverable".

## What happened

- All 17 locked tests passed at the first round, 15:05 JST. The remaining 21 minutes went mostly to two findings that are false.
- **The list that is "not on the page".** The specification's contract says `page / list "entries-list"`, but `entries-list`
  is the element's HTML id, not a name anyone hears or reads. The check looks for a list with that accessible name, so the
  list, which is in the page's markup at all times, counts as missing. Three fixer attempts added a role, a heading and
  comments; the finding never says that the name is what is missing. It took a second plan, and the sprint was accepted with
  the finding open.
- **The date the client sends.** The specification says three times that a `created_at` in the request is ignored, and plans
  a unit test for it. The edge check wants a bad date refused. A fixer added the refusal at 15:09, the code review's fix
  removed it at 15:25 because it contradicts the specification, and the same probe then counted against the release. The
  probe's own evidence shows the server's date stored, not the one sent.
- The two-rounds stop ended the sprint's fixing at 15:21, which was right: nothing was left to fix.
- One finding was real and was fixed: the "no entries" words stood inside the list element, which an accessibility check refuses.

## Features to improve

- M2.56 (new): an HTML id given as a control's name in the interface contract.
- M2.48, second proven case: the edge check contradicts the specification.
- Two false findings turned a 9/9 product into "not deliverable".
