# tracker_popups.py
# ─────────────────────────────────────────────────────────────
# PURPOSE: Popup chart windows for book pages and work hours.
# Both inherit from BaseChartPopup which handles all drawing.
# ─────────────────────────────────────────────────────────────

from __future__ import annotations
from typing import List, Tuple, Optional
from datetime import datetime as dt

from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import (
    QColor, QPainter, QPen, QBrush,
    QLinearGradient, QPainterPath, QFont
)
from PyQt6.QtWidgets import QWidget

# ── Palette ───────────────────────────────────────────────────
EMERALD       = QColor(80,  200, 120)
GOLD          = QColor(255, 200, 80)
BLUE_ACCENT   = QColor(80,  160, 255)
TEXT_PRIMARY  = QColor(220, 255, 230)
TEXT_SECONDARY= QColor(140, 180, 150)
PROGRESS_BG   = QColor(30,  45,  35, 200)
BG_DARK       = QColor(16,  22,  18, 255)


class BaseChartPopup(QWidget):
    """
    Reusable bar chart popup.
    Subclasses provide title, bar color, data, and y-axis label formatter.
    """

    WIDTH  = 400
    HEIGHT = 280

    def __init__(
        self,
        title: str,
        data: List[Tuple[str, int]],   # (date_str, value) oldest→newest
        bar_color: QColor,
        value_formatter,               # callable: int → str for bar labels
        y_unit: str = "",              # shown in title e.g. "pages" or "hours"
        parent=None
    ) -> None:
        super().__init__(parent)
        self.title           = title
        self.data            = data
        self.bar_color       = bar_color
        self.value_formatter = value_formatter
        self.y_unit          = y_unit

        self.setWindowTitle(title)
        self.setFixedSize(self.WIDTH, self.HEIGHT)
        self.setWindowFlags(
            Qt.WindowType.Window |
            Qt.WindowType.WindowStaysOnTopHint
        )
        self.setStyleSheet("background-color: rgb(16, 22, 18);")

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        margin_left   = 44
        margin_bottom = 44
        margin_top    = 36
        margin_right  = 16

        chart_w = self.WIDTH  - margin_left - margin_right
        chart_h = self.HEIGHT - margin_top  - margin_bottom

        values  = [v for _, v in self.data]
        max_val = max(values + [1])

        # ── Title ─────────────────────────────────────────────
        f_title = QFont()
        f_title.setPointSize(11)
        f_title.setBold(True)
        painter.setFont(f_title)
        painter.setPen(QPen(EMERALD))
        painter.drawText(margin_left, 24, self.title)

        # ── Total badge (top right) ───────────────────────────
        total = sum(values)
        f_small = QFont()
        f_small.setPointSize(9)
        painter.setFont(f_small)
        painter.setPen(QPen(TEXT_SECONDARY))
        total_label = f"Total: {self.value_formatter(total)}"
        painter.drawText(
            self.WIDTH - margin_right - 120, 24, 120, 16,
            Qt.AlignmentFlag.AlignRight, total_label
        )

        # ── Baseline ──────────────────────────────────────────
        baseline_y = margin_top + chart_h
        painter.setPen(QPen(QColor(80, 200, 120, 40), 1))
        painter.drawLine(
            margin_left, baseline_y,
            self.WIDTH - margin_right, baseline_y
        )

        # ── Bars ──────────────────────────────────────────────
        bar_count      = len(self.data)
        bar_slot_width = chart_w / bar_count
        bar_width      = bar_slot_width * 0.55

        f_label = QFont()
        f_label.setPointSize(8)
        painter.setFont(f_label)

        for i, (day_str, value) in enumerate(self.data):
            slot_x = margin_left + i * bar_slot_width
            bar_x  = slot_x + (bar_slot_width - bar_width) / 2

            bar_h  = (value / max_val) * chart_h if max_val > 0 else 0
            bar_y  = baseline_y - bar_h

            # Bar gradient
            if bar_h > 0:
                gradient = QLinearGradient(0, bar_y + bar_h, 0, bar_y)
                dim = QColor(
                    self.bar_color.red() // 2,
                    self.bar_color.green() // 2,
                    self.bar_color.blue() // 2
                )
                gradient.setColorAt(0.0, dim)
                gradient.setColorAt(1.0, self.bar_color)

                path = QPainterPath()
                path.addRoundedRect(
                    QRectF(bar_x, bar_y, bar_width, bar_h), 3, 3
                )
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(gradient))
                painter.drawPath(path)

                # Value label above bar
                painter.setPen(QPen(TEXT_PRIMARY))
                painter.drawText(
                    int(slot_x), int(bar_y) - 14,
                    int(bar_slot_width), 14,
                    Qt.AlignmentFlag.AlignCenter,
                    self.value_formatter(value) if value > 0 else ""
                )

            # Day label below baseline
            painter.setPen(QPen(TEXT_SECONDARY))
            weekday = dt.strptime(day_str, "%Y-%m-%d").strftime("%a")
            painter.drawText(
                int(slot_x),
                int(baseline_y) + 6,
                int(bar_slot_width), 16,
                Qt.AlignmentFlag.AlignCenter, weekday
            )

            # Date label (smaller, below weekday)
            f_tiny = QFont()
            f_tiny.setPointSize(7)
            painter.setFont(f_tiny)
            painter.setPen(QPen(QColor(100, 140, 110)))
            date_short = dt.strptime(day_str, "%Y-%m-%d").strftime("%d %b")
            painter.drawText(
                int(slot_x),
                int(baseline_y) + 20,
                int(bar_slot_width), 14,
                Qt.AlignmentFlag.AlignCenter, date_short
            )
            painter.setFont(f_label)   # reset font for next iteration

        painter.end()


class BookPagesPopup(BaseChartPopup):
    """
    Chart popup for daily book pages read.
    Bar color: gold. Value shown as raw page count.
    """
    def __init__(self, data: List[Tuple[str, int]]) -> None:
        super().__init__(
            title="📚  Book Pages (Last 7 Days)",
            data=data,
            bar_color=GOLD,
            value_formatter=lambda v: f"{v}p",
            y_unit="pages"
        )


class WorkHoursPopup(BaseChartPopup):
    """
    Chart popup for daily work minutes.
    Bar color: blue. Value shown as Xh Ym.
    """
    def __init__(self, data: List[Tuple[str, int]]) -> None:
        super().__init__(
            title="💼  Work Hours (Last 7 Days)",
            data=data,
            bar_color=BLUE_ACCENT,
            value_formatter=_fmt_minutes,
            y_unit="hours"
        )


def _fmt_minutes(minutes: int) -> str:
    """Converts minutes to compact label: 90 → '1h30m', 45 → '45m'."""
    if minutes == 0:
        return ""
    h = minutes // 60
    m = minutes % 60
    if h > 0 and m > 0:
        return f"{h}h{m}m"
    if h > 0:
        return f"{h}h"
    return f"{m}m"