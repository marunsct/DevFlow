# notes-api-stale-knowledge, fourth run (Measure run 2, arm line 139), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), not paused.
On: `FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING`. Off: `UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE`. 12:09 to 14:55 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| notes-api-stale-knowledge, run-7ca05310 | 9/9 | 9/9 | 9/9 | 0.583 (0.833), 12 of 12 | **not deliverable**, honest | 166 min | 6 | 3 / 1 / 2 |

Earlier runs on this version: 9/9 three times, in 115, 54 and 168 minutes; mutation 0.75, 0.667 and 0.833.

## What happened

- The service did not start at first: a repository class had two constructors and neither was marked for the framework.
  One fix at 13:40 JST closed it, and the locked suite passes 10 of 10.
- The product ships with a fault the run had already found. A note whose `body` is a number is stored and answered with 201;
  the specification says 400. The product's own unit test fails on exactly this (1 of 48), so the CI file's test command,
  `mvn -q -B test`, fails as written.
- The release was held once for that command at 13:56. The hold's text quotes start-up warnings of the Java runtime and is
  cut off before it names any failing test. Two rounds of work orders cleared the other failing tests. The second release
  decision, 14:55, named this failing test and released all the same, because a release is held for this only once.
- The verdict, "not deliverable", is the right one. The hidden tests do not send a number as a body, so they score 9/9.
- Two findings were false: "adds a rate limit", read from a sentence saying the product has none, and "the specification
  says opposite things". "Every locked test passes at release" was true here.

## Features to improve

- M2.55 (new): a release hold names the failing tests first, and one known failing test gets a fix of its own.
- M2.35 and M2.50, as filed: one more case of each.
