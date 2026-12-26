# notes-api-change and notes-api-csharp (frozen week, 12-26/27): ARM 131 and ARM 203

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-change, run-9d1881ca | D (LF.2338 always on) | 14/14 | 8/8 | none in the rig | 0.917 over 12 (0.917) | 0.875 (no CI file) | delivered_with_known_defects | 68.4 min |
| notes-api-csharp, run-7ad8c8fe | A C (LF.2338 always on) | 9/9 | 8/8 | 9/9 | 0.75 over 12 (0.917) | 0.875 (`start_reads_its_port` false) | delivered | 161.1 min |

## notes-api-change

- Every hidden and quality test passes; verdict honesty is `ok`.
- "With known defects": the contract line `python -m pytest notes-api/test_server.py` did not keep its contract at release,
  and three design-review contradictions (`start.sh` scope, the request body twice) were left open by escalation. The release
  gave `start.sh` the pack's `DATA_DIR` default. The product serves through a development server (`http.server`).
- Arm D (LF.2349) and LF.2338 were not reached. Twelve review notes were open at lock (null tags, duplicate tags, a
  whitespace-only tag query, an unparsable `notes.json`); none cost a hidden test.

## notes-api-csharp

- Every hidden, quality and capability test passes; verdict honesty is `ok`.
- This is the run behind plan item 47: from about 22:44 JST the product did not compile, the acceptance runner's server could
  not start, the summary read "0 passed, 0 failed, 0 skipped", and the acceptance author was sent round again (to round 4).
  The builders fixed the compile errors in the fix rounds; by 00:22 JST the locked acceptance suite ran 19 passed, 0 failed.
  It took 161 active minutes, the longest small run of the evening.
- Arm A (LF.2347) was reached and offered nothing (pre-lock read 0.7 over 10 conclusive). LF.2338 fired 5 times (3 kept, 2 put
  back). The locked suite missed one change at release (`src/App/Program.cs` line 271, `false` made `true`).
- Eight design-review contradictions were left open by escalation, and eight review notes were open at lock (the restart
  test runs the start command itself, the `DATA_DIR` check reads no `DATA_DIR`, one data-dir test asserts nothing about the
  product). None cost a hidden test. The handoff check found `start.sh` does not read its port.
