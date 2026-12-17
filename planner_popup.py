# planner_popup.py
# ─────────────────────────────────────────────────────────────
# PURPOSE: Weekly planner popup window.
# Shows 7 days (Sat→Fri) as columns.
# Each day has a free-form item list with add/done/delete, plus
# deep/shallow tasks planned ahead (they join the daily list that day).
# Navigate previous/next week with arrow buttons.
# Styled with the shared cream/ink theme (theme.py).
# ─────────────────────────────────────────────────────────────

from __future__ import annotations
from datetime import date, datetime, time, timedelta
from typing import List

from PyQt6.QtCore import Qt, QDate, QDateTime, QPoint, QTime
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton,
    QScrollArea, QSizePolicy, QDateTimeEdit, QToolTip
)

from database import DatabaseManager
from models import Task, split_priority
from planner import PlannerManager, PlannerItem
from points import PointsManager
from theme import (
    CREAM, CREAM_DARK, PAPER, INK, INK_SOFT, TERRACOTTA, TEAL, MUSTARD, SKY,
    rgb, window_style, label, header, style_card, input_style,
    button, button_style, ghost_button_style, scrollbar_style, divider
)

DAY_NAMES = ["Sat", "Sun", "Mon", "Tue", "Wed", "Thu", "Fri"]


class DayColumn(QWidget):
    """
    One day column in the planner grid.
    Contains:
      - Day header (name + date, highlighted if today)
      - Scrollable list of plans and planned tasks
      - Plan / Deep / Shallow choice + input to add (deep also asks start/finish)

    on_toggle / on_delete get the PlannerItem or Task itself.
    on_add gets (day, text, mode, start, finish).
    """

    def __init__(
        self,
        day_date: date,
        items: List[PlannerItem],
        tasks: List[Task],
        on_add:    callable,
        on_toggle: callable,
        on_delete: callable,
        is_today:  bool = False,
        parent=None
    ) -> None:
        super().__init__(parent)
        self.day_date  = day_date
        self.on_add    = on_add
        self.on_toggle = on_toggle
        self.on_delete = on_delete
        self.is_today  = is_today
        self.items     = items
        self._build(items + tasks)

    def _build(self, items: list) -> None:
        style_card(
            self,
            bg=MUSTARD.lighter(135) if self.is_today else PAPER,
            border=INK,
            width=3 if self.is_today else 2,
            radius=14,
            name="dayColumn",
        )
        self.setSizePolicy(QSizePolicy.Policy.Expanding,
                           QSizePolicy.Policy.Expanding)

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(4)

        # ── Header ────────────────────────────────────────────
        bd_index = (self.day_date.weekday() - 5) % 7   # Sat=0 ... Fri=6
        header_color = TERRACOTTA if self.is_today else TEAL
        lbl_day = label(DAY_NAMES[bd_index], size=11, bold=True,
                        color=header_color, display=True)
        lbl_day.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_date = label(self.day_date.strftime("%d %b"), size=8,
                         color=INK_SOFT)
        lbl_date.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(lbl_day)
        root.addWidget(lbl_date)
        root.addWidget(divider())

        # ── Items ─────────────────────────────────────────────
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet(
            "QScrollArea{border:none;background:transparent;}"
            "QScrollArea > QWidget > QWidget{background:transparent;}"
            + scrollbar_style()
        )

        items_widget = QWidget()
        items_widget.setStyleSheet("background:transparent;")
        items_layout = QVBoxLayout(items_widget)
        items_layout.setContentsMargins(0, 0, 0, 0)
        items_layout.setSpacing(4)
        for item in items:
            items_layout.addWidget(self._make_item_row(item))
        items_layout.addStretch()
        scroll.setWidget(items_widget)
        root.addWidget(scroll, stretch=1)

        # ── Add: Plan / Deep / Shallow, then the input ────────
        accent = TERRACOTTA if self.is_today else TEAL
        self.input_item = QLineEdit()
        self.input_item.setPlaceholderText("Add plan...")
        self.input_item.setStyleSheet(
            input_style(accent, size=8)
            + "QLineEdit{padding:3px 6px;border-radius:8px;}"
        )
        self.input_item.returnPressed.connect(self._submit)

        modes = QHBoxLayout()
        modes.setSpacing(2)
        self._mode_btns = {}
        for mode in ("Plan", "Deep", "Shallow"):
            b = QPushButton(mode)
            b.setCheckable(True)
            b.setAutoExclusive(True)
            b.setFixedHeight(18)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(
                f"QPushButton{{color:{rgb(INK_SOFT)};background:transparent;"
                f"border:1px solid {rgb(INK_SOFT)};border-radius:6px;"
                f"font-size:7pt;padding:0 4px;}}"
                f"QPushButton:checked{{color:{rgb(CREAM)};background:{rgb(accent)};"
                f"border-color:{rgb(INK)};}}"
            )
            modes.addWidget(b)
            self._mode_btns[mode] = b
        self._mode_btns["Plan"].setChecked(True)
        for b in self._mode_btns.values():
            b.toggled.connect(self._on_mode)

        # deep work window, on this day by default
        self.dt_start, self.dt_finish = self._make_dt(9), self._make_dt(10)

        root.addLayout(modes)
        root.addWidget(self.input_item)
        root.addWidget(self.dt_start)
        root.addWidget(self.dt_finish)

    def _make_dt(self, hour: int) -> QDateTimeEdit:
        d = self.day_date
        e = QDateTimeEdit(QDateTime(QDate(d.year, d.month, d.day), QTime(hour, 0)))
        e.setCalendarPopup(True)
        e.setDisplayFormat("d MMM  HH:mm")
        e.setStyleSheet(
            f"QDateTimeEdit{{color:{rgb(INK)};background:{rgb(CREAM_DARK)};"
            f"border:2px solid {rgb(TERRACOTTA if self.is_today else TEAL)};"
            f"border-radius:8px;padding:2px 6px;font-size:8pt;}}"
        )
        e.setVisible(False)
        return e

    def _mode(self) -> str:
        return next(m for m, b in self._mode_btns.items() if b.isChecked())

    def _on_mode(self) -> None:
        mode = self._mode()
        self.dt_start.setVisible(mode == "Deep")
        self.dt_finish.setVisible(mode == "Deep")
        self.input_item.setPlaceholderText(
            "Add plan..." if mode == "Plan" else f"{mode} task, then 1/2/3...")
        self.input_item.setFocus()

    def _make_item_row(self, item) -> QWidget:
        """A plan (PlannerItem) or a planned deep/shallow Task."""
        is_task = isinstance(item, Task)
        done = item.completed if is_task else item.done
        row = QWidget()
        row.setStyleSheet("background:transparent;border:none;")
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 1, 0, 1)
        layout.setSpacing(4)

        btn_done = QPushButton("✓" if done else "")
        btn_done.setFixedSize(18, 18)
        btn_done.setCursor(Qt.CursorShape.PointingHandCursor)
        fill = TEAL if done else CREAM_DARK
        btn_done.setStyleSheet(
            f"QPushButton{{color:{rgb(CREAM)};background:{rgb(fill)};"
            f"border:2px solid {rgb(INK)};border-radius:9px;"
            f"font-size:7pt;font-weight:bold;}}"
            f"QPushButton:hover{{background:{rgb(TEAL.lighter(120))};}}"
        )
        btn_done.clicked.connect(lambda checked, i=item: self.on_toggle(i))

        lbl = QLabel(item.title if is_task else item.content)
        f = QFont()
        f.setPointSize(9)
        f.setStrikeOut(done)
        lbl.setFont(f)
        lbl.setWordWrap(True)
        lbl.setStyleSheet(
            f"color:{rgb(INK_SOFT if done else INK)};"
            f"background:transparent;border:none;"
        )
        text_col = QVBoxLayout()
        text_col.setSpacing(0)
        text_col.addWidget(lbl)
        if is_task:
            deep = item.kind == "deep"
            tag = f"{'Deep' if deep else 'Shallow'} · {item.priority_label()}"
            window = item.window_label(datetime.combine(self.day_date, time()))
            if window:
                tag += f" · {window}"
            lbl_tag = QLabel(tag)
            lbl_tag.setWordWrap(True)
            lbl_tag.setStyleSheet(
                f"color:{rgb(TERRACOTTA if deep else TEAL)};font-size:7pt;"
                f"font-weight:bold;background:transparent;border:none;"
            )
            text_col.addWidget(lbl_tag)

        btn_del = QPushButton("×")
        btn_del.setFixedSize(16, 16)
        btn_del.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_del.setStyleSheet(ghost_button_style(TERRACOTTA, size=10))
        btn_del.clicked.connect(lambda checked, i=item: self.on_delete(i))

        layout.addWidget(btn_done, alignment=Qt.AlignmentFlag.AlignTop)
        layout.addLayout(text_col, stretch=1)
        layout.addWidget(btn_del, alignment=Qt.AlignmentFlag.AlignTop)
        return row

    def _submit(self) -> None:
        text = self.input_item.text().strip()
        if not text:
            return
        mode = self._mode()
        if mode == "Deep":
            start = self.dt_start.dateTime().toPyDateTime()
            finish = self.dt_finish.dateTime().toPyDateTime()
            if finish <= start:
                QToolTip.showText(
                    self.dt_finish.mapToGlobal(QPoint(0, self.dt_finish.height())),
                    "Finish must be after start", self.dt_finish)
                return
            self.on_add(self.day_date, text, mode, start, finish)
        else:
            self.on_add(self.day_date, text, mode, None, None)
        self.input_item.clear()


class WeeklyPlannerPopup(QWidget):
    """
    Main weekly planner popup.
    Shows 7 day columns (Sat→Fri) for the current or navigated week.
    """

    def __init__(
        self,
        planner: PlannerManager,
        db: DatabaseManager,
        on_points_changed: callable = None,
        on_tasks_changed: callable = None
    ) -> None:
        super().__init__()
        self.planner           = planner
        self.db                = db
        self.on_points_changed = on_points_changed
        self.on_tasks_changed  = on_tasks_changed
        self._ref_date   = date.today()
        self._week_dates = []

        self.setWindowTitle("Weekly Planner")
        self.setMinimumSize(900, 560)
        self.resize(1000, 620)
        self.setWindowFlags(
            Qt.WindowType.Window |
            Qt.WindowType.WindowStaysOnTopHint
        )
        self.setStyleSheet(window_style())
        self._build_ui()
        self._refresh()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        # ── Header row ────────────────────────────────────────
        header_row = QHBoxLayout()

        def nav_btn(text: str) -> QPushButton:
            b = QPushButton(text)
            b.setFixedHeight(32)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(button_style(SKY, INK, size=10)
                            + "QPushButton{padding:0 10px;}")
            return b

        btn_prev = nav_btn("Prev")
        btn_prev.clicked.connect(self._prev_week)
        btn_next = nav_btn("Next")
        btn_next.clicked.connect(self._next_week)

        self.lbl_week = label("", size=12, bold=True, color=INK, display=True)
        self.lbl_week.setAlignment(Qt.AlignmentFlag.AlignCenter)

        btn_today = button("Today", TERRACOTTA, CREAM)
        btn_today.setFixedHeight(32)
        btn_today.clicked.connect(self._go_today)

        header_row.addWidget(btn_prev)
        header_row.addStretch()
        header_row.addWidget(header("Weekly Planner", size=14, color=TEAL))
        header_row.addStretch()
        header_row.addWidget(self.lbl_week)
        header_row.addStretch()
        header_row.addWidget(btn_today)
        header_row.addWidget(btn_next)
        root.addLayout(header_row)

        # ── Day columns ───────────────────────────────────────
        self.grid_widget = QWidget()
        self.grid_widget.setStyleSheet("background:transparent;")
        self.grid_layout = QHBoxLayout(self.grid_widget)
        self.grid_layout.setSpacing(8)
        self.grid_layout.setContentsMargins(0, 0, 0, 0)
        root.addWidget(self.grid_widget, stretch=1)

        # ── Footer stats ──────────────────────────────────────
        self.lbl_stats = label("", size=9, color=INK_SOFT)
        self.lbl_stats.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(self.lbl_stats)

    def _refresh(self) -> None:
        """Recomputes week dates, fetches items, rebuilds columns."""
        self._week_dates = self.planner.get_week_dates(self._ref_date)
        self.lbl_week.setText(self.planner.get_week_label(self._week_dates))
        items_by_day = self.planner.get_items_for_week(self._week_dates)
        tasks_by_day = self.db.get_planned_tasks(self._week_dates)

        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        today = date.today()
        total_items = done_items = 0

        for day in self._week_dates:
            day_items = items_by_day.get(day.isoformat(), [])
            day_tasks = tasks_by_day.get(day.isoformat(), [])
            total_items += len(day_items) + len(day_tasks)
            done_items  += (sum(1 for i in day_items if i.done)
                            + sum(1 for t in day_tasks if t.completed))
            self.grid_layout.addWidget(DayColumn(
                day_date=day,
                items=day_items,
                tasks=day_tasks,
                on_add=self._on_add,
                on_toggle=self._on_toggle,
                on_delete=self._on_delete,
                is_today=(day == today)
            ))

        if total_items > 0:
            pct = int(done_items / total_items * 100)
            self.lbl_stats.setText(
                f"{done_items} of {total_items} done this week ({pct}%)"
            )
        else:
            self.lbl_stats.setText("Nothing planned yet")

    def _on_add(self, day_date: date, text: str, mode: str,
                start: datetime = None, finish: datetime = None) -> None:
        if mode == "Plan":
            self.planner.add_item(day_date, text)
        else:
            title, priority = split_priority(text)
            if not title:
                return
            # a deep task joins the daily list on its start day
            self.db.add_task(title, priority, start, finish,
                             plan_day=start.date() if start else day_date)
            self._tasks_changed()
        self._refresh()

    def _on_toggle(self, item) -> None:
        if isinstance(item, Task):
            if item.completed:
                self.db.uncomplete_task(item.id)
            elif self.db.complete_task(item.id):
                self._award(PointsManager.PRIORITY_POINTS[item.kind].get(item.priority, 0))
            self._tasks_changed()
        else:
            self._award(self.planner.toggle_done(item.id))
        self._refresh()

    def _on_delete(self, item) -> None:
        if isinstance(item, Task):
            self.db.delete_task(item.id)
            self._tasks_changed()
        else:
            self.planner.delete_item(item.id)
        self._refresh()

    def _award(self, points: int) -> None:
        if points and self.on_points_changed:
            self.on_points_changed(points)

    def _tasks_changed(self) -> None:
        """Lets the overlay's daily list pick up the change right away."""
        if self.on_tasks_changed:
            self.on_tasks_changed()

    def _prev_week(self) -> None:
        self._ref_date -= timedelta(weeks=1)
        self._refresh()

    def _next_week(self) -> None:
        self._ref_date += timedelta(weeks=1)
        self._refresh()

    def _go_today(self) -> None:
        self._ref_date = date.today()
        self._refresh()
