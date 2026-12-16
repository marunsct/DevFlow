# Recipe scaling

I cook for a small catering business, and my recipes are plain text files written for a certain number of people.
Every time a booking is for a different number I scale them by hand on paper and get it wrong. I'd like a small
command-line tool that does it for me.

A recipe file looks like this:

```
serves 4
200 g flour
1/2 cup milk
1.5 tsp salt
3 eggs
a pinch of nutmeg
```

The first line is always `serves` and a whole number of people. Every other line is an ingredient. It may start with a
quantity - a whole number, a decimal number like `1.5` or a fraction like `1/2` - followed by the rest of the line.

I want to run it as `python -m recipescale <file> --serves 6`. It prints `serves 6` on the first line, then every
ingredient line in the same order with its quantity multiplied by the new number of people divided by the old one.
Lines that don't start with a quantity are printed unchanged. Only the quantity at the start of a line changes;
everything after it stays exactly as written, spaces and any other numbers included. A new quantity is always printed
as a plain number, rounded to two decimal places, without trailing zeros: `300`, `4.5`, `2.25`, `0.67` (so `1/2`
doubled is `1`).

With `--json` it prints the result as JSON instead: `{"serves": 6, "lines": ["300 g flour", ...]}`, where `lines`
holds the scaled ingredient lines, without the `serves` line.

If the file isn't there, if its first line isn't `serves` with a whole number of 1 or more, or if `--serves` isn't a
whole number of 1 or more, print a short message to the error output and stop with a non-zero exit code, not a Python
traceback.

Python 3 with the standard library only, please.
