# guestbook-app (ARM 239), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e. Arms A, C and D on, E off, LF.2338 on. Ran
beside four or five other runs (09:37-12:04 JST).

| Run | Hidden | Quality | Mutation (with unit tests) | Visible | Active |
|---|---|---|---|---|---|
| run-3511f6d1 | 4/9 | 3/4 | 0.417 (0.833) | 1.0 (suite 14 passed / 0 failed) | 146 min |

The week's two earlier guestbook-app runs scored 9/9 and 4/4 each.

## What happened

- **The scorer marks it a silent loss and a false acceptance, but the miss looks like the rig's.** The five failed
  hidden tests all fail at the same step: the entry just signed (or added through the API) is not found on the page.
  The page puts its whole list of entries inside `<div id="entries" aria-live="polite">`, so that a new entry is read
  out. The hidden rig takes any text in a live region holding no control for an announcement ("Added ...",
  "Thanks, ...") and never for an entry, so it cannot see any of this page's entries. The brief does not state that
  rule (only the rig's own notes do), so nothing told the product its list must not be live. The lost edge (markup
  shown as typed) fails the same way. **Proven:** under the fixed rig (LF.2377) this run's product scores 9/9 hidden.
  Its stored record was not rescored in place and keeps 4/9; read it as a rig miss, not a false acceptance.
- **The product itself looks sound where the rig can see it:** the API tests pass, entries are built with
  `textContent` only, and the run's own suite of 14 tests (which finds entries by the list's label) passed.
- **Arms:** A offered nothing kept (its one strengthened test was refused for changing the product; 0.3 to 0.3);
  D checked 4 unit test files at writing, 2 sent back and fixed then; LF.2338 put its one rewrite back.

## Fixed

LF.2377 (scoring only): in the guestbook, countdown and reading-list rigs, a live region that holds list items is the
list, not an announcement; a page that only announces an entry still loses.
