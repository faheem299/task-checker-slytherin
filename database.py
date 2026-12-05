# database.py
# ─────────────────────────────────────────────────────────────
# PURPOSE: All database logic lives here.
# We use Python's built-in `sqlite3` module — no install needed.
# The DatabaseManager class wraps every SQL operation cleanly.
# ─────────────────────────────────────────────────────────────

import sqlite3
import os
from typing import List
from models import Task


class DatabaseManager:
    """
    Manages the SQLite database for tasks.

    On first launch:
      - Creates the database file (tasks.db) in the same folder.
      - Creates the 'tasks' table.
      - Inserts 3 sample tasks so the overlay isn't empty.

    On subsequent launches:
      - Reuses the existing database file.
    """

    DB_FILE = "tasks.db"  # SQLite saves everything in this single file

    def __init__(self) -> None:
        """Connect to the database and set up tables if needed."""
        # check_same_thread=False is needed because Qt may call DB from
        # a non-main thread in the future (safe for our read-heavy use case)
        self.connection = sqlite3.connect(self.DB_FILE, check_same_thread=False)
        self._create_table()
        self._seed_sample_data()

    def _create_table(self) -> None:
        """
        Creates the tasks table if it doesn't already exist.
        
        Schema:
            id            INTEGER  Primary key, auto-incremented.
            title         TEXT     Task description (required).
            priority      INTEGER  1=High, 2=Medium, 3=Low.
            completed     INTEGER  0=False, 1=True.
            duration_mins INTEGER  Optional duration in minutes (NULL = no timer).
            started_at    TEXT     ISO timestamp when timer started (NULL = not started).
            penalty_applied INTEGER 0=False, 1=True (prevents double penalty).
        """
        query = """
            CREATE TABLE IF NOT EXISTS tasks (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                title           TEXT    NOT NULL,
                priority        INTEGER NOT NULL DEFAULT 2,
                completed       INTEGER NOT NULL DEFAULT 0,
                duration_mins   INTEGER,
                started_at      TEXT,
                penalty_applied INTEGER NOT NULL DEFAULT 0
            );
        """
        self.connection.execute(query)
        self.connection.commit()
        self._migrate_add_timer_columns()

    def _migrate_add_timer_columns(self) -> None:
        """
        Safely adds timer columns to an existing tasks table.
        Uses ALTER TABLE only if the column doesn't already exist.
        Safe to call on every launch — silently skips if already present.
        """
        existing_columns = [
            row[1] for row in
            self.connection.execute("PRAGMA table_info(tasks);").fetchall()
        ]
        migrations = [
            ("duration_mins",    "ALTER TABLE tasks ADD COLUMN duration_mins INTEGER;"),
            ("started_at",       "ALTER TABLE tasks ADD COLUMN started_at TEXT;"),
            ("penalty_applied",  "ALTER TABLE tasks ADD COLUMN penalty_applied INTEGER NOT NULL DEFAULT 0;"),
        ]
        for col_name, sql in migrations:
            if col_name not in existing_columns:
                self.connection.execute(sql)
        self.connection.commit()

    def _seed_sample_data(self) -> None:
        """
        Inserts 3 example tasks ONLY if the table is currently empty.
        This prevents duplicate inserts on every app launch.
        """
        cursor = self.connection.execute("SELECT COUNT(*) FROM tasks;")
        count = cursor.fetchone()[0]

        # if count == 0:
        #     sample_tasks = [
        #         ("Feature Engineering", 1, 0),   # High priority, not done
        #         ("Train LightGBM",      1, 0),   # High priority, not done
        #         ("Portfolio Update",    2, 0),   # Medium priority, not done
        #     ]
        #     self.connection.executemany(
        #         "INSERT INTO tasks (title, priority, completed) VALUES (?, ?, ?);",
        #         sample_tasks
        #     )
        #     self.connection.commit()

    def get_top_tasks(self, limit: int = 10) -> List[Task]:
        """Fetches the top N tasks ordered by priority then completion."""
        query = """
            SELECT id, title, priority, completed,
                   duration_mins, started_at, penalty_applied
            FROM tasks
            ORDER BY priority ASC, completed ASC
            LIMIT ?;
        """
        cursor = self.connection.execute(query, (limit,))
        rows = cursor.fetchall()
        return [
            Task(
                id=row[0], title=row[1], priority=row[2],
                completed=bool(row[3]),
                duration_mins=row[4],
                started_at=row[5],
                penalty_applied=bool(row[6])
            )
            for row in rows
        ]

    def toggle_task(self, task_id: int) -> None:
        """
        Flips the completion status of a task (done ↔ not done).
        Useful for future click-to-complete feature.

        Args:
            task_id: The database ID of the task to toggle.
        """
        self.connection.execute(
            "UPDATE tasks SET completed = NOT completed WHERE id = ?;",
            (task_id,)
        )
        self.connection.commit()

    def add_task(self, title: str, priority: int = 2) -> None:
        """
        Adds a new task to the database.
        Prepared for future 'Add Task' UI expansion.

        Args:
            title:    Task description.
            priority: 1=High, 2=Medium, 3=Low.
        """
        self.connection.execute(
            "INSERT INTO tasks (title, priority, completed) VALUES (?, ?, 0);",
            (title, priority)
        )
        self.connection.commit()
    def delete_task(self, task_id: int) -> None:
        """
        Permanently removes a task from the database.
        Used when a task is marked complete and should disappear.

        Args:
            task_id: The database ID of the task to delete.
        """
        self.connection.execute(
            "DELETE FROM tasks WHERE id = ?;",
            (task_id,)
        )
        self.connection.commit()
    def start_task_timer(self, task_id: int) -> None:
        """
        Records the current timestamp as when the timer started.
        Called when the user sets a duration on a task.
        """
        from datetime import datetime
        now_str = datetime.now().isoformat()
        self.connection.execute(
            "UPDATE tasks SET started_at = ? WHERE id = ?;",
            (now_str, task_id)
        )
        self.connection.commit()

    def set_task_duration(self, task_id: int, duration_mins: int) -> None:
        """
        Sets the duration for a task and starts the timer immediately.

        Args:
            task_id      : The task to update.
            duration_mins: How many minutes allocated to this task.
        """
        from datetime import datetime
        now_str = datetime.now().isoformat()
        self.connection.execute(
            """UPDATE tasks
               SET duration_mins = ?, started_at = ?, penalty_applied = 0
               WHERE id = ?;""",
            (duration_mins, now_str, task_id)
        )
        self.connection.commit()

    def clear_task_timer(self, task_id: int) -> None:
        """Removes the timer from a task (resets duration and start time)."""
        self.connection.execute(
            """UPDATE tasks
               SET duration_mins = NULL, started_at = NULL, penalty_applied = 0
               WHERE id = ?;""",
            (task_id,)
        )
        self.connection.commit()
    def get_red_days(self, year: int, month: int) -> set:
        """Returns a set of day numbers marked red for a given month."""
        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS calendar_red_days (
                year  INTEGER NOT NULL,
                month INTEGER NOT NULL,
                day   INTEGER NOT NULL,
                PRIMARY KEY (year, month, day)
            );
        """)
        self.connection.commit()
        cursor = self.connection.execute(
            "SELECT day FROM calendar_red_days WHERE year = ? AND month = ?;",
            (year, month)
        )
        return set(row[0] for row in cursor.fetchall())

    def toggle_red_day(self, year: int, month: int, day: int) -> bool:
        """
        Toggles a day's red status.
        Returns True if day is now red, False if removed.
        """
        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS calendar_red_days (
                year  INTEGER NOT NULL,
                month INTEGER NOT NULL,
                day   INTEGER NOT NULL,
                PRIMARY KEY (year, month, day)
            );
        """)
        existing = self.connection.execute(
            "SELECT 1 FROM calendar_red_days "
            "WHERE year = ? AND month = ? AND day = ?;",
            (year, month, day)
        ).fetchone()

        if existing:
            self.connection.execute(
                "DELETE FROM calendar_red_days "
                "WHERE year = ? AND month = ? AND day = ?;",
                (year, month, day)
            )
            self.connection.commit()
            return False
        else:
            self.connection.execute(
                "INSERT INTO calendar_red_days (year, month, day) "
                "VALUES (?, ?, ?);",
                (year, month, day)
            )
            self.connection.commit()
            return True
    def close(self) -> None:
        """Closes the database connection. Called when the app exits."""
        self.connection.close()