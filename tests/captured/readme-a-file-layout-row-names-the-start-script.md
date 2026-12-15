# Notes API

A single-process HTTP service that stores short notes for other programs to use.
Notes live in one SQLite file under `DATA_DIR` and survive a restart of the service.
There is no authentication of any kind, no HTML page, and no event contract: the
product publishes no events, no webhooks and no queue messages.

Language: Python (>=3.9). Runtime dependencies: `flask` and `gunicorn` only.

## Layout

```
notes-api/
  notes_api/
    __init__.py     package marker
    app.py          create_app, the `notes` blueprint (six routes), JSON error handlers
    store.py        NoteStore (SQLite file) and InMemoryNoteStore (test substitute)
    wsgi.py         what gunicorn serves: notes_api.wsgi:app
    __main__.py     direct runs: python -m notes_api
  start.sh          the single-step start
  tests/            unit tests (Flask test client)
  acceptance/       acceptance tests (httpx against the running service)
  requirements.txt  flask>=3.1, gunicorn>=23
  requirements-dev.txt  pytest>=8, httpx>=0.27, pytest-timeout>=2
```

`notes_api/app.py` owns HTTP concerns only — status codes, JSON encoding, path
parsing, and whether a request is refused. It never opens a sqlite3 connection and
never builds SQL. `notes_api/store.py` is the storage boundary and returns plain
dicts, so nothing above it knows which store it holds.

## Install

Every command below names the directory it runs from. The project directory is
`notes-api/`; the workspace root is the directory that contains it.

From the workspace root, create the virtual environment the product's commands
expect at `notes-api/.venv` (this step comes first — `start.sh` and both test
commands run `.venv/bin/python`):

```sh
cd notes-api
python3 -m venv .venv
```

Then install the runtime and test dependencies, still from inside `notes-api/`:

```sh
cd notes-api
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip install -r requirements-dev.txt
```

`requirements.txt` carries `flask>=3.1` and `gunicorn>=23`;
`requirements-dev.txt` carries `pytest>=8`, `httpx>=0.27` and `pytest-timeout>=2`.
Nothing is added to either manifest.

## The six routes

Every note leaves the service as exactly three keys and no others:

```json
{"id": 1, "title": "shopping", "body": "milk, bread"}
```

`id` is a positive integer assigned by the store and never reused after a delete.
`title` is required. `body` is a string, `""` when the request omits it or sends
`null`.

### POST /notes

Request body is a JSON object: `title` (string, required) and `body` (string,
optional, default `""`). Any other key is ignored and never stored.

- `201` with the created note and Content-Type `application/json`.
- `400` `{"error": "title is required"}` when `title` is absent, `null`, not a JSON
  string, the empty string `""`, or empty once trimmed (only whitespace). Nothing
  is stored: no row is inserted and no id is returned.
- `400` `{"error": "invalid JSON body"}` when the body is missing, is not valid
  JSON, carries a Content-Type that is not `application/json`, or parses to a
  scalar or array rather than an object.

The title is stored exactly as received — no trim, no case folding, no accent
folding, no length limit. The trim is applied only to the emptiness check, so a
title with surrounding spaces around other characters is stored verbatim.

```sh
curl -i -X POST http://127.0.0.1:8000/notes \
  -H 'Content-Type: application/json' \
  -d '{"title": "shopping", "body": "milk, bread"}'
```

### GET /notes

No request body. `200` with a plain JSON array of every note ordered by ascending
id, no wrapper object and no count field. An empty store answers `200` with `[]`.

```json
[{"id": 1, "title": "shopping", "body": "milk"}, {"id": 2, "title": "call mom", "body": ""}]
```

### GET /notes/{id}

- `200` with one note object.
- `404` `{"error": "note not found"}` when no row matches, including when the path
  segment is not a positive integer (`/notes/abc`, `/notes/0`, `/notes/-1`,
  `/notes/1.5`).

### PUT /notes/{id}

Request body is a JSON object with the same shape and the same rules as
`POST /notes`. Both fields are overwritten, so an omitted `body` sets the note's
body to `""` rather than preserving the old value.

- `200` with the replaced note carrying the same id.
- `400` `{"error": "title is required"}` or `{"error": "invalid JSON body"}` for a
  bad body; the check runs before any UPDATE, so the existing note keeps its old
  title and old body exactly.
- `404` `{"error": "note not found"}` when no row matches or the id is not a
  positive integer.

The replacement is one transaction, so a failure anywhere in it leaves the
previous note intact.

### DELETE /notes/{id}

- `204` with an empty body — zero bytes, no JSON, no payload — when the row
  existed. The delete is a hard delete; no soft-delete flag exists.
- `404` `{"error": "note not found"}` when the row did not exist or the id is not
  a positive integer. A second DELETE of the same id answers `404` again.

### GET /health

`200` with `{"status": "ok"}` and Content-Type `application/json`, whether or not
any note exists and whether or not `DATA_DIR` existed before start.

### Errors are always JSON

Every non-2xx answer is a JSON object with exactly one key, `error`, a string. No
route ever returns an HTML error page.

| Status | Body | When |
| --- | --- | --- |
| 400 | `{"error": "title is required"}` | title absent, null, not a string, `""`, or whitespace-only |
| 400 | `{"error": "invalid JSON body"}` | body missing, not valid JSON, not `application/json`, or not an object |
| 404 | `{"error": "note not found"}` | no row matches, or the id is not a positive integer |
| 404 | `{"error": "not found"}` | any path no route matches, e.g. `/nope`, `GET /notes/1/extra` |
| 405 | `{"error": "method not allowed"}` | path matches a route but the method is not accepted, e.g. `DELETE /notes`, `POST /health` |
| 500 | `{"error": "internal server error"}` | unhandled exception, with no traceback and no request payload |

## Settings

`DATA_DIR` — directory path, required on the path that builds the store from it
(`notes_api/wsgi.py`, and `create_app` when no store is injected). Unset, empty or
whitespace-only stops the process with a stderr message naming `DATA_DIR` and a
non-zero exit. It is created if it does not exist. The database file is
`<DATA_DIR>/notes.db`. When a store is injected into `create_app`, `data_dir` is
optional and no `DATA_DIR` check runs, so `create_app(store=InMemoryNoteStore())`
is usable in a test that never sets the variable.

`PORT` — integer, the port the service answers on, with no default the product
invents. On the gunicorn path started by `start.sh` the product reads it with
`os.environ.get("PORT")` for its startup log only and never exits over it being
unset; the bind port comes from the harness's `${PORT:-8000}`. On the direct-run
path `python -m notes_api` it is required: unset, empty or not an integer stops the
process with a stderr message naming `PORT` and a non-zero exit. `create_app` and
`notes_api/wsgi.py` never exit over an unset `PORT`.

`HOST` — read only by `start.sh` (`${HOST:-127.0.0.1}`). The product never reads it
and never binds an address other than `127.0.0.1`.

## Stored file

`<DATA_DIR>/notes.db`, a SQLite database created idempotently at first start and
never deleted or rewritten at start. Table `notes`:

```sql
CREATE TABLE IF NOT EXISTS notes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL,
  body TEXT NOT NULL
)
```

No other column, so nothing else can leak into a response. Ids come from SQLite's
rowid read back as `cursor.lastrowid` on the same connection and transaction that
inserted the row — never `MAX(id) + 1` — so an id handed out once is never handed
out again after that note is deleted. WAL mode leaves `-wal` and `-shm` side files
beside the database inside `DATA_DIR`; those are part of the store, not separate
data.

The file is stamped `PRAGMA user_version = 1` on first creation (`SCHEMA_VERSION = 1`)
and the version is read on every open. A file stamped with a different version is
reported at startup and the process exits non-zero rather than querying columns the
code does not assume; the version check never rewrites stored notes.

## Starting the service

`start.sh` is the single step and works from either directory: it changes to its own
directory first, so the same command runs from inside `notes-api/` or from the
workspace root that contains it.

From inside `notes-api/`:

```sh
cd notes-api
DATA_DIR=/tmp/notes-data PORT=8080 sh start.sh
```

From the workspace root, naming the script's path:

```sh
DATA_DIR=/tmp/notes-data PORT=8080 sh notes-api/start.sh
```

Both forms are equivalent. The script runs gunicorn on `notes_api.wsgi:app` bound to
`${HOST:-127.0.0.1}:${PORT:-8000}`, so the service listens on `127.0.0.1` at the
port in `PORT` (or `8000` when `PORT` is unset) and keeps its data under the
directory in `DATA_DIR` (or `data/`). It creates `DATA_DIR` if it is missing. A
relative `DATA_DIR` is resolved inside `notes-api/`, because the script changes to
its own directory before it uses the value; an absolute path such as
`/tmp/notes-data` is the same from either directory. The app never binds an address
other than `127.0.0.1`.

`start.sh` runs `.venv/bin/python`, so the virtual environment from the Install
section must exist before this command, or the start fails before the service
answers.

For a direct run without gunicorn, `python -m notes_api` requires both settings and
binds `127.0.0.1` at `PORT` with debug off. It runs from inside `notes-api/`:

```sh
cd notes-api
DATA_DIR=/tmp/notes-data PORT=8080 .venv/bin/python -m notes_api
```

## Tests

Both commands run from inside `notes-api/`, with `.venv/bin/python` from the
Install section.

Unit tests drive the app through Flask's test client against a `tmp_path`
`DATA_DIR`, or against `InMemoryNoteStore`:

```sh
cd notes-api
.venv/bin/python -m pytest tests -q --junitxml=test-results/unit.xml
```

Acceptance tests drive the real service started by `start.sh` over HTTP with httpx,
using the `base_url` fixture from `acceptance/conftest.py`; each test file gets its
own service with an empty `DATA_DIR`:

```sh
cd notes-api
.venv/bin/python -m pytest acceptance -q --confcutdir=acceptance --junitxml=test-results/acceptance.xml
```

`pytest.ini` puts the project directory on the import path, so the service is
imported as `notes_api.app` from inside `notes-api/` — `notes_api.notes_api.app`
resolves to nothing.
