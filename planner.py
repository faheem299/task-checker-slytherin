# planner.py
# ─────────────────────────────────────────────────────────────
# PURPOSE: Weekly planner database logic.
# Each item belongs to a specific date (day of the week).
# Week runs Saturday → Friday (BD calendar).
# Items can be marked done or deleted.
# ─────────────────────────────────────────────────────────────

import sqlite3
from datetime import datetime, date, timedelta
from dataclasses import dataclass
from typing import List, Dict


@dataclass
class PlannerItem:
    id: int
    day_date: str      # ISO date string e.g. "2026-08-22"
    content: str
    done: bool
    created_at: str

    def time_label(self) -> str:
        dt = datetime.fromisoformat(self.created_at)
        return dt.strftime("%H:%M")


class PlannerManager:
    """
    Manages weekly planner items.

    Table: planner_items
        id         : auto pk
        day_date   : ISO date (which day this item belongs to)
        content    : the plan text
        done       : 0/1 completion status
        created_at : ISO timestamp
    """

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection
        self._create_table()

    def _create_table(self) -> None:
        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS planner_items (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                day_date   TEXT    NOT NULL,
                content    TEXT    NOT NULL,
                done       INTEGER NOT NULL DEFAULT 0,
                created_at TEXT    NOT NULL
            );
        """)
        self.connection.commit()

    def get_week_dates(self, reference: date = None) -> List[date]:
        """
        Returns the 7 dates of the current BD week (Sat → Fri)
        containing the reference date (defaults to today).
        """
        if reference is None:
            reference = date.today()

        # Saturday = weekday 5 in Python (Mon=0 ... Sun=6)
        weekday = reference.weekday()
        # Days since last Saturday
        days_since_sat = (weekday - 5) % 7
        week_start = reference - timedelta(days=days_since_sat)
        return [week_start + timedelta(days=i) for i in range(7)]

    def add_item(self, day_date: date, content: str) -> PlannerItem:
        """Adds a new item to a specific day."""
        now = datetime.now().isoformat()
        cursor = self.connection.execute(
            "INSERT INTO planner_items (day_date, content, done, created_at) "
            "VALUES (?, ?, 0, ?);",
            (day_date.isoformat(), content.strip(), now)
        )
        self.connection.commit()
        return PlannerItem(
            id=cursor.lastrowid,
            day_date=day_date.isoformat(),
            content=content.strip(),
            done=False,
            created_at=now
        )

    def get_items_for_week(
        self, week_dates: List[date]
    ) -> Dict[str, List[PlannerItem]]:
        """
        Returns a dict mapping date_str → list of PlannerItems
        for all 7 days in the given week.
        """
        date_strs = [d.isoformat() for d in week_dates]
        placeholders = ",".join("?" * len(date_strs))
        cursor = self.connection.execute(
            f"SELECT id, day_date, content, done, created_at "
            f"FROM planner_items "
            f"WHERE day_date IN ({placeholders}) "
            f"ORDER BY day_date ASC, created_at ASC;",
            date_strs
        )
        result: Dict[str, List[PlannerItem]] = {
            d: [] for d in date_strs
        }
        for row in cursor.fetchall():
            item = PlannerItem(
                id=row[0], day_date=row[1], content=row[2],
                done=bool(row[3]), created_at=row[4]
            )
            result[row[1]].append(item)
        return result

    def toggle_done(self, item_id: int) -> int:
        """
        Toggles completion status of an item.
        Returns +100 if item was just completed, 0 if it was
        un-ticked (no deduction) or not found.
        """
        row = self.connection.execute(
            "SELECT done FROM planner_items WHERE id = ?;",
            (item_id,)
        ).fetchone()

        if not row:
            return 0

        was_done = bool(row[0])
        self.connection.execute(
            "UPDATE planner_items SET done = NOT done WHERE id = ?;",
            (item_id,)
        )
        self.connection.commit()

        # Award points when completing; unchecking never deducts
        return 0 if was_done else 100

    

    def delete_item(self, item_id: int) -> None:
        """Permanently deletes an item."""
        self.connection.execute(
            "DELETE FROM planner_items WHERE id = ?;", (item_id,)
        )
        self.connection.commit()

    def get_week_label(self, week_dates: List[date]) -> str:
        """Returns a label like 'Aug 16 – Aug 22, 2026'."""
        start = week_dates[0].strftime("%b %d")
        end   = week_dates[-1].strftime("%b %d, %Y")
        return f"{start} – {end}"