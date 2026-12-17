# Run: python test_routine.py
from datetime import date, datetime, time

from routine import classes_on, shown_day


def test_days():
    wed = date(2026, 12, 16)
    assert [c.code for c in classes_on(wed)] == ["ECE 2213", "MATH 2207c", "CSE 2201", "ECE 2214 lab"]
    assert classes_on(date(2026, 12, 18)) == []                    # Friday off
    assert [c.code for c in classes_on(date(2026, 12, 15))][-1] == "ECE 2213c"  # Tue: no A1 lab
    assert classes_on(date(2026, 12, 6)) == []                      # before term


def test_shown_day():
    assert shown_day(datetime(2026, 12, 16, 9, 0))[0] == date(2026, 12, 16)
    assert shown_day(datetime(2026, 12, 16, 16, 59))[0] == date(2026, 12, 16)
    assert shown_day(datetime(2026, 12, 16, 17, 0))[0] == date(2026, 12, 17)   # Wed done → Thu
    assert shown_day(datetime(2026, 12, 18, 10, 0))[0] == date(2026, 12, 20)   # Fri → Sun


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok ", name)
