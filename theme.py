# theme.py
# ─────────────────────────────────────────────────────────────
# PURPOSE: One shared look for the whole app — the cream-paper /
# ink-outline cartoon theme of the main overlay.
# Every popup and widget pulls its colours, fonts and stylesheet
# snippets from here so the pages always match.
# ─────────────────────────────────────────────────────────────

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont
from PyQt6.QtWidgets import QLabel, QPushButton, QWidget

# ── Palette ───────────────────────────────────────────────────
CREAM      = QColor(246, 231, 200)
CREAM_DARK = QColor(232, 212, 172)
PAPER      = QColor(252, 243, 224)   # lighter cream for cards
SLATE      = QColor(38, 56, 64)
TERRACOTTA = QColor(214, 90, 62)
TEAL       = QColor(88, 160, 150)
MUSTARD    = QColor(238, 180, 60)
SKY        = QColor(150, 205, 215)
INK        = QColor(52, 40, 36)
INK_SOFT   = QColor(120, 98, 84)
SHADOW     = QColor(60, 40, 30, 50)

FONT_DISPLAY = "'Chalkboard SE','Comic Sans MS','Segoe Print',cursive"
FONT_BODY    = "'Nunito','Segoe UI Rounded','Segoe UI',sans-serif"
FONT_BANGLA  = "Li Niladri Rongtuli Unicode"


def rgb(c: QColor, a: int | None = None) -> str:
    """QColor → 'rgba(r,g,b,a)' for stylesheets."""
    return f"rgba({c.red()},{c.green()},{c.blue()},{c.alpha() if a is None else a})"


# ── Window / labels ───────────────────────────────────────────
def window_style() -> str:
    """Base stylesheet for every popup window."""
    return (f"background-color:{rgb(CREAM)};color:{rgb(INK)};"
            f"font-family:{FONT_BODY};")


def label(text: str, size: int = 9, bold: bool = False,
          color: QColor = INK, display: bool = False) -> QLabel:
    """Transparent label in the theme fonts."""
    lbl = QLabel(text)
    f = QFont()
    f.setPointSize(size)
    f.setBold(bold)
    lbl.setFont(f)
    fam = FONT_DISPLAY if display else FONT_BODY
    lbl.setStyleSheet(
        f"color:{rgb(color)};font-family:{fam};"
        f"background:transparent;border:none;"
    )
    return lbl


def header(text: str, size: int = 14, color: QColor = TERRACOTTA) -> QLabel:
    """Big hand-drawn style heading, like the main page title."""
    return label(text, size=size, bold=True, color=color, display=True)


# ── Cards / panels ────────────────────────────────────────────
def style_card(w: QWidget, bg: QColor = PAPER, border: QColor = INK,
               radius: int = 12, width: int = 2,
               hover_bg: QColor | None = None, name: str = "card") -> None:
    """
    Gives a widget a rounded, ink-outlined paper card look.
    Uses an objectName selector so child labels don't inherit borders.
    """
    w.setObjectName(name)
    w.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    css = (f"QWidget#{name}{{background:{rgb(bg)};"
           f"border:{width}px solid {rgb(border)};border-radius:{radius}px;}}")
    if hover_bg is not None:
        w.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        css += f"QWidget#{name}:hover{{background:{rgb(hover_bg)};}}"
    w.setStyleSheet(css)


# ── Inputs ────────────────────────────────────────────────────
def input_style(accent: QColor = TERRACOTTA, size: int = 10) -> str:
    """QLineEdit / QTextEdit look — matches the main page inputs."""
    return (
        f"QLineEdit, QTextEdit{{color:{rgb(INK)};background:{rgb(CREAM_DARK)};"
        f"border:2px solid {rgb(accent)};border-radius:10px;"
        f"padding:4px 10px;font-size:{size}pt;font-family:{FONT_BODY};}}"
        f"QLineEdit:focus, QTextEdit:focus{{background:{rgb(PAPER)};}}"
    ) + scrollbar_style()


def combo_style() -> str:
    return (
        f"QComboBox{{color:{rgb(INK)};background:{rgb(CREAM_DARK)};"
        f"border:2px solid {rgb(INK)};border-radius:8px;padding:4px 8px;"
        f"font-size:9pt;}}"
        f"QComboBox QAbstractItemView{{background:{rgb(PAPER)};color:{rgb(INK)};"
        f"selection-background-color:{rgb(MUSTARD)};selection-color:{rgb(INK)};}}"
    )


def checkbox_style() -> str:
    return (
        f"QCheckBox{{color:{rgb(INK)};background:transparent;font-size:9pt;}}"
        f"QCheckBox::indicator{{width:14px;height:14px;border:2px solid {rgb(INK)};"
        f"border-radius:4px;background:{rgb(CREAM_DARK)};}}"
        f"QCheckBox::indicator:checked{{background:{rgb(TEAL)};}}"
    )


# ── Buttons ───────────────────────────────────────────────────
def button_style(bg: QColor = TEAL, fg: QColor = CREAM,
                 size: int = 9, radius: int = 10) -> str:
    """Solid pill button with an ink outline (sticker look)."""
    return (
        f"QPushButton{{color:{rgb(fg)};background:{rgb(bg)};"
        f"border:2px solid {rgb(INK)};border-radius:{radius}px;"
        f"padding:4px 14px;font-size:{size}pt;font-weight:bold;}}"
        f"QPushButton:hover{{background:{rgb(bg.lighter(112))};}}"
        f"QPushButton:pressed{{background:{rgb(bg.darker(110))};}}"
    )


def button(text: str, bg: QColor = TEAL, fg: QColor = CREAM,
           size: int = 9) -> QPushButton:
    b = QPushButton(text)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setStyleSheet(button_style(bg, fg, size))
    return b


def ghost_button_style(color: QColor = TERRACOTTA, size: int = 10) -> str:
    """Borderless small text button (e.g. the × delete button)."""
    return (
        f"QPushButton{{color:{rgb(color, 170)};background:transparent;"
        f"border:none;font-size:{size}pt;font-weight:bold;}}"
        f"QPushButton:hover{{color:{rgb(color)};background:{rgb(color, 35)};"
        f"border-radius:6px;}}"
    )


def round_button_style(color: QColor, size: int) -> str:
    """Round '+' button like the ones on the main page."""
    return (
        f"QPushButton{{color:{rgb(CREAM)};background:{rgb(color)};"
        f"border:2px solid {rgb(INK)};border-radius:{size // 2}px;"
        f"font-weight:bold;font-size:12pt;}}"
        f"QPushButton:hover{{background:{rgb(color.lighter(115))};}}"
    )


# ── Scroll areas / tabs ───────────────────────────────────────
def scrollbar_style() -> str:
    return (
        f"QScrollBar:vertical{{background:{rgb(CREAM_DARK)};width:8px;"
        f"border-radius:4px;margin:2px;}}"
        f"QScrollBar::handle:vertical{{background:{rgb(INK_SOFT)};"
        f"border-radius:4px;min-height:24px;}}"
        f"QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical"
        f"{{height:0px;}}"
        f"QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical"
        f"{{background:transparent;}}"
    )


def scroll_area_style(bordered: bool = True) -> str:
    border = (f"border:2px solid {rgb(INK)};border-radius:12px;"
              if bordered else "border:none;")
    return (
        f"QScrollArea{{{border}background:{rgb(CREAM_DARK)};}}"
        f"QScrollArea > QWidget > QWidget{{background:transparent;}}"
    ) + scrollbar_style()


def tab_style() -> str:
    return (
        f"QTabWidget::pane{{border:2px solid {rgb(INK)};border-radius:12px;"
        f"background:{rgb(CREAM)};top:-2px;}}"
        f"QTabBar::tab{{color:{rgb(INK_SOFT)};background:{rgb(CREAM_DARK)};"
        f"border:2px solid {rgb(INK)};border-radius:10px;padding:6px 16px;"
        f"margin:0 4px 6px 0;font-size:9pt;font-weight:bold;}}"
        f"QTabBar::tab:selected{{color:{rgb(CREAM)};background:{rgb(TERRACOTTA)};}}"
        f"QTabBar::tab:hover:!selected{{background:{rgb(MUSTARD, 140)};}}"
    )


def divider() -> QWidget:
    """Soft horizontal ink line (same as the main page)."""
    line = QWidget()
    line.setFixedHeight(2)
    line.setStyleSheet(f"background:{rgb(INK, 40)};border-radius:1px;")
    return line
