# Duplicate files

Our family photo folder on the home computer has grown for fifteen years, and I'm sure half of it is copies: the same
picture saved from the camera, then from a phone backup, then again from an email. I'd like a small command-line tool
that looks through a folder, including all the folders inside it, and tells me which files are exact copies of each
other, whatever they are called, so I can tidy up by hand. It must never delete or change anything itself.

I want to type `dupes <folder>` once it's installed. It should print each group of identical files together, the group
that wastes the most space first, and at the end how much space I would get back by keeping just one file of every
group. Two files are only copies when their contents are exactly the same; the same name or the same size is not
enough. Empty files don't count.

With `--min-size` and a number of bytes it should skip files smaller than that, and with `--json` it should print the
same result as JSON so my son can use it in his scripts.

If the folder isn't there, give me a short error and stop with an error code, not a wall of technical text. Some of our
folders hold very big videos, so please don't read whole files into memory at once.

Python 3, please.
