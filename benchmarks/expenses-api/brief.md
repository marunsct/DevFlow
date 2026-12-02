# Household expenses

My partner and I want to keep track of what we spend, and I'd like a small backend service for it that our own
scripts, and later a phone app, can talk to over HTTP with JSON. No logins: it only runs on our home network.

Each expense has an amount, a category (whatever we type, like groceries or rent), the date it was spent and,
optionally, a short note. If we leave the date out, assume today. Amounts are in euros with cents. An amount of zero or
less makes no sense, so refuse it, and the same for an expense without a category or with an amount that isn't a
number. When something is refused, nothing should be saved.

We need to add expenses, see all of them, fix one we typed wrong (usually just the amount) and delete one. The part we
care about most is the totals per category, so we can see at a glance where the money goes. Those totals must always
match the expenses as they are now, after any fix or delete.

If we try to change or delete an expense that doesn't exist, tell us so instead of pretending it worked. Everything has
to still be there after the service is restarted.

Python, please; we'll run it on a small Linux box at home.
