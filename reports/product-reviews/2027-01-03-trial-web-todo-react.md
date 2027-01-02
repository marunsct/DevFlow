# web-todo-react, trial run on the order of work, 2027-01-03

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Started on 8e2ff8c3, resumed on b26e831f at 23:38 JST (mixed versions).

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| web-todo-react, run-e5d52053 | 10/10 | 6/6 | 6/6 | 0.75 (0.75), 12 of 12 | **delivered with known defects, wrongly** | 89 min | 2 | 1 / 1 / 0 |

## The known defect is false

The release names one defect: the project-wide type check fails. On a copy of the shipped product `npx tsc --noEmit` exits 0. It did fail at
00:17 and 00:18 JST; a fix at 00:20 repaired both configuration files for the production build, and nobody ran the type check again. The
milestone review at 00:24 was shown the old failure under "where each command stands now". The new rule of R3 could not help: it ties a finding to
the product it was read on, and here the evidence was older than the finding. Being fixed (LF.2613).

## The design review's second false finding

"The specification holds `title` to a most length the brief never sets" quotes a sentence that says the opposite. The reader took the quoted words "title
too long" in "there is no "title too long" entry" for a rule. Three design reviews and an escalation were spent on this specification; this
finding was one of those open at the end. Fixed (LF.2612).

## Otherwise

- The one defect of the build, a failing production build, was fixed in one round.
- The development-only advisories (`parse5`, `tinypool`) are named and do not ship. True, and rightly outside the verdict.
- The size limit: 473 lines counted one way, 563 the other, against 500. Said plainly in the release; right to say.

## Features to improve

- LF.2613 and LF.2612. Nothing else new.
