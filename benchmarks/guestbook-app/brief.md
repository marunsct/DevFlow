# Cottage guestbook

We rent out a holiday cottage, and the paper guestbook on the kitchen table is full. I'd like a small web guestbook
instead: a page where guests leave their name and a few words, and a small server behind it that keeps every entry, so
the next guests see what the last ones wrote on their own phones.

I start it with `sh start.sh`; it should listen on the port in the `PORT` environment variable and keep the entries in
the folder named by `DATA_DIR`, so nothing is lost when it restarts. The page is at `/`.

The page has a field labelled "Name", a field labelled "Message" and a button "Sign the guestbook". Signing adds the
entry to the list on the page at once. Every entry shows the guest's name and their message, the newest entry at the
top. A message is shown exactly as it was typed: if someone types something like `<b>hello</b>`, the page shows
those characters and never treats them as part of the page.

Our booking site will read and add entries too, as JSON. `GET /api/entries` answers with an array of entries, newest
first, each `{"name": ..., "message": ..., "created_at": ...}`, where `created_at` is when it was signed. `POST
/api/entries` with `{"name": ..., "message": ...}` adds one and answers 201.

An entry needs a name and a message: one that is empty or only spaces is refused, and a message may be at most 280
characters (exactly 280 is fine). The server answers 400 to anything it refuses and saves nothing; the page adds no
entry then either.

No accounts, it's for our guests only. JavaScript on Node for the server, please.
