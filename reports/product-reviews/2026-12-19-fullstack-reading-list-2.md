# fullstack-reading-list, 2026-12-19 (second run)

run-479e4c26, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed versions** (started 18:25 JST on a5e12217;
later deploys). Completed about 21:00 JST.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 10/10 | 5/5 | delivered with known defects | 1.0 | none |

## What did not

- **A false defect from the harness.** The specification stores an absent or empty author as null. A release probe
  read the null as a refused value and raised a defect. The fix rounds took about 28 minutes, one rewrite broke 11
  passing tests and was reverted, and the product now keeps an empty author as `""`, against its specification.
  Fixed as LF.2300.
- The README still states the old author rule. The review recorded this as minor, so it shipped.
- The specification added a rate limit the brief never names, and several pairs of statements that disagree; design
  review recorded them and left them open.

## Added value

A working reading list that meets the brief, on a narrow screen and across two computers.
