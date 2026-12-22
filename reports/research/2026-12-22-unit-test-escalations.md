# Runs escalated when only the product's own unit tests fail, 2026-12-22

Read-only root-cause review (Fable), over the bench records of the last 7.5 days and the transcripts and workspaces of
about 27 matching runs.

## The measure

In 24 of 294 runs from 12-15 to 12-22, a sprint was escalated with "exhausted remediation attempts; every acceptance
test due passes and only the unit tests fail". All 24 passed every hidden test. Only 2 were delivered: 12 were delivered
with cuts, 7 with known defects, and 3 were not deliverable. Their median wall time was about 135 minutes, against about
92 for other runs. The runs span Python, Rust, Node, Java and Go.

## Causes found

1. **Unit tests are drafted but never run until a remediation round.** Later rewrites move the product away from them.
   Measured cases: a test file calling a constructor with an argument the built one does not take (67 failures), a test
   naming a type that does not exist, and a test file that does not compile. About 8 of the 27 open with a test file that
   does not build or load.
2. **The side to fix is chosen per merged defect, not per cause.** When a unit-test compile error is merged with a
   failing-criterion line, every test file is dropped from the files to rewrite. One run's rewrites went to the manifest
   and the product code three times and never to the broken test file, which was set aside at release.
3. **Some unit tests assert details the brief does not require**, such as the source of a regular expression, padding or
   usage text.
4. Setting failing tests aside earlier would not change the verdicts, because a set-aside unit test is a cut. Only
   repairing the tests would.

## Gaps in what exists

- The quarantine after a green measurement needs a named test to fail in two product states. Compile errors name no
  test, and green arrives late.
- The tests-only write and fix-by-failure modes apply only to the first fix beside a green suite (1 of 44 such attempts
  fixed).
- Settling when green ends the attempt but repairs nothing.

## Being built

- **LF.2337 (bug fix, always on):** a unit test file whose own diagnostic says it does not build is the file to fix,
  even when a failing criterion is merged into the defect. A test's assertion about product behaviour still leaves the
  product as the file to fix.
- **LF.2338 (behind a switch, off until measured):** one repair pass limited to the test files, before the
  unit-tests-fail defect is raised beside a green suite, outside the attempt count. The rewrite is kept only if no
  product file changed, no test that passed now fails, and no test was dropped. Causes on the product's side are raised
  as before.
