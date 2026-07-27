# points.py
# ─────────────────────────────────────────────────────────────
# PURPOSE: Manages the points/score system.
# Tracks total points and applies midnight penalties for
# tasks that were not completed before the day ended.
# ─────────────────────────────────────────────────────────────

import sqlite3
from datetime import date
from typing import Optional
from daily_stats import DailyStatsManager

class PointsManager:
    """
    Manages scoring logic.

    Points awarded on completion:
        Priority 1 (High)   → +50
        Priority 2 (Medium) → +30
        Priority 3 (Low)    → +10

    Penalty:
        If a task is still incomplete when the day rolls over
        past midnight, the SAME amount is deducted once.
        The task itself stays on the list for the new day.
    """

    PRIORITY_POINTS = {1: 100, 2: 50, 3: 20}
    def award_points_flat(self, amount: int) -> None:
        """
        Awards a fixed point amount directly (used for ibadah completions).
        Unlike award_points(), takes the exact value rather than
        looking it up from a priority mapping.
        """
        self.connection.execute(
            "UPDATE score SET total = total + ? WHERE id = 1;", (amount,)
        )
        self.connection.commit()
        self.daily_stats.add_points_today(amount)

    def __init__(self, connection: sqlite3.Connection) -> None:
        """
        Reuses the same SQLite connection as DatabaseManager
        so everything lives in one file (tasks.db).
        """
        self.connection = connection
        self.daily_stats = DailyStatsManager(connection)
        self._create_tables()

    def _create_tables(self) -> None:
        """
        Creates two tables:
          - score: a single-row table holding the running total.
          - penalty_log: tracks which date each task was last
            penalized for, so we never double-penalize the same
            task on the same day.
        """
        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS score (
                id    INTEGER PRIMARY KEY CHECK (id = 1),
                total INTEGER NOT NULL DEFAULT 0
            );
        """)
        # Ensure the single score row exists
        self.connection.execute(
            "INSERT OR IGNORE INTO score (id, total) VALUES (1, 0);"
        )

        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS penalty_log (
                task_id        INTEGER NOT NULL,
                penalty_date   TEXT    NOT NULL,
                PRIMARY KEY (task_id, penalty_date)
            );
        """)
        self.connection.commit()

    def get_total(self) -> int:
        """Returns the current running point total (can be negative)."""
        cursor = self.connection.execute("SELECT total FROM score WHERE id = 1;")
        return cursor.fetchone()[0]

    def award_points(self, priority: int) -> None:
        """
        Adds points for completing a task of the given priority.
        Called when a task is marked complete in the UI.
        """
        points = self.PRIORITY_POINTS.get(priority, 0)
        self.connection.execute(
            "UPDATE score SET total = total + ? WHERE id = 1;", (points,)
        )
        self.connection.commit()
        self.daily_stats.add_points_today(points)

    def apply_midnight_penalties(self) -> int:
        """
        Checks all currently-incomplete tasks and deducts points
        for any that haven't already been penalized TODAY.

        Returns:
            The number of tasks penalized (useful for logging/UI).
        """
        today_str = date.today().isoformat()

        cursor = self.connection.execute(
            "SELECT id, priority FROM tasks WHERE completed = 0;"
        )
        incomplete_tasks = cursor.fetchall()

        penalized_count = 0
        for task_id, priority in incomplete_tasks:
            # Check if this exact task was already penalized today
            existing = self.connection.execute(
                "SELECT 1 FROM penalty_log WHERE task_id = ? AND penalty_date = ?;",
                (task_id, today_str)
            ).fetchone()

            if existing is None:
                points = self.PRIORITY_POINTS.get(priority, 0)
                self.connection.execute(
                    "UPDATE score SET total = total - ? WHERE id = 1;", (points,)
                )
                self.connection.execute(
                    "INSERT INTO penalty_log (task_id, penalty_date) VALUES (?, ?);",
                    (task_id, today_str)
                )
                self.daily_stats.add_points_today(-points)
                penalized_count += 1

        self.connection.commit()
        return penalized_count