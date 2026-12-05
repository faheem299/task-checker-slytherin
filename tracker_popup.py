# tracker_popup.py
# ─────────────────────────────────────────────────────────────
# PURPOSE: Popup chart windows for book pages and work hours.
# Both inherit from BaseChartPopup which handles all drawing.
# Styled with the shared cream/ink theme (theme.py), matching
# the main page's weekly points chart.
# ─────────────────────────────────────────────────────────────

from __future__ import annotations
from typing import List, Tuple
from datetime import datetime as dt

from PyQt6.QtCore import Qt, QRectF, QVariantAnimation, QEasingCurve
from PyQt6.QtGui import QColor, QPainter, QPen, QBrush, QFont
from PyQt6.QtWidgets import QWidget

from theme import INK, INK_SOFT, TERRACOTTA, TEAL, MUSTARD, window_style


class BaseChartPopup(QWidget):
    """
    Reusable bar chart popup.
    Subclasses provide title, bar color, data, and value formatter.
    """

    WIDTH  = 400
    HEIGHT = 290

    def __init__(
        self,
        title: str,
        data: List[Tuple[str, int]],   # (date_str, value) oldest→newest
        bar_color: QColor,
        value_formatter,               # callable: int → str for bar labels
        y_unit: str = "",
        parent=None
    ) -> None:
        super().__init__(parent)
        self.title           = title
        self.data            = data
        self.bar_color       = bar_color
        self.value_formatter = value_formatter
        self.y_unit          = y_unit
        self._grow           = 0.0

        self.setWindowTitle(title)
        self.setFixedSize(self.WIDTH, self.HEIGHT)
        self.setWindowFlags(
            Qt.WindowType.Window |
            Qt.WindowType.WindowStaysOnTopHint
        )
        self.setStyleSheet(window_style())

        # Bars grow up slowly, like the weekly points chart
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(1100)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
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

        ml, mb, mt, mr = 30, 46, 62, 20
        chart_w = self.WIDTH  - ml - mr
        chart_h = self.HEIGHT - mt - mb
        baseline_y = mt + chart_h

        values  = [v for _, v in self.data]
        max_val = max(values + [1])

        # ── Title + total ─────────────────────────────────────
        tf = QFont(); tf.setPointSize(12); tf.setBold(True)
        p.setFont(tf)
        p.setPen(QPen(TERRACOTTA))
        p.drawText(ml - 10, 28, self.title)

        sf = QFont(); sf.setPointSize(9); sf.setBold(True)
        p.setFont(sf)
        p.setPen(QPen(INK_SOFT))
        p.drawText(ml - 10, 34, 200, 16,
                   Qt.AlignmentFlag.AlignLeft,
                   f"Total: {self.value_formatter(sum(values)) or '0'}")

        # ── Baseline ──────────────────────────────────────────
        p.setPen(QPen(INK, 2))
        p.drawLine(ml, baseline_y, self.WIDTH - mr, baseline_y)

        # ── Bars ──────────────────────────────────────────────
        n    = max(len(self.data), 1)
        slot = chart_w / n
        bw   = slot * 0.55

        lf = QFont(); lf.setPointSize(8)
        tiny = QFont(); tiny.setPointSize(7)

        for i, (day_str, value) in enumerate(self.data):
            sx = ml + i * slot
            bx = sx + (slot - bw) / 2
            bh = (value / max_val) * chart_h * self._grow
            by = baseline_y - bh

            if value > 0:
                p.setPen(QPen(INK, 2))
                p.setBrush(QBrush(self.bar_color))
                p.drawRoundedRect(QRectF(bx, by, bw, max(bh, 1)), 6, 6)

                p.setFont(lf)
                p.setPen(QPen(INK))
                p.drawText(int(sx), int(by) - 16, int(slot), 14,
                           Qt.AlignmentFlag.AlignCenter,
                           self.value_formatter(value))

            day = dt.strptime(day_str, "%Y-%m-%d")
            p.setFont(lf)
            p.setPen(QPen(INK))
            p.drawText(int(sx), baseline_y + 6, int(slot), 16,
                       Qt.AlignmentFlag.AlignCenter, day.strftime("%a"))
            p.setFont(tiny)
            p.setPen(QPen(INK_SOFT))
            p.drawText(int(sx), baseline_y + 21, int(slot), 14,
                       Qt.AlignmentFlag.AlignCenter, day.strftime("%d %b"))

        p.end()


class BookPagesPopup(BaseChartPopup):
    """Chart popup for daily book pages read (mustard bars)."""

    def __init__(self, data: List[Tuple[str, int]]) -> None:
        super().__init__(
            title="📚  Book Pages (Last 7 Days)",
            data=data,
            bar_color=MUSTARD,
            value_formatter=lambda v: f"{v}p",
            y_unit="pages"
        )


class WorkHoursPopup(BaseChartPopup):
    """Chart popup for daily work minutes (teal bars)."""

    def __init__(self, data: List[Tuple[str, int]]) -> None:
        super().__init__(
            title="💼  Work Hours (Last 7 Days)",
            data=data,
            bar_color=TEAL,
            value_formatter=_fmt_minutes,
            y_unit="hours"
        )


def _fmt_minutes(minutes: int) -> str:
    """Converts minutes to compact label: 90 → '1h30m', 45 → '45m'."""
    if minutes == 0:
        return ""
    h, m = divmod(minutes, 60)
    if h and m:
        return f"{h}h{m}m"
    if h:
        return f"{h}h"
    return f"{m}m"
