# models.py
# ─────────────────────────────────────────────────────────────
# PURPOSE: Defines Python data classes used across the project.
# A "model" is just a clean container for your data.
# Using dataclasses saves boilerplate — no need to write __init__.
# ─────────────────────────────────────────────────────────────

from dataclasses import dataclass


@dataclass
class Task:
    """
    Represents a single task/to-do item.

    Attributes:
        id        : Unique identifier from the database.
        title     : Human-readable task name.
        priority  : 1 = High, 2 = Medium, 3 = Low.
        completed : True if the task is done, False otherwise.
    """
    id: int
    title: str
    priority: int
    completed: bool

    def priority_label(self) -> str:
        """Returns a human-readable priority string."""
        mapping = {1: "High", 2: "Medium", 3: "Low"}
        return mapping.get(self.priority, "Normal")

    def status_icon(self) -> str:
        """Returns a checkbox character based on completion status."""
        return "☑" if self.completed else "☐"