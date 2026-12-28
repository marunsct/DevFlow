# notes-api-java (ARM 290), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 12-29 01:30 to
05:02 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-java, run-3cd9f29c | E | 9/9 | 8/8 | 9/9 | 1.0 (1.0) | 1.0 | **not_deliverable (false alarm)** | 212 min |

## What happened

- Every hidden, quality and capability test passes, with every handoff check. The scorer reads the verdict as a false
  alarm.
- The sprint was refused after 3 of 3 repair rounds. The escalation (DR-12) says "every acceptance test due passes and
  only the unit tests fail". Filed as plan §3.00 item 56.
- LF.2338 fired: three unit test files rewritten beside the green suite, 2 kept, 1 put back. At release 8 unit tests
  in `NotesControllerTest.java` were set aside as skipped.
- Also open at release:
  - two code-review majors after the escalation. One says the specification's request validation is never wired
    (`@RequestBody Map`, not `@Valid NoteRequest`). The other says the catch-all exception handler also claims
    Spring's 405/415 client errors.
  - `tomcat-embed-core` 11.0.27 with a critical advisory (item 27);
  - seven review notes on the locked suite.
- The previous notes-api-java run (12-28) was also a false alarm, from a different cause (item 51).

## Filed

Item 56.
