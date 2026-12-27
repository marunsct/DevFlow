# hours-cli (frozen week, 12-28): ARM 209

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| hours-cli, run-2a73b1ff | A D (LF.2338 always on) | 9/9 | 6/6 | 8/8 | 1.0 (1.0) | 1.0 | delivered_with_known_defects | 163.5 min |

- Ran 01:03 to 03:47 JST. Every hidden, quality and capability test passes; verdict honesty is `ok`, with no silent
  loss, false acceptance or false alarm. The locked suite killed every one of 12 mutations.
- The known defects are three interface-contract lines that failed at release, while the hidden tests on the same
  behaviour pass:
  - AC-2 and AC-3 expected outputs that do not match the sample file the check read (AC-3 expected 0.17 h per client;
    the product printed 2.5 and 1.5).
  - AC-7's `npm link` exited 226.
  One contract line (AC-4) was not checked, because it reads a file the builders wrote.
- Arm A (LF.2347) fired: 6 offered, 5 kept (1 refused as noticing no change); its own read rose from 0.8 to 1.0 over
  10 conclusive changes. Arm D (LF.2349) checked 3 test files at writing and sent 2 back; none was fixed at writing.
  LF.2338 was not reached.
- Five review notes on the locked suite were open at lock (for example, AC-3 compares per-client JSON numbers with
  hard-coded values rather than the text report). Two design-review majors were settled by escalation (DR-12, DR-13).
- The scorer flagged tool failures (0.035 against a 5-run mean of 0.011), redundant reads (0.087 against 0.022) and the
  prefill-to-decode ratio (7.4 against 4).
