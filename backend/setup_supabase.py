# setup_supabase.py
# ─────────────────────────────────────────────────────────────
# PURPOSE: One-time move from tasks.db to Supabase.
#   1. Creates every table (by starting each manager, as the overlay does).
#   2. Copies all rows from tasks.db, keeping their ids.
#   3. Locks the tables to your account (supabase_security.sql).
#
# Run from the project folder:  python backend/setup_supabase.py
# tasks.db is only read, never changed — it stays as your backup.
# ─────────────────────────────────────────────────────────────

import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from database import DatabaseManager            # noqa: E402
from points import PointsManager                # noqa: E402
from ibadah import IbadahManager                # noqa: E402
from trackers import TrackerManager             # noqa: E402
from journal import JournalManager              # noqa: E402
from planner import PlannerManager              # noqa: E402
from money import MoneyManager                  # noqa: E402
from study import StudyManager                  # noqa: E402

SEEDED = {"score", "ibadah_definitions"}  # managers insert default rows into these


def main() -> None:
    db = DatabaseManager()
    for manager in (PointsManager, IbadahManager, TrackerManager, JournalManager,
                    PlannerManager, MoneyManager, StudyManager):
        manager(db.connection)
    db.get_red_days(2000, 1)  # creates calendar_red_days
    pg = db.connection

    pg_tables = {r[0] for r in pg.execute(
        "SELECT tablename FROM pg_tables WHERE schemaname = 'public';").fetchall()}
    for t in sorted(pg_tables - SEEDED):
        if pg.execute(f'SELECT 1 FROM "{t}" LIMIT 1;').fetchone():
            sys.exit(f"Supabase table '{t}' already has data, so nothing was copied "
                     "(this copy only runs once, to avoid overwriting phone changes).")

    src = sqlite3.connect(f"file:{os.path.join(ROOT, 'tasks.db')}?mode=ro", uri=True)
    pg.conn.autocommit = False  # all rows copy, or none do
    for (t,) in src.execute("SELECT name FROM sqlite_master "
                            "WHERE type = 'table' AND name != 'sqlite_sequence';"):
        if t not in pg_tables:
            print(f"skipped {t} (the app no longer uses it)")
            continue
        cols = [r[1] for r in src.execute(f'PRAGMA table_info("{t}");')]
        col_sql = ", ".join(f'"{c}"' for c in cols)
        rows = src.execute(f'SELECT {col_sql} FROM "{t}";').fetchall()
        if t in SEEDED:
            pg.execute(f'DELETE FROM "{t}";')
        pg.executemany(f'INSERT INTO "{t}" ({col_sql}) VALUES ({", ".join("?" * len(cols))});',
                       rows)
        if "id" in cols and pg.execute("SELECT pg_get_serial_sequence(?, 'id');",
                                       (t,)).fetchone()[0]:
            # next id continues after the copied ones
            pg.execute(f"SELECT setval(pg_get_serial_sequence(?, 'id'), MAX(id)) FROM \"{t}\";",
                       (t,))
        print(f"copied {len(rows):4d} rows  {t}")
    pg.conn.commit()
    pg.conn.autocommit = True

    with open(os.path.join(ROOT, "backend", "supabase_security.sql"), encoding="utf-8") as f:
        pg.executescript(f.read())
    print("tables locked to your account - done.")
    db.close()


if __name__ == "__main__":
    main()
