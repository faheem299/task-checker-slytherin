# models.py
from dataclasses import dataclass, field
from typing import Optional, Tuple
from datetime import datetime, timedelta


def split_priority(raw: str) -> Tuple[str, int]:
    """'Title 1' → ('Title', 1); without a trailing 1/2/3 it's medium."""
    raw = raw.strip()
    parts = raw.rsplit(" ", 1)
    if len(parts) == 2 and parts[1] in ("1", "2", "3"):
        return parts[0].strip(), int(parts[1])
    return raw, 2


@dataclass
class Task:
    """
    Represents a single task/to-do item.

    Attributes:
        id              : Unique identifier from the database.
        title           : Human-readable task name.
        priority        : 1=High, 2=Medium, 3=Low.
        completed       : True if the task is done.
        duration_mins   : Optional allocated duration in minutes.
        started_at      : ISO string of when the timer started.
        penalty_applied : True if the expired-timer penalty was already deducted.
        kind            : 'deep' or 'shallow'. A deep task's start is started_at
                          and its finish is started_at + duration_mins.
        plan_day        : 'YYYY-MM-DD' if added from the planner; it joins the
                          daily list on that day. None = in the list now.
    """
    id: int
    title: str
    priority: int
    completed: bool
    duration_mins: Optional[int] = None
    started_at: Optional[str] = None
    penalty_applied: bool = False
    kind: str = "shallow"
    plan_day: Optional[str] = None

    def priority_label(self) -> str:
        mapping = {1: "High", 2: "Medium", 3: "Low"}
        return mapping.get(self.priority, "Normal")

    def status_icon(self) -> str:
        return "☑" if self.completed else "☐"

    def has_timer(self) -> bool:
        """True if this task has a duration set and timer running."""
        return self.duration_mins is not None and self.started_at is not None

    def seconds_elapsed(self, now: Optional[datetime] = None) -> Optional[int]:
        """Seconds since the timer started (negative before a deep task starts)."""
        if not self.has_timer():
            return None
        started = datetime.fromisoformat(self.started_at)
        return int(((now or datetime.now()) - started).total_seconds())

    def seconds_remaining(self, now: Optional[datetime] = None) -> Optional[int]:
        """Seconds left before the timer expires. Negative = overdue."""
        if not self.has_timer():
            return None
        total = self.duration_mins * 60
        return total - self.seconds_elapsed(now)

    def timer_fraction(self, now: Optional[datetime] = None) -> Optional[float]:
        """
        Returns how much time is LEFT as a 0.0–1.0 fraction.
        1.0 = just started (or not started yet), 0.0 = expired.
        """
        if not self.has_timer():
            return None
        remaining = self.seconds_remaining(now)
        total = self.duration_mins * 60
        return min(max(remaining / total, 0.0), 1.0)

    def countdown_label(self, now: Optional[datetime] = None) -> Optional[str]:
        """
        Human-readable countdown string, same as deepStatus in rules.dart.
        e.g. 'starts 14:00', 'starts Wed 09:00', '2d 3h left',
        '1h 24m left', '12m left', 'OVERDUE'
        """
        if not self.has_timer():
            return None
        now = now or datetime.now()
        start = datetime.fromisoformat(self.started_at)
        if now < start:
            return f"starts {start:%H:%M}" if start.date() == now.date() \
                else f"starts {start:%a %H:%M}"
        remaining = self.seconds_remaining(now)
        if remaining <= 0:
            return "OVERDUE"
        days    = remaining // 86400
        hours   = (remaining % 86400) // 3600
        minutes = (remaining % 3600) // 60
        if days > 0:
            return f"{days}d {hours}h left"
        if hours > 0:
            return f"{hours}h {minutes:02d}m left"
        return f"{minutes}m left"

    def window_label(self, now: Optional[datetime] = None) -> Optional[str]:
        """Deep tasks only: '14:00 → 16:30', with dates when not today."""
        if self.kind != "deep" or not self.has_timer():
            return None
        now = now or datetime.now()
        start = datetime.fromisoformat(self.started_at)
        finish = start + timedelta(minutes=self.duration_mins)

        def when(d: datetime) -> str:
            return f"{d:%H:%M}" if d.date() == now.date() \
                else f"{d:%a} {d.day} {d:%b %H:%M}"
        return f"{when(start)} → {when(finish)}"