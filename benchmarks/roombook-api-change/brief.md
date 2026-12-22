# Change Brief: Room bookings - room sizes and moving a booking

## Overview
The room booking service in this repository is in use at our coworking space. Let a room say how many people it holds
and refuse bookings for more, and let a member move a booking to another time without cancelling it. Everything the
service does today keeps working exactly as it does: the same routes, the same answers, the same data across a
restart.

## Requirements
1. **Features**:
   - A room may have a capacity; a booking may say how many people it is for and is refused when they do not fit
   - A booking's title and times can be changed, under the same rules as a new booking
2. **Compatibility**: every existing request answers as it does today.

## Interface
- A room is now `{"id": ..., "name": ..., "capacity": <whole number or null>}`. `POST /rooms` takes an optional
  `capacity`, a whole number of 1 or more; without it the room's capacity is `null` (no limit). A `capacity` that is
  not a whole number of 1 or more (`0`, `-3`, `2.5`, `"six"`) is refused with 400 and no room is saved. `GET /rooms`
  lists the rooms with their capacity. Rooms stored before the change have `"capacity": null`.
- `POST /bookings` takes an optional `people`, a whole number of 1 or more, and the booking answered and listed is
  now `{"id", "room", "title", "start", "end", "people"}`, with `people` `null` when it was not given. A booking for
  more people than its room's capacity, or a `people` that is not a whole number of 1 or more, is refused with 400
  and not saved. A room whose capacity is `null` takes any number. Bookings stored before the change have
  `"people": null`.
- `PATCH /bookings/{id}` with any of `title`, `start` and `end` changes those and answers 200 with the whole booking.
  The changed booking is held to the rules of a new one: it must end after it starts and on the same day (400), and
  it may not overlap another booking of the same room (409), though it may overlap the time it held itself. A refused
  change changes nothing. An unknown booking answers 404. After a move, the time the booking held can be booked
  again.
- The change is made in this repository where the code is now: `start.sh` stays at its root. Every other route,
  answer and the `start.sh` contract (`PORT`, `DATA_DIR`) are as they are in the repository today.

## Technical Constraints
- Python, the existing code base; data stays under `DATA_DIR` and nothing may be lost when it restarts

## Acceptance Criteria
- A room's capacity can be given, is `null` without one, and is refused when not a whole number of 1 or more
- A booking for more people than the room holds is refused and nothing is saved
- A booking can be moved, and a move onto another booking, or to times that are not allowed, changes nothing
- Every existing behaviour of the service is unchanged
