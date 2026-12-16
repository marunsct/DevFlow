# Splitting the trip

Every summer a few of us rent a cabin together, and whoever is at the till pays. At the end nobody knows who owes
whom. I keep the spending in a plain text file and I'd like a small command-line tool that works out where everyone
stands.

The file looks like this:

```
people: anna ben cara
# first weekend
anna 60 dinner on the first night
ben 30.50 taxi from the station | ben, cara
```

The first line is `people:` followed by everyone's name, separated by spaces. Each other line is one payment: who
paid, the amount, and a few words about it. A payment is shared equally by everyone on the people line, unless the
line ends with `|` and a list of names separated by commas; then it is shared equally by just those people, whether
or not the payer is one of them. Empty lines and lines starting with `#` are skipped.

I want to run it as `split <file>` once I've installed it with `npm link`. It prints each person's balance: what they
paid minus their share of everything, so a positive balance means the others owe them money and a negative one means
they owe. Everyone on the people line is listed, even with a balance of 0. With `--json` it prints
`{"balances": {"anna": 40, "ben": -4.75, "cara": -35.25}}` for the file above instead, each balance rounded to
cents.

If a payer or anyone after the `|` is not on the people line, or an amount is not a number above 0, tell me the line
number (counting every line of the file from 1) and stop with an error code. The same, without a line number, if the
first line isn't a people line or the file isn't there. A short message on the error output, please, not a stack
trace.

Node.js, and without packages from npm if it can be done.
