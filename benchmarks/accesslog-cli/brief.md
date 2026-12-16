# Access log summary

I look after the web server of our small online bookshop, and once a week I want to know what happened on it without
scrolling through the log. The server writes one line per request in the usual "common log format", like this:

```
203.0.113.7 - - [14/Dec/2026:09:15:02 +0000] "GET /books/dune?ref=mail HTTP/1.1" 200 5120
```

I'd like a small command-line tool that I run as `python -m accesslog <file>`. By default it prints a short summary
I can read: how many requests there were, how many of each status code, and the most requested paths with how often
each was asked for. With `--json` it prints the same summary as JSON for my scripts, in this shape:
`{"requests": 8, "skipped": 1, "bytes": 12345, "statuses": {"200": 6, "404": 2}, "top_paths": [{"path": "/books",
"count": 3}, ...]}`. The status codes are the keys as text.

A path is counted without its query string, so `/books/dune?ref=mail` counts as `/books/dune`. The top paths come
most requested first; paths asked for equally often go in alphabetical order. `--top` and a number says how many top
paths to show; without it, show five. `bytes` is the total of the last field of every line, where a `-` means 0.

Our log has the odd broken line in it. A line that is not in the format above is not counted as a request, only in
`skipped`. Empty lines are simply ignored and are not counted as skipped.

If the file isn't there, or `--top` is not a whole number of 1 or more, print a short message to the error output
and stop with a non-zero exit code, not a Python traceback.

Python 3 with the standard library only, please.
