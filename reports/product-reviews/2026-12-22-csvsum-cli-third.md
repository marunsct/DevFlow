# csvsum-cli, 2026-12-22 (third run)

run-f05fe5fa, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 15:01 JST, 86 active minutes (wall 86), not
mixed.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 5/6 | all present | yes (quality) |

## What worked

Every hidden test passes, and the locked suite caught every deliberate change (1.0).

## What did not

- A silent quality loss: `test_text_in_any_script_is_kept_as_written` failed. The tool refuses a file of non-Latin text
  with "not valid CSV" and exits 1. The design review left open a contradiction about `csv.Sniffer`, which is the likely
  source. This quality test failed in 2 of 31 csvsum runs, so it is a product slip, not a harness pattern.
- Verdict "delivered with cuts": the sprint was escalated on unit tests alone, and one unit test was set aside at
  release.
- The specification held `name` to a maximum length the brief never sets (settled by DR-9).

## Added value

A correct summary tool for Latin text, with one real gap: a file in another script is refused as not CSV.
