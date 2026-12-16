# Splitting the bill

When a few of us go out for dinner, someone always ends up doing sums on a napkin to work out the tip and what each
of us owes. I'd like a single web page for it, nothing to install, that works on my phone at the table, so it must fit
a narrow screen (375 pixels wide) without scrolling sideways. It needs no server and no internet once it's open.

The page has three number fields, labelled "Bill", "Tip %" and "People". "Tip %" starts at 15 and "People" starts at
1, so usually I only type the bill. Below them it shows three results, labelled "Tip", "Total" and "Each person". Please
put each result's number in an element with the id `tip`, `total` and `each`, so my nephew can test it. Each number is
shown with two decimals, like 15.00. The results change while I type; there is no button to press.

The tip is the bill times the tip percentage, the total is the bill plus the tip, and each person pays the total
divided by the number of people. Each person's share is rounded up to the next cent, so nobody is short: a total of
115.00 for 3 people is 38.34 each. A bill with cents, like 12.5, is fine, and a tip of 0 is fine too.

If the bill is empty or below zero, the tip is below zero, or "People" is not a whole number of at least 1, the three
results are left empty and a short message says what is wrong, in an element with the id `message`.
