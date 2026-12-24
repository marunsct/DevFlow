# recipescale-cli (ARM 79), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(10:41-13:52 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| recipescale-cli, run-a1590a82 | C | 9/9 | 4/4 | 5/5 | 0.4, thin (0.8) | 191 min |

## What worked

- Full marks on every hidden set, and handoff 1.0.
- The design review caught specification errors before code: a fourth error string where the contract has three,
  and a usage line its own parser could not print (DR-13, DR-14).

## What did not

- The locked suite is thin: 5 conclusive changes of 7, 2 caught (0.4); the unit tests lift it to 0.8. Arm A was off.
- Two more design findings rated major were left open by an escalation: a worked example and a parsing rule that
  contradict the brief's own definitions.
- The release reported eight contract lines "not kept". Each ran the command against the run's sample recipe and
  compared it with an example written for a different recipe (`1 1/2 cups flour` where the sample has `400 g flour`):
  the contract's examples, not the product, are wrong. Hidden tests agree with the product.
- Tool failures (7.5%) and repeated calls were well above their 5-run means.

## Added value

A correct tool with a thin suite, and a release check that judged it against the wrong sample.
