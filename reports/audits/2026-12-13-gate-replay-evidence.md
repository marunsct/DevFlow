# Release gate: what each blocking check is worth on stored runs (2026-12-13)

Source: `scripts/loop/loop.sh gate-replay` over the scored records (today's verdict rules replayed on the gaps each run recorded). "Lost" = the run lost a hidden or quality test. A check's sole blocks are the runs that demoting it would let through.

| Check | All records: sole blocks, of them lost | Since 12-01: sole blocks, of them lost | Base rate (all / since 12-01) | Decision |
|---|---|---|---|---|
| Interface contract not kept | 78, 16 (21%) | 11, 1 (9%) | 17% / 14% | demote to a note |
| Stranger replay, README start line fails | 14, 3 (21%) | 14, 3 (21%) | 17% / 14% | demote to a note (small sample; re-check after two batches) |
| Edge / crash-class probe still finds | 23, 15 (65%) | 8, 6 (75%) | 17% / 14% | keep blocking |

Effect on December records: blocked runs 55 -> about 30, false alarms (blocked, lost nothing) 40 -> about 19, at the price of 4 runs that lost something shipping as delivered with known defects. The combined figures are estimates from the separate replays; the bundle's test replays both demotions together.

Limits: gaps were recorded by older versions of these checks (several false alarms were repaired since, LF.2189-2201), so current precision may be a little better; "lost a test" is the only ground truth, so a real handover defect the hidden tests do not exercise counts as a false alarm.

To build (not before batch 1 ends): the two gaps become notes in the verdict's classification, the lines still shown to the reader; the replay-hold repair round (LF.2194) is unchanged until measured.
