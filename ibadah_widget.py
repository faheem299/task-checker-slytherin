# ibadah_widget.py
# ─────────────────────────────────────────────────────────────
# PURPOSE: UI widget for the ibadah section of the overlay.
# Shows four progress bars with click-to-add-count interaction.
# Designed to be dropped into OverlayWindow's layout directly.
# Styled with the shared cream/ink theme (theme.py).
# ─────────────────────────────────────────────────────────────

from __future__ import annotations
from typing import Callable

from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QPainter, QPen, QBrush, QLinearGradient
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLineEdit

from ibadah import IbadahManager, IbadahItem
from theme import (
    CREAM, CREAM_DARK, INK, INK_SOFT, TEAL, MUSTARD, TERRACOTTA,
    FONT_BODY, rgb, label, input_style
)


def _name_style(completed: bool) -> str:
    color = MUSTARD.darker(135) if completed else INK
    return (f"color:{rgb(color)};font-size:9pt;font-weight:bold;"
            f"font-family:{FONT_BODY};background:transparent;")


class IbadahProgressBar(QWidget):
    """
    A single ibadah item row: name label, custom progress bar,
    count label, and a hidden QLineEdit for input.

    Click anywhere on the bar → input field appears → type number
    → press Enter → progress increases by that amount.
    """

    BAR_HEIGHT = 14

    def __init__(
        self,
        item: IbadahItem,
        on_submit: Callable[[int, int], None],   # (ibadah_id, amount) → None
        parent=None
    ) -> None:
        super().__init__(parent)
        self.item = item
        self.on_submit = on_submit
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 2, 0, 2)
        layout.setSpacing(3)

        top_row = QHBoxLayout()
        top_row.setSpacing(0)

        self.lbl_name = label(self.item.name, size=9, bold=True)
        self.lbl_name.setStyleSheet(_name_style(self.item.completed))

        self.lbl_count = label(self._count_text(), size=8, color=INK_SOFT)
        self.lbl_count.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )

        top_row.addWidget(self.lbl_name)
        top_row.addStretch()
        top_row.addWidget(self.lbl_count)
        layout.addLayout(top_row)

        self.bar = _ClickableBar(self.item, self._on_bar_clicked)
        self.bar.setFixedHeight(self.BAR_HEIGHT)
        layout.addWidget(self.bar)

        self.input_field = QLineEdit()
        self.input_field.setPlaceholderText(
            f"Add count (remaining: {self.item.remaining()})..."
        )
        self.input_field.setFixedHeight(26)
        self.input_field.setStyleSheet(
            input_style(TEAL, size=8) + "QLineEdit{padding:2px 8px;}"
        )
        self.input_field.setVisible(False)
        self.input_field.returnPressed.connect(self._on_enter_pressed)
        layout.addWidget(self.input_field)

    def update_item(self, item: IbadahItem) -> None:
        """Called after progress changes to refresh bar and label."""
        self.item = item
        self.bar.item = item
        self.lbl_count.setText(self._count_text())
        self.input_field.setPlaceholderText(
            f"Add count (remaining: {item.remaining()})..."
        )
        self.lbl_name.setStyleSheet(_name_style(item.completed))
        self.bar.update()

    def _on_bar_clicked(self) -> None:
        visible = self.input_field.isVisible()
        self.input_field.setVisible(not visible)
        if not visible:
            self.input_field.setFocus()
            self.input_field.clear()

    def _on_enter_pressed(self) -> None:
        text = self.input_field.text().strip()
        if text.isdigit() and int(text) > 0:
            self.on_submit(self.item.id, int(text))
        self.input_field.clear()
        self.input_field.setVisible(False)

    def _count_text(self) -> str:
        return f"{self.item.progress}/{self.item.target}"


class _ClickableBar(QWidget):
    """Fat ink-outlined progress bar (same style as the day progress bar)."""

    def __init__(self, item: IbadahItem, on_click: Callable, parent=None) -> None:
        super().__init__(parent)
        self.item = item
        self.on_click = on_click
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.on_click()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        r = QRectF(1, 1, self.width() - 2, self.height() - 2)
        rad = r.height() / 2

        # Track
        p.setPen(QPen(INK, 2))
        p.setBrush(QBrush(CREAM_DARK))
        p.drawRoundedRect(r, rad, rad)

        # Fill
        fill_w = r.width() * self.item.fraction()
        if fill_w > rad:
            g = QLinearGradient(r.x(), 0, r.x() + fill_w, 0)
            if self.item.completed:
                g.setColorAt(0.0, MUSTARD.darker(110))
                g.setColorAt(1.0, MUSTARD)
            else:
                g.setColorAt(0.0, TEAL)
                g.setColorAt(1.0, TEAL.lighter(115))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(g))
            p.drawRoundedRect(QRectF(r.x(), r.y(), fill_w, r.height()), rad, rad)

            # re-draw outline on top so the fill stays inside the ink line
            p.setPen(QPen(INK, 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r, rad, rad)

            # little cream highlight dot at the tip
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(CREAM))
            p.drawEllipse(QRectF(r.x() + fill_w - rad - 2, r.y() + 3,
                                 4, 4))

        p.end()


class IbadahSectionWidget(QWidget):
    """
    The complete ibadah section — header + four IbadahProgressBar rows.
    Dropped directly into OverlayWindow's main layout.
    """

    def __init__(
        self,
        ibadah_manager: IbadahManager,
        points_manager,       # PointsManager
        daily_stats,          # DailyStatsManager
        on_points_changed: Callable,
        parent=None
    ) -> None:
        super().__init__(parent)
        self.ibadah  = ibadah_manager
        self.points  = points_manager
        self.stats   = daily_stats
        self.on_points_changed = on_points_changed

        self._bar_widgets: list[IbadahProgressBar] = []
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        layout.addWidget(label("🌿  Daily Ibadah", size=13, bold=True,
                               color=TERRACOTTA, display=True))

        for item in self.ibadah.get_today_items():
            bar_widget = IbadahProgressBar(
                item=item, on_submit=self._handle_progress_submit
            )
            self._bar_widgets.append(bar_widget)
            layout.addWidget(bar_widget)

    def _handle_progress_submit(self, ibadah_id: int, amount: int) -> None:
        """
        Update progress; if this update caused a NEW completion,
        award the item's points.
        """
        before = {i.id: i for i in self.ibadah.get_today_items()}
        was_completed = before[ibadah_id].completed

        updated = self.ibadah.add_progress(ibadah_id, amount)

        if updated.completed and not was_completed:
            # award_points_flat already records the daily stat
            self.points.award_points_flat(updated.points)

        self.refresh()
        self.on_points_changed()

    def refresh(self) -> None:
        """Reloads today's ibadah data and updates all bar widgets."""
        for i, item in enumerate(self.ibadah.get_today_items()):
            if i < len(self._bar_widgets):
                self._bar_widgets[i].update_item(item)
