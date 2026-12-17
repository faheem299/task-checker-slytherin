# Run: python test_models.py
# The same labels are checked on the phone in mobile/test/rules_test.dart.
from datetime import datetime, timedelta

from models import Task, split_priority

NOW = datetime(2026, 12, 15, 13, 0)  # Tue 15 Dec


def deep(start: datetime, finish: datetime) -> Task:
    return Task(id=1, title="t", priority=1, completed=False, kind="deep",
                started_at=start.isoformat(),
                duration_mins=int((finish - start).total_seconds() // 60))


def test_deep_today():
    t = deep(datetime(2026, 12, 15, 14, 0), datetime(2026, 12, 15, 16, 30))
    assert t.countdown_label(NOW) == "starts 14:00"
    assert t.timer_fraction(NOW) == 1.0  # bar stays full until it starts
    assert t.window_label(NOW) == "14:00 → 16:30"
    assert t.countdown_label(datetime(2026, 12, 15, 15, 10)) == "1h 20m left"
    assert t.countdown_label(datetime(2026, 12, 15, 16, 25)) == "5m left"
    assert t.countdown_label(datetime(2026, 12, 15, 16, 30)) == "OVERDUE"
    assert t.timer_fraction(datetime(2026, 12, 15, 17, 0)) == 0.0


def test_deep_across_days():
    t = deep(datetime(2026, 12, 16, 9, 0), datetime(2026, 12, 18, 18, 0))
    assert t.countdown_label(NOW) == "starts Wed 09:00"
    assert t.window_label(NOW) == "Wed 16 Dec 09:00 → Fri 18 Dec 18:00"
    assert t.countdown_label(datetime(2026, 12, 16, 15, 0)) == "2d 3h left"


def test_shallow_timer_unchanged():
    t = Task(id=2, title="s", priority=2, completed=False, duration_mins=45,
             started_at=(NOW - timedelta(minutes=10)).isoformat())
    assert t.countdown_label(NOW) == "35m left"
    assert t.window_label(NOW) is None


def test_split_priority():
    assert split_priority("Read paper 1") == ("Read paper", 1)
    assert split_priority("  Read paper  ") == ("Read paper", 2)
    assert split_priority("Chapter 4") == ("Chapter 4", 2)
    assert split_priority("3") == ("3", 2)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok ", name)
