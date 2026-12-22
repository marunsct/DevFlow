"""Whether a shop is open, and when it next opens or closes, from its week written the way it hangs on the door.

    is_open("Mon-Fri 09:00-17:30; Sat 10:00-14:00", datetime(2027, 3, 10, 12, 0))          -> True
    next_opening(week, when, holidays=[date(2027, 3, 11)])                                -> datetime or None
    next_closing(week, when, holidays=...)                                                -> datetime or None

All times are the shop's own local time. Hours that make no sense raise a ValueError.
"""

from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta

__all__ = ["parse", "is_open", "next_opening", "next_closing"]

_DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
_LONG = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
_PART = re.compile(r"^([a-z]+)(?:\s*-\s*([a-z]+))?\s+(.+)$")
_STRETCH = re.compile(r"^(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})$")
_END_OF_DAY = 24 * 60


def _day(name: str) -> int:
    if name in _DAYS:
        return _DAYS.index(name)
    if name in _LONG:
        return _LONG.index(name)
    raise ValueError(f"no such day: {name!r}")


def _minute(hours: str, minutes: str, closing: bool) -> int:
    h, m = int(hours), int(minutes)
    if m > 59 or h > 24 or (h == 24 and (m or not closing)):
        raise ValueError(f"no such time: {hours}:{minutes}")
    return h * 60 + m


def parse(text: str) -> tuple[tuple[tuple[int, int], ...], ...]:
    """The week as seven days (Monday first), each a sorted tuple of (opening minute, closing minute) stretches."""
    if not isinstance(text, str):
        raise ValueError("the week must be text")
    week: list[list[tuple[int, int]]] = [[] for _ in _DAYS]
    for part in (p.strip().lower() for p in text.split(";")):
        if not part:
            continue
        found = _PART.match(part)
        if not found:
            raise ValueError(f"cannot read {part!r}")
        first = _day(found.group(1))
        last = _day(found.group(2)) if found.group(2) else first
        days = [(first + i) % 7 for i in range((last - first) % 7 + 1)]
        hours = found.group(3).strip()
        stretches: list[tuple[int, int]] = []
        if hours != "closed":
            for piece in (p.strip() for p in hours.split(",")):
                times = _STRETCH.match(piece)
                if not times:
                    raise ValueError(f"cannot read the hours {piece!r}")
                opens = _minute(times.group(1), times.group(2), closing=False)
                closes = _minute(times.group(3), times.group(4), closing=True)
                if closes <= opens:
                    raise ValueError(f"{piece!r} closes before it opens (hours never run past midnight)")
                stretches.append((opens, closes))
            stretches.sort()
            for (_, end), (start, _) in zip(stretches, stretches[1:]):
                if start < end:
                    raise ValueError(f"the hours {hours!r} overlap")
        for day in days:
            week[day] = list(stretches)
    return tuple(tuple(day) for day in week)


def _holidays(holidays) -> set[date]:
    out = set()
    for day in holidays or ():
        if isinstance(day, datetime):
            out.add(day.date())
        elif isinstance(day, date):
            out.add(day)
        else:
            out.add(date.fromisoformat(str(day).strip()))
    return out


def _week(week):
    return parse(week) if isinstance(week, str) else week


def _stretches_on(week, day: date, closed: set[date]):
    return () if day in closed else week[day.weekday()]


def _at(day: date, minute: int) -> datetime:
    return datetime.combine(day, time()) + timedelta(minutes=minute)


def _current(week, when: datetime, closed: set[date]):
    clock = when.hour * 60 + when.minute + (when.second + when.microsecond / 1e6) / 60
    for opens, closes in _stretches_on(week, when.date(), closed):
        if opens <= clock < closes:
            return opens, closes
    return None


def is_open(week, when: datetime, holidays=()) -> bool:
    """Whether the shop is open at `when`: from its opening minute until just before its closing minute."""
    return _current(_week(week), when, _holidays(holidays)) is not None


def _next_start(week, when: datetime, closed: set[date]):
    if not any(week):
        return None
    for offset in range(7 * 2 + len(closed) + 1):
        day = when.date() + timedelta(days=offset)
        for opens, closes in _stretches_on(week, day, closed):
            start = _at(day, opens)
            if start > when:
                return start, _at(day, closes)
    return None


def next_opening(week, when: datetime, holidays=()):
    """When the shop next opens after `when`; None when it never opens."""
    found = _next_start(_week(week), when, _holidays(holidays))
    return found[0] if found else None


def next_closing(week, when: datetime, holidays=()):
    """When the shop next closes: the end of the stretch it is open in, else of the next one; None when never open."""
    week, closed = _week(week), _holidays(holidays)
    current = _current(week, when, closed)
    if current:
        return _at(when.date(), current[1])
    found = _next_start(week, when, closed)
    return found[1] if found else None
