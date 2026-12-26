# league-api (ARM 123) and fullstack-bookmarks-py (ARM 111), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. league-api ran 19:09 to
21:10 12-26 JST; fullstack-bookmarks-py 18:34 to 21:09.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| league-api, run-a98048eb | D | **7/9** | 6/6 | 6/8 | 0.583 (0.667) | 1.0 | delivered_with_known_defects (false acceptance) | 120 min |
| fullstack-bookmarks-py, run-2e23b049 | C | 8/8 | 7/7 | 7/7 | 0.333 over 12 (0.583) | 1.0 | delivered_with_known_defects | 154.2 min |

## league-api: a false acceptance

- Released with the locked suite 17 passed, 0 failed, and 3 locked tests reclassified under dispute (AC-3 duplicate
  names differing in case or padding, AC-4, AC-5). It then failed 2 of 9 hidden tests and 2 of 8 capability tests:
  - `GET /teams` lists bare name strings, where the brief's `POST /teams` answers `{"name": ...}` and the rig reads rows
    with a `name` (its notes leave open only fields beyond `name`). Three tests failed on this shape.
  - Names are ordered with capitals first, not A to Z regardless of case.
- Second dispute-linked loss today (splitbill-cli was the first): plan 3.00 item 45 now lists both.
- Arm D (LF.2349) fired: 4 test files sent back at writing, all 4 fixed there. LF.2338 rewrote 4 unit test files, all
  put back.

## fullstack-bookmarks-py

- Full marks on every hidden set; locked suite 12 passed, 0 failed; one test reclassified under dispute (a bookmark with
  no title or a non-http(s) URL is not saved).
- The suite's mutation read was 0.333 (0.583 with unit tests); arm A was off. Eight defects were left open (5-run mean
  4.8) and redundant reads were 0.078 (mean 0.024). None cost a hidden test.
