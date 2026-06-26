# ibadah.py
# ─────────────────────────────────────────────────────────────
# PURPOSE: Tracks daily ibadah (zikr) progress.
# Four fixed daily targets reset at midnight.
# Progress persists across app restarts within the same day.
# Penalties deducted at midnight for anything not completed.
# ─────────────────────────────────────────────────────────────

import sqlite3
from datetime import date
from dataclasses import dataclass
from typing import List


@dataclass
class IbadahItem:
    """
    Represents one daily ibadah target.

    Attributes:
        id         : Database row ID.
        name       : Display name shown on the panel.
        target     : Total count required to complete (e.g. 5000).
        progress   : How many have been done today so far.
        points     : Points awarded on full completion.
        completed  : True if progress >= target.
    """
    id: int
    name: str
    target: int
    progress: int
    points: int
    completed: bool

    def fraction(self) -> float:
        """Returns completion as 0.0–1.0 for the progress bar."""
        return min(self.progress / self.target, 1.0)

    def remaining(self) -> int:
        """How many left to reach the target."""
        return max(self.target - self.progress, 0)


class IbadahManager:
    """
    Manages the four daily ibadah targets.

    Tables:
        ibadah_definitions  — the four fixed items (name, target, points)
        ibadah_progress     — one row per item per day (tracks today's count)
        ibadah_penalty_log  — prevents double-penalizing same item same day
    """

    # The four fixed daily items — defined once, never change at runtime
    DEFAULT_ITEMS = [
        ("Istigfar",                5000, 1000),
        ("Darud",                    100, 1000),
        ("Big Zikr",                 100, 1000),
        ("Subhanallahi Wa Bihamdihi", 100,  500),
    ]

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection
        self._create_tables()
        self._seed_definitions()

    def _create_tables(self) -> None:
        """Creates all three ibadah tables if they don't exist."""
        self.connection.executescript("""
            CREATE TABLE IF NOT EXISTS ibadah_definitions (
                id     INTEGER PRIMARY KEY AUTOINCREMENT,
                name   TEXT    NOT NULL,
                target INTEGER NOT NULL,
                points INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS ibadah_progress (
                ibadah_id INTEGER NOT NULL,
                day       TEXT    NOT NULL,
                progress  INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (ibadah_id, day)
            );

            CREATE TABLE IF NOT EXISTS ibadah_penalty_log (
                ibadah_id    INTEGER NOT NULL,
                penalty_date TEXT    NOT NULL,
                PRIMARY KEY  (ibadah_id, penalty_date)
            );
        """)
        self.connection.commit()

    def _seed_definitions(self) -> None:
        """
        Inserts the four fixed ibadah items only if the table is empty.
        This only ever runs once — on first launch.
        """
        cursor = self.connection.execute(
            "SELECT COUNT(*) FROM ibadah_definitions;"
        )
        if cursor.fetchone()[0] == 0:
            self.connection.executemany(
                "INSERT INTO ibadah_definitions (name, target, points) "
                "VALUES (?, ?, ?);",
                self.DEFAULT_ITEMS
            )
            self.connection.commit()

    def get_today_items(self) -> List[IbadahItem]:
        """
        Returns all four ibadah items with today's progress filled in.
        Items with no progress row yet show as 0.
        """
        today = date.today().isoformat()

        cursor = self.connection.execute("""
            SELECT
                d.id,
                d.name,
                d.target,
                COALESCE(p.progress, 0) AS progress,
                d.points
            FROM ibadah_definitions d
            LEFT JOIN ibadah_progress p
                ON d.id = p.ibadah_id AND p.day = ?
            ORDER BY d.id;
        """, (today,))

        rows = cursor.fetchall()
        return [
            IbadahItem(
                id=row[0],
                name=row[1],
                target=row[2],
                progress=row[3],
                points=row[4],
                completed=(row[3] >= row[2])
            )
            for row in rows
        ]

    def add_progress(self, ibadah_id: int, amount: int) -> IbadahItem:
        """
        Adds `amount` to today's progress for a given ibadah item.
        Progress is capped at the target (can't go over).
        Returns the updated IbadahItem.

        Args:
            ibadah_id : The ID of the ibadah item to update.
            amount    : How many to add (e.g. user types 200).
        """
        today = date.today().isoformat()

        # Fetch current state
        cursor = self.connection.execute(
            "SELECT target, points FROM ibadah_definitions WHERE id = ?;",
            (ibadah_id,)
        )
        row = cursor.fetchone()
        target, points = row[0], row[1]

        cursor2 = self.connection.execute(
            "SELECT progress FROM ibadah_progress WHERE ibadah_id = ? AND day = ?;",
            (ibadah_id, today)
        )
        existing = cursor2.fetchone()
        current_progress = existing[0] if existing else 0

        # Cap at target
        new_progress = min(current_progress + amount, target)

        self.connection.execute("""
            INSERT INTO ibadah_progress (ibadah_id, day, progress)
            VALUES (?, ?, ?)
            ON CONFLICT(ibadah_id, day)
            DO UPDATE SET progress = excluded.progress;
        """, (ibadah_id, today, new_progress))
        self.connection.commit()

        return IbadahItem(
            id=ibadah_id,
            name="",  # caller doesn't need name here
            target=target,
            progress=new_progress,
            points=points,
            completed=(new_progress >= target)
        )

    def apply_midnight_penalties(self) -> List[tuple]:
        """
        At midnight: for any ibadah item not fully completed today,
        deducts its full point value once (logged to prevent repeats).

        Returns:
            List of (ibadah_id, points_deducted) for each penalized item.
        """
        today = date.today().isoformat()
        items = self.get_today_items()
        penalized = []

        for item in items:
            if item.completed:
                continue

            # Check if already penalized today
            existing = self.connection.execute(
                "SELECT 1 FROM ibadah_penalty_log "
                "WHERE ibadah_id = ? AND penalty_date = ?;",
                (item.id, today)
            ).fetchone()

            if existing is None:
                self.connection.execute(
                    "INSERT INTO ibadah_penalty_log (ibadah_id, penalty_date) "
                    "VALUES (?, ?);",
                    (item.id, today)
                )
                penalized.append((item.id, item.points))

        self.connection.commit()
        return penalized