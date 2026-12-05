# journal_popups.py
# ─────────────────────────────────────────────────────────────
# PURPOSE: Popup windows for the diary and thoughts features.
#   DiaryPopup   — write entries, view past entries with dates,
#                  earn points per entry.
#   ThoughtsPopup — running list of thoughts/upcoming events,
#                   add and delete individually, no points.
# Styled with the shared cream/ink theme (theme.py).
# ─────────────────────────────────────────────────────────────

from __future__ import annotations
from typing import Callable

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLineEdit, QTextEdit, QPushButton, QScrollArea
)

from journal import JournalManager, DiaryEntry, Thought
from theme import (
    CREAM, PAPER, INK, INK_SOFT, TERRACOTTA, TEAL, MUSTARD,
    FONT_BANGLA, rgb, window_style, label, header, style_card,
    input_style, button, ghost_button_style, round_button_style,
    scroll_area_style, scrollbar_style, divider
)


def _scroll_list(spacing: int = 8):
    """Returns (scroll_area, container_layout) with a trailing stretch."""
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    scroll.setStyleSheet(scroll_area_style())
    container = QWidget()
    lay = QVBoxLayout(container)
    lay.setSpacing(spacing)
    lay.setContentsMargins(10, 10, 10, 10)
    lay.addStretch()
    scroll.setWidget(container)
    return scroll, lay


def _clear_list(lay: QVBoxLayout) -> None:
    while lay.count() > 1:   # keep the stretch at the end
        item = lay.takeAt(0)
        if item.widget():
            item.widget().deleteLater()


# ─────────────────────────────────────────────────────────────
# DIARY POPUP
# ─────────────────────────────────────────────────────────────

class DiaryPopup(QWidget):
    """
    Popup window for writing and reading diary entries.

    Layout:
      Top half   : scrollable list of past entries (newest first)
      Divider    : ────────────────────────
      Bottom half: title input + multiline body + Save button
      Footer     : shows points earned for current draft live
    """

    def __init__(
        self,
        journal: JournalManager,
        on_points_earned: Callable[[int], None]
    ) -> None:
        super().__init__()
        self.journal          = journal
        self.on_points_earned = on_points_earned

        self.setWindowTitle("📔  Diary")
        self.setMinimumSize(500, 620)
        self.setWindowFlags(
            Qt.WindowType.Window |
            Qt.WindowType.WindowStaysOnTopHint
        )
        self.setStyleSheet(window_style())
        self._build_ui()
        self._load_entries()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(10)

        root.addWidget(header("📔  Diary"))

        # ── Past entries ──────────────────────────────────────
        self.scroll_area, self.entries_layout = _scroll_list()
        self.scroll_area.setMinimumHeight(220)
        root.addWidget(self.scroll_area)

        root.addWidget(divider())
        root.addWidget(label("New Entry", size=11, bold=True,
                             color=TERRACOTTA, display=True))

        # ── Title input ───────────────────────────────────────
        self.input_title = QLineEdit()
        self.input_title.setPlaceholderText("Title (optional)...")
        self.input_title.setStyleSheet(input_style(TERRACOTTA))
        root.addWidget(self.input_title)

        # ── Body text area ────────────────────────────────────
        self.input_body = QTextEdit()
        self.input_body.setPlaceholderText(
            "Write your thoughts here...\n"
            "Points: 50 base + 2 per line"
        )
        self.input_body.setMinimumHeight(140)
        self.input_body.setStyleSheet(
            input_style(TERRACOTTA, size=14)
            + f"QTextEdit{{font-family:'{FONT_BANGLA}';padding:8px;}}"
        )
        self.input_body.textChanged.connect(self._update_points_preview)
        root.addWidget(self.input_body)

        # ── Footer: points preview + save ─────────────────────
        footer = QHBoxLayout()
        self.lbl_points_preview = label("Points: 50", size=10, bold=True,
                                        color=TEAL)
        self.btn_save = button("💾  Save Entry", TERRACOTTA, CREAM, size=10)
        self.btn_save.setFixedHeight(34)
        self.btn_save.clicked.connect(self._save_entry)
        footer.addWidget(self.lbl_points_preview)
        footer.addStretch()
        footer.addWidget(self.btn_save)
        root.addLayout(footer)

    def _load_entries(self) -> None:
        """Clears and reloads all diary entries into the scroll area."""
        _clear_list(self.entries_layout)

        entries = self.journal.get_diary_entries()
        if not entries:
            ph = label("No entries yet. Write your first one below.",
                       size=9, color=INK_SOFT)
            ph.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.entries_layout.insertWidget(0, ph)
            return

        for entry in entries:
            self.entries_layout.insertWidget(
                self.entries_layout.count() - 1, self._make_entry_card(entry)
            )

    def _make_entry_card(self, entry: DiaryEntry) -> QWidget:
        """Creates a clickable card widget for a single diary entry."""
        card = QWidget()
        style_card(card, bg=PAPER, hover_bg=CREAM)
        card.setCursor(Qt.CursorShape.PointingHandCursor)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(4)

        top = QHBoxLayout()
        top.addWidget(label(entry.date_label(), size=8, bold=True,
                            color=TEAL))
        top.addStretch()
        top.addWidget(label(f"+{entry.points_value()} pts", size=8,
                            bold=True, color=MUSTARD.darker(130)))
        layout.addLayout(top)

        if entry.title:
            layout.addWidget(label(entry.title, size=10, bold=True))

        # Body preview (first 3 lines)
        lines = entry.body.splitlines()
        preview = "\n".join(lines[:3]) + ("…" if len(lines) > 3 else "")
        lbl_body = label(preview, size=10, color=INK_SOFT)
        lbl_body.setFont(QFont(FONT_BANGLA, 10))
        lbl_body.setStyleSheet(
            f"color:{rgb(INK_SOFT)};background:transparent;border:none;"
        )
        lbl_body.setWordWrap(True)
        layout.addWidget(lbl_body)

        # Click anywhere on card → open full viewer
        def open_viewer(event, e=entry):
            viewer = DiaryEntryViewer(e)
            card._viewer = viewer   # keep reference alive
            viewer.show()

        card.mousePressEvent = open_viewer
        return card

    def _update_points_preview(self) -> None:
        body = self.input_body.toPlainText()
        lines = len([l for l in body.splitlines() if l.strip()])
        self.lbl_points_preview.setText(f"Points: {50 + lines * 2}")

    def _save_entry(self) -> None:
        """Saves the entry, awards points, refreshes the list."""
        body = self.input_body.toPlainText().strip()
        if not body:
            return

        title = self.input_title.text().strip()
        entry = self.journal.add_diary_entry(title, body)
        self.on_points_earned(entry.points_value())

        self.input_title.clear()
        self.input_body.clear()
        self._load_entries()
        self.scroll_area.verticalScrollBar().setValue(0)


# ─────────────────────────────────────────────────────────────
# THOUGHTS POPUP
# ─────────────────────────────────────────────────────────────

class ThoughtsPopup(QWidget):
    """
    Popup for quick thoughts and upcoming events.
    Running list — add anytime, delete individually.
    No points — just a mental release pad.
    """

    def __init__(self, journal: JournalManager) -> None:
        super().__init__()
        self.journal = journal

        self.setWindowTitle("💭  Thoughts & Events")
        self.setMinimumSize(420, 500)
        self.setWindowFlags(
            Qt.WindowType.Window |
            Qt.WindowType.WindowStaysOnTopHint
        )
        self.setStyleSheet(window_style())
        self._build_ui()
        self._load_thoughts()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(10)

        root.addWidget(header("💭  Thoughts & Upcoming Events", size=13,
                              color=TEAL))
        root.addWidget(label("Brain dump — no pressure, no points.",
                             size=9, color=INK_SOFT))

        # ── Input row ─────────────────────────────────────────
        input_row = QHBoxLayout()
        self.input_thought = QLineEdit()
        self.input_thought.setPlaceholderText(
            "Type a thought or upcoming event, then Enter..."
        )
        self.input_thought.setStyleSheet(input_style(TEAL))
        self.input_thought.returnPressed.connect(self._add_thought)

        btn_add = QPushButton("+")
        btn_add.setFixedSize(32, 32)
        btn_add.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_add.setStyleSheet(round_button_style(TEAL, 32))
        btn_add.clicked.connect(self._add_thought)
        input_row.addWidget(self.input_thought)
        input_row.addWidget(btn_add)
        root.addLayout(input_row)

        # ── Thoughts list ─────────────────────────────────────
        self.scroll_area, self.thoughts_layout = _scroll_list(spacing=6)
        root.addWidget(self.scroll_area)

    def _load_thoughts(self) -> None:
        _clear_list(self.thoughts_layout)

        thoughts = self.journal.get_thoughts()
        if not thoughts:
            ph = label("Nothing here yet. Add a thought above.",
                       size=9, color=INK_SOFT)
            ph.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.thoughts_layout.insertWidget(0, ph)
            return

        for thought in thoughts:
            self.thoughts_layout.insertWidget(
                self.thoughts_layout.count() - 1,
                self._make_thought_row(thought)
            )

    def _make_thought_row(self, thought: Thought) -> QWidget:
        row = QWidget()
        style_card(row, bg=PAPER, radius=10)
        layout = QHBoxLayout(row)
        layout.setContentsMargins(12, 6, 6, 6)
        layout.setSpacing(8)

        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        lbl_content = label(thought.content, size=10)
        lbl_content.setWordWrap(True)
        text_col.addWidget(lbl_content)
        text_col.addWidget(label(thought.date_label(), size=8, color=INK_SOFT))

        btn_del = QPushButton("✕")
        btn_del.setFixedSize(24, 24)
        btn_del.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_del.setStyleSheet(ghost_button_style(TERRACOTTA))
        btn_del.clicked.connect(
            lambda checked, tid=thought.id: self._delete_thought(tid)
        )

        layout.addLayout(text_col, stretch=1)
        layout.addWidget(btn_del, alignment=Qt.AlignmentFlag.AlignTop)
        return row

    def _add_thought(self) -> None:
        text = self.input_thought.text().strip()
        if text:
            self.journal.add_thought(text)
            self.input_thought.clear()
            self._load_thoughts()

    def _delete_thought(self, thought_id: int) -> None:
        self.journal.delete_thought(thought_id)
        self._load_thoughts()


# ─────────────────────────────────────────────────────────────
# DIARY ENTRY VIEWER
# ─────────────────────────────────────────────────────────────

class DiaryEntryViewer(QWidget):
    """
    Reading popup for a single diary entry.
    Opened by clicking any entry card in DiaryPopup.
    """

    def __init__(self, entry: DiaryEntry, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(entry.title or entry.date_label())
        self.setMinimumSize(480, 400)
        self.setWindowFlags(
            Qt.WindowType.Window |
            Qt.WindowType.WindowStaysOnTopHint
        )
        self.setStyleSheet(window_style())

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(10)

        root.addWidget(label(entry.date_label(), size=9, bold=True,
                             color=TEAL))
        if entry.title:
            root.addWidget(header(entry.title, size=14))
        root.addWidget(divider())

        body_display = QTextEdit()
        body_display.setFont(QFont(FONT_BANGLA, 14))
        body_display.setReadOnly(True)
        body_display.setPlainText(entry.body)
        body_display.setStyleSheet(
            f"QTextEdit{{color:{rgb(INK)};background:{rgb(PAPER)};"
            f"border:2px solid {rgb(INK)};border-radius:12px;padding:14px;"
            f"font-size:14pt;font-family:'{FONT_BANGLA}';}}"
            + scrollbar_style()
        )
        root.addWidget(body_display)

        footer = QHBoxLayout()
        footer.addWidget(label(f"+{entry.points_value()} pts earned",
                               size=9, bold=True, color=MUSTARD.darker(130)))
        footer.addStretch()
        btn_close = button("Close", TERRACOTTA, CREAM)
        btn_close.clicked.connect(self.close)
        footer.addWidget(btn_close)
        root.addLayout(footer)
