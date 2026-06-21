# daily_stats.py
# ─────────────────────────────────────────────────────────────
# PURPOSE: Tracks net points earned per calendar day.
# Used to power the weekly bar chart popup.
# Lives in the same SQLite file as everything else (tasks.db).
# ─────────────────────────────────────────────────────────────

import sqlite3
from datetime import date, timedelta
from typing import List, Tuple


class DailyStatsManager:
    """
    Tracks one row per calendar day, storing the NET points
    earned that day (points awarded minus penalties applied).

    Table: daily_points
        day    TEXT PRIMARY KEY   (ISO format, e.g. "2026-06-21")
        points INTEGER            (can be negative)
    """

    def __init__(self, connection: sqlite3.Connection) -> None:
        # Reuses the same connection as DatabaseManager/PointsManager
        self.connection = connection
        self._create_table()

    def _create_table(self) -> None:
        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS daily_points (
                day    TEXT PRIMARY KEY,
                points INTEGER NOT NULL DEFAULT 0
            );
        """)
        self.connection.commit()

    def add_points_today(self, amount: int) -> None:
        """
        Adds (or subtracts, if amount is negative) points to today's
        running total. Creates today's row if it doesn't exist yet.

        Called from both:
          - PointsManager.award_points()         → positive amount
          - PointsManager.apply_midnight_penalties() → negative amount
        """
        today_str = date.today().isoformat()

        self.connection.execute(
            "INSERT INTO daily_points (day, points) VALUES (?, ?) "
            "ON CONFLICT(day) DO UPDATE SET points = points + excluded.points;",
            (today_str, amount)
        )
        self.connection.commit()

    def get_last_n_days(self, n: int = 7) -> List[Tuple[str, int]]:
        """
        Returns the last N calendar days (oldest → newest), including
        days with zero recorded points, so the chart always shows
        a consistent N bars even if some days had no activity.

        Returns:
            List of (date_str, points) tuples, e.g.
            [("2026-06-15", 30), ("2026-06-16", 0), ...]
        """
        today = date.today()
        days = [today - timedelta(days=i) for i in range(n - 1, -1, -1)]

        # Fetch all existing rows in one query, then fill in gaps
        cursor = self.connection.execute(
            "SELECT day, points FROM daily_points WHERE day >= ?;",
            ((today - timedelta(days=n - 1)).isoformat(),)
        )
        existing = dict(cursor.fetchall())

        return [(d.isoformat(), existing.get(d.isoformat(), 0)) for d in days]