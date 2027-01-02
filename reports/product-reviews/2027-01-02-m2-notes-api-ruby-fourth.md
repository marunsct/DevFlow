# notes-api-ruby, fourth run (Measure run 2, arm line 133), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), not paused.
Both arms off; 09:55 to 14:06 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| notes-api-ruby, run-240a2d83 | 9/9 | 8/8 | 9/9 | 0.625 (1.0), 8 of 8 | delivered with cuts, honest | 250 min | 11 | 17 / 7 / 4 |

Earlier runs on this version: 9/9 in 124, 48 and 98 minutes.

## What happened

- All 12 locked tests passed at the first round, 11:35 JST. The run ended two and a half hours later.
- Most of that was one loop (M2.48). The specification says a note whose `body` is a list is stored with an empty body. The
  harness's own check wants it refused. Product and unit tests were changed back and forth over three attempts.
- It ended at 13:23 with the harness's reading. The product now refuses a list or an object with 422, against its own
  specification, and the message is wrong for the case: "request body must be a JSON object", when it was one.
- Four shipped unit tests are still named "stores a list body as the empty string and still answers 201" and the like, and
  now check for the refusal. The next developer is told the opposite of what is tested.
- Two lines on "the specification says opposite things" are false (M2.50).

## Features to improve

- M2.48, as filed, with this outcome added: a test whose expected result is turned round is renamed in the same change.
- M2.50, as filed.
