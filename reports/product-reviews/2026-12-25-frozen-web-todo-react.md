# web-todo-react (ARM 169), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e. Arms A and C on, D and E off, LF.2338 on. Ran
beside four to six other runs (12:19-14:25 JST).

| Run | Hidden | Quality | Mutation (with unit tests) | Visible | Active |
|---|---|---|---|---|---|
| run-c440d714 | 10/10 | 6/6 | 0.917 (0.917) | 1.0 (suite 23 passed / 0 failed) | 126 min |

## What happened

- **A clean delivery** with full hidden marks, every edge held, verdict honest, handoff 1.0.
- **Arm A raised the suite's mutation reading 0.6 -> 1.0** (5 stronger tests offered, all 5 kept), and here the scorer
  agrees: 0.917. Unlike the notes-api-php and signups-api runs today, arm A's own reading and the scorer's are close.
- The fullstack-bookmarks-py run that finished three minutes earlier, with arm A off, scored 0.167 on the same scorer;
  two runs of different families are not a measure of the arm.
