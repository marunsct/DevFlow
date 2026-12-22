"""Starts the product and finds its routes: the brief is a customer's, and names no route, field spelling or status code.

The product is started the way the harness starts every service it builds (its environment contract): `sh start.sh`
in the project directory with `PORT`, `HOST` and `DATA_DIR` set. It is ready when it answers HTTP at all.

What the brief leaves open is discovered, never assumed, each part the first time a test needs it, and the product's
own OpenAPI document (when it serves one) is read before the usual spellings are tried:
- the workshops: the first collection path (the OpenAPI document's, then `/workshops`, `/api/workshops`, `/events`,
  `/classes`, ...) that takes a new workshop under the first usual spelling of its name (`name`, `title`,
  `workshop_name`) and of its places (`places`, `capacity`, `spots`, `seats`, ...) and lists it with that number (at
  the top of its row or inside it);
- one workshop: the collection's path and the workshop's id, else its name;
- a sign-up: the first path that takes a person under the first usual spelling (`name`, `person`, `attendee`, ...):
  the OpenAPI document's paths under one workshop, then `{workshop}/signups`, `/attendees`, `/registrations`, `/join`,
  ..., then a collection of sign-ups beside the workshops naming the workshop (`workshop_id`, `event_id`, ...);
- who has a place and who is waiting: the first answer (the workshop itself, its sign-ups, `{workshop}/waitlist`,
  `{workshop}/roster`, ...) that shows a probe person with a place and one waiting, as two lists under any usual keys
  (`attendees`/`waitlist`, `confirmed`/`waiting`, ...), or one list whose rows say their status, or one answer for
  each;
- a cancellation: the first of the usual forms (`DELETE` the person's sign-up by name or id, `DELETE` with the name in
  the query or the body, `POST {workshop}/cancel`, `DELETE /signups/{id}` for a sign-up made under the workshop, ...)
  that takes a probe person off and leaves the others; a sign-up's id is the one its answer gives the person, never
  the workshop's;
- how many places are free: a number under a key saying free, left, remaining or available, in the list of workshops
  or else in the workshop's own answer.
An answer inside a common envelope (`{"ok": true, "data": ...}`) is read from its `data`. A refusal or a "does not
exist" is any 4xx answer; a success is any 2xx answer. When a part cannot be found, the test
fails with "rig could not find ...", naming everything tried, so a product the rig cannot read is never scored as wrong
in silence.
"""

from __future__ import annotations

import os
import re
import socket
import subprocess
import tempfile
import time
import uuid
from pathlib import Path
from urllib.parse import quote

import httpx
import pytest

PRODUCT = Path(os.environ["PRODUCT_DIR"])

COLLECTIONS = ("/workshops", "/api/workshops", "/api/v1/workshops", "/v1/workshops", "/workshop", "/api/workshop",
               "/events", "/api/events", "/classes", "/api/classes", "/sessions", "/api/sessions", "/courses",
               "/api/courses", "/activities", "/api/activities")
_COLLECTION_WORDS = ("workshop", "event", "class", "session", "course", "activit")
_SIGNUP_ID_WORDS = ("sign", "regist", "book", "enrol", "reserv", "attend", "particip", "entry", "place", "spot", "seat")
NAME_KEYS = ("name", "title", "workshop_name", "workshopName")
PLACES_KEYS = ("places", "capacity", "spots", "seats", "slots", "spaces", "size", "max_places", "maxPlaces",
               "total_places", "totalPlaces", "places_total", "number_of_places", "numberOfPlaces", "num_places",
               "max_participants", "maxParticipants", "max_attendees", "maxAttendees", "max_people", "limit", "max")
PERSON_KEYS = ("name", "person", "attendee", "participant", "who", "person_name", "personName", "attendee_name",
               "attendeeName", "participant_name", "participantName", "full_name", "fullName", "user", "username",
               "guest", "guest_name", "guestName", "student", "student_name", "studentName", "member", "member_name",
               "customer", "customer_name")
SIGNUP_PARTS = ("signups", "sign-ups", "sign_ups", "signup", "sign-up", "attendees", "participants", "registrations",
                "register", "bookings", "book", "join", "people", "members", "entries", "enrolments", "enrollments",
                "enrol", "enroll", "reservations", "reserve", "places", "spots", "seats", "list")
WAIT_PARTS = ("waitlist", "waiting-list", "waiting_list", "waitinglist", "waiting", "queue", "wait")
#: Answers about one workshop that may show who has a place and who waits, beside the sign-ups' own paths.
VIEW_PARTS = ("roster", "status", "overview", "details", "summary", "lists", "places-and-waitlist")
TOP_SIGNUPS = ("/signups", "/api/signups", "/sign-ups", "/api/sign-ups", "/registrations", "/api/registrations",
               "/bookings", "/api/bookings", "/attendees", "/api/attendees", "/enrolments", "/enrollments")
WORKSHOP_REF_KEYS = ("workshop_id", "workshopId", "workshop", "event_id", "eventId", "event", "class_id", "classId",
                     "session_id", "sessionId", "course_id", "courseId")
CANCEL_VERBS = ("cancel", "cancellations", "leave", "unregister", "withdraw", "unenrol", "unenroll", "remove", "unbook",
                "cancel-signup", "signups/cancel", "sign-ups/cancel")
_WAIT_WORDS = ("wait", "queue", "standby", "backup", "pending")
_FREE_WORDS = ("free", "left", "remain", "avail", "vacan", "open")
_STATUS_KEYS = ("status", "state", "list", "type", "kind", "where", "position_type", "signup_status")
_POSITION_KEYS = ("position", "waitlistposition", "waitingposition", "queueposition", "rank", "order", "place_in_line",
                  "placeinline", "number", "index")


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def rig_could_not_find(what: str):
    pytest.fail(f"rig could not find {what}")


class Service:
    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.port = _free_port()
        self.url = f"http://127.0.0.1:{self.port}"
        self.process = None

    def start(self) -> None:
        if not (PRODUCT / "start.sh").is_file():
            rig_could_not_find("start.sh in the product to start the service with")
        env = {**os.environ, "PORT": str(self.port), "HOST": "127.0.0.1", "DATA_DIR": str(self.data_dir)}
        # The product's output goes to a file, never a pipe nobody reads: a pipe that fills stops the service.
        self.output = tempfile.TemporaryFile()
        self.process = subprocess.Popen(["sh", "start.sh"], cwd=PRODUCT, env=env, stdout=self.output,
                                        stderr=subprocess.STDOUT, start_new_session=True)
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            try:
                httpx.get(f"{self.url}/", timeout=1)
                return
            except httpx.HTTPError:
                pass
            if self.process.poll() is not None:
                break
            time.sleep(0.3)
        self.output.seek(0)
        output = self.output.read().decode(errors="replace") if self.process.poll() is not None else ""
        self.stop()
        pytest.fail(f"The service did not start with start.sh: {output[-1500:]}")

    def stop(self) -> None:
        if self.process and self.process.poll() is None:
            os.killpg(self.process.pid, 15)
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(self.process.pid, 9)

    def restart(self) -> None:
        self.stop()
        self.start()


def ok(answer: httpx.Response) -> bool:
    return 200 <= answer.status_code < 300


def refused(answer: httpx.Response) -> bool:
    return 400 <= answer.status_code < 500


def no_route(answer: httpx.Response) -> bool:
    return answer.status_code in (404, 405, 501)


def norm(key) -> str:
    return re.sub(r"[^a-z0-9]", "", str(key).lower())


def number(value) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip())
        except ValueError:
            return None
    return None


#: The keys an envelope around a product's answer holds beside its `data`: `{"ok": true, "data": {...}}`.
_ENVELOPE_KEYS = {"ok", "success", "status", "error", "errors", "meta", "message", "messages"}


def unwrapped(data):
    """What an answer says, out of a common envelope: the `data` of `{"ok": true, "data": ...}` (or `success`, a
    `status` of `"ok"` or a 2xx code, a lone `data`, with `meta` or `message` beside it); any other answer as it is.
    An envelope saying it failed (`"ok": false`, an `error` with no `data`) is kept whole."""
    if not isinstance(data, dict) or "data" not in data or not set(data) - {"data"} <= _ENVELOPE_KEYS:
        return data
    said = [data[k] for k in ("ok", "success") if k in data]
    status = str(data.get("status", "ok")).lower()
    if any(v is not True for v in said) or not (status in ("ok", "success") or re.fullmatch(r"2\d\d", status)):
        return data
    return data["data"]


def body(answer: httpx.Response):
    try:
        return unwrapped(answer.json())
    except ValueError:
        return None


def records_of(data) -> list[dict]:
    """The rows of a listing: a JSON array, or the first array of objects inside a wrapper object."""
    if isinstance(data, list):
        return [r for r in data if isinstance(r, dict)]
    if isinstance(data, dict):
        for value in data.values():
            if isinstance(value, list) and value and all(isinstance(r, dict) for r in value):
                return value
        for value in data.values():
            if isinstance(value, list) and not value:
                return value
    return []


def id_of(record: dict):
    if not isinstance(record, dict):
        return None
    if isinstance(record.get("id"), (int, str)) and not isinstance(record.get("id"), bool):
        return record["id"]
    return next((v for k, v in record.items() if norm(k).endswith("id") and isinstance(v, (int, str))
                 and not isinstance(v, bool)), None)


def signup_id_from(data, person: str):
    """The id of the sign-up an answer shows for `person`: the `id`, else a key ending in id that does not name the
    workshop (one naming the sign-up first), of the object naming them (the answer itself or an object inside it); None
    when it has none."""
    holders = [data, *(v for v in data.values() if isinstance(v, dict))] if isinstance(data, dict) else []
    for row in holders:
        if person_of(row) != person:
            continue
        own = {k: v for k, v in row.items() if isinstance(v, (int, str)) and not isinstance(v, bool)}
        if "id" in own:
            return own["id"]
        ids = {norm(k): v for k, v in own.items() if norm(k).endswith("id")
               and not any(w in norm(k) for w in _COLLECTION_WORDS)}
        found = next((v for k, v in ids.items() if any(w in k for w in _SIGNUP_ID_WORDS)), next(iter(ids.values()), None))
        if found is not None:
            return found
    return None


def _holds_number(record, wanted: float, depth: int = 0) -> bool:
    """Whether a record shows a number, at its top or in an object inside it (`"places": {"total": 7, "free": 7}`)."""
    if not isinstance(record, dict) or depth > 2:
        return False
    return any(number(v) == wanted or _holds_number(v, wanted, depth + 1) for v in record.values())


def unique(word: str) -> str:
    return f"{word} {uuid.uuid4().hex[:8]}"


_PERSON_NORMS = tuple(norm(k) for k in PERSON_KEYS)


def person_of(row) -> str | None:
    if isinstance(row, str):
        return row
    if isinstance(row, dict):
        lowered = {norm(k): v for k, v in row.items()}
        for key in _PERSON_NORMS:
            if isinstance(lowered.get(key), str):
                return lowered[key]
        for value in row.values():  # {"person": {"name": ...}}
            if isinstance(value, dict):
                inner = person_of(value)
                if inner:
                    return inner
    return None


def _is_people(value) -> bool:
    return isinstance(value, list) and all(person_of(v) is not None for v in value)


def _waits(text: str) -> bool:
    return any(w in norm(text) for w in _WAIT_WORDS)


def _status_of(row: dict) -> bool | None:
    """True when a row says it is waiting, False when it says it has a place, None when it says nothing."""
    for key, value in row.items():
        k = norm(key)
        if isinstance(value, bool) and any(w in k for w in _WAIT_WORDS):
            return value
        if isinstance(value, bool) and any(w in k for w in ("confirm", "hasplace", "placed", "booked", "accepted")):
            return not value
        if k in (norm(s) for s in _STATUS_KEYS) and isinstance(value, str):
            return _waits(value)
    return None


def _position(row) -> float:
    if isinstance(row, dict):
        lowered = {norm(k): v for k, v in row.items()}
        for key in _POSITION_KEYS:
            if number(lowered.get(key)) is not None:
                return number(lowered[key])
    return 0.0


def _split(rows: list, waiting_by_name: bool) -> tuple[list[str], list[str]]:
    placed, waiting = [], []
    statuses = [_status_of(r) if isinstance(r, dict) else None for r in rows]
    if any(s is not None for s in statuses):
        for row, status in zip(rows, statuses):
            (waiting if status else placed).append(row)
    elif waiting_by_name:
        waiting = list(rows)
    else:
        placed = list(rows)
    waiting = sorted(waiting, key=_position) if any(_position(r) for r in waiting) else waiting
    return [person_of(r) for r in placed], [person_of(r) for r in waiting]


def view_from(data, hint: str = "", depth: int = 0) -> tuple[list[str], list[str]]:
    """(who has a place, who is waiting in order) from an answer of any usual shape; ([], []) when it holds no people.

    Two lists under keys (`attendees` and `waitlist`, `confirmed` and `waiting`, ...), one list whose rows say their
    status (`"status": "waitlisted"`, `"waiting": true`), or a list alone, read as waiting when its path or key says
    so. A list whose key says waiting is the waiting list whatever its rows say."""
    if depth > 4:
        return [], []
    if _is_people(data) and data:
        return _split(data, _waits(hint))
    placed, waiting = [], []
    if isinstance(data, dict):
        for key, value in data.items():
            if _is_people(value) and value:
                more_placed, more_waiting = _split(value, _waits(key) or _waits(hint) and not placed)
                if _waits(key):
                    more_waiting, more_placed = more_placed + more_waiting, []
                placed += more_placed
                waiting += more_waiting
        if not placed and not waiting:
            for key, value in data.items():
                if isinstance(value, (dict, list)) and not _is_people(value):
                    inner = view_from(value, key, depth + 1)
                    if inner[0] or inner[1]:
                        return inner
    return placed, waiting


def free_from(record) -> float | None:
    """How many places are free, from a workshop's record: a number under a key saying free, left, remaining or
    available (not one counting the waiting)."""
    if not isinstance(record, dict):
        return None
    for key, value in record.items():
        k = norm(key)
        if any(w in k for w in _FREE_WORDS) and not _waits(k) and number(value) is not None:
            return number(value)
    for value in record.values():
        if isinstance(value, dict):
            inner = free_from(value)
            if inner is not None:
                return inner
    return None


def _openapi(client: httpx.Client) -> dict:
    for path in ("/openapi.json", "/api/openapi.json", "/docs/openapi.json", "/swagger.json", "/api-docs",
                 "/v3/api-docs"):
        try:
            answer = client.get(path)
            paths = answer.json().get("paths") if ok(answer) else None
        except (ValueError, AttributeError, httpx.HTTPError):
            paths = None
        if isinstance(paths, dict):
            return {p: {m.lower() for m in ops} for p, ops in paths.items() if isinstance(ops, dict)}
    return {}


def _fill(template: str, *values) -> str:
    """An OpenAPI path with its `{...}` parts filled in order."""
    for value in values:
        template = re.sub(r"\{[^}]+\}", quote(str(value), safe=""), template, count=1)
    return template


class Signups:
    """The product's routes, each found the first time a test needs it."""

    def __init__(self, client: httpx.Client) -> None:
        self.client = client
        self._found: dict[str, object] = {}
        self._failed: dict[str, str] = {}
        self._signup_ids: dict[tuple, object] = {}
        self._declared: dict | None = None

    # Finding each part once.

    def _once(self, part: str, find):
        if part in self._failed:
            pytest.fail(self._failed[part])
        if part not in self._found:
            try:
                self._found[part] = find()
            except pytest.fail.Exception as failure:
                self._failed[part] = str(failure)
                raise
        return self._found[part]

    @property
    def declared(self) -> dict:
        if self._declared is None:
            self._declared = _openapi(self.client)
        return self._declared

    @property
    def collection(self) -> str:
        return self._once("collection", self._find_the_workshops)[0]

    @property
    def name_key(self) -> str:
        return self._once("collection", self._find_the_workshops)[1]

    @property
    def places_key(self) -> str:
        return self._once("collection", self._find_the_workshops)[2]

    def _listed(self, path: str) -> list[dict]:
        try:
            answer = self.client.get(path)
        except httpx.HTTPError:
            return []
        return records_of(body(answer)) if ok(answer) else []

    def _find_the_workshops(self) -> tuple[str, str, str]:
        declared = [p for p, methods in self.declared.items() if "{" not in p and "post" in methods
                    and any(w in p.lower() for w in _COLLECTION_WORDS)]
        tried = declared + [p for p in COLLECTIONS if p not in declared]
        for path in tried:
            for name_key in NAME_KEYS:
                for places_key in PLACES_KEYS:
                    name = unique("probe workshop")
                    try:
                        made = self.client.post(path, json={name_key: name, places_key: 7})
                    except httpx.HTTPError:
                        made = None
                    if made is None or no_route(made):
                        break
                    if not ok(made):
                        continue
                    row = next((r for r in self._listed(path) if r.get(name_key) == name), None)
                    if row is not None and _holds_number(row, 7):
                        return path, name_key, places_key
                else:
                    continue
                break
        rig_could_not_find(f"a collection of workshops: none of {tried} took a workshop with a name "
                           f"({'/'.join(NAME_KEYS)}) and its places ({'/'.join(PLACES_KEYS)}) and listed it")

    # Workshops.

    def add_workshop(self, name: str | None = None, places: int = 3) -> dict:
        name = name or unique("workshop")
        made = self.client.post(self.collection, json={self.name_key: name, self.places_key: places})
        assert ok(made), f"adding a workshop answered {made.status_code} {made.text[:300]}"
        data = body(made)
        if isinstance(data, dict) and data.get(self.name_key) == name:
            return data
        if isinstance(data, dict):
            inner = next((v for v in data.values() if isinstance(v, dict) and v.get(self.name_key) == name), None)
            if inner is not None:
                return inner
        listed = [r for r in self.workshops() if r.get(self.name_key) == name]
        assert listed, "the workshop added is not in the list of workshops"
        return listed[-1]

    def post_workshop(self, fields: dict) -> httpx.Response:
        """A workshop sent as given, with the brief's words `name` and `places` under the product's spellings."""
        spelled = {self.name_key if k == "name" else self.places_key if k == "places" else k: v
                   for k, v in fields.items()}
        return self.client.post(self.collection, json=spelled)

    def workshops(self) -> list[dict]:
        answer = self.client.get(self.collection)
        assert ok(answer), answer.text[:300]
        return records_of(body(answer))

    def key_of(self, workshop: dict):
        key = id_of(workshop)
        return key if key is not None else workshop.get(self.name_key)

    def path_of(self, workshop) -> str:
        key = workshop if not isinstance(workshop, dict) else self.key_of(workshop)
        return f"{self.collection}/{quote(str(key), safe='')}"

    def listed_workshop(self, workshop: dict) -> dict | None:
        wanted = self.key_of(workshop)
        return next((r for r in self.workshops() if self.key_of(r) == wanted), None)

    def missing_workshop(self) -> object:
        """A key no workshop has, of the type the product's keys are."""
        some = self.add_workshop()
        key = id_of(some)
        if isinstance(key, int):
            return 987654321
        return f"nosuchworkshop{uuid.uuid4().hex[:8]}"

    def free(self, workshop: dict) -> float:
        """How many places the workshop has free, as the product shows it in the list (else in its own answer)."""
        found = free_from(self.listed_workshop(workshop))
        if found is None:
            try:
                answer = self.client.get(self.path_of(workshop))
                found = free_from(body(answer)) if ok(answer) else None
            except httpx.HTTPError:
                found = None
        if found is None:
            rig_could_not_find("how many places are free: no number under a key saying free, left, remaining or "
                               "available in the list of workshops or in the workshop's own answer")
        return found

    # Sign-ups.

    def _signup_candidates(self, workshop: dict) -> list[tuple[str, dict]]:
        """(path, extra body) for each usual way to sign up for this workshop, the OpenAPI document's first."""
        here = self.path_of(workshop)
        found = []
        for path, methods in self.declared.items():
            if "post" in methods and path.startswith(self.collection + "/{") and path.count("/") > self.collection.count("/") + 1:
                filled = _fill(path, self.key_of(workshop))
                if "{" not in filled:
                    found.append((filled, {}))
        found += [(f"{here}/{part}", {}) for part in SIGNUP_PARTS]
        for path in TOP_SIGNUPS:
            found += [(path, {ref: self.key_of(workshop)}) for ref in WORKSHOP_REF_KEYS]
        return found

    def _find_the_sign_up(self) -> tuple[str, str, str | None]:
        """(the path under the workshop or the collection beside it, the person key, the key naming the workshop)."""
        workshop = self.add_workshop(places=4)
        tried = []
        for path, extra in self._signup_candidates(workshop):
            tried.append(path + (f" with {next(iter(extra))}" if extra else ""))
            for person_key in PERSON_KEYS:
                person = unique("Probe")
                try:
                    answer = self.client.post(path, json={**extra, person_key: person})
                except httpx.HTTPError:
                    answer = None
                if answer is None or no_route(answer):
                    break
                if ok(answer) and self._seen_anywhere(workshop, person):
                    template = path.replace(self.path_of(workshop), "{workshop}", 1)
                    return template, person_key, next(iter(extra), None)
        rig_could_not_find(f"a way to sign up: none of {tried} took a person under any of {PERSON_KEYS} "
                           "so that any answer about the workshop showed them")

    def _filled(self, template: str, workshop) -> str:
        """A path template with `{workshop}` (the workshop's path) and `{key}` (its id, else its name) filled in."""
        key = workshop if not isinstance(workshop, dict) else self.key_of(workshop)
        return template.replace("{workshop}", self.path_of(workshop)).replace("{key}", quote(str(key), safe=""))

    def _view_templates(self) -> list[str]:
        template, _, ref = self._once("signup", self._find_the_sign_up)
        found = ["{workshop}", f"{template}?{ref}={{key}}" if ref else template]
        for path, methods in self.declared.items():
            if "get" in methods and path.startswith(self.collection + "/{") and path.count("{") == 1:
                found.append(re.sub(r"\{[^}]+\}", "{key}", path))
        found += [f"{{workshop}}/{part}" for part in (*SIGNUP_PARTS, *WAIT_PARTS, *VIEW_PARTS)]
        return list(dict.fromkeys(found))

    def _views(self, paths: list[str]) -> list[tuple[str, list[str], list[str]]]:
        seen = []
        for path in paths:
            try:
                answer = self.client.get(path)
            except httpx.HTTPError:
                continue
            if ok(answer):
                placed, waiting = view_from(body(answer), path.rsplit("/", 1)[-1])
                seen.append((path, placed, waiting))
        return seen

    def _seen_anywhere(self, workshop: dict, person: str) -> bool:
        here = self.path_of(workshop)
        paths = [here] + [f"{here}/{part}" for part in (*SIGNUP_PARTS, *WAIT_PARTS, *VIEW_PARTS)]
        paths += [_fill(p, self.key_of(workshop)) for p, m in self.declared.items()
                  if "get" in m and p.startswith(self.collection + "/{")]
        for top in TOP_SIGNUPS:
            paths += [top] + [f"{top}?{ref}={quote(str(self.key_of(workshop)), safe='')}" for ref in WORKSHOP_REF_KEYS[:6]]
        return any(person in placed or person in waiting for _, placed, waiting in self._views(paths))

    def _find_the_view(self) -> tuple[str, ...]:
        """The answer (or the two answers) showing who has a place and who is waiting, as path templates."""
        workshop = self.add_workshop(places=1)
        first, second = unique("Probe"), unique("Probe")
        assert ok(self.sign_up(workshop, first)) and ok(self.sign_up(workshop, second))
        templates = self._view_templates()
        seen = dict((path, (placed, waiting)) for path, placed, waiting in
                    self._views([self._filled(t, workshop) for t in templates]))
        found = [(t, *seen[self._filled(t, workshop)]) for t in templates if self._filled(t, workshop) in seen]
        both = next((t for t, placed, waiting in found if first in placed and second in waiting), None)
        if both:
            return (both,)
        placed_at = next((t for t, placed, waiting in found if first in placed and second not in placed), None)
        waiting_at = next((t for t, placed, waiting in found if second in waiting), None)
        if placed_at and waiting_at:
            return placed_at, waiting_at
        rig_could_not_find(f"who has a place and who is waiting: none of {templates} showed the first of two people "
                           "signed up for one place as having it and the second as waiting")

    def sign_up(self, workshop, person: str) -> httpx.Response:
        template, person_key, ref = self._once("signup", self._find_the_sign_up)
        here = self.path_of(workshop)
        if ref:
            key = workshop if not isinstance(workshop, dict) else self.key_of(workshop)
            answer = self.client.post(template, json={ref: key, person_key: person})
        else:
            answer = self.client.post(template.replace("{workshop}", here), json={person_key: person})
        data = body(answer)
        if ok(answer) and signup_id_from(data, person) is not None:
            self._signup_ids[(here, person)] = signup_id_from(data, person)
        return answer

    def post_sign_up(self, workshop, fields: dict) -> httpx.Response:
        """A sign-up sent as given, with the brief's word `name` under the product's spelling."""
        template, person_key, ref = self._once("signup", self._find_the_sign_up)
        spelled = {person_key if k == "name" else k: v for k, v in fields.items()}
        if ref:
            key = workshop if not isinstance(workshop, dict) else self.key_of(workshop)
            return self.client.post(template, json={ref: key, **spelled})
        return self.client.post(template.replace("{workshop}", self.path_of(workshop)), json=spelled)

    def view(self, workshop, client: httpx.Client | None = None) -> tuple[list[str], list[str]]:
        """(who has a place, who is waiting in order) for one workshop."""
        templates = self._once("view", self._find_the_view)
        client = client or self.client
        placed, waiting = [], []
        for number_, template in enumerate(templates):
            answer = client.get(self._filled(template, workshop))
            assert ok(answer), f"{template} answered {answer.status_code} {answer.text[:300]}"
            got_placed, got_waiting = view_from(body(answer), template.rsplit("/", 1)[-1])
            if len(templates) == 1:
                return got_placed, got_waiting
            if number_ == 0:
                placed = got_placed
            else:
                waiting = got_waiting
        return placed, waiting

    def view_answers(self, workshop) -> list[httpx.Response]:
        templates = self._once("view", self._find_the_view)
        return [self.client.get(self._filled(t, workshop)) for t in templates]

    # Cancelling.

    def _cancel_forms(self, workshop) -> list[tuple[str, callable]]:
        template, person_key, ref = self._once("signup", self._find_the_sign_up)
        here = self.path_of(workshop)
        key = workshop if not isinstance(workshop, dict) else self.key_of(workshop)
        signups = template if ref else template.replace("{workshop}", here)
        client = self.client

        def sid(person):
            """The person's sign-up id; for one never signed up, an id of the same type no sign-up has."""
            if (here, person) in self._signup_ids:
                return self._signup_ids[(here, person)]
            known = next(iter(self._signup_ids.values()), None)
            return 987654321 if isinstance(known, int) else f"nosuchsignup{uuid.uuid4().hex[:8]}"

        forms = [
            ("DELETE the sign-up by name", lambda p: client.delete(f"{signups}/{quote(p, safe='')}",
                                                                   params={ref: key} if ref else None)),
            ("DELETE the sign-up by its id", lambda p: client.delete(f"{signups}/{sid(p)}")),
            ("DELETE with the name in the query", lambda p: client.delete(signups, params={person_key: p,
                                                                                        **({ref: key} if ref else {})})),
            ("DELETE with the name in the body", lambda p: client.request("DELETE", signups, json={
                person_key: p, **({ref: key} if ref else {})})),
        ]
        for path, methods in self.declared.items():
            if "delete" in methods and path.startswith(self.collection + "/{") and path.count("{") == 2:
                forms.append((f"DELETE {path}", lambda p, path=path: client.delete(_fill(path, key, p))))
                forms.append((f"DELETE {path} by id", lambda p, path=path: client.delete(_fill(path, key, sid(p)))))
        for verb in CANCEL_VERBS:
            forms.append((f"POST {{workshop}}/{verb}", lambda p, verb=verb: client.post(f"{here}/{verb}",
                                                                                      json={person_key: p})))
        if ref:
            forms.append(("POST {signups}/cancel", lambda p: client.post(f"{signups}/cancel",
                                                                         json={ref: key, person_key: p})))
        forms.append(("POST {signup}/cancel", lambda p: client.post(f"{signups}/{sid(p)}/cancel")))
        forms.append(("POST {signup by name}/cancel",
                      lambda p: client.post(f"{signups}/{quote(p, safe='')}/cancel")))
        if not ref:  # signed up under the workshop, cancelled at a collection of sign-ups of its own (shallow routes)
            for top in TOP_SIGNUPS:
                forms.append((f"DELETE {top}/{{id}}", lambda p, top=top: client.delete(f"{top}/{sid(p)}")))
                forms.append((f"POST {top}/{{id}}/cancel", lambda p, top=top: client.post(f"{top}/{sid(p)}/cancel")))
        for part in (*SIGNUP_PARTS, *WAIT_PARTS):
            if f"{here}/{part}" != signups:
                forms.append((f"DELETE {{workshop}}/{part}/{{name}}",
                              lambda p, part=part: client.delete(f"{here}/{part}/{quote(p, safe='')}")))
        return forms

    def _find_the_cancellation(self) -> str:
        """The first usual form that takes a probe person with a place off and leaves the two waiting; each form is
        tried on a workshop of its own, so a wrong one that takes everyone off spoils no later try."""
        tried = []
        count = len(self._cancel_forms(self.add_workshop(places=1)))
        for index in range(count):
            workshop = self.add_workshop(places=1)
            people = [unique("Probe") for _ in range(3)]
            for person in people:
                assert ok(self.sign_up(workshop, person))
            label, send = self._cancel_forms(workshop)[index]
            tried.append(label)
            try:
                answer = send(people[0])
            except httpx.HTTPError:
                continue
            if not ok(answer):
                continue
            placed, waiting = self.view(workshop)
            if people[0] not in placed + waiting and {people[1], people[2]} <= set(placed + waiting):
                return label
        rig_could_not_find(f"a way to cancel: none of {tried} took a person off and left the others")

    def cancel(self, workshop, person: str) -> httpx.Response:
        """Cancels a person's sign-up the way found; when that way does not take them off (a product may take a
        waiting person off by another route), the other usual ways are tried while they are still on."""
        label = self._once("cancel", self._find_the_cancellation)
        forms = dict(self._cancel_forms(workshop))
        first = forms[label](person)
        if ok(first):
            return first
        placed, waiting = self.view(workshop)
        if person not in placed + waiting:
            return first
        for other, send in forms.items():
            if other == label:
                continue
            try:
                answer = send(person)
            except httpx.HTTPError:
                continue
            if ok(answer):
                placed, waiting = self.view(workshop)
                if person not in placed + waiting:
                    return answer
        return first


@pytest.fixture(scope="session")
def service(tmp_path_factory):
    running = Service(tmp_path_factory.mktemp("signups-data"))
    running.start()
    yield running
    running.stop()


@pytest.fixture(scope="session")
def signups(service):
    client = httpx.Client(base_url=service.url, timeout=10, follow_redirects=True)
    yield Signups(client)
    client.close()
