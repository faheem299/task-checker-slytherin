# journal.py
# ─────────────────────────────────────────────────────────────
# PURPOSE: Manages diary entries and thoughts/upcoming events.
#
# Diary:
#   - Each entry has a timestamp, title, and body text.
#   - Points: 50 base + 2 per line.
#   - Entries are permanent (no delete — it's a diary).
#
# Thoughts:
#   - Short notes/upcoming events.
#   - Running list, can be deleted individually.
#   - No points — just a mental release pad.
# ─────────────────────────────────────────────────────────────

import sqlite3
from datetime import datetime
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class DiaryEntry:
    id: int
    title: str
    body: str
    created_at: str       # ISO timestamp string

    def date_label(self) -> str:
        """Returns a readable date like 'Mon, 27 Jul 2026 — 14:32'."""
        dt = datetime.fromisoformat(self.created_at)
        return dt.strftime("%a, %d %b %Y — %H:%M")

    def points_value(self) -> int:
        """50 base + 2 per line."""
        lines = len([l for l in self.body.splitlines() if l.strip()])
        return 50 + (lines * 2)


@dataclass
class Thought:
    id: int
    content: str
    created_at: str

    def date_label(self) -> str:
        dt = datetime.fromisoformat(self.created_at)
        return dt.strftime("%d %b — %H:%M")


class JournalManager:
    """
    Manages diary entries and thoughts in the shared tasks.db.
    """

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection
        self._create_tables()

    def _create_tables(self) -> None:
        self.connection.executescript("""
            CREATE TABLE IF NOT EXISTS diary_entries (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                title      TEXT    NOT NULL DEFAULT '',
                body       TEXT    NOT NULL,
                created_at TEXT    NOT NULL
            );

            CREATE TABLE IF NOT EXISTS thoughts (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                content    TEXT    NOT NULL,
                created_at TEXT    NOT NULL
            );
        """)
        self.connection.commit()

    # ─────────────────────────────────────────────────────────
    # DIARY
    # ─────────────────────────────────────────────────────────

    def add_diary_entry(self, title: str, body: str) -> DiaryEntry:
        """
        Saves a new diary entry and returns it with its assigned ID.
        Points are calculated by the caller and awarded to PointsManager.
        """
        now = datetime.now().isoformat()
        cursor = self.connection.execute(
            "INSERT INTO diary_entries (title, body, created_at) VALUES (?, ?, ?);",
            (title.strip(), body.strip(), now)
        )
        self.connection.commit()
        entry = DiaryEntry(
            id=cursor.lastrowid,
            title=title.strip(),
            body=body.strip(),
            created_at=now
        )
        return entry

    def get_diary_entries(self, limit: int = 50) -> List[DiaryEntry]:
        """Returns diary entries newest first."""
        cursor = self.connection.execute(
            "SELECT id, title, body, created_at FROM diary_entries "
            "ORDER BY created_at DESC LIMIT ?;",
            (limit,)
        )
        return [
            DiaryEntry(id=r[0], title=r[1], body=r[2], created_at=r[3])
            for r in cursor.fetchall()
        ]

    # ─────────────────────────────────────────────────────────
    # THOUGHTS
    # ─────────────────────────────────────────────────────────

    def add_thought(self, content: str) -> Thought:
        """Adds a new thought to the running list."""
        now = datetime.now().isoformat()
        cursor = self.connection.execute(
            "INSERT INTO thoughts (content, created_at) VALUES (?, ?);",
            (content.strip(), now)
        )
        self.connection.commit()
        return Thought(id=cursor.lastrowid, content=content.strip(), created_at=now)

    def get_thoughts(self) -> List[Thought]:
        """Returns all thoughts, newest first."""
        cursor = self.connection.execute(
            "SELECT id, content, created_at FROM thoughts "
            "ORDER BY created_at DESC;"
        )
        return [
            Thought(id=r[0], content=r[1], created_at=r[2])
            for r in cursor.fetchall()
        ]

    def delete_thought(self, thought_id: int) -> None:
        """Permanently deletes a single thought."""
        self.connection.execute(
            "DELETE FROM thoughts WHERE id = ?;", (thought_id,)
        )
        self.connection.commit()