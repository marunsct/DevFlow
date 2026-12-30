"""Imports the library the brief names (`openhours`) and finds how it is asked each of the brief's three questions.

The brief names the package and the questions (is the shop open at a moment, when does it next open, when does it next
close), and leaves the names and the shape of the interface open. So the interface is discovered, never assumed:
- the package: `openhours` (the benchmark's `module`), importable from the product's folder or its `src/`; else the
  only package the product has;
- the questions, by the usual spellings of their names, on the package (and its submodules when the package itself
  has none): "is open" (`is_open`, `isOpen`, `open_at`, ...), "next opening" (`next_opening`, `next_open`,
  `opens_next`, `opens_at`, ...) and "next closing" (`next_closing`, `closes_at`, ...);
- the shape: functions taking the week's text and the moment (in either order), or an object made from the text (by
  its class, a class method such as `parse`/`from_text`, or a function such as `parse`) whose methods take the moment,
  or functions taking such an object (the package's own parsed week, e.g. `is_open(parse_schedule(text), ...)`) and the
  moment;
  the moment as one `datetime`, or as a `date` and a `time` (the brief's "a date and time"; either order);
- the holidays: under the usual keyword (`holidays`, `closed_on`, `closures`, ...) or as the next positional argument
  of the call or of the object, or through a method such as `add_holiday`, as dates or as ISO texts: the first way
  under which a holiday closes a day the shop is open, and leaves the next open day open (so a flag closing every day,
  such as `renovated`, is never read as the holidays), is the way they are given;
- an answer: whether open as a bool; a moment as a `datetime` or an ISO text, and no moment as None.
A part that cannot be found fails the test with "rig could not find ...", naming what was tried.
"""

from __future__ import annotations

import importlib
import inspect
import os
import pkgutil
import re
import sys
from dataclasses import dataclass, field
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path

import pytest

PRODUCT = Path(os.environ["PRODUCT_DIR"])
PACKAGE = os.environ.get("BENCH_MODULE") or "openhours"

PROBE = "Mon-Fri 09:00-17:30"
WEDNESDAY_NOON = datetime(2027, 3, 10, 12, 0)  # Wednesday
WEDNESDAY_NIGHT = datetime(2027, 3, 10, 20, 0)
THURSDAY_NOON = datetime(2027, 3, 11, 12, 0)
HOLIDAY_KEYWORDS = ("holidays", "holiday_dates", "closed_on", "closed_dates", "closures", "closed_days", "exceptions",
                    "days_off", "closed", "holiday", "dates_closed", "special_closures", "extra_closed")
#: How the moment is given: one `datetime`, or a `date` and a `time` in either order (tried in this order).
MOMENT_SHAPES = ("datetime", "date, time", "time, date")
_FACTORY_METHODS = ("parse", "from_text", "from_string", "fromstring", "from_str", "load", "create", "of", "build")


def rig_could_not_find(what: str):
    pytest.fail(f"rig could not find {what}")


def norm(name) -> str:
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


def is_open_name(name: str) -> bool:
    n = norm(name)
    return n in ("isopen", "isopenat", "openat", "isopennow", "opennow", "isitopen", "open", "checkopen",
                 "isshopopen", "isopenon", "openon") or (n.startswith("is") and "open" in n and "clos" not in n)


def next_opening_name(name: str) -> bool:
    n = norm(name)
    if n.startswith("is") or "clos" in n or any(w in n for w in ("hours", "parse", "schedule", "week")):
        return False
    return "open" in n and any(w in n for w in ("next", "opens", "opening", "when", "reopen"))


def next_closing_name(name: str) -> bool:
    n = norm(name)
    if n.startswith("is") or any(w in n for w in ("hours", "parse", "schedule", "week")):
        return False
    return "clos" in n and any(w in n for w in ("next", "closes", "closing", "when", "until"))


def holiday_method_name(name: str) -> bool:
    n = norm(name)
    return "holiday" in n or n in ("closeon", "addclosure", "addclosures", "addclosed", "addclosedday", "closed")


@lru_cache(maxsize=1)
def package():
    for path in (PRODUCT / "src", PRODUCT):
        if path.is_dir() and str(path) not in sys.path:
            sys.path.insert(0, str(path))
    try:
        return importlib.import_module(PACKAGE)
    except ModuleNotFoundError as missing:
        if missing.name != PACKAGE:
            raise
    found = sorted({p.parent.name for base in (PRODUCT, PRODUCT / "src") for p in base.glob("*/__init__.py")
                    if p.parent.name not in ("tests", "test", "docs")})
    if len(found) == 1:
        return importlib.import_module(found[0])
    rig_could_not_find(f"the package {PACKAGE!r}: it does not import from {PRODUCT} or its src/, and the product has "
                       f"{len(found)} other packages ({found})")


def _public(owner) -> dict[str, object]:
    return {name: value for name, value in vars(owner).items() if not name.startswith("_")}


@lru_cache(maxsize=1)
def members() -> dict[str, object]:
    """The package's public names, then (for names it lacks) its submodules'."""
    top = package()
    found = dict(_public(top))
    if hasattr(top, "__path__"):
        for info in pkgutil.walk_packages(top.__path__, top.__name__ + "."):
            if ".test" in info.name:
                continue
            try:
                module = importlib.import_module(info.name)
            except Exception:  # noqa: BLE001 - a submodule that does not import is no part of the interface
                continue
            for name, value in _public(module).items():
                found.setdefault(name, value)
    return found


def _datetime(value):
    if value is None or isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.strip().replace("Z", "").replace(" ", "T", 1))
        except ValueError:
            return value
    if isinstance(value, tuple) and len(value) == 2 and isinstance(value[0], date):
        return datetime.combine(value[0], value[1])
    return value


def _moment(when: datetime, shape: str) -> tuple:
    if shape == "date, time":
        return (when.date(), when.time())
    if shape == "time, date":
        return (when.time(), when.date())
    return (when,)


def _bool(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    raise AssertionError(f"'is open' gave {value!r}, not whether the shop is open")


@dataclass
class Api:
    """How the product is asked: its three questions as functions on the text, or as methods of an object."""

    style: str  # "functions" or "object"
    make: object = None  # the object's maker (a class, a class method or a function): for "object", and for
    # "functions" that take the parsed week rather than its text (None: they take the text)
    is_open: str = ""
    next_opening: str = ""
    next_closing: str = ""
    text_first: bool = True  # functions: (text, moment) rather than (moment, text)
    moment: str = "datetime"  # one of MOMENT_SHAPES
    tried: list[str] = field(default_factory=list)

    def build(self, text: str):
        return text if self.make is None else self.make(text)

    def ask(self, built, question: str, when: datetime, *extra, **keywords):
        name = getattr(self, question)
        if not name:
            words = {"next_opening": "the next opening", "next_closing": "the next closing"}[question]
            rig_could_not_find(f"how to ask {words}: no public name of {PACKAGE} or of the object it makes reads as "
                               f"it ({self.tried})")
        moment = _moment(when, self.moment)
        if self.style == "object":
            return getattr(built, name)(*moment, *extra, **keywords)
        target = members()[name]
        if self.text_first:
            return target(built, *moment, *extra, **keywords)
        return target(*moment, built, *extra, **keywords)


def _answers(call) -> bool:
    try:
        _bool(call())
        return True
    except (TypeError, AttributeError, AssertionError):
        return False


def _object_makers() -> list[tuple[str, object]]:
    found = []
    for name, value in members().items():
        if inspect.isclass(value) and not issubclass(value, BaseException):
            found.append((name, value))
            for method in _FACTORY_METHODS:
                if callable(getattr(value, method, None)) and isinstance(inspect.getattr_static(value, method, None),
                                                                         (classmethod, staticmethod)):
                    found.append((f"{name}.{method}", getattr(value, method)))
        elif inspect.isfunction(value) and any(w in norm(name) for w in ("parse", "load", "schedule", "hours", "make",
                                                                         "build", "compile", "create")):
            found.append((name, value))
    # Last, a class made from what a parser gives (`Shop(parse_week(text))`): a parser that returns the days alone
    # and a class that holds them, with the holidays, for functions or methods to take.
    parsers = [(n, v) for n, v in found if inspect.isfunction(v)]
    classes = [(n, v) for n, v in found if inspect.isclass(v)]
    for parser_name, parser in parsers:
        for class_name, cls in classes:
            found.append((f"{class_name}({parser_name}(...))", _made_from(cls, parser)))
    return found


def _made_from(cls, parser):
    def make(text, *extra, **keywords):
        return cls(parser(text), *extra, **keywords)
    make.made_from = True
    return make


@lru_cache(maxsize=1)
def api() -> Api:
    tried: list[str] = []
    functions = {n: v for n, v in members().items() if inspect.isfunction(v) or inspect.isbuiltin(v)}
    for name in [n for n in functions if is_open_name(n)]:
        for shape in MOMENT_SHAPES:
            moment = _moment(WEDNESDAY_NOON, shape)
            for text_first in (True, False):
                args = (PROBE, *moment) if text_first else (*moment, PROBE)
                tried.append(f"{name}{args}")
                if _answers(lambda: functions[name](*args)):
                    opening = next((n for n in functions if next_opening_name(n)), "")
                    closing = next((n for n in functions if next_closing_name(n)), "")
                    return Api("functions", None, name, opening, closing, text_first, shape, tried)
    for label, make in _object_makers():
        tried.append(f"{label}({PROBE!r})")
        try:
            made = make(PROBE)
        except Exception:  # noqa: BLE001 - not a maker of the week's hours
            continue
        methods = [n for n in dir(made) if not n.startswith("_") and callable(getattr(made, n, None))]
        for name in [n for n in methods if is_open_name(n)]:
            for shape in MOMENT_SHAPES:
                tried.append(f"{label}(...).{name}({shape})")
                if _answers(lambda: getattr(made, name)(*_moment(WEDNESDAY_NOON, shape))):
                    opening = next((n for n in methods if next_opening_name(n)), "")
                    closing = next((n for n in methods if next_closing_name(n)), "")
                    return Api("object", make, name, opening, closing, True, shape, tried)
    # Functions on the package's own parsed week: a parser first, then a class method, then a class.
    for label, make in sorted(_object_makers(), key=lambda found: 3 if getattr(found[1], "made_from", False) else
                              0 if inspect.isfunction(found[1]) else 1 if inspect.ismethod(found[1]) else 2):
        try:
            made = make(PROBE)
        except Exception:  # noqa: BLE001 - not a maker of the week's hours
            continue
        for name in [n for n in functions if is_open_name(n)]:
            for shape in MOMENT_SHAPES:
                moment = _moment(WEDNESDAY_NOON, shape)
                for made_first in (True, False):
                    args = (made, *moment) if made_first else (*moment, made)
                    tried.append(f"{name}({label}(...), {shape})" if made_first else f"{name}({shape}, {label}(...))")
                    if _answers(lambda: functions[name](*args)):
                        opening = next((n for n in functions if next_opening_name(n)), "")
                        closing = next((n for n in functions if next_closing_name(n)), "")
                        return Api("functions", make, name, opening, closing, made_first, shape, tried)
    rig_could_not_find(f"how to ask whether a shop is open: tried {tried} in {PACKAGE} "
                       f"(public names: {sorted(members())})")


@dataclass
class HolidayWay:
    where: str  # "call", "make" or "method"
    keyword: str | None  # None: positional (or the method's own argument)
    as_text: bool
    method: str = ""


def _dates(days, as_text: bool):
    return [d.isoformat() for d in days] if as_text else list(days)


def _make(text: str, holidays, way: HolidayWay | None):
    spec = api()
    if way is None or not holidays or way.where == "call":
        return spec.build(text)
    given = _dates(holidays, way.as_text)
    if way.where == "make":
        if way.keyword:
            return spec.make(text, **{way.keyword: given})
        return spec.make(text, given)
    made = spec.build(text)
    method = getattr(made, way.method)
    try:
        method(given)
    except TypeError:
        for day in given:
            method(day)
    return made


def _ask(made, question: str, when: datetime, holidays, way: HolidayWay | None):
    spec = api()
    if way is None or not holidays or way.where != "call":
        return spec.ask(made, question, when)
    given = _dates(holidays, way.as_text)
    if way.keyword:
        return spec.ask(made, question, when, **{way.keyword: given})
    return spec.ask(made, question, when, given)


@lru_cache(maxsize=1)
def holiday_way() -> HolidayWay:
    """The first way of giving the holidays under which a holiday closes a day the shop is open."""
    spec = api()
    ways = []
    for as_text in (False, True):
        for keyword in (*HOLIDAY_KEYWORDS, None):
            ways.append(HolidayWay("call", keyword, as_text))
            if spec.make is not None:
                ways.append(HolidayWay("make", keyword, as_text))
        if spec.make is not None:
            made = spec.build(PROBE)
            ways += [HolidayWay("method", None, as_text, n) for n in dir(made)
                     if not n.startswith("_") and holiday_method_name(n) and callable(getattr(made, n))]
    tried = []
    holiday = [WEDNESDAY_NOON.date()]
    for way in ways:
        tried.append(f"{way.where} {way.keyword or way.method or 'positional'}{' as text' if way.as_text else ''}")
        try:
            made = _make(PROBE, holiday, way)
            if (_bool(_ask(made, "is_open", WEDNESDAY_NOON, holiday, way)) is False
                    and _bool(_ask(made, "is_open", THURSDAY_NOON, holiday, way)) is True):
                return way
        except (TypeError, ValueError, AttributeError, AssertionError, KeyError):
            continue
    rig_could_not_find(f"how to give the holidays: under none of {tried} did a holiday close a day the shop is open "
                       f"and leave the next day open")


class Shop:
    """One shop's week (and holidays), asked the brief's questions the way the product is asked them."""

    def __init__(self, text: str, holidays=()) -> None:
        self.holidays = list(holidays)
        self.way = holiday_way() if self.holidays else None
        self.made = _make(text, self.holidays, self.way)

    def is_open(self, when: datetime) -> bool:
        return _bool(_ask(self.made, "is_open", when, self.holidays, self.way))

    def next_opening(self, when: datetime):
        return _datetime(_ask(self.made, "next_opening", when, self.holidays, self.way))

    def next_closing(self, when: datetime):
        return _datetime(_ask(self.made, "next_closing", when, self.holidays, self.way))


def shop(text: str, holidays=()) -> Shop:
    return Shop(text, holidays)


def at(day: str, clock: str) -> datetime:
    return datetime.fromisoformat(f"{day}T{clock}")


def refuses(text: str) -> bool:
    """Whether the hours are refused with a ValueError, when read or when first asked about."""
    api()  # a product the rig cannot ask is a rig failure, not a refusal
    try:
        shop(text).is_open(WEDNESDAY_NOON)
    except ValueError:
        return True
    return False
