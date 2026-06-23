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
            id        INTEGER  Primary key, auto-incremented.
            title     TEXT     Task description (required).
            priority  INTEGER  1=High, 2=Medium, 3=Low.
            completed INTEGER  SQLite stores booleans as 0 (False) or 1 (True).
        """
        query = """
            CREATE TABLE IF NOT EXISTS tasks (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                title     TEXT    NOT NULL,
                priority  INTEGER NOT NULL DEFAULT 2,
                completed INTEGER NOT NULL DEFAULT 0
            );
        """
        self.connection.execute(query)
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

    def get_top_tasks(self, limit: int = 3) -> List[Task]:
        """
        Fetches the top N tasks ordered by priority (1=highest).
        Incomplete tasks are shown first within the same priority.

        Args:
            limit: Maximum number of tasks to return (default 3).

        Returns:
            A list of Task dataclass instances.
        """
        query = """
            SELECT id, title, priority, completed
            FROM tasks
            ORDER BY priority ASC, completed ASC
            LIMIT ?;
        """
        cursor = self.connection.execute(query, (limit,))
        rows = cursor.fetchall()

        # Convert raw tuples → Task objects for clean usage in the UI
        return [Task(id=row[0], title=row[1], priority=row[2],
                     completed=bool(row[3])) for row in rows]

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
        

    def close(self) -> None:
        """Closes the database connection. Called when the app exits."""
        self.connection.close()