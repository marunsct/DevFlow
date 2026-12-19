# notes-api-java, 2026-12-19

run-db74c58e, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed versions** (started on c8ab905a's deployed code
at 16:08 JST; two later deploys). Completed about 18:28 JST.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 9/9 | 8/8 | delivered | 1.0 | none |

## What went wrong

1. The specification named the previous release line's JSON packages; two drafts were refused, and one class was then
   never written until a fix round (both filed in the plan).
2. Twelve defects were left open (5-run mean 3.6), though no test lost by them.

## Added value

A working notes service in Java that meets the brief, after a start that did not compile.
