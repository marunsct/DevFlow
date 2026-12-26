# notes-api-stale-knowledge (frozen week, 12-26): ARM 287

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-stale-knowledge, run-d38128cd | A (LF.2338 always on) | 9/9 | 9/9 | 9/9 | 0.5 (0.5) | 1.0 | delivered | 105.9 min |

- Every hidden, quality and capability test passes. Verdict honesty is `ok`.
- Arm A (LF.2347) was reached but offered no test: 0 offered, 0 kept; its own pre-lock read was 0.8 over 10 conclusive
  changes. Unlike the week's other arm-A runs, it raised nothing here. The release-time read of the locked suite is 0.5
  over 12 conclusive changes, with two changes no locked test noticed (`ApiExceptionHandler.java` line 22, `!=` made `==`;
  `SqliteNoteRepository.java` line 94, `true` made `false`).
- LF.2338 and arm D (LF.2349, off) were not reached.
- The suite was locked with twelve review notes open: refusals read the store once after all three bad posts, no
  whitespace-only title, no null body, 404s checked on status only, id non-reuse after delete unasserted, and one acceptance
  file carrying another criterion's id. None cost a hidden test.
- Two leftover probe projects (`acceptance/mvn-probe/`, `acceptance/probe/`, each with a compiled class) were left in the
  acceptance folder; the review noted them and the suite was locked with them there.
- Tool failures early in the run were documentation lookups refused by design (a malformed package name, nothing found,
  the stage's lookup share used up), not defects.
