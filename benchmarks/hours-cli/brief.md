# Freelance hours

I'm a freelance designer and I write down my working hours in a plain text file, one line for each stretch of work:
the date, the start and end time, the client, and then a few words about what I did. For example:

```
2026-11-03 09:15-11:45 acme logo drafts
2026-11-03 13:00-14:30 birchwood call about the menu
```

Empty lines and lines starting with # are notes to myself and should be skipped.

I'd like a small command-line tool that reads such a file and tells me how many hours I worked for each client, and
the total, so I can write my invoices. I want to run it as `hours <file>` once I've installed it with npm link. With
`--client acme` it should only count that client, and with `--month 2026-11` only that month; both at once should
work too. By default it prints a short report I can read; with `--json` it prints the same numbers as JSON for my
spreadsheet scripts.

If a line is wrong, like a time of 25:00, an end before the start or no client, don't guess: tell me the line number
and stop with an error, so I can fix the file. The same if the file isn't there. I never work past midnight.

Node.js, please, and if it can do without extra packages from npm, even better.
