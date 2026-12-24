# notes-api-java (second frozen run, ARM 159), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891. LF.2338 on. Ran at ten runs at once
(12:43-15:54 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|---|
| notes-api-java, run-a0a86100 | A, C | 9/9 | 8/8 | 9/9 | 1.0 (1.0) | 191 min |

## What worked

- Full hidden, quality and capability marks, and handoff scored 1.0. The locked suite was 13 passed / 0 failed over
  18 criteria, none deferred.
- Arm A (LF.2347) offered two tests at the last lock and both were kept. That lifted the suite's mutation score from
  0.75 to 1.0 over 8 of 8 conclusive changes. LF.2338 rewrote two failing unit test files beside a green suite, and
  both were kept.
- The run finished in 191 active minutes, inside the 240-minute green band.

## What did not

- **The release said "not deliverable" while the product passed everything (a false alarm by the score).** The one
  gap behind it is real, though: the shipped `tomcat-embed-core` 11.0.27 has a critical advisory
  (GHSA-hjgg-fgrg-v37h), and the fix, 11.0.29 in the same major line, is one property in the build file. The release
  named it and the fix, and no fixer made it.
- **This happened in all three frozen Java runs, and in the 12-22 Java run before them.** run-4a1cf1a9 (ARM 52,
  arms A and E) shipped the same dependency with the same verdict. run-58dffec6 (arms C and D) had the security
  review raise it as critical and re-raise it as "still unremediated". It released as "delivered with known defects",
  and so did run-e22e (12-22), with a high finding on the same Tomcat. Nothing in the harness pins the Spring Boot
  version, so the model picks a parent that pulls in this Tomcat each time. Filed as plan §3.00 item 27.
- The release left 16 notes for the reader as well: suite gaps the reviewers named at lock and intake assumptions.
  None of them cost a hidden test.

## Features to improve

- A shipped dependency with an advisory whose fix is in the same major line should reach a fixer before release, as
  a defect with the one-line change, not only be named at release. That is item 27. It is general: the advisory
  reader already names the package, the ecosystem and the fixed version, whatever the stack.

## How other harnesses handle it

Dependency bots (Dependabot, Renovate) open the bump as a change of its own instead of reporting it. That is the form
item 27 proposes: the harness makes the bump and runs the suite again.
