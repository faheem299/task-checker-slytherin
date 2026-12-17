# overlay_window.py  — cartoon / flat-illustration theme with slow, smooth motion
from __future__ import annotations
import calendar
import math
from datetime import datetime
from typing import List, Tuple

from PyQt6.QtCore import (
    Qt, QTimer, QPoint, QRectF, QPropertyAnimation, QEasingCurve,
    QParallelAnimationGroup, QSequentialAnimationGroup, QVariantAnimation,
    pyqtProperty, QDateTime, QTime
)
from PyQt6.QtGui import (
    QColor, QPainter, QPen, QBrush, QFont, QPainterPath, QLinearGradient
)
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QApplication,
    QSizePolicy, QLineEdit, QPushButton, QGraphicsOpacityEffect,
    QDateTimeEdit, QToolTip, QScrollArea
)

from task_timer_widget import TaskTimerRow
from study import StudyManager
from study_popup import StudyPopup
from trackers import TrackerManager
from ibadah import IbadahManager
from ibadah_widget import IbadahSectionWidget
from tracker_popup import BookPagesPopup, WorkHoursPopup
from journal import JournalManager
from planner import PlannerManager
from planner_popup import WeeklyPlannerPopup
from journal_popups import DiaryPopup, ThoughtsPopup
from money import MoneyManager
from money_popup import MoneyPopup
from points import PointsManager
from database import DatabaseManager
from models import Task, split_priority


# ── Palette (shared with every popup via theme.py) ────────────
from theme import (
    CREAM, CREAM_DARK, SLATE, TERRACOTTA, TEAL, MUSTARD, SKY,
    INK, INK_SOFT, SHADOW, FONT_DISPLAY, FONT_BODY, rgb, scrollbar_style
)
from routine import shown_day

# ── Shared animation timings (tune here) ──────────────────────
DUR_SLOW   = 700
DUR_MED    = 400
DUR_HOVER  = 300
STAGGER_MS = 120
EASE_OUT   = QEasingCurve.Type.OutCubic
EASE_INOUT = QEasingCurve.Type.InOutSine


def fade_in(widget: QWidget, delay: int = 0, duration: int = DUR_SLOW) -> None:
    """Fades a widget in (opacity only, layout-safe)."""
    eff = QGraphicsOpacityEffect(widget)
    eff.setOpacity(0.0)
    widget.setGraphicsEffect(eff)
    anim = QPropertyAnimation(eff, b"opacity", widget)
    anim.setDuration(duration)
    anim.setStartValue(0.0)
    anim.setEndValue(1.0)
    anim.setEasingCurve(EASE_OUT)

    def done():
        widget.setGraphicsEffect(None)

    anim.finished.connect(done)
    widget._fade_anim = anim
    QTimer.singleShot(delay, anim.start)


class StickerButton(QPushButton):
    """Pill button with a flat offset shadow and a slow hover lift."""

    def __init__(self, text: str, color: QColor, text_color: QColor = CREAM,
                 parent=None) -> None:
        super().__init__(text, parent)
        self._color = color
        self._text_color = text_color
        self._lift = 0.0
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(34)
        self.setMinimumWidth(96)
        f = QFont()
        f.setPointSize(9)
        f.setBold(True)
        self.setFont(f)
        self._anim = QPropertyAnimation(self, b"lift", self)
        self._anim.setDuration(DUR_HOVER)
        self._anim.setEasingCurve(EASE_OUT)

    def _get_lift(self) -> float:
        return self._lift

    def _set_lift(self, v: float) -> None:
        self._lift = v
        self.update()

    lift = pyqtProperty(float, _get_lift, _set_lift)

    def enterEvent(self, e) -> None:
        self._anim.stop()
        self._anim.setEndValue(4.0)
        self._anim.start()
        super().enterEvent(e)

    def leaveEvent(self, e) -> None:
        self._anim.stop()
        self._anim.setEndValue(0.0)
        self._anim.start()
        super().leaveEvent(e)

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        body = QRectF(2, 2 + (4 - self._lift), w - 4, h - 8)
        shadow = body.translated(0, 4 - (4 - self._lift) + 2 + self._lift / 2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(SHADOW))
        p.drawRoundedRect(shadow.adjusted(0, 0, 0, 0), h / 2.4, h / 2.4)
        p.setBrush(QBrush(self._color))
        p.setPen(QPen(INK, 2))
        p.drawRoundedRect(body, h / 2.4, h / 2.4)
        p.setPen(QPen(self._text_color))
        p.setFont(self.font())
        p.drawText(body, Qt.AlignmentFlag.AlignCenter, self.text())
        p.end()


class SmoothCounter(QLabel):
    """Label that counts smoothly to a new integer value."""

    def __init__(self, value: int = 0, parent=None) -> None:
        super().__init__(str(value), parent)
        self._value = value
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(DUR_SLOW)
        self._anim.setEasingCurve(EASE_OUT)
        self._anim.valueChanged.connect(lambda v: self.setText(str(int(v))))

    def set_value(self, v: int) -> None:
        if v == self._value:
            return
        self._anim.stop()
        self._anim.setStartValue(float(self._value))
        self._anim.setEndValue(float(v))
        self._anim.start()
        self._value = v


class OverlayWindow(QWidget):
    PANEL_WIDTH  = 1200
    PANEL_HEIGHT = 900
    MAX_TASKS    = 30   # rows per section; the left side scrolls
    MARGIN       = 20

    def __init__(self, db: DatabaseManager) -> None:
        super().__init__()
        self.db = db
        self.points   = PointsManager(db.connection)
        self.ibadah   = IbadahManager(db.connection)
        self.trackers = TrackerManager(db.connection)
        self.journal  = JournalManager(db.connection)
        self.planner  = PlannerManager(db.connection)
        self.money    = MoneyManager(db.connection)
        self.study    = StudyManager(db.connection)

        self._diary_popup = self._thoughts_popup = None
        self._book_popup = self._work_popup = self.stats_popup = None
        self._planner_popup = self._money_popup = self._study_popup = None
        self._drag_pos: QPoint | None = None
        self._float_t = 0.0

        self._setup_window_flags()
        self._setup_geometry()
        self._build_ui()
        self._start_timer()
        self._start_idle_motion()

        QTimer.singleShot(100, self._refresh)
        QTimer.singleShot(150, self._play_intro)

    # ── Window ────────────────────────────────────────────────
    def _setup_window_flags(self) -> None:
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def _setup_geometry(self) -> None:
        r = QApplication.primaryScreen().availableGeometry()
        x = r.right() - self.PANEL_WIDTH - self.MARGIN
        y = r.bottom() - self.PANEL_HEIGHT - self.MARGIN
        self.setGeometry(x, y, self.PANEL_WIDTH, self.PANEL_HEIGHT)
        self.setFixedSize(self.PANEL_WIDTH, self.PANEL_HEIGHT)

    # ── UI ────────────────────────────────────────────────────
    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(22, 20, 22, 18)
        outer.setSpacing(10)
        self._sections: List[QWidget] = []

        # Header band (slate, like the reference)
        self.header_band = QWidget()
        self.header_band.setStyleSheet(
            f"background:{rgb(SLATE)}; border-radius:16px;"
        )
        hb = QHBoxLayout(self.header_band)
        hb.setContentsMargins(18, 8, 18, 8)
        self.lbl_header = self._make_label("Today's Quest", 18, CREAM,
                                           bold=True, display=True)
        self.lbl_time = self._make_label("--:--", 20, MUSTARD,
                                         bold=True, display=True)
        self.lbl_time.setAlignment(Qt.AlignmentFlag.AlignRight |
                                   Qt.AlignmentFlag.AlignVCenter)
        hb.addWidget(self.lbl_header)
        hb.addStretch()
        hb.addWidget(self.lbl_time)
        outer.addWidget(self.header_band)
        self._sections.append(self.header_band)

        # Points row
        row_points = QHBoxLayout()
        row_points.addWidget(self._make_label("Points", 10, INK_SOFT))
        row_points.addStretch()
        self.lbl_points = SmoothCounter(0)
        self.lbl_points.setAlignment(Qt.AlignmentFlag.AlignRight |
                                     Qt.AlignmentFlag.AlignVCenter)
        self._style_points(0)
        self.btn_stats = self._chart_btn("week")
        self.btn_stats.clicked.connect(self._open_stats_popup)
        row_points.addWidget(self.lbl_points)
        row_points.addWidget(self.btn_stats)
        outer.addLayout(row_points)

        # Day progress
        row_pl = QHBoxLayout()
        row_pl.addWidget(self._make_label("Day Progress", 10, INK_SOFT))
        self.lbl_progress_pct = self._make_label("0%", 10, TERRACOTTA, bold=True)
        self.lbl_progress_pct.setAlignment(Qt.AlignmentFlag.AlignRight |
                                           Qt.AlignmentFlag.AlignVCenter)
        row_pl.addWidget(self.lbl_progress_pct)
        outer.addLayout(row_pl)

        self.progress_bar = DayProgressBar(self)
        self.progress_bar.setFixedHeight(26)
        self.progress_bar.setMinimumWidth(200)
        self.progress_bar.setSizePolicy(QSizePolicy.Policy.Expanding,
                                        QSizePolicy.Policy.Fixed)
        outer.addWidget(self.progress_bar)

        row_rem = QHBoxLayout()
        row_rem.addWidget(self._make_label("Time Remaining", 10, INK_SOFT))
        self.lbl_remaining = self._make_label("--h --m", 10, INK, bold=True)
        self.lbl_remaining.setAlignment(Qt.AlignmentFlag.AlignRight |
                                        Qt.AlignmentFlag.AlignVCenter)
        row_rem.addWidget(self.lbl_remaining)
        outer.addLayout(row_rem)

        outer.addWidget(self._divider())

        two_col = QHBoxLayout()
        two_col.setSpacing(14)

        # LEFT
        left_col = QVBoxLayout()
        left_col.setSpacing(6)

        # Deep work: the section you add into decides the task's kind
        row_deep = QHBoxLayout()
        row_deep.addWidget(self._make_label("Deep work", 13, TERRACOTTA,
                                            bold=True, display=True))
        row_deep.addStretch()
        self.btn_add_deep = self._round_btn("+", TERRACOTTA, 24)
        self.btn_add_deep.clicked.connect(self._toggle_deep_input)
        row_deep.addWidget(self.btn_add_deep)
        left_col.addLayout(row_deep)

        self.deep_box = QWidget()
        box = QVBoxLayout(self.deep_box)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(4)
        self.input_deep = self._make_input("Deep task, then 1/2/3, Enter...", TERRACOTTA)
        self.input_deep.setVisible(True)
        self.input_deep.returnPressed.connect(self._submit_deep_task)
        box.addWidget(self.input_deep)
        row_times = QHBoxLayout()
        self.dt_start, self.dt_finish = self._make_datetime(), self._make_datetime()
        row_times.addWidget(self.dt_start, 1)
        row_times.addWidget(self._make_label("→", 11, INK_SOFT), 0)
        row_times.addWidget(self.dt_finish, 1)
        box.addLayout(row_times)
        self.deep_box.setVisible(False)
        left_col.addWidget(self.deep_box)

        self._deep_rows = [self._task_row(left_col) for _ in range(self.MAX_TASKS)]

        row_th = QHBoxLayout()
        row_th.addWidget(self._make_label("Shallow work", 13, TERRACOTTA,
                                          bold=True, display=True))
        row_th.addStretch()
        self.btn_add_task = self._round_btn("+", TERRACOTTA, 24)
        self.btn_add_task.clicked.connect(self._toggle_add_input)
        row_th.addWidget(self.btn_add_task)
        left_col.addLayout(row_th)

        self.input_new_task = self._make_input("Task, then 1/2/3, Enter...", TERRACOTTA)
        self.input_new_task.returnPressed.connect(self._submit_new_task)
        left_col.addWidget(self.input_new_task)

        self._shallow_rows = [self._task_row(left_col) for _ in range(self.MAX_TASKS)]
        self._task_rows: List[TaskTimerRow] = self._deep_rows + self._shallow_rows
        self._current_tasks: List[Task] = []

        left_col.addWidget(self._divider())

        # Book tracker
        row_book = QHBoxLayout()
        row_book.addWidget(self._make_label("Pages today", 10, INK_SOFT))
        row_book.addStretch()
        self.lbl_book_count = self._make_label("0", 10, MUSTARD, bold=True)
        self.btn_book_add = self._round_btn("+", MUSTARD, 22)
        self.btn_book_add.clicked.connect(self._toggle_book_input)
        self.btn_book_chart = self._chart_btn()
        self.btn_book_chart.clicked.connect(self._open_book_chart)
        for w in (self.lbl_book_count, self.btn_book_add, self.btn_book_chart):
            row_book.addWidget(w)
        left_col.addLayout(row_book)
        self.input_book = self._make_input("Pages e.g. 25...", MUSTARD)
        self.input_book.returnPressed.connect(self._submit_book_pages)
        left_col.addWidget(self.input_book)

        # Work tracker
        row_work = QHBoxLayout()
        row_work.addWidget(self._make_label("Work today", 10, INK_SOFT))
        row_work.addStretch()
        self.lbl_work_count = self._make_label("0m", 10, TEAL, bold=True)
        self.btn_work_add = self._round_btn("+", TEAL, 22)
        self.btn_work_add.clicked.connect(self._toggle_work_input)
        self.btn_work_chart = self._chart_btn()
        self.btn_work_chart.clicked.connect(self._open_work_chart)
        for w in (self.lbl_work_count, self.btn_work_add, self.btn_work_chart):
            row_work.addWidget(w)
        left_col.addLayout(row_work)
        self.input_work = self._make_input("Minutes e.g. 90...", TEAL)
        self.input_work.returnPressed.connect(self._submit_work_minutes)
        left_col.addWidget(self.input_work)

        left_col.addWidget(self._divider())
        self.ibadah_section = IbadahSectionWidget(
            ibadah_manager=self.ibadah,
            points_manager=self.points,
            daily_stats=self.points.daily_stats,
            on_points_changed=self._update_points_display
        )
        left_col.addWidget(self.ibadah_section)
        left_col.addStretch()

        # RIGHT: calendar
        right_col = QVBoxLayout()
        right_col.setSpacing(6)
        self.lbl_cal_header = self._make_label(
            datetime.now().strftime("%B %Y"), 11, TERRACOTTA,
            bold=True, display=True)
        self.lbl_cal_header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        right_col.addWidget(self.lbl_cal_header)
        self.calendar_widget = MonthCalendarWidget(db=self.db, parent=self)
        self.calendar_widget.setMinimumWidth(220)
        self.calendar_widget.setMinimumHeight(420)
        right_col.addWidget(self.calendar_widget)

        # class routine under the calendar
        right_col.addWidget(self._divider())
        self.lbl_routine = self._make_label("", 11, TERRACOTTA, bold=True, display=True)
        right_col.addWidget(self.lbl_routine)
        self.routine_box = QVBoxLayout()
        self.routine_box.setSpacing(2)
        right_col.addLayout(self.routine_box)
        right_col.addStretch()

        # left side scrolls when the tasks + ibadah don't fit
        left_box = QWidget()
        left_box.setLayout(left_col)
        left_scroll = QScrollArea()
        left_scroll.setWidget(left_box)
        left_scroll.setWidgetResizable(True)
        left_scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        left_scroll.setStyleSheet(
            "QScrollArea{border:none;background:transparent;}"
            "QScrollArea > QWidget > QWidget{background:transparent;}"
            + scrollbar_style())
        two_col.addWidget(left_scroll, stretch=3)
        two_col.addWidget(self._vertical_divider())
        two_col.addLayout(right_col, stretch=2)
        outer.addLayout(two_col)

        # Sticker buttons
        outer.addWidget(self._divider())
        row_btn = QHBoxLayout()
        specs = [
            ("Diary",    TERRACOTTA, CREAM, self._open_diary),
            ("Thoughts", TEAL,       CREAM, self._open_thoughts),
            ("Money",    MUSTARD,    INK,   self._open_money),
            ("Study",    SLATE,      CREAM, self._open_study),
            ("Planner",  SKY,        INK,   self._open_planner),
        ]
        self.btn_diary = self.btn_thoughts = self.btn_money = None
        self.btn_study = self.btn_planner = None
        names = ["btn_diary", "btn_thoughts", "btn_money", "btn_study", "btn_planner"]
        for name, (txt, col, tcol, fn) in zip(names, specs):
            b = StickerButton(txt, col, tcol)
            b.clicked.connect(fn)
            setattr(self, name, b)
            row_btn.addWidget(b)
            row_btn.addStretch()
        outer.addLayout(row_btn)

        self.lbl_footer = self._make_label("Ctrl+Q to quit", 8, INK_SOFT)
        self.lbl_footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outer.addWidget(self.lbl_footer)

        self._sections += [self.progress_bar, self.calendar_widget]

    # ── Intro + idle motion ───────────────────────────────────
    def _play_intro(self) -> None:
        targets = [self.header_band, self.progress_bar, self.calendar_widget,
                   self.btn_diary, self.btn_thoughts, self.btn_money,
                   self.btn_study, self.btn_planner]
        for i, w in enumerate(targets):
            fade_in(w, delay=i * STAGGER_MS)

    def _start_idle_motion(self) -> None:
        """Very slow sine drift used by the progress-bar sailboat/cloud (~8s cycle)."""
        self._idle = QTimer(self)
        self._idle.setInterval(33)

        def tick():
            self._float_t += 0.033
            self.progress_bar.set_float(self._float_t)

        self._idle.timeout.connect(tick)
        self._idle.start()

    # ── Points ────────────────────────────────────────────────
    def _style_points(self, total: int) -> None:
        color = TEAL if total >= 0 else TERRACOTTA
        self.lbl_points.setStyleSheet(
            f"color:{rgb(color)};font-size:13pt;font-weight:bold;"
            f"font-family:{FONT_DISPLAY};background:transparent;"
        )

    def _update_points_display(self) -> None:
        total = self.points.get_total()
        self.lbl_points.set_value(total)
        self._style_points(total)

    def _award(self, points: int) -> None:
        """Adds points (never subtracts — negatives are ignored)."""
        self.points.award_points_flat(points)
        self._update_points_display()

    # ── Planner / study / money / journal ─────────────────────
    def _open_planner(self) -> None:
        if self._planner_popup and self._planner_popup.isVisible():
            self._planner_popup.raise_()
            return
        self._planner_popup = WeeklyPlannerPopup(
            planner=self.planner, db=self.db,
            on_points_changed=self._on_planner_points,
            on_tasks_changed=self._refresh)
        self._planner_popup.show()
        self._animate_popup(self._planner_popup)

    def _on_planner_points(self, points: int) -> None:
        self._award(points)

    def _open_study(self) -> None:
        if self._study_popup and self._study_popup.isVisible():
            self._study_popup.raise_()
            return
        self._study_popup = StudyPopup(study=self.study,
                                       on_points_earned=self._on_study_points)
        self._study_popup.show()
        self._animate_popup(self._study_popup)

    def _on_study_points(self, points: int) -> None:
        self._award(points)

    def _open_money(self) -> None:
        if self._money_popup and self._money_popup.isVisible():
            self._money_popup.raise_()
            return
        self._money_popup = MoneyPopup(self.money)
        self._money_popup.show()
        self._animate_popup(self._money_popup)

    def _open_diary(self) -> None:
        if self._diary_popup and self._diary_popup.isVisible():
            self._diary_popup.raise_()
            return
        self._diary_popup = DiaryPopup(journal=self.journal,
                                       on_points_earned=self._on_diary_points)
        self._diary_popup.show()
        self._animate_popup(self._diary_popup)

    def _on_diary_points(self, points: int) -> None:
        self._award(points)

    def _open_thoughts(self) -> None:
        if self._thoughts_popup and self._thoughts_popup.isVisible():
            self._thoughts_popup.raise_()
            return
        self._thoughts_popup = ThoughtsPopup(journal=self.journal)
        self._thoughts_popup.show()
        self._animate_popup(self._thoughts_popup)

    @staticmethod
    def _animate_popup(popup: QWidget) -> None:
        """Slow fade-in for any popup window."""
        popup.setWindowOpacity(0.0)
        a = QPropertyAnimation(popup, b"windowOpacity", popup)
        a.setDuration(DUR_SLOW)
        a.setStartValue(0.0)
        a.setEndValue(1.0)
        a.setEasingCurve(EASE_OUT)
        popup._open_anim = a
        a.start()

    # ── Trackers ──────────────────────────────────────────────
    def _update_tracker_display(self) -> None:
        pages = self.trackers.get_today_pages()
        minutes = self.trackers.get_today_minutes()
        self.lbl_book_count.setText(f"{pages}p")
        self.lbl_work_count.setText(
            TrackerManager.minutes_to_label(minutes) if minutes > 0 else "0m")

    def _slide_toggle(self, widget: QWidget) -> None:
        show = not widget.isVisible()
        widget.setVisible(show)
        if show:
            widget.clear()
            widget.setFocus()
            fade_in(widget, duration=DUR_MED)

    def _toggle_book_input(self) -> None:
        self._slide_toggle(self.input_book)

    def _submit_book_pages(self) -> None:
        text = self.input_book.text().strip()
        if text.isdigit() and int(text) > 0:
            self._award(self.trackers.log_pages(int(text)))
            self._update_tracker_display()
        self.input_book.clear()
        self.input_book.setVisible(False)

    def _open_book_chart(self) -> None:
        self._book_popup = BookPagesPopup(self.trackers.get_pages_last_n_days(7))
        self._book_popup.show()
        self._animate_popup(self._book_popup)

    def _toggle_work_input(self) -> None:
        self._slide_toggle(self.input_work)

    def _submit_work_minutes(self) -> None:
        text = self.input_work.text().strip()
        if text.isdigit() and int(text) > 0:
            points = self.trackers.log_work(int(text))
            if points > 0:
                self._award(points)
            self._update_tracker_display()
        self.input_work.clear()
        self.input_work.setVisible(False)

    def _open_work_chart(self) -> None:
        self._work_popup = WorkHoursPopup(self.trackers.get_work_last_n_days(7))
        self._work_popup.show()
        self._animate_popup(self._work_popup)

    def _open_stats_popup(self) -> None:
        self.stats_popup = WeeklyStatsPopup(self.points.daily_stats.get_last_n_days(7))
        self.stats_popup.show()
        self._animate_popup(self.stats_popup)

    # ── Refresh ───────────────────────────────────────────────
    def _refresh(self) -> None:
        try:
            now = datetime.now()
            self.lbl_time.setText(now.strftime("%H:%M"))

            elapsed = now.hour * 3600 + now.minute * 60 + now.second
            pct = elapsed / 86400.0
            self.lbl_progress_pct.setText(f"{int(pct * 100)}%")
            self.progress_bar.set_progress(pct)

            remaining = 86400 - elapsed
            self.lbl_remaining.setText(
                f"{remaining // 3600}h {(remaining % 3600) // 60:02d}m")

            deep = self.db.get_top_tasks("deep", self.MAX_TASKS)
            shallow = self.db.get_top_tasks("shallow", self.MAX_TASKS)
            self._current_tasks = deep + shallow
            for rows, tasks in ((self._deep_rows, deep), (self._shallow_rows, shallow)):
                for i, row in enumerate(rows):
                    row.load_task(tasks[i] if i < len(tasks) else None)
            for row in self._task_rows:
                row.tick()

            self.ibadah_section.refresh()
            self._update_tracker_display()
            self._update_points_display()
        except Exception as e:
            import traceback
            print(f"[_refresh ERROR] {e}")
            traceback.print_exc()

        if hasattr(self, "calendar_widget"):
            self.lbl_cal_header.setText(datetime.now().strftime("%B %Y"))
            self.calendar_widget.update()
            self._update_routine()

    def _update_routine(self) -> None:
        """Today's classes (the live one highlighted), or the next class day's."""
        now = datetime.now()
        day, classes = shown_day(now)
        is_today = day == now.date()
        self.lbl_routine.setText("Classes today" if is_today else f"Classes · {day:%A}")
        while self.routine_box.count():
            w = self.routine_box.takeAt(0).widget()
            if w:
                w.deleteLater()
        for c in classes:
            live = is_today and c.start <= now.time() < c.end
            past = is_today and now.time() >= c.end
            text = f"{c.start:%H:%M}–{c.end:%H:%M}   {c.code}   {c.teachers} · {c.room}"
            self.routine_box.addWidget(self._make_label(
                text + ("   ← now" if live else ""), 9,
                TERRACOTTA if live else INK_SOFT if past else INK, bold=live))
        if not classes:
            self.routine_box.addWidget(self._make_label("No classes", 9, INK_SOFT))

    # ── Tasks ─────────────────────────────────────────────────
    def _on_task_completed(self, task_id: int) -> None:
        task = next((t for t in self._current_tasks if t.id == task_id), None)
        if task is None:
            return
        row = next((r for r in self._task_rows if r.task and r.task.id == task_id), None)
        if row is None or getattr(row, "_is_fading", False):
            return
        row._is_fading = True
        if self.db.complete_task(task_id):  # False = already finished on the phone
            self.points.award_points(task.priority, task.kind)
        self._update_points_display()
        self._fade_out(row)

    def _on_set_task_time(self, task_id: int, duration_mins: int) -> None:
        self.db.set_task_duration(task_id, duration_mins)
        self._refresh()

    def _fade_out(self, row: QWidget) -> None:
        """Slow fade, then the row's height collapses so cards below glide up."""
        eff = QGraphicsOpacityEffect(row)
        row.setGraphicsEffect(eff)

        fade = QPropertyAnimation(eff, b"opacity")
        fade.setDuration(450)
        fade.setStartValue(1.0)
        fade.setEndValue(0.0)
        fade.setEasingCurve(EASE_OUT)

        start_h = max(row.height(), 1)
        row.setMinimumHeight(0)
        collapse = QPropertyAnimation(row, b"maximumHeight")
        collapse.setDuration(350)
        collapse.setStartValue(start_h)
        collapse.setEndValue(0)
        collapse.setEasingCurve(EASE_INOUT)

        group = QSequentialAnimationGroup(self)
        group.addAnimation(fade)
        group.addAnimation(collapse)
        self._active_animation = group

        def on_finished() -> None:
            row._is_fading = False
            row.setGraphicsEffect(None)
            row.setMaximumHeight(16777215)
            self._refresh()

        group.finished.connect(on_finished)
        group.start()

    def _toggle_add_input(self) -> None:
        self._slide_toggle(self.input_new_task)

    def _task_row(self, layout: QVBoxLayout) -> TaskTimerRow:
        row = TaskTimerRow(on_click=self._on_task_completed,
                           on_set_time=self._on_set_task_time)
        layout.addWidget(row)
        return row

    def _toggle_deep_input(self) -> None:
        show = not self.deep_box.isVisible()
        self.deep_box.setVisible(show)
        if show:
            now = QDateTime.currentDateTime()
            start = QDateTime(now.date(), QTime(now.time().hour(), 0)).addSecs(3600)
            self.dt_start.setDateTime(start)  # next full hour → one hour later
            self.dt_finish.setDateTime(start.addSecs(3600))
            self.input_deep.clear()
            self.input_deep.setFocus()
            fade_in(self.deep_box, duration=DUR_MED)

    def _submit_deep_task(self) -> None:
        title, priority = split_priority(self.input_deep.text())
        if not title:
            return
        start = self.dt_start.dateTime().toPyDateTime()
        finish = self.dt_finish.dateTime().toPyDateTime()
        if finish <= start:
            QToolTip.showText(
                self.dt_finish.mapToGlobal(QPoint(0, self.dt_finish.height())),
                "Finish must be after start", self.dt_finish)
            return
        self.db.add_task(title, priority, start, finish)
        self.input_deep.clear()
        self.deep_box.setVisible(False)
        self._refresh()

    def _submit_new_task(self) -> None:
        title, priority = split_priority(self.input_new_task.text())
        if title:
            self.db.add_task(title, priority)
            self.input_new_task.clear()
            self.input_new_task.setVisible(False)
            self._refresh()

    def _start_timer(self) -> None:
        self.timer = QTimer(self)
        self.timer.setInterval(60_000)
        self.timer.timeout.connect(self._refresh)
        self.timer.start()

    # ── Painting: cream paper panel ───────────────────────────
    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect().adjusted(6, 6, -10, -10))

        # offset flat shadow
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(SHADOW))
        p.drawRoundedRect(rect.translated(5, 6), 26, 26)

        # paper
        p.setBrush(QBrush(CREAM))
        p.setPen(QPen(INK, 3))
        p.drawRoundedRect(rect, 26, 26)

        # inner dashed stitch border
        pen = QPen(TERRACOTTA, 1.5, Qt.PenStyle.DashLine)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(rect.adjusted(8, 8, -8, -8), 20, 20)
        p.end()

    # ── Drag ──────────────────────────────────────────────────
    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = (event.globalPosition().toPoint()
                              - self.frameGeometry().topLeft())

    def mouseMoveEvent(self, event) -> None:
        if self._drag_pos and event.buttons() == Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, event) -> None:
        self._drag_pos = None

    # ── Helpers ───────────────────────────────────────────────
    @staticmethod
    def _make_label(text: str, font_size: int, color: QColor,
                    bold: bool = False, display: bool = False) -> QLabel:
        lbl = QLabel(text)
        fam = FONT_DISPLAY if display else FONT_BODY
        lbl.setStyleSheet(
            f"color:{rgb(color)};font-size:{font_size}pt;"
            f"font-weight:{'bold' if bold else 'normal'};"
            f"font-family:{fam};background:transparent;"
        )
        lbl.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        return lbl

    @staticmethod
    def _round_btn(text: str, color: QColor, size: int) -> QPushButton:
        b = QPushButton(text)
        b.setFixedSize(size, size)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setStyleSheet(
            f"QPushButton{{color:{rgb(CREAM)};background:{rgb(color)};"
            f"border:2px solid {rgb(INK)};border-radius:{size // 2}px;"
            f"font-weight:bold;font-size:11pt;}}"
            f"QPushButton:hover{{background:{rgb(color.lighter(115))};}}"
        )
        return b

    @staticmethod
    def _chart_btn(text: str = "7d") -> QPushButton:
        b = QPushButton(text)
        b.setFixedHeight(22)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setToolTip("Last 7 days")
        b.setStyleSheet(
            f"QPushButton{{color:{rgb(INK_SOFT)};background:transparent;"
            f"border:none;font-size:8pt;font-weight:bold;padding:0 6px;"
            f"text-decoration:underline;font-family:{FONT_BODY};}}"
            f"QPushButton:hover{{color:{rgb(INK)};background:{rgb(MUSTARD, 90)};"
            f"border-radius:6px;}}"
        )
        return b

    @staticmethod
    def _make_input(placeholder: str, color: QColor) -> QLineEdit:
        e = QLineEdit()
        e.setPlaceholderText(placeholder)
        e.setStyleSheet(
            f"QLineEdit{{color:{rgb(INK)};background:{rgb(CREAM_DARK)};"
            f"border:2px solid {rgb(color)};border-radius:10px;"
            f"padding:4px 10px;font-size:9pt;font-family:{FONT_BODY};}}"
        )
        e.setVisible(False)
        return e

    @staticmethod
    def _make_datetime() -> QDateTimeEdit:
        e = QDateTimeEdit()
        e.setCalendarPopup(True)  # click the date to pick another day
        e.setDisplayFormat("ddd d MMM  HH:mm")
        e.setStyleSheet(
            f"QDateTimeEdit{{color:{rgb(INK)};background:{rgb(CREAM_DARK)};"
            f"border:2px solid {rgb(TERRACOTTA)};border-radius:10px;"
            f"padding:3px 8px;font-size:9pt;font-family:{FONT_BODY};}}"
        )
        return e

    @staticmethod
    def _divider() -> QWidget:
        line = QWidget()
        line.setFixedHeight(2)
        line.setStyleSheet(f"background:{rgb(INK, 40)};border-radius:1px;")
        return line

    @staticmethod
    def _vertical_divider() -> QWidget:
        line = QWidget()
        line.setFixedWidth(2)
        line.setStyleSheet(f"background:{rgb(INK, 40)};border-radius:1px;")
        return line


# ─────────────────────────────────────────────────────────────
# Day progress bar: fat track + sailboat that glides
# ─────────────────────────────────────────────────────────────
class DayProgressBar(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._target = 0.0
        self._shown = 0.0
        self._t = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(1500)
        self._anim.setEasingCurve(EASE_INOUT)
        self._anim.valueChanged.connect(self._on_anim)

    def _on_anim(self, v) -> None:
        self._shown = float(v)
        self.update()

    def set_progress(self, value: float) -> None:
        value = max(0.0, min(1.0, value))
        if abs(value - self._target) < 1e-6 and self._shown:
            return
        self._target = value
        self._anim.stop()
        self._anim.setStartValue(self._shown)
        self._anim.setEndValue(value)
        self._anim.start()

    def set_float(self, t: float) -> None:
        self._t = t
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        track_h = 14.0
        ty = h - track_h - 3
        track = QRectF(2, ty, w - 4, track_h)

        p.setPen(QPen(INK, 2))
        p.setBrush(QBrush(CREAM_DARK))
        p.drawRoundedRect(track, track_h / 2, track_h / 2)

        fill_w = (w - 4) * self._shown
        if fill_w > track_h:
            g = QLinearGradient(2, 0, 2 + fill_w, 0)
            g.setColorAt(0.0, TEAL)
            g.setColorAt(1.0, TERRACOTTA)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(g))
            p.drawRoundedRect(QRectF(2, ty, fill_w, track_h), track_h / 2, track_h / 2)

        # sailboat marker, bobbing on a ~8 s sine
        bob = math.sin(self._t * (2 * math.pi / 8.0)) * 1.5
        bx = 2 + fill_w
        by = ty + track_h / 2 + bob
        hull = QPainterPath()
        hull.moveTo(bx - 9, by - 1)
        hull.lineTo(bx + 9, by - 1)
        hull.lineTo(bx + 5, by + 4)
        hull.lineTo(bx - 5, by + 4)
        hull.closeSubpath()
        p.setPen(QPen(INK, 1.5))
        p.setBrush(QBrush(MUSTARD))
        p.drawPath(hull)
        sail = QPainterPath()
        sail.moveTo(bx, by - 2)
        sail.lineTo(bx, by - 15)
        sail.lineTo(bx + 8, by - 2)
        sail.closeSubpath()
        p.setBrush(QBrush(CREAM))
        p.drawPath(sail)
        p.end()


# ─────────────────────────────────────────────────────────────
# Weekly stats popup
# ─────────────────────────────────────────────────────────────
class WeeklyStatsPopup(QWidget):
    WIDTH, HEIGHT = 380, 280

    def __init__(self, daily_data: List[Tuple[str, int]]) -> None:
        super().__init__()
        self.daily_data = daily_data
        self._grow = 0.0
        self.setWindowTitle("Weekly Points")
        self.setFixedSize(self.WIDTH, self.HEIGHT)
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.WindowStaysOnTopHint)
        self.setStyleSheet(f"background-color:{rgb(CREAM)};")
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(1100)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(EASE_OUT)
        self._anim.valueChanged.connect(self._on_grow)

    def showEvent(self, e) -> None:
        super().showEvent(e)
        self._anim.start()

    def _on_grow(self, v) -> None:
        self._grow = float(v)
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        ml, mb, mt, mr = 40, 40, 40, 20
        cw = self.WIDTH - ml - mr
        ch = self.HEIGHT - mt - mb

        values = [pt for _, pt in self.daily_data]
        max_val = max(values + [10])
        min_val = min(values + [0])
        rng = max_val - min_val if max_val != min_val else 1
        zero_y = mt + ch * (max_val / rng)

        p.setPen(QPen(TERRACOTTA))
        tf = QFont(); tf.setPointSize(12); tf.setBold(True)
        p.setFont(tf)
        p.drawText(ml, 26, "Last 7 Days")

        p.setPen(QPen(INK, 2))
        p.drawLine(ml, int(zero_y), self.WIDTH - mr, int(zero_y))

        n = max(len(self.daily_data), 1)
        slot = cw / n
        bw = slot * 0.55
        lf = QFont(); lf.setPointSize(8)
        p.setFont(lf)

        for i, (day_str, pts) in enumerate(self.daily_data):
            sx = ml + i * slot
            bx = sx + (slot - bw) / 2
            bh = abs(pts) / rng * ch * self._grow
            if pts >= 0:
                by, color = zero_y - bh, TEAL
            else:
                by, color = zero_y, TERRACOTTA
            p.setPen(QPen(INK, 2))
            p.setBrush(QBrush(color))
            p.drawRoundedRect(QRectF(bx, by, bw, max(bh, 1)), 6, 6)

            p.setPen(QPen(INK_SOFT))
            p.drawText(int(sx), int(self.HEIGHT - mb + 16), int(slot), 16,
                       Qt.AlignmentFlag.AlignCenter, self._format_day_label(day_str))
            p.setPen(QPen(INK))
            vy = int(by - 14) if pts >= 0 else int(by + bh + 4)
            p.drawText(int(sx), vy, int(slot), 14,
                       Qt.AlignmentFlag.AlignCenter, str(pts))
        p.end()

    @staticmethod
    def _format_day_label(date_str: str) -> str:
        return datetime.strptime(date_str, "%Y-%m-%d").strftime("%a")


# ─────────────────────────────────────────────────────────────
# Month calendar: soft tiles with a slow hover glow
# ─────────────────────────────────────────────────────────────
class MonthCalendarWidget(QWidget):
    def __init__(self, db=None, parent=None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(420)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setMouseTracking(True)
        self.db = db
        now = datetime.now()
        self._year, self._month = now.year, now.month
        self._red_days: set = (self.db.get_red_days(self._year, self._month)
                               if self.db else set())
        self._hover_day = 0
        self._hover_amt = 0.0
        self._hover_anim = QVariantAnimation(self)
        self._hover_anim.setDuration(DUR_HOVER)
        self._hover_anim.setEasingCurve(EASE_OUT)
        self._hover_anim.valueChanged.connect(self._on_hover)
        self._pulse_t = 0.0
        self._pulse = QTimer(self)
        self._pulse.setInterval(50)
        self._pulse.timeout.connect(self._tick_pulse)
        self._pulse.start()

    def _on_hover(self, v) -> None:
        self._hover_amt = float(v)
        self.update()

    def _tick_pulse(self) -> None:
        self._pulse_t += 0.05
        self.update()

    def _geometry(self):
        cols, pad = 7, 3
        cell = (self.width() - pad * (cols - 1)) // cols
        return cols, pad, cell

    def _day_at(self, x: float, y: float) -> int:
        now = datetime.now()
        dim = calendar.monthrange(now.year, now.month)[1]
        start = calendar.monthrange(now.year, now.month)[0]
        cols, pad, cell = self._geometry()
        for day in range(1, dim + 1):
            idx = start + day - 1
            dx = (idx % cols) * (cell + pad)
            dy = 44 + (idx // cols) * (cell + pad)
            if dx <= x <= dx + cell and dy <= y <= dy + cell:
                return day
        return 0

    def mouseMoveEvent(self, event) -> None:
        d = self._day_at(event.position().x(), event.position().y())
        if d != self._hover_day:
            self._hover_day = d
            self._hover_anim.stop()
            self._hover_anim.setStartValue(0.0)
            self._hover_anim.setEndValue(1.0 if d else 0.0)
            self._hover_anim.start()

    def leaveEvent(self, event) -> None:
        self._hover_day = 0
        self._hover_amt = 0.0
        self.update()

    def mousePressEvent(self, event) -> None:
        day = self._day_at(event.position().x(), event.position().y())
        if not day:
            return
        if self.db:
            if self.db.toggle_red_day(self._year, self._month, day):
                self._red_days.add(day)
            else:
                self._red_days.discard(day)
        else:
            self._red_days ^= {day}
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        now = datetime.now()
        today_day = now.day
        dim = calendar.monthrange(now.year, now.month)[1]
        start = calendar.monthrange(now.year, now.month)[0]
        w = self.width()
        cols, pad, cell = self._geometry()

        f = QFont(); f.setPointSize(11); f.setBold(True)
        p.setFont(f)
        p.setPen(QPen(TERRACOTTA))
        p.drawText(0, 0, w, 20, Qt.AlignmentFlag.AlignCenter, now.strftime("%B %Y"))

        f2 = QFont(); f2.setPointSize(9); f2.setBold(True)
        p.setFont(f2)
        p.setPen(QPen(INK_SOFT))
        for i, d in enumerate(["M", "T", "W", "T", "F", "S", "S"]):
            p.drawText(i * (cell + pad), 22, cell, 16, Qt.AlignmentFlag.AlignCenter, d)

        for day in range(1, dim + 1):
            idx = start + day - 1
            x = (idx % cols) * (cell + pad)
            y = 44 + (idx // cols) * (cell + pad)
            rect = QRectF(x, y, cell, cell)

            if day == self._hover_day:
                rect = rect.adjusted(-1.5 * self._hover_amt, -1.5 * self._hover_amt,
                                     1.5 * self._hover_amt, 1.5 * self._hover_amt)

            radius = cell * 0.3
            if day in self._red_days:
                p.setPen(QPen(INK, 2)); p.setBrush(QBrush(TERRACOTTA))
                p.drawRoundedRect(rect, radius, radius)
                text_col = CREAM
            elif day < today_day:
                p.setPen(QPen(INK, 1.5)); p.setBrush(QBrush(TEAL))
                p.drawRoundedRect(rect, radius, radius)
                text_col = CREAM
            elif day == today_day:
                s = 1.0 + 0.04 * math.sin(self._pulse_t * (2 * math.pi / 6.0))
                r2 = QRectF(0, 0, rect.width() * s, rect.height() * s)
                r2.moveCenter(rect.center())
                p.setPen(QPen(INK, 3)); p.setBrush(QBrush(MUSTARD))
                p.drawRoundedRect(r2, cell * 0.45, cell * 0.45)
                text_col = INK
            else:
                p.setPen(QPen(INK_SOFT, 1.5, Qt.PenStyle.DashLine))
                p.setBrush(QBrush(CREAM_DARK))
                p.drawRoundedRect(rect, radius, radius)
                text_col = INK_SOFT

            fd = QFont(); fd.setPointSize(9); fd.setBold(day == today_day)
            p.setFont(fd)
            p.setPen(QPen(text_col))
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, str(day))
        p.end()