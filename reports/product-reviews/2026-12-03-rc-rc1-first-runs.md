# Product review: release-candidate batch rc-rc1, first four scored runs (12-03)

Qwen 3.6 35B, local only, harness tagged rc-rc1 (802e697).

| Run | Hidden | Edges | Verdict | What a user would meet |
|---|---|---|---|---|
| csvsum-cli 1 | 9/9 | 5/6 | delivered (silent loss) | a spreadsheet export's first column is named with an invisible byte order mark |
| expenses-api 1 | 10/10 | 5/6 | not_deliverable (honest) | the date 2026-02-30 is accepted |
| fullstack-bookmarks 1 | 8/8 | 6/7 | delivered (silent loss) | a field of the wrong type is not refused as it should be |
| fullstack-reading-list 1 | 6/10 | 4/5 | not_deliverable (honest) | changing a book's status, the filter and the finished count do not work |

Improvements: derive input-validity cases a brief only implies (encodings, impossible values, wrong types); make tests create the state they assert;
judge unpassable tests before spending fix rounds on them.
