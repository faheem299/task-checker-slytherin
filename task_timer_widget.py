# task_timer_widget.py
# ─────────────────────────────────────────────────────────────
# PURPOSE: Widget for a single task row with optional countdown
# timer and declining progress bar. Handles its own painting.
# ─────────────────────────────────────────────────────────────

from __future__ import annotations
from typing import Callable, Optional

from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import (
    QColor, QPainter, QPen, QBrush,
    QLinearGradient, QPainterPath
)
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QSizePolicy
)

from models import Task
from PyQt6.QtGui import QFont

def get_font(size: int, bold: bool = False, semibold: bool = False) -> "QFont":
    from PyQt6.QtGui import QFont
    f = QFont()
    f.setPointSize(size)
    if bold:
        f.setWeight(QFont.Weight.Bold)
    elif semibold:
        f.setWeight(QFont.Weight.DemiBold)
    return f
# ── Colors ────────────────────────────────────────────────────
EMERALD      = QColor(80,  200, 120)
TEXT_PRIMARY  = QColor(220, 255, 230)
TEXT_SECONDARY= QColor(140, 180, 150)
TEXT_MUTED    = QColor(100, 140, 110)
PROGRESS_BG   = QColor(30,  45,  35, 200)
COLOR_OK      = QColor(80,  200, 120)       # plenty of time — green
COLOR_WARN    = QColor(255, 180, 50)        # under 25% — amber
COLOR_DANGER  = QColor(220, 80,  80)        # overdue — red


def _timer_color(fraction: Optional[float]) -> QColor:
    """Returns the appropriate bar color based on time remaining."""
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
    Color transitions: green → amber (25% left) → red (overdue).
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._fraction: float = 1.0   # 1.0 = full, 0.0 = empty

    def set_fraction(self, value: float) -> None:
        self._fraction = max(0.0, min(1.0, value))
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = float(self.width()), float(self.height())
        r = h / 2
        color = _timer_color(self._fraction)

        # Track
        track = QPainterPath()
        track.addRoundedRect(0.0, 0.0, w, h, r, r)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(PROGRESS_BG))
        painter.drawPath(track)

        # Fill — bar shrinks from RIGHT
        fill_w = w * self._fraction
        if fill_w > 0:
            gradient = QLinearGradient(0, 0, fill_w, 0)
            dim = QColor(color.red()//2, color.green()//2, color.blue()//2)
            gradient.setColorAt(0.0, dim)
            gradient.setColorAt(1.0, color)

            fill = QPainterPath()
            fill.addRoundedRect(0.0, 0.0, fill_w, h, r, r)
            painter.setBrush(QBrush(gradient))
            painter.drawPath(fill)

            # Glowing tip at the right edge of remaining time
            tip_color = QColor(
                min(color.red() + 60, 255),
                min(color.green() + 60, 255),
                min(color.blue() + 60, 255), 200
            )
            painter.setBrush(QBrush(tip_color))
            painter.drawEllipse(int(fill_w) - 4, 0, 6, int(h))

        painter.end()


class TaskTimerRow(QWidget):
    """
    A single task row widget containing:
      - Status icon + title
      - Countdown label (e.g. '1h 20m left' or 'OVERDUE')
      - Declining bar (only shown when a timer is active)
      - Hidden input for setting duration (appears on right-click or timer icon click)

    on_click   : called when user left-clicks the title (complete the task)
    on_set_time: called with (task_id, duration_mins) when user sets a timer
    on_penalty : called with (task_id, points) when timer expires
    """

    def __init__(
        self,
        on_click:    Callable[[int], None],
        on_set_time: Callable[[int, int], None],
        on_penalty:  Callable[[int, int], None],
        parent=None
    ) -> None:
        super().__init__(parent)
        self.task: Optional[Task] = None
        self.on_click    = on_click
        self.on_set_time = on_set_time
        self.on_penalty  = on_penalty
        self._penalty_fired = False
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 1, 0, 1)
        layout.setSpacing(2)

        # ── Top row: icon + title + countdown ─────────────────
        top = QHBoxLayout()
        top.setSpacing(6)

        self.lbl_title = QLabel("")
        self.lbl_title.setFont(get_font(11, semibold=True))
        self.lbl_title.setStyleSheet(
            "color: rgba(220,255,230,255); background: transparent;"
        )
        self.lbl_title.setCursor(Qt.CursorShape.PointingHandCursor)
        self.lbl_title.mousePressEvent = self._on_title_click

        self.lbl_countdown = QLabel("")
        self.lbl_countdown.setFont(get_font(11))
        self.lbl_countdown.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self.lbl_countdown.setStyleSheet(
            "color: rgba(140,180,150,255); background: transparent;"
        )

        # Small clock icon button to set/clear timer
        self.btn_timer = QLabel("⏱")
        self.btn_timer.setFont(get_font(11))
        self.btn_timer.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_timer.setStyleSheet("background: transparent;")
        self.btn_timer.setToolTip("Set timer (click)")
        self.btn_timer.mousePressEvent = self._on_timer_icon_click

        top.addWidget(self.lbl_title, stretch=1)
        top.addWidget(self.lbl_countdown)
        top.addWidget(self.btn_timer)
        layout.addLayout(top)

        # ── Declining bar (hidden when no timer) ───────────────
        self.declining_bar = DecliningBar(self)
        self.declining_bar.setFixedHeight(6)
        self.declining_bar.setVisible(False)
        layout.addWidget(self.declining_bar)

        # ── Duration input (hidden by default) ────────────────
        self.input_duration = QLineEdit()
        self.input_duration.setPlaceholderText(
            "Duration in minutes (e.g. 45), then Enter..."
        )
        self.input_duration.setFont(get_font(12))
        self.input_duration.setFixedHeight(24)
        self.input_duration.setStyleSheet("""
            QLineEdit {
                color: rgb(220,255,230);
                background: rgba(20,30,22,200);
                border: 1px solid rgba(255,180,50,100);
                border-radius: 4px;
                padding: 2px 6px;
            }
        """)
        self.input_duration.setVisible(False)
        self.input_duration.returnPressed.connect(self._on_duration_entered)
        layout.addWidget(self.input_duration)

    def load_task(self, task: Optional[Task]) -> None:
        """
        Populates the row with a task's data.
        Pass None to hide/clear the row.
        """
        self.task = task
        self._penalty_fired = False

        if task is None:
            self.setVisible(False)
            return

        self.setVisible(True)

        # Title with status icon and priority dot
        dot = "🟢" if task.priority == 1 else "🟡" if task.priority == 2 else "🔵"
        title_text = f"{task.status_icon()}  {task.title}  {dot}"
        self.lbl_title.setText(title_text)

        # Dim completed tasks
        color = "rgba(140,180,150,255)" if task.completed else "rgba(220,255,230,255)"
        self.lbl_title.setStyleSheet(
            f"color: {color}; background: transparent;"
        )

        self._refresh_timer_display()

    def tick(self) -> None:
        """
        Called every minute by the main QTimer to update
        countdown label, bar fraction, and check for expiry.
        """
        if self.task is None or self.task.completed:
            return
        self._refresh_timer_display()
        self._check_penalty()

    def _refresh_timer_display(self) -> None:
        """Updates countdown label and declining bar from task state."""
        if self.task is None:
            return

        if not self.task.has_timer():
            self.lbl_countdown.setText("")
            self.declining_bar.setVisible(False)
            self.btn_timer.setText("⏱")
            return

        countdown = self.task.countdown_label()
        fraction  = self.task.timer_fraction()
        color     = _timer_color(fraction)

        # Countdown label with color feedback
        self.lbl_countdown.setText(countdown or "")
        self.lbl_countdown.setStyleSheet(
            f"color: rgba({color.red()},{color.green()},{color.blue()},255);"
            f"background: transparent;"
        )

        # Declining bar
        self.declining_bar.setVisible(True)
        self.declining_bar.set_fraction(fraction or 0.0)

        # Timer icon turns red when overdue
        self.btn_timer.setStyleSheet(
            f"color: rgba({color.red()},{color.green()},{color.blue()},255);"
            f"background: transparent;"
        )

    def _check_penalty(self) -> None:
        """
        Fires the penalty callback if the timer just expired
        and the penalty hasn't been applied yet.
        """
        if self.task is None:
            return
        if self._penalty_fired:
            return
        if self.task.penalty_applied:
            return
        if not self.task.has_timer():
            return

        remaining = self.task.seconds_remaining()
        if remaining is not None and remaining <= 0:
            self._penalty_fired = True
            self.on_penalty(self.task.id, self.task.priority_points())

    def _on_title_click(self, event) -> None:
        """Left-click on title → complete the task."""
        if self.task and event.button() == Qt.MouseButton.LeftButton:
            self.on_click(self.task.id)

    def _on_timer_icon_click(self, event) -> None:
        """Click ⏱ → toggle the duration input field."""
        if self.task is None:
            return
        visible = self.input_duration.isVisible()
        self.input_duration.setVisible(not visible)
        if not visible:
            self.input_duration.clear()
            self.input_duration.setFocus()

    def _on_duration_entered(self) -> None:
        """Parse the typed duration and call on_set_time."""
        text = self.input_duration.text().strip()
        if text.isdigit() and int(text) > 0:
            self.on_set_time(self.task.id, int(text))
        self.input_duration.clear()
        self.input_duration.setVisible(False)