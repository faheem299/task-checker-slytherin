# planner_popup.py
# ─────────────────────────────────────────────────────────────
# PURPOSE: Weekly planner popup window.
# Shows 7 days (Sat→Fri) as columns.
# Each day has a free-form item list with add/done/delete.
# Navigate previous/next week with arrow buttons.
# Styled with the shared cream/ink theme (theme.py).
# ─────────────────────────────────────────────────────────────

from __future__ import annotations
from datetime import date, timedelta
from typing import List

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton,
    QScrollArea, QSizePolicy
)

from planner import PlannerManager, PlannerItem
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
      - Scrollable list of items
      - Input field to add new items
    """

    def __init__(
        self,
        day_date: date,
        items: List[PlannerItem],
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
        self._build(items)

    def _build(self, items: List[PlannerItem]) -> None:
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

        # ── Add input ─────────────────────────────────────────
        self.input_item = QLineEdit()
        self.input_item.setPlaceholderText("Add plan...")
        self.input_item.setStyleSheet(
            input_style(TERRACOTTA if self.is_today else TEAL, size=8)
            + "QLineEdit{padding:3px 6px;border-radius:8px;}"
        )
        self.input_item.returnPressed.connect(self._submit)
        root.addWidget(self.input_item)

    def _make_item_row(self, item: PlannerItem) -> QWidget:
        row = QWidget()
        row.setStyleSheet("background:transparent;border:none;")
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 1, 0, 1)
        layout.setSpacing(4)

        btn_done = QPushButton("✓" if item.done else "")
        btn_done.setFixedSize(18, 18)
        btn_done.setCursor(Qt.CursorShape.PointingHandCursor)
        fill = TEAL if item.done else CREAM_DARK
        btn_done.setStyleSheet(
            f"QPushButton{{color:{rgb(CREAM)};background:{rgb(fill)};"
            f"border:2px solid {rgb(INK)};border-radius:9px;"
            f"font-size:7pt;font-weight:bold;}}"
            f"QPushButton:hover{{background:{rgb(TEAL.lighter(120))};}}"
        )
        btn_done.clicked.connect(lambda checked, i=item.id: self.on_toggle(i))

        lbl = QLabel(item.content)
        f = QFont()
        f.setPointSize(9)
        f.setStrikeOut(item.done)
        lbl.setFont(f)
        lbl.setWordWrap(True)
        lbl.setStyleSheet(
            f"color:{rgb(INK_SOFT if item.done else INK)};"
            f"background:transparent;border:none;"
        )

        btn_del = QPushButton("×")
        btn_del.setFixedSize(16, 16)
        btn_del.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_del.setStyleSheet(ghost_button_style(TERRACOTTA, size=10))
        btn_del.clicked.connect(lambda checked, i=item.id: self.on_delete(i))

        layout.addWidget(btn_done, alignment=Qt.AlignmentFlag.AlignTop)
        layout.addWidget(lbl, stretch=1)
        layout.addWidget(btn_del, alignment=Qt.AlignmentFlag.AlignTop)
        return row

    def _submit(self) -> None:
        text = self.input_item.text().strip()
        if text:
            self.on_add(self.day_date, text)
            self.input_item.clear()


class WeeklyPlannerPopup(QWidget):
    """
    Main weekly planner popup.
    Shows 7 day columns (Sat→Fri) for the current or navigated week.
    """

    def __init__(
        self,
        planner: PlannerManager,
        on_points_changed: callable = None
    ) -> None:
        super().__init__()
        self.planner           = planner
        self.on_points_changed = on_points_changed
        self._ref_date   = date.today()
        self._week_dates = []

        self.setWindowTitle("🗓  Weekly Planner")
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
            b.setFixedSize(34, 32)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(button_style(SKY, INK, size=10)
                            + "QPushButton{padding:0;}")
            return b

        btn_prev = nav_btn("◀")
        btn_prev.clicked.connect(self._prev_week)
        btn_next = nav_btn("▶")
        btn_next.clicked.connect(self._next_week)

        self.lbl_week = label("", size=12, bold=True, color=INK, display=True)
        self.lbl_week.setAlignment(Qt.AlignmentFlag.AlignCenter)

        btn_today = button("Today", TERRACOTTA, CREAM)
        btn_today.setFixedHeight(32)
        btn_today.clicked.connect(self._go_today)

        header_row.addWidget(btn_prev)
        header_row.addStretch()
        header_row.addWidget(header("🗓  Weekly Planner", size=14, color=TEAL))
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

        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        today = date.today()
        total_items = done_items = 0

        for day in self._week_dates:
            day_items = items_by_day.get(day.isoformat(), [])
            total_items += len(day_items)
            done_items  += sum(1 for i in day_items if i.done)
            self.grid_layout.addWidget(DayColumn(
                day_date=day,
                items=day_items,
                on_add=self._on_add,
                on_toggle=self._on_toggle,
                on_delete=self._on_delete,
                is_today=(day == today)
            ))

        if total_items > 0:
            pct = int(done_items / total_items * 100)
            self.lbl_stats.setText(
                f"{done_items}/{total_items} items done this week  ({pct}% complete)"
            )
        else:
            self.lbl_stats.setText("No items planned yet — add some below each day")

    def _on_add(self, day_date: date, content: str) -> None:
        self.planner.add_item(day_date, content)
        self._refresh()

    def _on_toggle(self, item_id: int) -> None:
        self.planner.toggle_done(item_id)
        self._refresh()

    def _on_delete(self, item_id: int) -> None:
        self.planner.delete_item(item_id)
        self._refresh()

    def _prev_week(self) -> None:
        self._ref_date -= timedelta(weeks=1)
        self._refresh()

    def _next_week(self) -> None:
        self._ref_date += timedelta(weeks=1)
        self._refresh()

    def _go_today(self) -> None:
        self._ref_date = date.today()
        self._refresh()
