# Change Brief: Notes API - tags and search

## Overview
The Notes API in this repository is in use. Add tags to notes, a way to list
only the notes with one tag, and a search over titles and bodies. Everything
the service does today keeps working exactly as it does: the same routes, the
same answers, the same data across a restart.

## Requirements
1. **Features**:
   - A note may have tags; a new note has none unless some are given
   - Set or replace a note's tags
   - List only the notes that have one tag
   - Search notes for a piece of text in their title or body
2. **Compatibility**: every existing request answers as it does today.

## Interface
- A note is now `{"id": <integer>, "title": <string>, "body": <string>, "tags": [<string>, ...]}`.
- `POST /notes` with `{"title": ..., "body": ..., "tags": [...]}` (`tags` optional) answers 201 with the note; a note created without `tags` has `"tags": []`.
- `PUT /notes/{id}` with `{"title": ..., "body": ..., "tags": [...]}` replaces the title, the body and the tags; when `tags` is left out, the note keeps the tags it had.
- `tags` must be an array of non-empty strings; anything else is refused with 400 or 422, and nothing is stored or changed.
- Tags come back in the order they were given.
- `GET /notes?tag=<tag>` answers 200 with only the notes that have exactly that tag.
- `GET /notes?q=<text>` answers 200 with only the notes whose title or body contains the text, without regard to capital letters.
- `GET /notes` with neither answers every note, as today.
- The change is made in this repository where the code is now: `start.sh` stays at its root. Every other route, answer and the `start.sh` contract (`PORT`, `DATA_DIR`) are as they are in the repository today. Data stored before the change keeps working: notes stored without tags have `"tags": []`.

## Technical Constraints
- Python, the existing code base; data stays under `DATA_DIR`

## Acceptance Criteria
- Tags can be given, replaced and kept, and are refused when they are not a list of non-empty strings
- The tag filter and the search list only the notes they name
- Every existing behaviour of the service is unchanged
