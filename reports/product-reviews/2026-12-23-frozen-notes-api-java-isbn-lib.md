# notes-api-java (ARM 17), isbn-lib (ARM 23), 2026-12-23

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 57de4b64 (one version), LF.2338 on in both. Both ran
wholly at ten runs at once.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| notes-api-java, run-58dffec6 | C, D | 9/9 | 8/8 | 9/9 | 0.8 (0.8) | 263 min |
| isbn-lib, run-09d21caa | C, D | 9/9 | 6/6 | 7/7 | 0.917 (0.917) | 125 min |

## What worked

- Both products pass every hidden, quality and capability test with full handoff marks; both locked suites passed in
  full at release (19 of 19, 18 of 18).
- **notes-api-java fixed a critical advisory in what it ships.** The security review found the embedded Tomcat that
  Spring Boot 4.1.3's parent manages (11.0.27) named by GHSA-hjgg-fgrg-v37h. The technical lead planned a build-property
  override, drafting set `tomcat.version` to 11.0.29 in `pom.xml` (17:54 JST), a testing specialist added a test that
  the resolved container is 11.0.29 or newer, and the milestone review confirmed it (18:10).
- A blocking design-review contradiction in notes-api-java (two data-source compositions) was settled by DR-12.
- isbn-lib's mutation score is 0.917 from the locked suite alone.

## What did not

- **The release record still lists that critical finding as open** (18:13 JST), quoting the earlier review's "no
  `<tomcat.version>` override" after the override had shipped and been confirmed. A reader of the gaps would think a
  critical advisory shipped. Filed as item 13.
- notes-api-java took 263 minutes (identical calls 4.4%, tool failures 3.4%); one locked test was reclassified under
  dispute (the exact note shape), and a flipped `<` in `NoteController.java` went unnoticed.
- isbn-lib: five acceptance author/review rounds (about 45 minutes) before the suite was accepted; two locked tests
  were reclassified under dispute; a contradiction on non-string arguments was escalated and left open. Redundant
  reads 12%, two defects left open.

## Added value

Two correct products, and a real security fix made by the harness's own review loop. The harness then misreported it:
the gap list should be checked against what the product holds at release, not copied from an earlier round.
