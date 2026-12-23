# notes-api (ARM 13), hours-cli (ARM 6), 2026-12-23

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 57de4b64 (one version), LF.2338 on in both.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| notes-api, run-7ff48d2a | C, D | 9/9 | 8/8 | 9/9 | 0.583 (0.917) | 105 min |
| hours-cli, run-2bb82e7f | none | 9/9 | 6/6 | 8/8 | 0.75 (1.0) | 215 min |

notes-api ran wholly at ten runs at once (12:03-13:49 JST); hours-cli started at six (10:37) and finished at ten
(14:12), with a restart in between (11:50).

## What worked

- Both products pass every hidden, quality and capability test.
- notes-api: arm D sent back one unit test file at writing, fixed there. hours-cli: LF.2338 rewrote 7 failing unit test
  files beside a green suite, kept 3 and put 4 back.

## What did not

- **notes-api's fixer was given opposite orders for seven rounds.** The interface-contract edge check said a list sent
  as `body` must be refused; the adopted backend and security advice called that refusal invented (the brief names only
  the title rule) and asked for it removed. Two fixes were reverted; acceptance was green (18 of 18) from round 4.
  The hidden tests passed either way. Filed as item 9.
- notes-api's suite was locked with six review notes open (refusal codes, the 127.0.0.1 binding, the empty 204, the
  malformed body, a non-string title, the full list), and with arm A off nothing strengthened it: 0.583 alone.
- hours-cli took 215 minutes: an hour at the architect stage while the restart and the heavier load landed, then
  three defects left open (mean 1.6) and one reply lost to the length limit. Its suite was locked with the `--help`
  contract line untested.

## Added value

Two correct products. notes-api shows a cost the headline does not: about an hour of fix rounds spent between two
harness checks that disagree.
