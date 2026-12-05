# study.py
# ─────────────────────────────────────────────────────────────
# PURPOSE: Manages study tracking.
#   - Subjects (theory or lab)
#   - Syllabus completion percentage
#   - CT marks (theory only, 3 slots, out of 20)
#   - Study sessions (manual hours + live timer)
#   - Points: 100 per 1% syllabus completed
# ─────────────────────────────────────────────────────────────

import sqlite3
from datetime import datetime, date, timedelta
from dataclasses import dataclass, field
from typing import List, Optional, Tuple


@dataclass
class Subject:
    id: int
    name: str
    is_lab: bool
    syllabus_pct: float        # 0.0 to 100.0
    ct1: Optional[float]
    ct2: Optional[float]
    ct3: Optional[float]
    total_hours: float         # all-time study hours

    def ct_display(self, ct: Optional[float]) -> str:
        return f"{ct:.1f}/20" if ct is not None else "--/20"


@dataclass
class StudySession:
    id: int
    subject_id: int
    hours: float
    logged_at: str
    is_live: bool              # True if logged via live timer


class StudyManager:
    """
    Manages all study tracking data.

    Tables:
        study_subjects  — subject definitions
        study_sessions  — individual study sessions
        live_timer      — tracks an active live timer (one at a time)
    """

    POINTS_PER_PCT = 100   # points per 1% syllabus completed

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection
        self._create_tables()

    def _create_tables(self) -> None:
        self.connection.executescript("""
            CREATE TABLE IF NOT EXISTS study_subjects (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                name         TEXT    NOT NULL,
                is_lab       INTEGER NOT NULL DEFAULT 0,
                syllabus_pct REAL    NOT NULL DEFAULT 0.0,
                ct1          REAL,
                ct2          REAL,
                ct3          REAL,
                created_at   TEXT    NOT NULL
            );

            CREATE TABLE IF NOT EXISTS study_sessions (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_id INTEGER NOT NULL,
                hours      REAL    NOT NULL,
                logged_at  TEXT    NOT NULL,
                is_live    INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (subject_id) REFERENCES study_subjects(id)
            );

            CREATE TABLE IF NOT EXISTS live_timer (
                id         INTEGER PRIMARY KEY CHECK (id = 1),
                subject_id INTEGER NOT NULL,
                started_at TEXT    NOT NULL
            );
        """)
        self.connection.commit()

    # ─────────────────────────────────────────────────────────
    # SUBJECTS
    # ─────────────────────────────────────────────────────────

    def add_subject(self, name: str, is_lab: bool = False) -> Subject:
        now = datetime.now().isoformat()
        cursor = self.connection.execute(
            "INSERT INTO study_subjects "
            "(name, is_lab, syllabus_pct, created_at) VALUES (?, ?, 0, ?);",
            (name.strip(), int(is_lab), now)
        )
        self.connection.commit()
        return Subject(
            id=cursor.lastrowid, name=name.strip(),
            is_lab=is_lab, syllabus_pct=0.0,
            ct1=None, ct2=None, ct3=None, total_hours=0.0
        )

    def get_subjects(self) -> List[Subject]:
        cursor = self.connection.execute("""
            SELECT
                s.id, s.name, s.is_lab, s.syllabus_pct,
                s.ct1, s.ct2, s.ct3,
                COALESCE(SUM(ss.hours), 0) AS total_hours
            FROM study_subjects s
            LEFT JOIN study_sessions ss ON ss.subject_id = s.id
            GROUP BY s.id
            ORDER BY s.created_at ASC;
        """)
        return [
            Subject(
                id=r[0], name=r[1], is_lab=bool(r[2]),
                syllabus_pct=r[3], ct1=r[4], ct2=r[5], ct3=r[6],
                total_hours=round(r[7], 2)
            )
            for r in cursor.fetchall()
        ]

    def delete_subject(self, subject_id: int) -> None:
        self.connection.execute(
            "DELETE FROM study_subjects WHERE id = ?;", (subject_id,)
        )
        self.connection.execute(
            "DELETE FROM study_sessions WHERE subject_id = ?;", (subject_id,)
        )
        self.connection.commit()

    def update_syllabus(
        self, subject_id: int, pct: float
    ) -> float:
        """
        Updates syllabus % and returns the DELTA points to award.
        Only awards points for NEW progress (not for going back).
        """
        old = self.connection.execute(
            "SELECT syllabus_pct FROM study_subjects WHERE id = ?;",
            (subject_id,)
        ).fetchone()[0]

        new_pct = max(0.0, min(100.0, pct))
        self.connection.execute(
            "UPDATE study_subjects SET syllabus_pct = ? WHERE id = ?;",
            (new_pct, subject_id)
        )
        self.connection.commit()

        delta = max(new_pct - old, 0.0)
        return delta * self.POINTS_PER_PCT

    def update_ct(
        self, subject_id: int, ct_num: int, mark: float
    ) -> None:
        """Updates a CT mark (ct_num: 1, 2, or 3)."""
        col = f"ct{ct_num}"
        mark = max(0.0, min(20.0, mark))
        self.connection.execute(
            f"UPDATE study_subjects SET {col} = ? WHERE id = ?;",
            (mark, subject_id)
        )
        self.connection.commit()

    # ─────────────────────────────────────────────────────────
    # STUDY SESSIONS
    # ─────────────────────────────────────────────────────────

    def log_hours(
        self, subject_id: int, hours: float, is_live: bool = False
    ) -> None:
        """Logs a study session."""
        self.connection.execute(
            "INSERT INTO study_sessions "
            "(subject_id, hours, logged_at, is_live) VALUES (?, ?, ?, ?);",
            (subject_id, round(hours, 2),
             datetime.now().isoformat(), int(is_live))
        )
        self.connection.commit()

    def get_hours_per_subject_last_7_days(
        self
    ) -> List[Tuple[str, float]]:
        """
        Returns (subject_name, total_hours) for the last 7 days,
        for the bar chart.
        """
        since = (date.today() - timedelta(days=6)).isoformat()
        cursor = self.connection.execute("""
            SELECT s.name, COALESCE(SUM(ss.hours), 0)
            FROM study_subjects s
            LEFT JOIN study_sessions ss
                ON ss.subject_id = s.id
                AND ss.logged_at >= ?
            GROUP BY s.id
            ORDER BY SUM(ss.hours) DESC;
        """, (since,))
        return [(r[0], round(r[1], 2)) for r in cursor.fetchall()]

    def get_daily_hours_last_7_days(self) -> List[Tuple[str, float]]:
        """
        Returns (date_str, total_hours) for the last 7 days,
        for the trend line.
        """
        today = date.today()
        days  = [today - timedelta(days=i) for i in range(6, -1, -1)]
        since = days[0].isoformat()

        cursor = self.connection.execute("""
            SELECT DATE(logged_at) as day, SUM(hours)
            FROM study_sessions
            WHERE logged_at >= ?
            GROUP BY day;
        """, (since,))
        existing = dict(cursor.fetchall())
        return [
            (d.isoformat(), round(existing.get(d.isoformat(), 0.0), 2))
            for d in days
        ]

    # ─────────────────────────────────────────────────────────
    # LIVE TIMER
    # ─────────────────────────────────────────────────────────

    def start_live_timer(self, subject_id: int) -> None:
        """Starts a live study timer for a subject."""
        now = datetime.now().isoformat()
        self.connection.execute("""
            INSERT INTO live_timer (id, subject_id, started_at)
            VALUES (1, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                subject_id = excluded.subject_id,
                started_at = excluded.started_at;
        """, (subject_id, now))
        self.connection.commit()

    def stop_live_timer(self) -> Optional[Tuple[int, float]]:
        """
        Stops the live timer, logs the session, and returns
        (subject_id, hours_studied). Returns None if no timer running.
        """
        row = self.connection.execute(
            "SELECT subject_id, started_at FROM live_timer WHERE id = 1;"
        ).fetchone()

        if not row:
            return None

        subject_id = row[0]
        started    = datetime.fromisoformat(row[1])
        hours      = (datetime.now() - started).total_seconds() / 3600

        self.log_hours(subject_id, hours, is_live=True)
        self.connection.execute("DELETE FROM live_timer WHERE id = 1;")
        self.connection.commit()

        return subject_id, round(hours, 2)

    def get_live_timer(self) -> Optional[Tuple[int, str]]:
        """Returns (subject_id, started_at) if a timer is running."""
        row = self.connection.execute(
            "SELECT subject_id, started_at FROM live_timer WHERE id = 1;"
        ).fetchone()
        return (row[0], row[1]) if row else None

    def get_live_elapsed(self) -> Optional[str]:
        """Returns a formatted elapsed time string e.g. '1h 23m'."""
        timer = self.get_live_timer()
        if not timer:
            return None
        started = datetime.fromisoformat(timer[1])
        elapsed = datetime.now() - started
        total_minutes = int(elapsed.total_seconds() // 60)
        h = total_minutes // 60
        m = total_minutes % 60
        return f"{h}h {m:02d}m" if h > 0 else f"{m}m"