# overlay_window.py
# ─────────────────────────────────────────────────────────────
# PURPOSE: Defines the main overlay window and all its widgets.
# This is the visual heart of the application.
#
# Key PyQt6 concepts used here:
#   - QWidget          : Base class for all windows/panels.
#   - Qt.WindowType    : Flags that control window behavior.
#   - QPainter         : Draws custom shapes (rounded rect, glow).
#   - QTimer           : Fires a signal every N milliseconds.
#   - QVBoxLayout      : Stacks widgets vertically.
# ─────────────────────────────────────────────────────────────

from __future__ import annotations
from task_timer_widget import TaskTimerRow
from trackers import TrackerManager
from ibadah import IbadahManager
from ibadah_widget import IbadahSectionWidget
from tracker_popup import BookPagesPopup, WorkHoursPopup
from typing import List, Tuple
from journal import JournalManager
from journal_popups import DiaryPopup, ThoughtsPopup
from PyQt6.QtCore import (
    Qt, QTimer, QPoint, QRect, QRectF,
    QPropertyAnimation, QEasingCurve
)
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QApplication, QSizePolicy,
    QLineEdit, QPushButton,
    QGraphicsOpacityEffect
)
from points import PointsManager
from datetime import datetime, date, time as dt_time
import sys
from datetime import datetime, time as dt_time
from typing import List
from trackers import TrackerManager
from tracker_popup import BookPagesPopup, WorkHoursPopup

from PyQt6.QtCore import (
    Qt, QTimer, QPoint, QRect,QRectF
)
from PyQt6.QtGui import (
    QColor, QPainter, QPen, QBrush,
    QLinearGradient, QFont, QPainterPath,
    QFontDatabase
)
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QApplication, QSizePolicy,
    QLineEdit, QPushButton
)

from database import DatabaseManager
from models import Task


# ── Palette ───────────────────────────────────────────────────
#Every color is defined once here so changing the theme is easy.
EMERALD       = QColor(80, 200, 120)       # Primary accent — Slytherin green
EMERALD_DIM   = QColor(80, 200, 120, 100)  # Translucent version for glows
EMERALD_GLOW  = QColor(80, 200, 120, 30)   # Very faint glow behind panel
BG_PANEL      = QColor(12, 18, 14, 210)    # Near-black dark green tint, semi-transparent
BG_INNER      = QColor(20, 30, 22, 180)    # Slightly lighter inner sections
TEXT_PRIMARY   = QColor(220, 255, 230)     # Soft white-green for main text
TEXT_SECONDARY = QColor(140, 180, 150)     # Muted green for labels
BORDER_COLOR   = QColor(80, 200, 120, 60)  # Faint emerald border
PROGRESS_BG    = QColor(30, 45, 35, 200)   # Progress bar track
BLUE_ACCENT = QColor(80, 160, 255)

class OverlayWindow(QWidget):
    """
    The main transparent overlay widget.

    Behavior:
      - Frameless (no title bar, no system borders).
      - Transparent window background (the panel is drawn manually).
      - Always on top of the desktop, but below normal windows.
      - Does NOT appear in the taskbar.
      - Positioned in the bottom-right corner.
      - Draggable so you can reposition during development.
    """
    def _update_tracker_display(self) -> None:
        """Refreshes the today counts on both tracker rows."""
        pages = self.trackers.get_today_pages()
        minutes = self.trackers.get_today_minutes()
        self.lbl_book_count.setText(f"{pages}p")
        self.lbl_work_count.setText(
            TrackerManager.minutes_to_label(minutes) if minutes > 0 else "0m"
        )

    def _toggle_book_input(self) -> None:
        visible = self.input_book.isVisible()
        self.input_book.setVisible(not visible)
        if not visible:
            self.input_book.clear()
            self.input_book.setFocus()

    def _submit_book_pages(self) -> None:
        text = self.input_book.text().strip()
        if text.isdigit() and int(text) > 0:
            pages = int(text)
            points = self.trackers.log_pages(pages)
            self.db.connection.execute(
                "UPDATE score SET total = total + ? WHERE id = 1;", (points,)
            )
            self.db.connection.commit()
            self.points.daily_stats.add_points_today(points)
            self._update_tracker_display()
            self._update_points_display()
        self.input_book.clear()
        self.input_book.setVisible(False)

    def _open_book_chart(self) -> None:
        data = self.trackers.get_pages_last_n_days(7)
        self._book_popup = BookPagesPopup(data)
        self._book_popup.show()

    def _toggle_work_input(self) -> None:
        visible = self.input_work.isVisible()
        self.input_work.setVisible(not visible)
        if not visible:
            self.input_work.clear()
            self.input_work.setFocus()

    def _submit_work_minutes(self) -> None:
        text = self.input_work.text().strip()
        if text.isdigit() and int(text) > 0:
            minutes = int(text)
            points = self.trackers.log_work(minutes)
            if points > 0:
                self.db.connection.execute(
                    "UPDATE score SET total = total + ? WHERE id = 1;", (points,)
                )
                self.db.connection.commit()
                self.points.daily_stats.add_points_today(points)
            self._update_tracker_display()
            self._update_points_display()
        self.input_work.clear()
        self.input_work.setVisible(False)

    def _open_work_chart(self) -> None:
        data = self.trackers.get_work_last_n_days(7)
        self._work_popup = WorkHoursPopup(data)
        self._work_popup.show()
    PANEL_WIDTH  = 600   # px — fixed width of the overlay panel
    PANEL_HEIGHT = 900   # px — fixed height (auto-adjusts with content)
    MARGIN       = 20    # px — gap from screen edge

    def __init__(self, db: DatabaseManager) -> None:
        super().__init__()
        self.db = db
        self.points = PointsManager(db.connection)
        self.ibadah = IbadahManager(db.connection)   # shares the same SQLite connection
        self.trackers = TrackerManager(db.connection)
        self.journal        = JournalManager(db.connection)
        self._diary_popup   = None
        self._thoughts_popup = None
        self._book_popup = None    # holds popup instance when open
        self._work_popup = None
        self.stats_popup = None
        # Tracks the last date we checked for midnight penalties,
        # so we only run the penalty check once per day rollover
        self._last_checked_date = date.today()
        # ── Track mouse position for drag-to-move ──────────────
        self._drag_pos: QPoint | None = None

        self._setup_window_flags()
        self._setup_geometry()
        self._build_ui()
        self._start_timer()

        

        # Initial data load
        QTimer.singleShot(100, self._refresh)

    def _update_points_display(self) -> None:
        """Refreshes the points label with the current total."""
        total = self.points.get_total()
        self.lbl_points.setText(str(total))
        # Optional: color feedback — green if positive, dim red if negative
        color = EMERALD if total >= 0 else QColor(220, 90, 90)
        self.lbl_points.setStyleSheet(
            f"color: rgba({color.red()},{color.green()},{color.blue()},{color.alpha()});"
            f"font-size: 11pt; font-weight: bold; background: transparent;"
        )
    # ─────────────────────────────────────────────────────────
    # WINDOW CONFIGURATION
    # ─────────────────────────────────────────────────────────

    def _setup_window_flags(self) -> None:
        """
        Configures window behavior flags.

        Flag breakdown:
          FramelessWindowHint  → removes title bar and system borders
          WindowStaysOnTopHint → keeps overlay above the desktop icon layer
          Tool                 → hides window from the taskbar (Windows-specific)
          WindowTransparentForInput (NOT set) → we still want mouse events
          WA_TranslucentBackground → makes the Qt window itself transparent
                                     so we can draw our custom panel shape
        """
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint 
            #Qt.WindowType.WindowStaysOnTopHint |
            #Qt.WindowType.Tool                  # Hides from taskbar on Windows
        )
        # This attribute tells Qt: "the window background is transparent;
        # I'll draw everything myself in paintEvent."
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def _setup_geometry(self) -> None:
        """Positions the window in the bottom-right corner of the primary screen."""
        screen = QApplication.primaryScreen()
        screen_rect = screen.availableGeometry()  # excludes taskbar area

        x = screen_rect.right()  - self.PANEL_WIDTH  - self.MARGIN
        y = screen_rect.bottom() - self.PANEL_HEIGHT - self.MARGIN

        self.setGeometry(x, y, self.PANEL_WIDTH, self.PANEL_HEIGHT)
        self.setFixedSize(self.PANEL_WIDTH, self.PANEL_HEIGHT)

    # ─────────────────────────────────────────────────────────
    # UI CONSTRUCTION
    # ─────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        """
        Constructs all child widgets and lays them out.
        The layout is: outer padding → VBox → sections stacked top to bottom.
        """
        # Outer layout provides internal padding inside the rounded panel
        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 16, 18, 16)
        outer.setSpacing(10)

        # ── Header ──────────────────────────────────────────
        self.lbl_header = self._make_label(
            "⬡  Today's Quest",
            font_size=16,
            color=EMERALD,
            bold=True
        )
        outer.addWidget(self.lbl_header)

        # ── Time Section ────────────────────────────────────
        outer.addWidget(self._divider())

        self.lbl_time = self._make_label(
            "--:--",
            font_size=26,
            color=TEXT_PRIMARY,
            bold=True
        )
        self.lbl_time.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outer.addWidget(self.lbl_time)

        # ── Points Row ─────────────────────────────────────
        row_points = QHBoxLayout()
        lbl_points_caption = self._make_label("Points", 9, TEXT_SECONDARY)
        self.lbl_points = self._make_label("0", 11, EMERALD, bold=True)
        self.lbl_points.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        self.btn_stats = QPushButton("📊")
        self.btn_stats.setFixedSize(22, 20)
        self.btn_stats.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_stats.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                font-size: 11pt;
            }
            QPushButton:hover {
                background: rgba(80, 200, 120, 40);
                border-radius: 4px;
            }
        """)
        self.btn_stats.clicked.connect(self._open_stats_popup)

        row_points.addWidget(lbl_points_caption)
        row_points.addStretch()
        row_points.addWidget(self.lbl_points)
        row_points.addWidget(self.btn_stats)
        outer.addLayout(row_points)

        # Row: "Day Progress" label + percentage
        row_progress_label = QHBoxLayout()
        self.lbl_progress_text = self._make_label("Day Progress", 11, TEXT_SECONDARY)
        self.lbl_progress_pct  = self._make_label("0%", 11, EMERALD, bold=True)
        self.lbl_progress_pct.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        row_progress_label.addWidget(self.lbl_progress_text)
        row_progress_label.addWidget(self.lbl_progress_pct)
        outer.addLayout(row_progress_label)

        # Custom progress bar (we draw it in a subclass widget)
        self.progress_bar = DayProgressBar(self)
        self.progress_bar.setFixedHeight(10)
        self.progress_bar.setMinimumWidth(200)
        self.progress_bar.setSizePolicy(
        QSizePolicy.Policy.Expanding,
        QSizePolicy.Policy.Fixed
        )
        outer.addWidget(self.progress_bar)

        # Remaining time row
        row_remaining = QHBoxLayout()
        lbl_rem_caption = self._make_label("Time Remaining", 11, TEXT_SECONDARY)
        self.lbl_remaining = self._make_label("--h --m", 11, TEXT_PRIMARY, bold=True)
        self.lbl_remaining.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        row_remaining.addWidget(lbl_rem_caption)
        row_remaining.addWidget(self.lbl_remaining)
        outer.addLayout(row_remaining)

        # ── Tasks Section ────────────────────────────────────
        # ── Tasks Section ────────────────────────────────────
        outer.addWidget(self._divider())

        row_tasks_header = QHBoxLayout()
        lbl_tasks_header = self._make_label("⚡  Tasks", 12, EMERALD, bold=True)
        self.btn_add_task = QPushButton("+")
        self.btn_add_task.setFixedSize(22, 22)
        self.btn_add_task.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_add_task.setStyleSheet(f"""
            QPushButton {{
                color: rgb(220, 255, 230);
                background: rgba(80, 200, 120, 40);
                border: 1px solid rgba(80, 200, 120, 100);
                border-radius: 10px;
                font-weight: bold;
                font-size: 12pt;
            }}
            QPushButton:hover {{
                background: rgba(80, 200, 120, 80);
            }}
        """)
        self.btn_add_task.clicked.connect(self._toggle_add_input)
        row_tasks_header.addWidget(lbl_tasks_header)
        row_tasks_header.addStretch()
        row_tasks_header.addWidget(self.btn_add_task)
        outer.addLayout(row_tasks_header)

        # We store task label references so _refresh() can update them
        # Three TaskTimerRow widgets replace the plain QLabels
        self._task_rows: List[TaskTimerRow] = []
        self._current_tasks: List[Task] = []

        for _ in range(10):
            row = TaskTimerRow(
                on_click    = self._on_task_completed,
                on_set_time = self._on_set_task_time,
                on_penalty  = self._on_timer_penalty
            )
            self._task_rows.append(row)
            outer.addWidget(row)

        # ── New Task Input (hidden by default) ────────────────
        self.input_new_task = QLineEdit()
        self.input_new_task.setPlaceholderText("Type task, press Enter...")
        self.input_new_task.setStyleSheet("""
            QLineEdit {
                color: rgb(220, 255, 230);
                background: rgba(20, 30, 22, 200);
                border: 1px solid rgba(80, 200, 120, 80);
                border-radius: 6px;
                padding: 4px 8px;
                font-size: 9pt;
            }
        """)
        self.input_new_task.setVisible(False)   # hidden until "+" is clicked
        self.input_new_task.returnPressed.connect(self._submit_new_task)
        outer.addWidget(self.input_new_task)

        # Spacer pushes everything up if there's leftover space
        outer.addStretch()
        # ── Trackers Section ──────────────────────────────────
        outer.addWidget(self._divider())

        # ── Book Pages row ────────────────────────────────────
        row_book = QHBoxLayout()
        lbl_book = self._make_label("📚  Pages today", 9, TEXT_SECONDARY)

        self.lbl_book_count = self._make_label("0", 9, EMERALD, bold=True)
        self.lbl_book_count.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )

        self.btn_book_add = QPushButton("+")
        self.btn_book_add.setFixedSize(20, 20)
        self.btn_book_add.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_book_add.setStyleSheet("""
            QPushButton {
                color: rgb(255,200,80);
                background: rgba(255,200,80,30);
                border: 1px solid rgba(255,200,80,80);
                border-radius: 10px;
                font-weight: bold; font-size: 11pt;
            }
            QPushButton:hover { background: rgba(255,200,80,60); }
        """)
        self.btn_book_add.clicked.connect(self._toggle_book_input)

        self.btn_book_chart = QPushButton("📊")
        self.btn_book_chart.setFixedSize(22, 20)
        self.btn_book_chart.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_book_chart.setStyleSheet(
            "QPushButton { background: transparent; border: none; font-size: 10pt; }"
            "QPushButton:hover { background: rgba(255,200,80,30); border-radius: 4px; }"
        )
        self.btn_book_chart.clicked.connect(self._open_book_chart)

        row_book.addWidget(lbl_book)
        row_book.addStretch()
        row_book.addWidget(self.lbl_book_count)
        row_book.addWidget(self.btn_book_add)
        row_book.addWidget(self.btn_book_chart)
        outer.addLayout(row_book)

        # Hidden page input
        self.input_book = QLineEdit()
        self.input_book.setPlaceholderText("Pages read (e.g. 25), then Enter...")
        self.input_book.setStyleSheet("""
            QLineEdit {
                color: rgb(255,200,80);
                background: rgba(20,30,22,200);
                border: 1px solid rgba(255,200,80,80);
                border-radius: 5px;
                padding: 3px 7px;
                font-size: 9pt;
            }
        """)
        self.input_book.setVisible(False)
        self.input_book.returnPressed.connect(self._submit_book_pages)
        outer.addWidget(self.input_book)

        # ── Work Hours row ─────────────────────────────────────
        row_work = QHBoxLayout()
        lbl_work = self._make_label("💼  Work today", 9, TEXT_SECONDARY)

        self.lbl_work_count = self._make_label("0m", 9, BLUE_ACCENT, bold=True)
        self.lbl_work_count.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )

        self.btn_work_add = QPushButton("+")
        self.btn_work_add.setFixedSize(20, 20)
        self.btn_work_add.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_work_add.setStyleSheet("""
            QPushButton {
                color: rgb(80,160,255);
                background: rgba(80,160,255,30);
                border: 1px solid rgba(80,160,255,80);
                border-radius: 10px;
                font-weight: bold; font-size: 11pt;
            }
            QPushButton:hover { background: rgba(80,160,255,60); }
        """)
        self.btn_work_add.clicked.connect(self._toggle_work_input)

        self.btn_work_chart = QPushButton("📊")
        self.btn_work_chart.setFixedSize(22, 20)
        self.btn_work_chart.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_work_chart.setStyleSheet(
            "QPushButton { background: transparent; border: none; font-size: 10pt; }"
            "QPushButton:hover { background: rgba(80,160,255,30); border-radius: 4px; }"
        )
        self.btn_work_chart.clicked.connect(self._open_work_chart)

        row_work.addWidget(lbl_work)
        row_work.addStretch()
        row_work.addWidget(self.lbl_work_count)
        row_work.addWidget(self.btn_work_add)
        row_work.addWidget(self.btn_work_chart)
        outer.addLayout(row_work)

        # Hidden work input
        self.input_work = QLineEdit()
        self.input_work.setPlaceholderText("Minutes worked (e.g. 90), then Enter...")
        self.input_work.setStyleSheet("""
            QLineEdit {
                color: rgb(80,160,255);
                background: rgba(20,30,22,200);
                border: 1px solid rgba(80,160,255,80);
                border-radius: 5px;
                padding: 3px 7px;
                font-size: 9pt;
            }
        """)
        self.input_work.setVisible(False)
        self.input_work.returnPressed.connect(self._submit_work_minutes)
        outer.addWidget(self.input_work)

        # ── Ibadah Section ───────────────────────────────────
        outer.addWidget(self._divider())

        self.ibadah_section = IbadahSectionWidget(
            ibadah_manager=self.ibadah,
            points_manager=self.points,
            daily_stats=self.points.daily_stats,
            on_points_changed=self._update_points_display
        )
        outer.addWidget(self.ibadah_section)

        # ── Journal & Thoughts buttons ────────────────────────
        outer.addWidget(self._divider())

        row_journal = QHBoxLayout()

        self.btn_diary = QPushButton("📔  Diary")
        self.btn_diary.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_diary.setStyleSheet("""
            QPushButton {
                color: rgb(220,255,230);
                background: rgba(80,200,120,30);
                border: 1px solid rgba(80,200,120,80);
                border-radius: 8px;
                padding: 5px 12px;
                font-size: 9pt;
                font-weight: bold;
            }
            QPushButton:hover { background: rgba(80,200,120,60); }
        """)
        self.btn_diary.clicked.connect(self._open_diary)

        self.btn_thoughts = QPushButton("💭  Thoughts")
        self.btn_thoughts.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_thoughts.setStyleSheet("""
            QPushButton {
                color: rgb(220,255,230);
                background: rgba(80,160,255,20);
                border: 1px solid rgba(80,160,255,60);
                border-radius: 8px;
                padding: 5px 12px;
                font-size: 9pt;
                font-weight: bold;
            }
            QPushButton:hover { background: rgba(80,160,255,50); }
        """)
        self.btn_thoughts.clicked.connect(self._open_thoughts)

        row_journal.addWidget(self.btn_diary)
        row_journal.addStretch()
        row_journal.addWidget(self.btn_thoughts)
        outer.addLayout(row_journal)


        # ── Footer ───────────────────────────────────────────
        self.lbl_footer = self._make_label(
            "▸ Press Ctrl+Q to quit",
            font_size=7,
            color=QColor(80, 120, 90, 160)
        )
        self.lbl_footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outer.addWidget(self.lbl_footer)

    # ─────────────────────────────────────────────────────────
    # DATA REFRESH  (called every 60 seconds by QTimer)
    # ─────────────────────────────────────────────────────────

    def _refresh(self) -> None:
        try:
            now = datetime.now()
            today = now.date()

        # ── Midnight rollover check ───────────────────────────
            if today != self._last_checked_date:
                self.points.apply_midnight_penalties()
                ibadah_penalties = self.ibadah.apply_midnight_penalties()
                for ibadah_id, points_amount in ibadah_penalties:
                    self.db.connection.execute(
                        "UPDATE score SET total = total - ? WHERE id = 1;",
                        (points_amount,)
                    )
                    self.points.daily_stats.add_points_today(-points_amount)
                if ibadah_penalties:
                    self.db.connection.commit()
                self._last_checked_date = today

        # ── Current time ──────────────────────────────────────
            self.lbl_time.setText(now.strftime("%H:%M"))

        # ── Day progress ──────────────────────────────────────
            seconds_elapsed = (now.hour * 3600) + (now.minute * 60) + now.second
            pct = seconds_elapsed / 86400.0
            pct_display = int(pct * 100)
            self.lbl_progress_pct.setText(f"{pct_display}%")
            self.progress_bar.set_progress(pct)

        # ── Remaining time ────────────────────────────────────
            seconds_remaining = 86400 - seconds_elapsed
            hours_left   = seconds_remaining // 3600
            minutes_left = (seconds_remaining % 3600) // 60
            self.lbl_remaining.setText(f"{hours_left}h {minutes_left:02d}m")

        # ── Tasks ─────────────────────────────────────────────
            self._current_tasks = self.db.get_top_tasks(limit=10)
            for i, row in enumerate(self._task_rows):
                task = self._current_tasks[i] if i < len(self._current_tasks) else None
                row.load_task(task)

        # Tick timers
            for row in self._task_rows:
                row.tick()

        # ── Ibadah ────────────────────────────────────────────
            self.ibadah_section.refresh()

        # ── Points ────────────────────────────────────────────
            self._update_tracker_display()
            self._update_points_display()

        except Exception as e:
            import traceback
            print(f"[_refresh ERROR] {e}")
            traceback.print_exc()

            

    # ─────────────────────────────────────────────────────────
    # TIMER
    # ─────────────────────────────────────────────────────────
    def _on_task_completed(self, task_id: int) -> None:
        """
        Called when user clicks a task title to complete it.
        Finds the matching task row, awards points, fades and deletes.
        """
        # Find the task object by ID
        task = next((t for t in self._current_tasks if t.id == task_id), None)
        if task is None:
            return

        # Find the row widget
        row = next(
            (r for r in self._task_rows if r.task and r.task.id == task_id),
            None
        )
        if row is None or getattr(row, "_is_fading", False):
            return

        row._is_fading = True

        # Award points and update daily stats
        self.points.award_points(task.priority)
        self._update_points_display()

        # Fade out the row then delete from DB
        self._fade_out_and_delete(row.lbl_title, task_id)

    def _on_set_task_time(self, task_id: int, duration_mins: int) -> None:
        """
        Called when user sets a duration on a task via the ⏱ input.
        Saves to DB and refreshes the row immediately.
        """
        self.db.set_task_duration(task_id, duration_mins)
        self._refresh()

    def _on_timer_penalty(self, task_id: int, points: int) -> None:
        """
        Called by TaskTimerRow when a task's timer expires.
        Deducts points once and marks penalty as applied in DB.
        """
        self.db.mark_timer_penalty_applied(task_id)
        # Deduct directly (negative award)
        self.db.connection.execute(
            "UPDATE score SET total = total - ? WHERE id = 1;", (points,)
        )
        self.db.connection.commit()
        self.points.daily_stats.add_points_today(-points)
        self._update_points_display()
        
    def _open_stats_popup(self) -> None:
        """
        Opens the weekly bar chart popup window.
        Fetches the last 7 days of net points fresh each time it's opened.
        """
        daily_data = self.points.daily_stats.get_last_n_days(7)
        self.stats_popup = WeeklyStatsPopup(daily_data)
        self.stats_popup.show()

    def _fade_out_and_delete(self, label: QLabel, task_id: int) -> None:
        """
        Animates a task label's opacity from 1.0 → 0.0 over 350ms,
        then deletes the task from the database and refreshes the panel.
        """
        effect = QGraphicsOpacityEffect(label)
        label.setGraphicsEffect(effect)

        animation = QPropertyAnimation(effect, b"opacity")
        animation.setDuration(350)              # milliseconds
        animation.setStartValue(1.0)
        animation.setEndValue(0.0)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)

        # Keep a reference so Python's garbage collector doesn't kill
        # the animation mid-flight (Qt animations need to be held onto)
        self._active_animation = animation

        def on_finished() -> None:
            self.db.delete_task(task_id)
            label._is_fading = False
            label.setGraphicsEffect(None)   # reset for reuse
            self._refresh()

        animation.finished.connect(on_finished)
        animation.start()

    def _toggle_add_input(self) -> None:
        """Shows or hides the 'add task' text field when '+' is clicked."""
        is_visible = self.input_new_task.isVisible()
        self.input_new_task.setVisible(not is_visible)
        if not is_visible:
            self.input_new_task.setFocus()   # auto-focus so you can type immediately

    def _submit_new_task(self) -> None:
        """
        Called when Enter is pressed in the new-task input field.

        Supports two formats:
          "Fix SHAP plots 1"   → title="Fix SHAP plots", priority=1
          "Fix SHAP plots"     → title="Fix SHAP plots", priority=2 (default)

        The priority must be the LAST token and exactly 1, 2, or 3.
        """
        raw_text = self.input_new_task.text().strip()
        if not raw_text:
            return

        parts = raw_text.rsplit(" ", 1)   # split off the last word only

        if len(parts) == 2 and parts[1] in ("1", "2", "3"):
            title = parts[0].strip()
            priority = int(parts[1])
        else:
            title = raw_text
            priority = 2   # default to Medium if no priority given

        if title:   # guard against empty title after stripping priority
            self.db.add_task(title, priority)
            self.input_new_task.clear()
            self.input_new_task.setVisible(False)
            self._refresh()

    def _start_timer(self) -> None:
        """
        QTimer fires _refresh() every 60,000 ms (1 minute).
        Using a QTimer instead of a thread keeps everything on
        the main Qt thread — no thread-safety issues.
        """
        self.timer = QTimer(self)
        self.timer.setInterval(60_000)       # 60 seconds
        self.timer.timeout.connect(self._refresh)
        self.timer.start()

    # ─────────────────────────────────────────────────────────
    # CUSTOM PAINTING  (the glassmorphism panel)
    # ─────────────────────────────────────────────────────────

    def paintEvent(self, event) -> None:
        """
        Qt calls this whenever the window needs to redraw itself.
        We paint a rounded-rectangle panel with a glow border —
        everything else is transparent.
        """
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(self.rect().adjusted(4, 4, -4, -4))  # 4px inset, as QRectF

        # ── Outer glow ───────────────────────────────────────
        glow_path = QPainterPath()
        glow_path.addRoundedRect(rect.adjusted(-3, -3, 3, 3), 18.0, 18.0)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(EMERALD_GLOW))
        painter.drawPath(glow_path)

        # ── Main panel background ────────────────────────────
        panel_path = QPainterPath()
        panel_path.addRoundedRect(rect, 16.0, 16.0)
        painter.setBrush(QBrush(BG_PANEL))
        painter.drawPath(panel_path)

        # ── Border ───────────────────────────────────────────
        pen = QPen(BORDER_COLOR, 1.2)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(panel_path)

        # ── Top accent line (the "Slytherin stripe") ─────────
        accent_pen = QPen(EMERALD, 2)
        painter.setPen(accent_pen)
        painter.drawLine(
            int(rect.x() + 16), int(rect.y()),
            int(rect.x() + rect.width() - 16), int(rect.y())
        )

        painter.end()

    # ─────────────────────────────────────────────────────────
    # DRAG TO MOVE
    # ─────────────────────────────────────────────────────────

    def mousePressEvent(self, event) -> None:
        """Records mouse position when user clicks the panel."""
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event) -> None:
        """Moves the window as the user drags."""
        if self._drag_pos and event.buttons() == Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, event) -> None:
        """Clears drag state on mouse release."""
        self._drag_pos = None


    def _open_diary(self) -> None:
        """Opens the diary popup. Reuses existing instance if already open."""
        if self._diary_popup and self._diary_popup.isVisible():
            self._diary_popup.raise_()
            return
        self._diary_popup = DiaryPopup(
            journal=self.journal,
            on_points_earned=self._on_diary_points
        )
        self._diary_popup.show()

    def _on_diary_points(self, points: int) -> None:
        """
        Called by DiaryPopup when an entry is saved.
        Awards points to the running total and daily stats.
        """
        self.db.connection.execute(
            "UPDATE score SET total = total + ? WHERE id = 1;", (points,)
        )
        self.db.connection.commit()
        self.points.daily_stats.add_points_today(points)
        self._update_points_display()

    def _open_thoughts(self) -> None:
        """Opens the thoughts popup. Reuses existing instance if already open."""
        if self._thoughts_popup and self._thoughts_popup.isVisible():
            self._thoughts_popup.raise_()
            return
        self._thoughts_popup = ThoughtsPopup(journal=self.journal)
        self._thoughts_popup.show()

    # ─────────────────────────────────────────────────────────
    # HELPERS
    # ─────────────────────────────────────────────────────────

    @staticmethod
    def _make_label(
        text: str,
        font_size: int,
        color: QColor,
        bold: bool = False
    ) -> QLabel:
        """
        Factory that creates a styled QLabel.
        Using rgba() CSS so Qt respects the alpha channel.
        """
        lbl = QLabel(text)
        weight = "bold" if bold else "normal"
        lbl.setStyleSheet(
            f"color: rgba({color.red()},{color.green()},{color.blue()},{color.alpha()});"
            f"font-size: {font_size}pt;"
            f"font-weight: {weight};"
            f"background: transparent;"
        )
        lbl.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        return lbl

    @staticmethod
    def _divider() -> QWidget:
        """Creates a thin horizontal separator line."""
        line = QWidget()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background: rgba(80,200,120,50);")
        return line


# ─────────────────────────────────────────────────────────────
# CUSTOM WIDGET: Day Progress Bar
# ─────────────────────────────────────────────────────────────

class DayProgressBar(QWidget):
    """
    A custom-drawn progress bar because Qt's default QProgressBar
    is difficult to style consistently across platforms.

    We draw:
      - A rounded track (dark background).
      - A filled portion in an emerald gradient.
      - A tiny glowing tip at the fill edge.
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._progress: float = 0.0   # 0.0 to 1.0

    def set_progress(self, value: float) -> None:
        """
        Updates the fill level.
        Args:
            value: Float between 0.0 (empty) and 1.0 (full).
        """
        self._progress = max(0.0, min(1.0, value))
        self.update()
       # triggers a repaint

    # ── Book pages ────────────────────────────────────────────

    def _toggle_book_input(self) -> None:
        visible = self.input_book.isVisible()
        self.input_book.setVisible(not visible)
        if not visible:
            self.input_book.clear()
            self.input_book.setFocus()

    def _submit_book_pages(self) -> None:
        text = self.input_book.text().strip()
        if text.isdigit() and int(text) > 0:
            pages = int(text)
            points = self.trackers.log_pages(pages)
            # Award points to running total and daily stats
            self.db.connection.execute(
                "UPDATE score SET total = total + ? WHERE id = 1;", (points,)
            )
            self.db.connection.commit()
            self.points.daily_stats.add_points_today(points)
            self._update_tracker_display()
            self._update_points_display()
        self.input_book.clear()
        self.input_book.setVisible(False)

    def _open_book_chart(self) -> None:
        data = self.trackers.get_pages_last_n_days(7)
        self._book_popup = BookPagesPopup(data)
        self._book_popup.show()

    # ── Work hours ────────────────────────────────────────────

    def _toggle_work_input(self) -> None:
        visible = self.input_work.isVisible()
        self.input_work.setVisible(not visible)
        if not visible:
            self.input_work.clear()
            self.input_work.setFocus()

    def _submit_work_minutes(self) -> None:
        text = self.input_work.text().strip()
        if text.isdigit() and int(text) > 0:
            minutes = int(text)
            points = self.trackers.log_work(minutes)
            if points > 0:
                self.db.connection.execute(
                    "UPDATE score SET total = total + ? WHERE id = 1;", (points,)
                )
                self.db.connection.commit()
                self.points.daily_stats.add_points_today(points)
            self._update_tracker_display()
            self._update_points_display()
        self.input_work.clear()
        self.input_work.setVisible(False)

    def _open_work_chart(self) -> None:
        data = self.trackers.get_work_last_n_days(7)
        self._work_popup = WorkHoursPopup(data)
        self._work_popup.show()

    def _update_tracker_display(self) -> None:
        """Refreshes the today counts on both tracker rows."""
        pages   = self.trackers.get_today_pages()
        minutes = self.trackers.get_today_minutes()
        self.lbl_book_count.setText(f"{pages}p")
        from trackers import _fmt_minutes  
        self.lbl_work_count.setText(
            TrackerManager.minutes_to_label(minutes) if minutes > 0 else "0m"
        )

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        radius = h / 2

        # Track (background)
        track = QPainterPath()
        track.addRoundedRect(0.0, 0.0, float(w), float(h), radius, radius)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(PROGRESS_BG))
        painter.drawPath(track)

        # Fill
        fill_width = int(w * self._progress)
        if fill_width > 0:
            gradient = QLinearGradient(0, 0, fill_width, 0)
            gradient.setColorAt(0.0, QColor(40, 140, 80))
            gradient.setColorAt(1.0, EMERALD)

            fill = QPainterPath()
            fill.addRoundedRect(0.0, 0.0, float(fill_width), float(h), radius, radius)
            painter.setBrush(QBrush(gradient))
            painter.drawPath(fill)

            # Glowing tip
            tip_x = fill_width - 2
            painter.setBrush(QBrush(QColor(160, 255, 190, 200)))
            painter.drawEllipse(tip_x - 2, 0, 5, h)

        painter.end()

# ─────────────────────────────────────────────────────────────
# POPUP WINDOW: Weekly Points Bar Chart
# ─────────────────────────────────────────────────────────────

class WeeklyStatsPopup(QWidget):
    """
    A standalone popup window showing the last 7 days of net points
    as a simple custom-drawn bar chart. Opened by clicking a button
    on the main overlay panel.
    """

    WIDTH  = 360
    HEIGHT = 260

    def __init__(self, daily_data: List[Tuple[str, int]]) -> None:
        """
        Args:
            daily_data: List of (date_str, points) tuples, oldest → newest.
                        Expected to come from DailyStatsManager.get_last_n_days().
        """
        super().__init__()
        self.daily_data = daily_data

        self.setWindowTitle("Weekly Points")
        self.setFixedSize(self.WIDTH, self.HEIGHT)

        # Normal popup behavior — has a title bar, can be closed/moved normally,
        # stays on top of the main overlay but behaves like a regular dialog.
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.WindowStaysOnTopHint)
        self.setStyleSheet(f"background-color: rgb(16, 22, 18);")

    def paintEvent(self, event) -> None:
        """Draws the bar chart manually using QPainter."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # ── Layout constants ───────────────────────────────────
        margin_left   = 40   # space for y-axis labels
        margin_bottom = 40   # space for day labels
        margin_top    = 30
        margin_right  = 20

        chart_w = self.WIDTH  - margin_left - margin_right
        chart_h = self.HEIGHT - margin_top  - margin_bottom

        values = [points for _, points in self.daily_data]
        max_val = max(values + [10])   # avoid divide-by-zero, min scale of 10
        min_val = min(values + [0])    # handle negative days

        value_range = max_val - min_val if max_val != min_val else 1

        # Zero line position (where the baseline sits if there are negatives)
        zero_y = margin_top + chart_h * (max_val / value_range)

        # ── Title ───────────────────────────────────────────────
        painter.setPen(QPen(EMERALD))
        title_font = QFont()
        title_font.setPointSize(11)
        title_font.setBold(True)
        painter.setFont(title_font)
        painter.drawText(margin_left, 20, "Last 7 Days")

        # ── Zero baseline ──────────────────────────────────────
        painter.setPen(QPen(QColor(80, 200, 120, 60), 1))
        painter.drawLine(margin_left, int(zero_y), self.WIDTH - margin_right, int(zero_y))

        # ── Bars ────────────────────────────────────────────────
        bar_count = len(self.daily_data)
        bar_slot_width = chart_w / bar_count
        bar_width = bar_slot_width * 0.5

        label_font = QFont()
        label_font.setPointSize(8)
        painter.setFont(label_font)

        for i, (day_str, points) in enumerate(self.daily_data):
            slot_x = margin_left + i * bar_slot_width
            bar_x = slot_x + (bar_slot_width - bar_width) / 2

            bar_height = abs(points) / value_range * chart_h

            if points >= 0:
                bar_y = zero_y - bar_height
                color = EMERALD
            else:
                bar_y = zero_y
                color = QColor(220, 90, 90)   # red for negative days

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(color))
            painter.drawRoundedRect(
                int(bar_x), int(bar_y), int(bar_width), int(max(bar_height, 1)), 3, 3
            )

            # Day label (e.g. "Mon") below the x-axis
            painter.setPen(QPen(TEXT_SECONDARY))
            weekday_label = self._format_day_label(day_str)
            painter.drawText(
                int(slot_x), int(self.HEIGHT - margin_bottom + 16),
                int(bar_slot_width), 16,
                Qt.AlignmentFlag.AlignCenter, weekday_label
            )

            # Value label above/below the bar
            painter.setPen(QPen(TEXT_PRIMARY))
            value_label_y = int(bar_y - 14) if points >= 0 else int(bar_y + bar_height + 4)
            painter.drawText(
                int(slot_x), value_label_y,
                int(bar_slot_width), 14,
                Qt.AlignmentFlag.AlignCenter, str(points)
            )

        painter.end()

    @staticmethod
    def _format_day_label(date_str: str) -> str:
        """Converts '2026-06-21' into a short weekday label like 'Sat'."""
        from datetime import datetime as dt
        return dt.strptime(date_str, "%Y-%m-%d").strftime("%a")