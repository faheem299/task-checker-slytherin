# main.py
# ─────────────────────────────────────────────────────────────
# PURPOSE: Application entry point.
# Creates the QApplication, initialises the database,
# shows the overlay window, and starts the event loop.
#
# Rule: main.py should do as little logic as possible.
# It wires things together and hands off to other modules.
# ─────────────────────────────────────────────────────────────

import sys
import traceback
from PyQt6.QtWidgets import QApplication, QMessageBox
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtCore import Qt

from database import DatabaseManager
from overlay_window import OverlayWindow


def _report_error(exc_type, exc, tb) -> None:
    """Shows the error instead of letting PyQt6 abort the whole overlay."""
    traceback.print_exception(exc_type, exc, tb)
    QMessageBox.warning(
        None, "Not saved",
        "That change may not have been saved (no internet is the usual cause).\n\n"
        f"{exc}")


def main() -> None:
    """
    Application entry function.

    Flow:
      1. Create QApplication  (required before any Qt widget).
      2. Connect to the shared Supabase database.
      3. Create and show the overlay window.
      4. Register Ctrl+Q shortcut to quit cleanly.
      5. Enter the Qt event loop (blocks until the app exits).
      6. Close the database connection on exit.
    """

    # ── 1. Qt Application ─────────────────────────────────────
    # sys.argv passes command-line arguments to Qt (needed even if empty)
    app = QApplication(sys.argv)

    # Prevent the app from quitting when the last *visible* window closes
    # (important for system-tray or always-on-top tools)
    app.setQuitOnLastWindowClosed(False)
    sys.excepthook = _report_error

    # ── 2. Database ───────────────────────────────────────────
    try:
        db = DatabaseManager()
    except Exception as e:
        QMessageBox.critical(None, "Can't reach the database", str(e))
        sys.exit(1)

    # ── 3. Overlay Window ─────────────────────────────────────
    window = OverlayWindow(db)
    window.show()

    # ── 4. Keyboard Shortcut: Ctrl+Q to quit ─────────────────
    quit_shortcut = QShortcut(QKeySequence("Ctrl+Q"), window)
    quit_shortcut.activated.connect(app.quit)

    # ── 5. Event Loop ─────────────────────────────────────────
    # app.exec() blocks here until the app is closed.
    exit_code = app.exec()

    # ── 6. Cleanup ────────────────────────────────────────────
    db.close()
    sys.exit(exit_code)


if __name__ == "__main__":
  main()