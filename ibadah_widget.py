# ibadah_widget.py
# ─────────────────────────────────────────────────────────────
# PURPOSE: UI widget for the ibadah section of the overlay.
# Shows four progress bars with click-to-add-count interaction.
# Designed to be dropped into OverlayWindow's layout directly.
# ─────────────────────────────────────────────────────────────

from __future__ import annotations
from typing import TYPE_CHECKING, Callable

from PyQt6.QtCore import Qt, QRectF, QTimer
from PyQt6.QtGui import (
    QColor, QPainter, QPen, QBrush,
    QLinearGradient, QPainterPath, QFont
)
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QSizePolicy
)

from ibadah import IbadahManager, IbadahItem

if TYPE_CHECKING:
    from points import PointsManager
    from daily_stats import DailyStatsManager

# ── Colors (matching main palette) ───────────────────────────
EMERALD        = QColor(80, 200, 120)
EMERALD_DIM    = QColor(80, 200, 120, 60)
GOLD           = QColor(255, 200, 80)       # gold for completed items
GOLD_DIM       = QColor(255, 200, 80, 60)
TEXT_PRIMARY   = QColor(220, 255, 230)
TEXT_SECONDARY = QColor(140, 180, 150)
PROGRESS_BG    = QColor(30, 45, 35, 200)
RED            = QColor(220, 90, 90)


class IbadahProgressBar(QWidget):
    """
    A single ibadah item row: name label, custom progress bar,
    count label, and a hidden QLineEdit for input.

    Click anywhere on the bar → input field appears → type number
    → press Enter → progress increases by that amount.
    """

    BAR_HEIGHT = 10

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
        layout.setSpacing(2)

        # ── Top row: name + count ──────────────────────────────
        top_row = QHBoxLayout()
        top_row.setSpacing(0)

        self.lbl_name = QLabel(self.item.name)
        self.lbl_name.setStyleSheet(
            "color: rgba(220,255,230,255); font-size: 9pt; background: transparent;"
        )

        self.lbl_count = QLabel(self._count_text())
        self.lbl_count.setStyleSheet(
            "color: rgba(140,180,150,255); font-size: 8pt; background: transparent;"
        )
        self.lbl_count.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )

        top_row.addWidget(self.lbl_name)
        top_row.addStretch()
        top_row.addWidget(self.lbl_count)
        layout.addLayout(top_row)

        # ── Progress bar (clickable) ───────────────────────────
        self.bar = _ClickableBar(self.item, self._on_bar_clicked)
        self.bar.setFixedHeight(self.BAR_HEIGHT)
        layout.addWidget(self.bar)

        # ── Hidden input field ─────────────────────────────────
        self.input_field = QLineEdit()
        self.input_field.setPlaceholderText(f"Add count (remaining: {self.item.remaining()})...")
        self.input_field.setFixedHeight(22)
        self.input_field.setStyleSheet("""
            QLineEdit {
                color: rgb(220, 255, 230);
                background: rgba(20, 30, 22, 200);
                border: 1px solid rgba(80, 200, 120, 80);
                border-radius: 4px;
                padding: 2px 6px;
                font-size: 8pt;
            }
        """)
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

        # Gold color when completed
        if item.completed:
            self.lbl_name.setStyleSheet(
                "color: rgba(255,200,80,255); font-size: 9pt; background: transparent;"
            )
        else:
            self.lbl_name.setStyleSheet(
                "color: rgba(220,255,230,255); font-size: 9pt; background: transparent;"
            )

        self.bar.update()   # repaint the bar

    def _on_bar_clicked(self) -> None:
        """Toggles the input field visibility."""
        visible = self.input_field.isVisible()
        self.input_field.setVisible(not visible)
        if not visible:
            self.input_field.setFocus()
            self.input_field.clear()

    def _on_enter_pressed(self) -> None:
        """Parses the typed number and calls on_submit."""
        text = self.input_field.text().strip()
        if text.isdigit() and int(text) > 0:
            self.on_submit(self.item.id, int(text))
        self.input_field.clear()
        self.input_field.setVisible(False)

    def _count_text(self) -> str:
        return f"{self.item.progress}/{self.item.target}"


class _ClickableBar(QWidget):
    """
    The actual drawn progress bar for one ibadah item.
    Handles its own painting and click detection.
    """

    def __init__(self, item: IbadahItem, on_click: Callable, parent=None) -> None:
        super().__init__(parent)
        self.item = item
        self.on_click = on_click
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.on_click()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = float(self.width()), float(self.height())
        radius = h / 2

        # Track
        track = QPainterPath()
        track.addRoundedRect(0.0, 0.0, w, h, radius, radius)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(PROGRESS_BG))
        painter.drawPath(track)

        # Fill
        fill_w = w * self.item.fraction()
        if fill_w > 0:
            color_start = QColor(40, 140, 80)
            color_end   = GOLD if self.item.completed else EMERALD

            gradient = QLinearGradient(0, 0, fill_w, 0)
            gradient.setColorAt(0.0, color_start)
            gradient.setColorAt(1.0, color_end)

            fill = QPainterPath()
            fill.addRoundedRect(0.0, 0.0, fill_w, h, radius, radius)
            painter.setBrush(QBrush(gradient))
            painter.drawPath(fill)

            # Glowing tip
            painter.setBrush(
                QBrush(QColor(255, 240, 160, 220) if self.item.completed
                       else QColor(160, 255, 190, 200))
            )
            painter.drawEllipse(int(fill_w) - 4, 0, 5, int(h))

        painter.end()


class IbadahSectionWidget(QWidget):
    """
    The complete ibadah section — header + four IbadahProgressBar rows.
    Dropped directly into OverlayWindow's main layout.

    Wires together IbadahManager (data), PointsManager (scoring),
    and DailyStatsManager (daily chart data).
    """

    def __init__(
        self,
        ibadah_manager: IbadahManager,
        points_manager,       # PointsManager
        daily_stats,          # DailyStatsManager
        on_points_changed: Callable,   # callback → OverlayWindow._update_points_display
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

        # Header row
        header = QLabel("🌿  Daily Ibadah")
        header.setStyleSheet(
            "color: rgba(80,200,120,255); font-size: 10pt; "
            "font-weight: bold; background: transparent;"
        )
        layout.addWidget(header)

        # One bar widget per ibadah item
        # We create them with placeholder items first; refresh() fills real data
        items = self.ibadah.get_today_items()
        for item in items:
            bar_widget = IbadahProgressBar(
                item=item,
                on_submit=self._handle_progress_submit
            )
            self._bar_widgets.append(bar_widget)
            layout.addWidget(bar_widget)

    def _handle_progress_submit(self, ibadah_id: int, amount: int) -> None:
        """
        Called when user types a number and presses Enter on any bar.

        Steps:
          1. Update progress in database (capped at target).
          2. If this update caused completion → award full points.
          3. Refresh the bar display.
          4. Notify overlay to update the points label.
        """
        # Get state before update to check if it was already completed
        items_before = {i.id: i for i in self.ibadah.get_today_items()}
        was_completed = items_before[ibadah_id].completed

        # Apply progress
        updated = self.ibadah.add_progress(ibadah_id, amount)

        # Award points only if this update caused a NEW completion
        if updated.completed and not was_completed:
            self.points.award_points_flat(updated.points)
            self.stats.add_points_today(updated.points)

        # Refresh this specific bar
        self.refresh()
        self.on_points_changed()

    def refresh(self) -> None:
        """Reloads today's ibadah data and updates all bar widgets."""
        items = self.ibadah.get_today_items()
        for i, item in enumerate(items):
            if i < len(self._bar_widgets):
                self._bar_widgets[i].update_item(item)