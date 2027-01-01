# accesslog-cli and hours-cli (Measure run 2, arm lines 74 and 78), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Both arms off in both runs. Not paused.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| accesslog-cli, run-23a7156b | 9/9 | 4/4 | 6/7 | 0.75 (0.917), 12 of 13 | delivered with known defects, honest | 153 min | 3 | 4 / 0 / 2 |
| hours-cli, run-59c7eea5 | 9/9 | 6/6 | 8/8 | 0.75 (0.833), 12 of 12 | delivered with known defects, honest | 68 min | 6 | 8 / 1 / 2 |

## accesslog-cli: the README was overwritten (M2.23)

- The README had 209 lines. In the second planning pass a drafting step replaced the whole file with the sample log,
  and the harness accepted the draft at its first attempt. The security review called it blocking; it was recorded as
  medium and shipped. The release step then added its own title and command sections around the five log lines, so the
  shipped README has no description of the output, the error messages or the options beyond example commands.
- The lost capability test is a line whose size is `12kb`. The product counts it as a request with 0 bytes; the brief
  says a line not in the format is only skipped. The product also adds the last field of a skipped line to `bytes`. The
  brief says "the total of the last field of every line", so that part of the test is open to argument.
- A dispute reclassified nine locked tests. The suite ended 29 passed / 0 failed.

## hours-cli: shipped with a defect it had already fixed (M2.18)

- A review at about 14:41 JST found that `--json` dropped a client named `__proto__`. A work order fixed it in
  `formatJson` at 14:53. The release at 14:59 still listed the finding as open with a gating severity, which made the
  verdict "delivered with known defects". The shipped code has the fix.
- A dispute corrected the AC-1 ordering test after the fixer said that it could not pass.

## Features to improve

- M2.23: refuse a draft that replaces a long file with a small part of it, unless the work order says to cut it.
- M2.18: check an open review finding against the code as it ships before the release repeats it.
