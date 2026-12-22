# web-todo, 2026-12-22 (third run)

run-3053d4d1, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 15:56 JST, 127 active minutes (wall 127). Paused
for the 15:09 deploy (marked mixed versions).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 7/10 | 5/6 | all present | yes |

## What worked

Adding, completing and filtering work, and the list survives a reload in the passing tests. Every locked test passes.

## What did not

- **A silent loss of three hidden tests and one quality test.** The brief says each record has a control named "Edit"
  and one named "Delete", and a "Done" checkbox. The product shows those words but sets `aria-label` to the word plus
  the record's title ("Edit Old name", "Done Soon done"). That replaces the accessible name, so a check that asks for
  "Edit" by name finds nothing and times out, and one that asks for "Done" matches several elements. The locked suite
  found the controls some other way, and no defect was raised.
- **Why the harness missed it:** its renamed-control check reads the page only as loaded. It explicitly does not judge
  a control that appears only once there are records, and every per-record control is one. LF.2340 is being built to
  read such overrides from the page's source before any record exists.
- Verdict "delivered with known defects". A [blocking] milestone finding (the unit suite in scope does not exist) and a
  [major] one (the empty state does not follow the filter) stayed open. The sprint was escalated on unit tests, and the
  fixer reported that the only place to fix was `package.json`, which it may not change.

## Added value

The web-todo family's first hidden loss in recent runs, and a harness gap it exposes: brief-named controls on each
record were never checked by name.
