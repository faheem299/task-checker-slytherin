# points.py
# ─────────────────────────────────────────────────────────────
# PURPOSE: Manages the points/score system.
# Points only ever go UP — there are no penalties or deductions.
# ─────────────────────────────────────────────────────────────

import sqlite3
from daily_stats import DailyStatsManager


class PointsManager:
    """
    Manages scoring logic.

    Points awarded on task completion (High / Medium / Low):
        Deep work    → +100 / +90 / +80
        Shallow work → +40  / +30 / +20

    No penalties: unfinished tasks, expired timers and incomplete
    ibadah never cost points.
    """

    PRIORITY_POINTS = {
        "deep":    {1: 100, 2: 90, 3: 80},
        "shallow": {1: 40, 2: 30, 3: 20},
    }

    def __init__(self, connection: sqlite3.Connection) -> None:
        """
        Reuses the same SQLite connection as DatabaseManager
        so everything lives in one file (tasks.db).
        """
        self.connection = connection
        self.daily_stats = DailyStatsManager(connection)
        self._create_tables()

    def _create_tables(self) -> None:
        """Creates the single-row score table holding the running total."""
        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS score (
                id    INTEGER PRIMARY KEY CHECK (id = 1),
                total INTEGER NOT NULL DEFAULT 0
            );
        """)
        self.connection.execute(
            "INSERT INTO score (id, total) VALUES (1, 0) ON CONFLICT DO NOTHING;"
        )
        self.connection.commit()

    def get_total(self) -> int:
        """Returns the current running point total."""
        cursor = self.connection.execute("SELECT total FROM score WHERE id = 1;")
        return cursor.fetchone()[0]

    def award_points_flat(self, amount: int) -> None:
        """
        Awards a fixed point amount (ibadah, diary, study, trackers...).
        Negative or zero amounts are ignored — points never go down.
        """
        if amount <= 0:
            return
        self.connection.execute(
            "UPDATE score SET total = total + ? WHERE id = 1;", (amount,)
        )
        self.connection.commit()
        self.daily_stats.add_points_today(amount)

    def award_points(self, priority: int, kind: str = "shallow") -> None:
        """Adds points for completing a deep or shallow task of the given priority."""
        self.award_points_flat(self.PRIORITY_POINTS[kind].get(priority, 0))
