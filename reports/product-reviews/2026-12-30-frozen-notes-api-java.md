# notes-api-java (ARM 149), 2026-12-30

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 30c00827 throughout (not mixed). LF.2338 on. Ran 00:48
to 03:26 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-java, run-13b17a46 | C | 9/9 | 8/8 | 9/9 | 0.75 (1.0), 12 of 13 conclusive | 1.0 | delivered with known defects | 158 min |

The previous run of this family (12-29, arm E) was 9/9 8/8 9/9 but stopped as not deliverable, a false alarm.

## What happened

- Every hidden, quality and capability test passes, and the verdict is honest. This time the known defect was named
  rather than stopping the run.
- **The named defect is a critical security finding left open at release.** The build carries
  `tomcat-embed-core` 11.0.27 through `spring-boot-starter-parent` 4.1.3, under advisory GHSA-hjgg-fgrg-v37h. The fix
  is 11.0.29, a bump within the same major line. The review re-raised the finding because no file under review touched
  the dependency.
- The architect's documentation lookups failed often early on (11 of the first 26 calls): Maven names in the wrong
  form, and the per-stage lookup limit. The run recovered. The scorer flags the tool failure, redundant read and
  identical call rates as regressions (0.047, 0.034 and 0.074 against means of 0.025, 0.013 and 0.017).
- The locked suite did not notice one of the scorer's changes (`StorageInitializer.java` line 39, `||` made `&&`).
  No locked test runs the project's own unit test command (`mvn -q -B test`).
- With only arm C on, LF.2338, arm A and arm D were not reached.

## To improve (after the week)

- A critical advisory whose fix is a same-major bump of a pinned parent could be closed by one manifest change. The
  finding names the line. Whether the fixers were ever sent to `pom.xml` is worth reading in the after-week review,
  since the batch under review did not touch it.
