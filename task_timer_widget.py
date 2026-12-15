# task_timer_widget.py
# ─────────────────────────────────────────────────────────────
# PURPOSE: Widget for a single task row with optional countdown
# timer and declining progress bar. Handles its own painting.
# Timers are visual only — an expired timer never costs points.
# Styled with the shared cream/ink theme (theme.py).
# ─────────────────────────────────────────────────────────────

from __future__ import annotations
from typing import Callable, Optional

from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QColor, QPainter, QPen, QBrush, QFont
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit

from models import Task
from theme import (
    CREAM_DARK, INK, INK_SOFT, TEAL, MUSTARD, TERRACOTTA,
    FONT_BODY, rgb, input_style
)


def get_font(size: int, bold: bool = False, semibold: bool = False) -> QFont:
    f = QFont()
    f.setPointSize(size)
    if bold:
        f.setWeight(QFont.Weight.Bold)
    elif semibold:
        f.setWeight(QFont.Weight.DemiBold)
    return f


# ── Timer colours ─────────────────────────────────────────────
COLOR_OK     = TEAL          # plenty of time
COLOR_WARN   = MUSTARD       # under 25% left
COLOR_DANGER = TERRACOTTA    # overdue


def _timer_color(fraction: Optional[float]) -> QColor:
    if fraction is None:
        return COLOR_OK
    if fraction <= 0:
        return COLOR_DANGER
    if fraction <= 0.25:
        return COLOR_WARN
    return COLOR_OK


class DecliningBar(QWidget):
    """
    A horizontal bar that SHRINKS from right to left as time runs out.
    Colour: teal → mustard (25% left) → terracotta (overdue).
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._fraction: float = 1.0

    def set_fraction(self, value: float) -> None:
        self._fraction = max(0.0, min(1.0, value))
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(1, 1, self.width() - 2, self.height() - 2)
        rad = r.height() / 2

        p.setPen(QPen(INK, 1.5))
        p.setBrush(QBrush(CREAM_DARK))
        p.drawRoundedRect(r, rad, rad)

        fill_w = r.width() * self._fraction
        if fill_w > rad:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(_timer_color(self._fraction)))
            p.drawRoundedRect(QRectF(r.x(), r.y(), fill_w, r.height()), rad, rad)
            p.setPen(QPen(INK, 1.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r, rad, rad)
        p.end()


class TaskTimerRow(QWidget):
    """
    A single task row widget containing:
      - Priority stripe + title
      - Countdown label (e.g. '1h 20m left' or 'OVERDUE')
      - Declining bar (only shown when a timer is active)
      - Hidden input for setting duration (click "timer")

    on_click   : called when user left-clicks the title (complete the task)
    on_set_time: called with (task_id, duration_mins) when user sets a timer
    """

    def __init__(
        self,
        on_click:    Callable[[int], None],
        on_set_time: Callable[[int, int], None],
        parent=None
    ) -> None:
        super().__init__(parent)
        self.task: Optional[Task] = None
        self.on_click    = on_click
        self.on_set_time = on_set_time
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 1, 0, 1)
        layout.setSpacing(2)

        top = QHBoxLayout()
        top.setSpacing(6)

        self.lbl_title = QLabel("")
        self.lbl_title.setFont(get_font(11, semibold=True))
        self.lbl_title.setCursor(Qt.CursorShape.PointingHandCursor)
        self.lbl_title.mousePressEvent = self._on_title_click

        self.lbl_countdown = QLabel("")
        self.lbl_countdown.setFont(get_font(10, bold=True))
        self.lbl_countdown.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self.lbl_countdown.setStyleSheet(
            f"color:{rgb(INK_SOFT)};background:transparent;"
        )

        self.btn_timer = QLabel("timer")
        self.btn_timer.setFont(get_font(8))
        self.btn_timer.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_timer.setStyleSheet(
            f"color:{rgb(INK_SOFT)};background:transparent;text-decoration:underline;")
        self.btn_timer.setToolTip("Set timer (click)")
        self.btn_timer.mousePressEvent = self._on_timer_icon_click

        # thin coloured stripe shows priority (high / medium / low)
        self.priority_mark = QLabel()
        self.priority_mark.setFixedSize(4, 18)
        top.addWidget(self.priority_mark)
        top.addWidget(self.lbl_title, stretch=1)
        top.addWidget(self.lbl_countdown)
        top.addWidget(self.btn_timer)
        layout.addLayout(top)

        self.declining_bar = DecliningBar(self)
        self.declining_bar.setFixedHeight(8)
        self.declining_bar.setVisible(False)
        layout.addWidget(self.declining_bar)

        # deep work only: '14:00 → 16:30'
        self.lbl_window = QLabel("")
        self.lbl_window.setFont(get_font(9))
        self.lbl_window.setStyleSheet(
            f"color:{rgb(INK_SOFT)};font-family:{FONT_BODY};background:transparent;")
        self.lbl_window.setVisible(False)
        layout.addWidget(self.lbl_window)

        self.input_duration = QLineEdit()
        self.input_duration.setPlaceholderText(
            "Duration in minutes (e.g. 45), then Enter..."
        )
        self.input_duration.setFixedHeight(28)
        self.input_duration.setStyleSheet(
            input_style(MUSTARD, size=9) + "QLineEdit{padding:2px 8px;}"
        )
        self.input_duration.setVisible(False)
        self.input_duration.returnPressed.connect(self._on_duration_entered)
        layout.addWidget(self.input_duration)

    def load_task(self, task: Optional[Task]) -> None:
        """Populates the row with a task's data. None hides the row."""
        self.task = task
        if task is None:
            self.setVisible(False)
            return
        self.setVisible(True)

        mark = {1: TERRACOTTA, 2: MUSTARD}.get(task.priority, TEAL)
        self.priority_mark.setStyleSheet(
            f"background:{rgb(mark)};border-radius:2px;"
        )
        self.priority_mark.setToolTip(task.priority_label() + " priority")
        self.btn_timer.setVisible(task.kind != "deep")  # its start/finish is the timer
        self.lbl_title.setText(task.title)
        color = INK_SOFT if task.completed else INK
        self.lbl_title.setStyleSheet(
            f"color:{rgb(color)};font-family:{FONT_BODY};background:transparent;"
        )
        self._refresh_timer_display()

    def tick(self) -> None:
        """Called every minute by the main QTimer to update the countdown."""
        if self.task is None or self.task.completed:
            return
        self._refresh_timer_display()

    def _refresh_timer_display(self) -> None:
        if self.task is None:
            return

        window = self.task.window_label()
        self.lbl_window.setText(window or "")
        self.lbl_window.setVisible(window is not None)

        if not self.task.has_timer():
            self.lbl_countdown.setText("")
            self.declining_bar.setVisible(False)
            self.btn_timer.setStyleSheet(
            f"color:{rgb(INK_SOFT)};background:transparent;text-decoration:underline;")
            return

        fraction = self.task.timer_fraction()
        color    = _timer_color(fraction)
        text_col = color.darker(130) if color == COLOR_WARN else color

        self.lbl_countdown.setText(self.task.countdown_label() or "")
        self.lbl_countdown.setStyleSheet(
            f"color:{rgb(text_col)};background:transparent;"
        )
        self.declining_bar.setVisible(True)
        self.declining_bar.set_fraction(fraction or 0.0)
        self.btn_timer.setStyleSheet(
            f"color:{rgb(text_col)};background:transparent;text-decoration:underline;"
        )

    def _on_title_click(self, event) -> None:
        if self.task and event.button() == Qt.MouseButton.LeftButton:
            self.on_click(self.task.id)

    def _on_timer_icon_click(self, event) -> None:
        if self.task is None:
            return
        visible = self.input_duration.isVisible()
        self.input_duration.setVisible(not visible)
        if not visible:
            self.input_duration.clear()
            self.input_duration.setFocus()

    def _on_duration_entered(self) -> None:
        text = self.input_duration.text().strip()
        if text.isdigit() and int(text) > 0:
            self.on_set_time(self.task.id, int(text))
        self.input_duration.clear()
        self.input_duration.setVisible(False)
