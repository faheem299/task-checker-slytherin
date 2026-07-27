# trackers.py
# ─────────────────────────────────────────────────────────────
# PURPOSE: Tracks book pages read and work hours logged.
# Both follow the same pattern:
#   - Log entries with a timestamp and amount
#   - Daily totals for chart display
#   - Points awarded per unit
# ─────────────────────────────────────────────────────────────

import sqlite3
from datetime import date, timedelta
from typing import List, Tuple


class TrackerManager:
    """
    Manages two trackers:
      - Book pages : 10 points per page
      - Work time  : 100 points per hour (60 min),
                      50 points per 30 min block

    Both store raw log entries so daily totals can be
    computed flexibly for charts.
    """

    POINTS_PER_PAGE    = 10
    POINTS_PER_HOUR    = 100   # per 60 minutes
    POINTS_PER_HALF    = 50    # per 30 minutes

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection
        self._create_tables()

    def _create_tables(self) -> None:
        """
        Creates two log tables.

        book_pages_log:
            id       : auto pk
            day      : ISO date string
            pages    : number of pages logged in this entry
            logged_at: full ISO timestamp

        work_log:
            id        : auto pk
            day       : ISO date string
            minutes   : minutes logged in this entry
            logged_at : full ISO timestamp
        """
        self.connection.executescript("""
            CREATE TABLE IF NOT EXISTS book_pages_log (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                day       TEXT    NOT NULL,
                pages     INTEGER NOT NULL,
                logged_at TEXT    NOT NULL
            );

            CREATE TABLE IF NOT EXISTS work_log (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                day       TEXT    NOT NULL,
                minutes   INTEGER NOT NULL,
                logged_at TEXT    NOT NULL
            );
        """)
        self.connection.commit()

    # ─────────────────────────────────────────────────────────
    # BOOK PAGES
    # ─────────────────────────────────────────────────────────

    def log_pages(self, pages: int) -> int:
        """
        Logs a number of pages read right now.
        Returns the points awarded for this entry.

        Args:
            pages: Number of pages to add to today's total.
        """
        from datetime import datetime
        now = datetime.now()
        self.connection.execute(
            "INSERT INTO book_pages_log (day, pages, logged_at) VALUES (?, ?, ?);",
            (now.date().isoformat(), pages, now.isoformat())
        )
        self.connection.commit()
        return pages * self.POINTS_PER_PAGE

    def get_today_pages(self) -> int:
        """Returns total pages read today."""
        today = date.today().isoformat()
        cursor = self.connection.execute(
            "SELECT COALESCE(SUM(pages), 0) FROM book_pages_log WHERE day = ?;",
            (today,)
        )
        return cursor.fetchone()[0]

    def get_total_pages(self) -> int:
        """Returns all-time total pages read."""
        cursor = self.connection.execute(
            "SELECT COALESCE(SUM(pages), 0) FROM book_pages_log;"
        )
        return cursor.fetchone()[0]

    def get_pages_last_n_days(self, n: int = 7) -> List[Tuple[str, int]]:
        """
        Returns daily page totals for the last N days.
        Days with no entries show as 0.
        """
        today = date.today()
        days = [today - timedelta(days=i) for i in range(n - 1, -1, -1)]

        start = (today - timedelta(days=n - 1)).isoformat()
        cursor = self.connection.execute(
            "SELECT day, SUM(pages) FROM book_pages_log "
            "WHERE day >= ? GROUP BY day;",
            (start,)
        )
        existing = dict(cursor.fetchall())
        return [(d.isoformat(), existing.get(d.isoformat(), 0)) for d in days]

    # ─────────────────────────────────────────────────────────
    # WORK HOURS
    # ─────────────────────────────────────────────────────────

    def log_work(self, minutes: int) -> int:
        """
        Logs a work session by duration in minutes.
        Points: 100 per full 60-min block + 50 per leftover 30-min block.
        Returns total points awarded.

        Examples:
            90 min  → 1 full hour (100) + 1 half hour (50) = 150 pts
            45 min  → 0 full hours + 1 half hour (50) = 50 pts
            120 min → 2 full hours (200) = 200 pts
            20 min  → 0 pts (less than 30 min)

        Args:
            minutes: Total minutes worked in this session.
        """
        from datetime import datetime
        now = datetime.now()
        self.connection.execute(
            "INSERT INTO work_log (day, minutes, logged_at) VALUES (?, ?, ?);",
            (now.date().isoformat(), minutes, now.isoformat())
        )
        self.connection.commit()

        full_hours  = minutes // 60
        half_hours  = (minutes % 60) // 30
        points = (full_hours * self.POINTS_PER_HOUR) + (half_hours * self.POINTS_PER_HALF)
        return points

    def get_today_minutes(self) -> int:
        """Returns total minutes worked today."""
        today = date.today().isoformat()
        cursor = self.connection.execute(
            "SELECT COALESCE(SUM(minutes), 0) FROM work_log WHERE day = ?;",
            (today,)
        )
        return cursor.fetchone()[0]

    def get_work_last_n_days(self, n: int = 7) -> List[Tuple[str, int]]:
        """
        Returns daily work totals (in minutes) for the last N days.
        Days with no entries show as 0.
        """
        today = date.today()
        days = [today - timedelta(days=i) for i in range(n - 1, -1, -1)]

        start = (today - timedelta(days=n - 1)).isoformat()
        cursor = self.connection.execute(
            "SELECT day, SUM(minutes) FROM work_log "
            "WHERE day >= ? GROUP BY day;",
            (start,)
        )
        existing = dict(cursor.fetchall())
        return [(d.isoformat(), existing.get(d.isoformat(), 0)) for d in days]

    @staticmethod
    def minutes_to_label(minutes: int) -> str:
        """Converts raw minutes to a readable label e.g. '2h 30m'."""
        h = minutes // 60
        m = minutes % 60
        if h > 0 and m > 0:
            return f"{h}h {m}m"
        if h > 0:
            return f"{h}h"
        return f"{m}m"