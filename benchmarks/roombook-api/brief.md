# Meeting room bookings

Our coworking space has a few meeting rooms, and members keep double-booking them on the shared calendar. I'd like a
small backend service that our members' page and the screen by each door can talk to over HTTP with JSON. It only runs
on our own network, so no logins.

I start it with `sh start.sh`; it should listen on 127.0.0.1 at the port in the `PORT` environment variable and keep
its data in the folder named by `DATA_DIR`. Nothing may be lost when it restarts.

`POST /rooms` with `{"name": "Garden room"}` adds a room and answers 201 with `{"id": ..., "name": ...}`; `GET /rooms`
lists them.

`POST /bookings` with `{"room": <the room's id>, "title": "Team sync", "start": "2026-12-01T09:00", "end":
"2026-12-01T10:00"}` books a room and answers 201 with the booking: `{"id", "room", "title", "start", "end"}`, the
times written back as given. Times are always written like that, in our own local time, with no time zones. A booking
must end after it starts and on the same day it starts; one crossing midnight is refused like one ending before it
starts, with 400. A room that doesn't exist answers 404. A booking that overlaps another booking of the same room in
any way, even one lying wholly inside it or around it, is refused with 409. A booking may start exactly when the
previous one ends, and bookings of different rooms never clash. Anything refused is not saved.

`GET /rooms/{id}/bookings?date=2026-12-01` lists that room's bookings on that day only, earliest first; without
`date` it lists all of the room's bookings, earliest first. `DELETE /bookings/{id}` cancels a booking and answers 204,
or 404 when there is no such booking; the time it held can then be booked again.

Python, please.
