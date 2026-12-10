# Kitchen stock

We keep buying food we already have and running out of things we thought we had. I'd like a small backend service
that keeps track of the food at home, so a little page on the kitchen tablet, and later our own scripts, can talk to
it over HTTP with JSON. It only runs on our home network, so no logins.

Each item has a name, a quantity (a whole number; 0 means we have run out but want to remember it), a location, which
is the fridge, the freezer or the pantry and nothing else, and, optionally, a best-before date. If we add something
that is already in the same place under the same name, add to its quantity instead of making a second one. The same
name in two places is two items.

We need to add items, change the quantity when we use some, delete an item, see everything, see only what is in one
place, and see a shopping list of everything we have run out of. We'd also like a summary that says, for each of the
three places, how many different things are kept there and how many of those we have run out of.

Refuse anything that makes no sense, like no name, a negative quantity or a place we don't have, and save nothing then.
If we change or delete an item that doesn't exist, say so. Everything must still be there after a restart.

Python, please.
