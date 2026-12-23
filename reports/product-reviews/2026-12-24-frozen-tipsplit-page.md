# tipsplit-page (ARM 58), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(04:18-06:13 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| tipsplit-page, run-9fda3c86 | C, D | 9/9 | 5/5 | 6/6 | 0.75 (1.0) | 115 min |

## What worked

- Full marks everywhere and handoff 1.0, in 115 minutes, the quickest run of the night.
- With the unit tests, every planted bug was caught.

## What did not

- The browser suite finds controls by element ids no person sees (`e2e/offline.spec.js`, lines 42-45).
- Design review left two contradictions about type sizes open.

## Added value

A clean static page.
