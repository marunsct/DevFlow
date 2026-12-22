# Change Brief: Access log - methods, bytes per path and a status filter

## Overview
The `accesslog` command in this repository is in use on our bookshop's web server. Count the request methods, show
how many bytes each top path served, and let us look at the requests of one status code only. Everything the command
does today keeps working exactly as it does: the same line format, the same counts, the same refusals.

## Requirements
1. **Features**:
   - The JSON summary counts the requests of each method (GET, POST, ...)
   - Each top path also gives the bytes served for it
   - `--status` and a code summarises only the requests answered with that code
2. **Compatibility**: every log that works today gives the same summary; every refusal stays.

## Interface
- `python -m accesslog <file> --json` prints the summary as today with one more key, `methods`: the number of
  requests of each method, the method written as in the log line (`{"GET": 6, "POST": 2}`; `{}` when there are no
  requests).
- Each entry of `top_paths` gains `bytes`: the total of the last field of that path's lines (a `-` is 0), so an entry
  is `{"path": "/books", "count": 3, "bytes": 5120}`. The ranking and `--top` are as today.
- `--status <code>`, with a three-digit status code, summarises only the requests answered with that code:
  `requests`, `bytes`, `statuses`, `methods` and `top_paths` count only those lines. Well-formed lines with another
  code are left out and are not counted in `skipped`; lines not in the format are still counted in `skipped` as
  today. It works with `--json`, `--top` and the readable summary alike. A code that is not three digits (`4o4`,
  `40`, `4040`) is refused like a bad `--top`: a short message on the error output, a non-zero exit code, no
  Python traceback.
- The readable summary may show the methods and the bytes of each path too; it still shows the number of requests and
  each top path with its count.
- The change is made in this repository where the code is now: it still runs as `python -m accesslog <file>`. Every
  other option, output and error is as it is in the repository today.

## Technical Constraints
- Python 3, the existing code base, the standard library only

## Acceptance Criteria
- The JSON summary counts each method
- Each top path gives its bytes, a `-` counted as 0
- `--status` summarises only the requests with that code and refuses a code that is not three digits
- Every existing behaviour of the command is unchanged
