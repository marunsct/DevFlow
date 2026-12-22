# Change Brief: League API - removing a result, a team's matches and its recent form

## Overview
The league service in this repository is in use at the sports hall. Add a way to remove a result entered by mistake,
a list of one team's matches, and each team's recent form in the table. Everything the service does today keeps
working exactly as it does: the same routes, the same answers, the same data across a restart.

## Requirements
1. **Features**:
   - Remove a recorded match; the table no longer counts it
   - List only the matches one team played, at home or away
   - Show each team's form in the table: its last five results, oldest first
2. **Compatibility**: every existing request answers as it does today.

## Interface
- Every match carries an `"id"` (an integer, unique among matches), in the 201 answer of `POST /matches` and in each
  row of `GET /matches`.
- `DELETE /matches/{id}` removes that match and answers 204; an id no match has is answered 404 and changes nothing.
  A removed match is gone from `GET /matches` and from every count of `GET /table`, also after a restart.
- `GET /matches?team=<name>` answers 200 with only the matches that team played, at home or away, in the order they
  were recorded; the name is matched without regard to capitals ("red lions" finds "Red Lions"). `GET /matches` with
  no `team` answers all of them, as today.
- Each row of `GET /table` gains `"form"`: a string of the team's last five results, oldest first and most recent
  last, `W` for a win, `D` for a draw and `L` for a loss (`"WWDLW"`); a team with fewer than five matches has one
  letter for each (`""` before its first match). Every other key of the row, and the table's order, are as today.
- The change is made in this repository where the code is now: `start.sh` stays at its root. Every other route, answer
  and the `start.sh` contract (`PORT`, `DATA_DIR`) are as they are in the repository today. Data stored before the
  change keeps working.

## Technical Constraints
- JavaScript on Node, the existing code base; data stays under `DATA_DIR`

## Acceptance Criteria
- A match can be removed by its id, and the table stops counting it
- A team's matches can be listed on their own, whatever the capitals of its name
- Each table row shows the team's last five results in order
- Every existing behaviour of the service is unchanged
