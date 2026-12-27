# notes-api-java (frozen week, 12-28): ARM 229

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-java, run-caac2f57 | D E (LF.2338 always on) | 9/9 | 8/8 | 9/9 | 0.583 (0.667) | 1.0 | **not_deliverable (false alarm)** | 178.7 min |

- Ran 03:48 to 06:47 JST. Every hidden, quality and capability test passes; verdict honesty is `ok`, but the release
  was blocked: a false alarm, filed as plan item 51.
- At release the locked suite stood at 16 passed, 1 failed. The failure was the list test's "notes this test did not
  create must be unchanged", a check over the whole store, so its two criteria (AC-2, AC-9) shipped "deferred,
  unproven". The hidden tests on listing pass.
- The first sprint attempt spent its 3 repair rounds on a product that did not compile (`jakarta.validation.constraints`,
  `org.springframework.jdbc.core` missing). The run's Maven cache held no jars for them until 06:08, during the re-plan.
  From then on the product built and its unit tests ran (29, 1 failing).
- Open at release: a shipping dependency with a critical advisory (`tomcat-embed-core` 11.0.27, fixed in 11.0.29), two
  code-review majors after escalation (DR-12), and eight review notes on the locked suite, among them that no test
  restarts the service to prove notes survive. The release check found one change no test noticed
  (`GlobalExceptionHandler.java` line 49, `!=` made `==`).
- Arm D (LF.2349) fired: 3 test files checked at writing, 1 did not load, 2 sent back, 1 fixed. Arm A was off; LF.2338
  was not reached. The scorer flagged mutation (0.583 against a 5-run mean of 0.86) and defects left open (9 against 1).
