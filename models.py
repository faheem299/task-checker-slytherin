# models.py
from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime, timedelta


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
    """
    id: int
    title: str
    priority: int
    completed: bool
    duration_mins: Optional[int] = None
    started_at: Optional[str] = None
    penalty_applied: bool = False

    def priority_label(self) -> str:
        mapping = {1: "High", 2: "Medium", 3: "Low"}
        return mapping.get(self.priority, "Normal")

    def status_icon(self) -> str:
        return "☑" if self.completed else "☐"

    def has_timer(self) -> bool:
        """True if this task has a duration set and timer running."""
        return self.duration_mins is not None and self.started_at is not None

    def seconds_elapsed(self) -> Optional[int]:
        """Seconds since the timer started. None if no timer."""
        if not self.has_timer():
            return None
        started = datetime.fromisoformat(self.started_at)
        return int((datetime.now() - started).total_seconds())

    def seconds_remaining(self) -> Optional[int]:
        """Seconds left before the timer expires. Negative = overdue."""
        if not self.has_timer():
            return None
        total = self.duration_mins * 60
        return total - self.seconds_elapsed()

    def timer_fraction(self) -> Optional[float]:
        """
        Returns how much time is LEFT as a 0.0–1.0 fraction.
        1.0 = just started, 0.0 = expired.
        Clamped so it never goes below 0.
        """
        if not self.has_timer():
            return None
        remaining = self.seconds_remaining()
        total = self.duration_mins * 60
        return max(remaining / total, 0.0)

    def countdown_label(self) -> Optional[str]:
        """
        Human-readable countdown string.
        e.g. '1h 24m left', '12m left', 'OVERDUE'
        """
        if not self.has_timer():
            return None
        remaining = self.seconds_remaining()
        if remaining <= 0:
            return "OVERDUE"
        hours   = remaining // 3600
        minutes = (remaining % 3600) // 60
        if hours > 0:
            return f"{hours}h {minutes:02d}m left"
        return f"{minutes}m left"

    def priority_points(self) -> int:
        """Points value of this task based on priority."""
        return {1: 50, 2: 30, 3: 10}.get(self.priority, 10)