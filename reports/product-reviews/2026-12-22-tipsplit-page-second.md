# tipsplit-page, 2026-12-22 (second run)

run-3635db96, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 09:36 JST, 122 active minutes. Started after the
01:49 deploy and ran on it throughout (not marked mixed).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 5/5 | all present | none |

## What worked

Every hidden and quality test passes and all 20 locked tests pass. The locked suite caught all 12 of 12 conclusive
deliberate changes (mutation 0.83 counting the inconclusive). All eight defects raised were closed.

## What did not

- Verdict "delivered with known defects": the README names no line that starts the product, so a stranger replaying it
  cannot start the page; the release gate recorded this and let the run through.
- The page tests find controls by something no person sees (hidden identifiers on a dozen lines), so they would not notice
  a page whose visible labels are wrong.
- Six lines of the interface contract were not checked at release (the page's message region among them).
- Open points of the brief (rounding of the tip to the next cent, the number format, whether entries survive a reopen)
  were settled by assumption.

## Added value

A page with the full set of defects closed and complete detection, handed over with a README a stranger cannot follow to
the first start: the hidden tests start it for themselves, so the score cannot show that.
