# routine.py
# ─────────────────────────────────────────────────────────────
# PURPOSE: Weekly class routine (CSE, KUET, 2nd Year 2nd Term,
# Section A, lab group A1), shown under the calendar.
# shortcut: typed in from the routine sheet, desktop only; next term,
# replace CLASSES (or move it to the database if the phone needs it).
# ─────────────────────────────────────────────────────────────
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import List, Tuple

TERM_START = date(2026, 12, 13)

ROOM_THEORY = "CSE 105"


@dataclass(frozen=True)
class Class:
    weekday: int          # Monday=0 ... Sunday=6 (Python's weekday())
    start: time
    end: time
    code: str
    teachers: str
    room: str = ROOM_THEORY


def _t(hhmm: str) -> time:
    h, m = map(int, hhmm.split(":"))
    return time(h, m)


def _c(day: int, start: str, end: str, code: str, teachers: str, room: str = ROOM_THEORY) -> Class:
    return Class(day, _t(start), _t(end), code, teachers, room)


SUN, MON, TUE, WED, THU = 6, 0, 1, 2, 3

CLASSES: List[Class] = [
    _c(SUN, "10:40", "11:30", "CSE 2209", "DD"),
    _c(SUN, "11:30", "12:20", "MATH 2207", "JJ"),
    _c(SUN, "12:20", "13:10", "CSE 2201", "MAN"),
    _c(SUN, "14:30", "17:00", "CSE 2200 lab", "NS+NFS", "CSE 103"),

    _c(MON, "08:00", "08:50", "HUM 2207", "HKM"),
    _c(MON, "08:50", "09:40", "CSE 2201c", "AA/MAN"),
    _c(MON, "09:40", "10:30", "MATH 2207", "MSA"),
    _c(MON, "10:40", "13:10", "CSE 2208 lab", "MMH+LD", "CSE 201"),

    _c(TUE, "08:00", "08:50", "CSE 2209", "NS"),
    _c(TUE, "08:50", "09:40", "HUM 2207c", "MFA/HKM"),
    _c(TUE, "09:40", "10:30", "ECE 2213c", "FRH/FH"),

    _c(WED, "10:40", "11:30", "ECE 2213", "FRH"),
    _c(WED, "11:30", "12:20", "MATH 2207c", "JJ/MSA"),
    _c(WED, "12:20", "13:10", "CSE 2201", "AA"),
    _c(WED, "14:30", "17:00", "ECE 2214 lab", "FRH+FH", "ECE-104"),

    _c(THU, "10:40", "11:30", "HUM 2207", "MFA"),
    _c(THU, "11:30", "12:20", "ECE 2213", "FH"),
    _c(THU, "14:30", "17:00", "CSE 2202 lab", "AA+MAN", "CSE 202"),
]


def classes_on(day: date) -> List[Class]:
    if day < TERM_START:
        return []
    return sorted((c for c in CLASSES if c.weekday == day.weekday()), key=lambda c: c.start)


def shown_day(now: datetime) -> Tuple[date, List[Class]]:
    """Today's classes until the last one ends; after that (or on a day
    off) the next day that has classes."""
    day = now.date()
    today = classes_on(day)
    if today and now.time() < today[-1].end:
        return day, today
    for i in range(1, 8):
        nxt = day + timedelta(days=i)
        if classes_on(nxt):
            return nxt, classes_on(nxt)
    return day, []
