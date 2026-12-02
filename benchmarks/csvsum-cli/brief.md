# CSV summary tool

Every week I get CSV exports from our web shop and from our supplier, and I want a small command-line tool that tells
me what is in one without opening a spreadsheet. I'd like to run it as `python -m csvsum <file>`.

It should tell me how many rows the file has, not counting the header line, and then, for every column, how many of
its cells are empty. For a column that holds numbers I want the smallest, the largest, the total and the average,
leaving the empty cells out. For any other column, how many different values it has and which value turns up most
often.

By default it prints a readable summary for me to look at. With `--json` it prints the same summary as JSON instead,
so I can feed it to other scripts.

Our supplier's files use semicolons instead of commas between the fields, and the tool should work that out by itself.
Some of our product names have commas in them, inside quotes, and those must not split the column. If the file doesn't
exist or can't be read as CSV, I want a short error message and a non-zero exit code so my scripts notice, not a Python
traceback.

Python 3. The standard library only would be nice, so I can copy it to other machines.
