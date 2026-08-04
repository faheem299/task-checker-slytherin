# journal_popups.py
# ─────────────────────────────────────────────────────────────
# PURPOSE: Popup windows for the diary and thoughts features.
#   DiaryPopup   — write entries, view past entries with dates,
#                  earn points per entry.
#   ThoughtsPopup — running list of thoughts/upcoming events,
#                   add and delete individually, no points.
# ─────────────────────────────────────────────────────────────

from __future__ import annotations
from typing import Callable, List

from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QColor, QFont, QTextCharFormat, QTextCursor
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QTextEdit,
    QPushButton, QScrollArea, QFrame,
    QSizePolicy
)

from journal import JournalManager, DiaryEntry, Thought

# ── Palette ───────────────────────────────────────────────────
EMERALD        = QColor(80,  200, 120)
GOLD           = QColor(255, 200, 80)
TEXT_PRIMARY   = QColor(220, 255, 230)
TEXT_SECONDARY = QColor(140, 180, 150)
BG_DARK        = "rgb(16, 22, 18)"
BG_PANEL       = "rgba(20, 30, 22, 220)"
BORDER         = "rgba(80, 200, 120, 60)"


def _base_style() -> str:
    return f"background-color: {BG_DARK}; color: rgb(220,255,230);"


def _label(text: str, size: int = 9, bold: bool = False,
           color: str = "rgb(220,255,230)") -> QLabel:
    lbl = QLabel(text)
    f = QFont()
    f.setPointSize(size)
    f.setBold(bold)
    lbl.setFont(f)
    lbl.setStyleSheet(f"color: {color}; background: transparent;")
    return lbl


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
        self.setStyleSheet(_base_style())
        self._build_ui()
        self._load_entries()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)

        # ── Header ────────────────────────────────────────────
        root.addWidget(_label("📔  Diary", size=14, bold=True,
                               color="rgb(80,200,120)"))

        # ── Past entries scroll area ───────────────────────────
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setMinimumHeight(220)
        self.scroll_area.setStyleSheet(f"""
            QScrollArea {{
                border: 1px solid {BORDER};
                border-radius: 8px;
                background: {BG_PANEL};
            }}
            QScrollBar:vertical {{
                background: rgba(20,30,22,180);
                width: 6px; border-radius: 3px;
            }}
            QScrollBar::handle:vertical {{
                background: rgba(80,200,120,120);
                border-radius: 3px;
            }}
        """)

        self.entries_container = QWidget()
        self.entries_layout    = QVBoxLayout(self.entries_container)
        self.entries_layout.setSpacing(8)
        self.entries_layout.setContentsMargins(10, 10, 10, 10)
        self.entries_layout.addStretch()
        self.scroll_area.setWidget(self.entries_container)
        root.addWidget(self.scroll_area)

        # ── Divider ───────────────────────────────────────────
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("color: rgba(80,200,120,60);")
        root.addWidget(line)

        root.addWidget(_label("New Entry", size=10, bold=True,
                               color="rgb(80,200,120)"))

        # ── Title input ───────────────────────────────────────
        self.input_title = QLineEdit()
        self.input_title.setPlaceholderText("Title (optional)...")
        self.input_title.setStyleSheet(self._input_style())
        root.addWidget(self.input_title)

        # ── Body text area ────────────────────────────────────
        self.input_body = QTextEdit()
        self.input_body.setPlaceholderText(
            "Write your thoughts here...\n"
            "Points: 50 base + 2 per line"
        )
        self.input_body.setMinimumHeight(140)
        self.input_body.setStyleSheet(f"""
            QTextEdit {{
                color: rgb(220,255,230);
                background: rgba(20,30,22,200);
                border: 1px solid rgba(80,200,120,80);
                border-radius: 8px;
                padding: 8px;
                font-size: 14pt;
                font-family: "Courier New"
            }}
        """)
        self.input_body.textChanged.connect(self._update_points_preview)
        root.addWidget(self.input_body)

        # ── Footer row: points preview + save button ──────────
        footer = QHBoxLayout()
        self.lbl_points_preview = _label(
            "Points: 50", size=9, color="rgb(80,200,120)"
        )
        self.btn_save = QPushButton("💾  Save Entry")
        self.btn_save.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_save.setStyleSheet("""
            QPushButton {
                color: rgb(12,18,14);
                background: rgb(80,200,120);
                border: none;
                border-radius: 8px;
                padding: 6px 18px;
                font-size: 10pt;
                font-weight: bold;
            }
            QPushButton:hover { background: rgb(100,220,140); }
        """)
        self.btn_save.clicked.connect(self._save_entry)
        footer.addWidget(self.lbl_points_preview)
        footer.addStretch()
        footer.addWidget(self.btn_save)
        root.addLayout(footer)

    def _load_entries(self) -> None:
        """Clears and reloads all diary entries into the scroll area."""
        # Remove all existing entry widgets
        while self.entries_layout.count() > 1:   # keep the stretch at end
            item = self.entries_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        entries = self.journal.get_diary_entries()

        if not entries:
            placeholder = _label(
                "No entries yet. Write your first one below.",
                size=9, color="rgb(100,140,110)"
            )
            placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.entries_layout.insertWidget(0, placeholder)
            return

        for entry in entries:
            card = self._make_entry_card(entry)
            self.entries_layout.insertWidget(
                self.entries_layout.count() - 1, card
            )

    def _make_entry_card(self, entry: DiaryEntry) -> QWidget:
        """Creates a clickable card widget for a single diary entry."""
        card = QWidget()
        card.setStyleSheet("""
            QWidget {
                background: rgba(30,45,35,180);
                border: 1px solid rgba(80,200,120,40);
                border-radius: 8px;
            }
            QWidget:hover {
                background: rgba(40,60,45,200);
                border: 1px solid rgba(80,200,120,100);
            }
        """)
        card.setCursor(Qt.CursorShape.PointingHandCursor)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(4)

        # Date + points row
        top = QHBoxLayout()
        lbl_date = _label(entry.date_label(), size=8,
                          color="rgb(80,200,120)")
        top.addWidget(lbl_date)
        top.addStretch()
        lbl_pts = _label(f"+{entry.points_value()}pts", size=8,
                         color="rgb(255,200,80)")
        top.addWidget(lbl_pts)
        layout.addLayout(top)

        if entry.title:
            layout.addWidget(_label(entry.title, size=10, bold=True))

        # Body preview (first 3 lines)
        preview_lines = entry.body.splitlines()[:3]
        preview = "\n".join(preview_lines)
        if len(entry.body.splitlines()) > 3:
            preview += "…"
        lbl_body = _label(preview, size=10, color="rgb(180,220,190)")
        f = QFont("Courier New", 10)
        lbl_body.setFont(f)
        lbl_body.setWordWrap(True)
        layout.addWidget(lbl_body)

        # Click anywhere on card → open full viewer
        # We store the viewer reference on the card so it doesn't
        # get garbage collected while open
        def open_viewer(event, e=entry):
            viewer = DiaryEntryViewer(e)
            card._viewer = viewer   # keep reference alive
            viewer.show()

        card.mousePressEvent = open_viewer

        return card

    def _update_points_preview(self) -> None:
        """Updates the live points preview as the user types."""
        body = self.input_body.toPlainText()
        lines = len([l for l in body.splitlines() if l.strip()])
        pts = 50 + (lines * 2)
        self.lbl_points_preview.setText(f"Points: {pts}")

    def _save_entry(self) -> None:
        """Saves the entry, awards points, refreshes the list."""
        body = self.input_body.toPlainText().strip()
        if not body:
            return

        title = self.input_title.text().strip()
        entry = self.journal.add_diary_entry(title, body)
        pts   = entry.points_value()

        # Award points via callback to OverlayWindow
        self.on_points_earned(pts)

        # Clear inputs
        self.input_title.clear()
        self.input_body.clear()

        # Reload entry list
        self._load_entries()

        # Scroll to top to show new entry
        self.scroll_area.verticalScrollBar().setValue(0)

    @staticmethod
    def _input_style() -> str:
        return """
            QLineEdit {
                color: rgb(220,255,230);
                background: rgba(20,30,22,200);
                border: 1px solid rgba(80,200,120,80);
                border-radius: 6px;
                padding: 5px 8px;
                font-size: 10pt;
            }
        """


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
        self.setStyleSheet(_base_style())
        self._build_ui()
        self._load_thoughts()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)

        # Header
        root.addWidget(_label("💭  Thoughts & Upcoming Events",
                               size=13, bold=True, color="rgb(80,200,120)"))
        root.addWidget(_label(
            "Brain dump — no pressure, no points.",
            size=9, color="rgb(100,140,110)"
        ))

        # ── Input row ─────────────────────────────────────────
        input_row = QHBoxLayout()
        self.input_thought = QLineEdit()
        self.input_thought.setPlaceholderText(
            "Type a thought or upcoming event, then Enter..."
        )
        self.input_thought.setStyleSheet("""
            QLineEdit {
                color: rgb(220,255,230);
                background: rgba(20,30,22,200);
                border: 1px solid rgba(80,200,120,80);
                border-radius: 6px;
                padding: 5px 8px;
                font-size: 10pt;
            }
        """)
        self.input_thought.returnPressed.connect(self._add_thought)

        btn_add = QPushButton("+")
        btn_add.setFixedSize(32, 32)
        btn_add.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_add.setStyleSheet("""
            QPushButton {
                color: rgb(80,200,120);
                background: rgba(80,200,120,30);
                border: 1px solid rgba(80,200,120,100);
                border-radius: 16px;
                font-size: 16pt; font-weight: bold;
            }
            QPushButton:hover { background: rgba(80,200,120,60); }
        """)
        btn_add.clicked.connect(self._add_thought)
        input_row.addWidget(self.input_thought)
        input_row.addWidget(btn_add)
        root.addLayout(input_row)

        # ── Scrollable thoughts list ───────────────────────────
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setStyleSheet(f"""
            QScrollArea {{
                border: 1px solid {BORDER};
                border-radius: 8px;
                background: {BG_PANEL};
            }}
            QScrollBar:vertical {{
                background: rgba(20,30,22,180);
                width: 6px; border-radius: 3px;
            }}
            QScrollBar::handle:vertical {{
                background: rgba(80,200,120,120);
                border-radius: 3px;
            }}
        """)

        self.thoughts_container = QWidget()
        self.thoughts_layout    = QVBoxLayout(self.thoughts_container)
        self.thoughts_layout.setSpacing(6)
        self.thoughts_layout.setContentsMargins(10, 10, 10, 10)
        self.thoughts_layout.addStretch()
        self.scroll_area.setWidget(self.thoughts_container)
        root.addWidget(self.scroll_area)

    def _load_thoughts(self) -> None:
        """Clears and reloads all thoughts."""
        while self.thoughts_layout.count() > 1:
            item = self.thoughts_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        thoughts = self.journal.get_thoughts()

        if not thoughts:
            ph = _label("Nothing here yet. Add a thought above.",
                        size=9, color="rgb(100,140,110)")
            ph.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.thoughts_layout.insertWidget(0, ph)
            return

        for thought in thoughts:
            row = self._make_thought_row(thought)
            self.thoughts_layout.insertWidget(
                self.thoughts_layout.count() - 1, row
            )

    def _make_thought_row(self, thought: Thought) -> QWidget:
        """Creates a single thought row with delete button."""
        row = QWidget()
        row.setStyleSheet("""
            QWidget {
                background: rgba(25,38,28,180);
                border: 1px solid rgba(80,200,120,30);
                border-radius: 6px;
            }
        """)
        layout = QHBoxLayout(row)
        layout.setContentsMargins(10, 6, 6, 6)
        layout.setSpacing(8)

        # Content + date stacked
        text_col = QVBoxLayout()
        text_col.setSpacing(2)

        lbl_content = _label(thought.content, size=10)
        lbl_content.setWordWrap(True)
        lbl_date = _label(thought.date_label(), size=8,
                          color="rgb(100,140,110)")

        text_col.addWidget(lbl_content)
        text_col.addWidget(lbl_date)

        # Delete button
        btn_del = QPushButton("✕")
        btn_del.setFixedSize(24, 24)
        btn_del.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_del.setStyleSheet("""
            QPushButton {
                color: rgba(220,90,90,180);
                background: transparent;
                border: none;
                font-size: 10pt;
            }
            QPushButton:hover {
                color: rgb(220,90,90);
                background: rgba(220,90,90,20);
                border-radius: 4px;
            }
        """)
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

class DiaryEntryViewer(QWidget):
    """
    Full-screen reading popup for a single diary entry.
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
        self.setStyleSheet(_base_style())

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(10)

        # Date
        root.addWidget(_label(entry.date_label(), size=9,
                               color="rgb(80,200,120)"))

        # Title
        if entry.title:
            root.addWidget(_label(entry.title, size=13, bold=True))

        # Divider
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("color: rgba(80,200,120,60);")
        root.addWidget(line)

        # Full body in a scrollable read-only text area
        body_display = QTextEdit()
        body_display.setFont(QFont("Courier New", 14))
        body_display.setReadOnly(True)
        body_display.setPlainText(entry.body)
        body_display.setStyleSheet("""
            QTextEdit {
                color: rgb(220,255,230);
                background: rgba(20,30,22,200);
                border: 1px solid rgba(80,200,120,40);
                border-radius: 8px;
                padding: 14px;
                font-size: 14pt;
                font-family: "Courier New";
            }
            QScrollBar:vertical {
                background: rgba(20,30,22,180);
                width: 6px; border-radius: 3px;
            }
            QScrollBar::handle:vertical {
                background: rgba(80,200,120,120);
                border-radius: 3px;
            }
        """)
        root.addWidget(body_display)

        # Points + close button row
        footer = QHBoxLayout()
        footer.addWidget(_label(f"+{entry.points_value()} pts earned",
                                size=9, color="rgb(255,200,80)"))
        footer.addStretch()
        btn_close = QPushButton("Close")
        btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_close.setStyleSheet("""
            QPushButton {
                color: rgb(12,18,14);
                background: rgb(80,200,120);
                border: none; border-radius: 6px;
                padding: 5px 16px; font-size: 9pt;
                font-weight: bold;
            }
            QPushButton:hover { background: rgb(100,220,140); }
        """)
        btn_close.clicked.connect(self.close)
        footer.addWidget(btn_close)
        root.addLayout(footer)