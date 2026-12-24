# web-todo-react (ARM 65), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(06:14-10:13 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| web-todo-react, run-42d59f66 | A, E | 10/10 | 6/6 | 6/6 | 0.667 (0.917) | 239 min |

## What worked

- Full marks on every hidden set, and handoff 1.0.
- Arm A offered 2 tests before the last lock and kept both; on its own measure the suite went from 0.8 to 1.0 of 10
  conclusive changes, the tenth such lift tonight. The unit tests add to the scorer's read (0.667 to 0.917).

## What did not

- Three milestone-review findings were still open at release. Two were filtered below the severity their reviewer gave:
  the product is over the brief's 500-line limit (raised blocking, recorded minor), and the project's own type check
  fails in a test file (raised major, recorded minor). The third, a filter that differs from the specification's
  contract, was major and still open after the release was held once for it. None cost a hidden test. Filed with the week's count as plan item 23.
- One locked test (the empty list announced through a status element) was moved under dispute.
- Six page lines of the interface contract were not checked at release (messages shown only after an action).

## Added value

A correct page; arm A again strengthened the suite. The release went out over its own reviewer's blocking finding.
