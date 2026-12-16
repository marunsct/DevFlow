# Neighbourhood polls

Our residents' association decides small things by vote: the date of the summer party, the colour of the new
benches. I'd like a small backend service that our website can talk to over HTTP with JSON. It only runs on our own
network, so no logins.

I start it with `sh start.sh`; it should listen on 127.0.0.1 at the port in the `PORT` environment variable and keep
its data in the folder named by `DATA_DIR`. Nothing may be lost when it restarts.

A poll has a question and its options. `POST /polls` with `{"question": "...", "options": ["...", "..."]}` creates
one and answers 201 with the poll: `{"id": ..., "question": ..., "options": [...], "open": true}`. A poll needs a
question and at least two options, no two of them the same; otherwise answer 400 and save nothing. `GET /polls` lists
every poll, and `GET /polls/{id}` gives one, or 404 when there is no such poll.

To vote, `POST /polls/{id}/votes` with `{"voter": "Anna", "option": "Saturday"}`, answered with 201. Each person
votes once in a poll, and "Anna" and "anna" are the same person: a second vote is refused with 409. A person may vote
in as many different polls as they like. An option the poll doesn't have, or a vote without a voter's name (a name of
only spaces is no name), is refused with 400. `POST /polls/{id}/close` closes a poll and answers 200 with the poll, now
`"open": false`; after that every vote on it is refused with 409.

`GET /polls/{id}/results` answers `{"total": <number of votes>, "results": [{"option": ..., "votes": ...,
"percent": ...}, ...]}`, the options in the order the poll lists them, and `percent` each option's share of all votes
rounded to one decimal place (0 for every option while nobody has voted). It works for open and closed polls.

Python, please.
