# add_task.py
# ─────────────────────────────────────────────────────────────
# PURPOSE: Command-line tool to add tasks without opening the overlay.
# Run this from a terminal, or trigger it from a hotkey/shortcut.
# ─────────────────────────────────────────────────────────────

import sys
from database import DatabaseManager


def main() -> None:
    db = DatabaseManager()

    if len(sys.argv) >= 2:
        # Usage: python add_task.py "Task title" 1
        title = sys.argv[1]
        priority = int(sys.argv[2]) if len(sys.argv) >= 3 else 2
    else:
        # Interactive mode
        title = input("Task title: ").strip()
        priority_input = input("Priority (1=High, 2=Medium, 3=Low) [2]: ").strip()
        priority = int(priority_input) if priority_input else 2

    db.add_task(title, priority)
    print(f"✅ Added: '{title}' (priority {priority})")
    db.close()


if __name__ == "__main__":
    main()