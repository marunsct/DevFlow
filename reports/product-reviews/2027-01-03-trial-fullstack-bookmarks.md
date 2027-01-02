# fullstack-bookmarks, trial run on the order of work, 2027-01-03

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Started on b26e831f, resumed on dfdbfbcec and 1ee01bc9 (mixed versions).

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Test rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| fullstack-bookmarks, run-bbdba09b | 8/8 | 7/7 | 7/7 | 0.33 (1.0), 12 of 12 | delivered with known defects | 131 min | 9 | 4 / 1 / 2 |

## Two visible faults ship, and the run's own unit tests had caught both

Read in the shipped `public/main.js`; the specification rules out both, the brief is silent, and no hidden or quality test looks:

1. With bookmarks saved, the page says "Loading..." for good after it has loaded. Nothing clears the message when the list is not empty.
2. Typing a filter that matches nothing shows no "No bookmarks match this tag." The field redraws the list and leaves the message alone.

What became of them at release, with the new one fix for a failing unit test (LF.2588):

| Test file | What the fixer did | What the harness did |
|---|---|---|
| `app.test.js` | corrected the product: a deleted id was given out again | kept it. A real fault gone |
| `browser/ui.test.js` | corrected the product, **both faults above** | **put it back**: that test also holds a mistake of its own, so its file still had one failure |
| `main.test.js` | rewrote the test, whose wait failed on "Loading..." | kept it: the test now accepts fault 1 |

Replayed on a copy: with the discarded correction 11 unit tests fail instead of 12 and none that passed breaks. Fixed: a change to the product is
judged by the whole unit run (LF.2619).

This is the first case of the watch list's "a unit test bent to a wrong product". The release does name the changed test, but says it was "out of
step with the brief", which a reader would take for settled.

## The three tests marked skipped

One holds the right assertion on fault 2 and a wrong one (it looks for `f-` where the title `F-Gamma` holds it). The other two, in `main.test.js`, were not
judged one by one.

## Said earlier, not checked again

`nextId` giving out a deleted id again. The code it quotes was corrected at release, so the note is right to stand apart.

## Features to improve

- LF.2619.
- T7 in the plan: a rewritten test is checked against the specification's sentence on what it asserted before.
