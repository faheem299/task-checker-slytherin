# study_popup.py
# ─────────────────────────────────────────────────────────────
# PURPOSE: Study tracker popup window.
# Styled with the shared cream/ink theme (theme.py).
# ─────────────────────────────────────────────────────────────

from __future__ import annotations
from typing import Callable, List, Tuple

from PyQt6.QtCore import Qt, QTimer, QRectF
from PyQt6.QtGui import QPainter, QPen, QBrush, QFont
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLineEdit, QPushButton, QScrollArea, QCheckBox, QTabWidget
)

from study import StudyManager, Subject
from theme import (
    CREAM, CREAM_DARK, PAPER, INK, INK_SOFT, TERRACOTTA, TEAL, MUSTARD,
    SKY, SLATE, rgb, window_style, label, header, style_card, input_style,
    checkbox_style, button, ghost_button_style, scroll_area_style, tab_style
)


def _f(size: int, bold: bool = False) -> QFont:
    f = QFont()
    f.setPointSize(size)
    f.setBold(bold)
    return f


def _input(placeholder: str = "", width: int = 0,
           accent=TEAL) -> QLineEdit:
    e = QLineEdit()
    e.setPlaceholderText(placeholder)
    if width:
        e.setFixedWidth(width)
    e.setStyleSheet(input_style(accent, size=9)
                    + "QLineEdit{padding:3px 8px;border-radius:8px;}")
    return e


# ─────────────────────────────────────────────────────────────
# BAR + TREND CHART WIDGET
# ─────────────────────────────────────────────────────────────

class StudyChartWidget(QWidget):
    """
    Combined chart:
      - Teal bars: hours per subject (last 7 days)
      - Terracotta trend line: daily total hours over last 7 days
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.bar_data:   List[Tuple[str, float]] = []
        self.trend_data: List[Tuple[str, float]] = []
        self.setMinimumHeight(200)

    def load(self, bar_data: List[Tuple[str, float]],
             trend_data: List[Tuple[str, float]]) -> None:
        self.bar_data   = bar_data
        self.trend_data = trend_data
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        ml, mr, mt, mb = 14, 14, 44, 40
        chart_w = w - ml - mr
        chart_h = h - mt - mb
        baseline = mt + chart_h

        # Title
        p.setPen(QPen(TERRACOTTA))
        p.setFont(_f(11, bold=True))
        p.drawText(ml, 20, "Study Hours (Last 7 Days)")

        # Legend
        p.setFont(_f(8))
        for i, (col, text) in enumerate(((TEAL, "Hours/Subject"),
                                         (TERRACOTTA, "Daily Trend"))):
            y = 8 + i * 16
            p.setPen(QPen(INK, 1.5))
            p.setBrush(QBrush(col))
            p.drawRoundedRect(QRectF(w - mr - 104, y, 10, 10), 3, 3)
            p.setPen(QPen(INK))
            p.drawText(w - mr - 88, y - 1, 90, 12,
                       Qt.AlignmentFlag.AlignLeft, text)

        # Baseline
        p.setPen(QPen(INK, 2))
        p.drawLine(ml, baseline, w - mr, baseline)

        if not self.bar_data:
            p.setPen(QPen(INK_SOFT))
            p.setFont(_f(9))
            p.drawText(QRectF(ml, mt, chart_w, chart_h),
                       Qt.AlignmentFlag.AlignCenter, "No subjects yet")
            p.end()
            return

        max_bar   = max((v for _, v in self.bar_data), default=0)
        max_trend = max((v for _, v in self.trend_data), default=0)
        max_val   = max(max_bar, max_trend) or 1

        n    = len(self.bar_data)
        slot = chart_w / n
        bw   = slot * 0.5

        # Bars
        for i, (name, hours) in enumerate(self.bar_data):
            bx = ml + i * slot + (slot - bw) / 2
            bh = (hours / max_val) * chart_h
            by = baseline - bh
            if bh > 0:
                p.setPen(QPen(INK, 2))
                p.setBrush(QBrush(TEAL))
                p.drawRoundedRect(QRectF(bx, by, bw, bh), 6, 6)
                p.setPen(QPen(INK))
                p.setFont(_f(8, bold=True))
                p.drawText(int(bx) - 10, int(by) - 16, int(bw) + 20, 14,
                           Qt.AlignmentFlag.AlignCenter, f"{hours:.1f}h")

            p.setPen(QPen(INK_SOFT))
            p.setFont(_f(8))
            short = name[:6] + "…" if len(name) > 7 else name
            p.drawText(int(ml + i * slot), baseline + 6, int(slot), 14,
                       Qt.AlignmentFlag.AlignCenter, short)

        # Trend line
        if len(self.trend_data) > 1:
            pts = []
            for i, (_day, hours) in enumerate(self.trend_data):
                x = ml + (i / (len(self.trend_data) - 1)) * chart_w
                y = baseline - (hours / max_val) * chart_h
                pts.append((x, y))
            p.setPen(QPen(TERRACOTTA, 2.5, Qt.PenStyle.SolidLine,
                          Qt.PenCapStyle.RoundCap))
            for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
                p.drawLine(int(x1), int(y1), int(x2), int(y2))
            p.setPen(QPen(INK, 1.5))
            p.setBrush(QBrush(MUSTARD))
            for x, y in pts:
                p.drawEllipse(QRectF(x - 4, y - 4, 8, 8))

        p.end()


# ─────────────────────────────────────────────────────────────
# SUBJECT CARD WIDGET
# ─────────────────────────────────────────────────────────────

class _SyllabusBar(QWidget):
    """Fat cartoon progress bar (same look as the main page)."""

    def __init__(self, fraction: float, parent=None) -> None:
        super().__init__(parent)
        self.fraction = max(0.0, min(1.0, fraction))
        self.setFixedHeight(14)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(1, 1, self.width() - 2, self.height() - 2)
        rad = r.height() / 2
        p.setPen(QPen(INK, 2))
        p.setBrush(QBrush(CREAM_DARK))
        p.drawRoundedRect(r, rad, rad)
        fw = r.width() * self.fraction
        if fw > rad:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(TEAL))
            p.drawRoundedRect(QRectF(r.x(), r.y(), fw, r.height()), rad, rad)
            p.setPen(QPen(INK, 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r, rad, rad)
        p.end()


class SubjectCard(QWidget):
    """
    One card per subject showing:
      - Name + type badge + delete button
      - Syllabus progress bar + input
      - CT marks (theory only)
      - Study hours + manual log input
      - Live timer start/stop button
    """

    def __init__(
        self,
        subject: Subject,
        on_syllabus_update: Callable[[int, float], None],
        on_ct_update:       Callable[[int, int, float], None],
        on_log_hours:       Callable[[int, float], None],
        on_start_timer:     Callable[[int], None],
        on_stop_timer:      Callable[[], None],
        on_delete:          Callable[[int], None],
        is_live_subject:    bool = False,
        parent=None
    ) -> None:
        super().__init__(parent)
        self.subject     = subject
        self.on_syllabus = on_syllabus_update
        self.on_ct       = on_ct_update
        self.on_log      = on_log_hours
        self.on_start    = on_start_timer
        self.on_stop     = on_stop_timer
        self.on_delete   = on_delete
        self.is_live     = is_live_subject
        self._build()

    def _build(self) -> None:
        s = self.subject
        style_card(self, bg=PAPER, radius=14,
                   width=3 if self.is_live else 2, name="subjectCard")
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 10, 14, 12)
        root.setSpacing(7)

        # ── Header row ────────────────────────────────────────
        hdr = QHBoxLayout()
        badge_bg = SKY if s.is_lab else MUSTARD
        badge = label("🔬 Lab" if s.is_lab else "📖 Theory", size=8,
                      bold=True)
        badge.setStyleSheet(
            f"color:{rgb(INK)};background:{rgb(badge_bg)};"
            f"border:2px solid {rgb(INK)};border-radius:8px;padding:1px 6px;"
        )

        btn_del = QPushButton("✕")
        btn_del.setFixedSize(22, 22)
        btn_del.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_del.setStyleSheet(ghost_button_style(TERRACOTTA))
        btn_del.clicked.connect(lambda: self.on_delete(s.id))

        hdr.addWidget(label(s.name, size=12, bold=True, color=SLATE,
                            display=True))
        hdr.addWidget(badge)
        hdr.addStretch()
        hdr.addWidget(label(f"{s.total_hours:.1f}h total", size=8, bold=True,
                            color=INK_SOFT))
        hdr.addWidget(btn_del)
        root.addLayout(hdr)

        # ── Syllabus ──────────────────────────────────────────
        root.addWidget(_SyllabusBar(s.syllabus_pct / 100.0))

        syl_row = QHBoxLayout()
        syl_row.addWidget(label(f"Syllabus: {s.syllabus_pct:.0f}%", size=9,
                                bold=True, color=TEAL))
        syl_row.addStretch()
        self.input_syl = _input("Set % (0-100)", width=100)
        self.input_syl.returnPressed.connect(self._submit_syllabus)
        btn_syl = button("Update", TEAL, CREAM)
        btn_syl.setFixedHeight(28)
        btn_syl.clicked.connect(self._submit_syllabus)
        syl_row.addWidget(self.input_syl)
        syl_row.addWidget(btn_syl)
        root.addLayout(syl_row)

        # ── CT marks (theory only) ────────────────────────────
        if not s.is_lab:
            ct_row = QHBoxLayout()
            ct_row.addWidget(label("CT Marks:", size=9, color=INK_SOFT))
            for ct_num in range(1, 4):
                mark = getattr(s, f"ct{ct_num}")
                inp = _input(f"CT{ct_num}/20", width=62, accent=MUSTARD)
                inp.setText(str(mark) if mark is not None else "")

                def make_ct_submit(num=ct_num, field=inp):
                    def submit():
                        try:
                            self.on_ct(s.id, num, float(field.text().strip()))
                        except ValueError:
                            pass
                    return submit

                inp.returnPressed.connect(make_ct_submit())
                ct_row.addWidget(label(f"CT{ct_num}:", size=8, color=INK_SOFT))
                ct_row.addWidget(inp)
            ct_row.addStretch()
            root.addLayout(ct_row)

        # ── Study session logging ──────────────────────────────
        study_row = QHBoxLayout()
        self.input_hours = _input("Hours (e.g. 1.5)", width=110)
        self.input_hours.returnPressed.connect(self._submit_hours)
        btn_log = button("Log Hours", MUSTARD, INK)
        btn_log.setFixedHeight(28)
        btn_log.clicked.connect(self._submit_hours)

        if self.is_live:
            self.btn_timer = button("⏹ Stop Timer", TERRACOTTA, CREAM)
            self.btn_timer.clicked.connect(self.on_stop)
        else:
            self.btn_timer = button("▶ Start Timer", SKY, INK)
            self.btn_timer.clicked.connect(lambda: self.on_start(s.id))
        self.btn_timer.setFixedHeight(28)

        study_row.addWidget(self.input_hours)
        study_row.addWidget(btn_log)
        study_row.addStretch()
        study_row.addWidget(self.btn_timer)
        root.addLayout(study_row)

    def _submit_syllabus(self) -> None:
        try:
            self.on_syllabus(self.subject.id, float(self.input_syl.text().strip()))
            self.input_syl.clear()
        except ValueError:
            pass

    def _submit_hours(self) -> None:
        try:
            hours = float(self.input_hours.text().strip())
            if hours > 0:
                self.on_log(self.subject.id, hours)
                self.input_hours.clear()
        except ValueError:
            pass


# ─────────────────────────────────────────────────────────────
# MAIN POPUP
# ─────────────────────────────────────────────────────────────

class StudyPopup(QWidget):
    """
    Main study tracker popup with two tabs:
      Tab 1: Subjects — cards with progress, CTs, timers
      Tab 2: Chart — bar chart + trend line
    """

    def __init__(
        self,
        study: StudyManager,
        on_points_earned: Callable[[int], None]
    ) -> None:
        super().__init__()
        self.study            = study
        self.on_points_earned = on_points_earned

        self.setWindowTitle("📚  Study Tracker")
        self.setMinimumSize(560, 680)
        self.setWindowFlags(
            Qt.WindowType.Window |
            Qt.WindowType.WindowStaysOnTopHint
        )
        self.setStyleSheet(window_style())
        self._build_ui()
        self._refresh()

        # Refresh live timer display every 30 seconds
        self._tick_timer = QTimer(self)
        self._tick_timer.setInterval(30_000)
        self._tick_timer.timeout.connect(self._refresh_live_label)
        self._tick_timer.start()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(10)

        root.addWidget(header("📚  Study Tracker", color=SLATE))

        # Live timer banner (hidden by default)
        self.lbl_live = label("", size=10, bold=True)
        self.lbl_live.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_live.setStyleSheet(
            f"color:{rgb(INK)};background:{rgb(MUSTARD)};"
            f"border:2px solid {rgb(INK)};border-radius:10px;padding:5px;"
        )
        self.lbl_live.setVisible(False)
        root.addWidget(self.lbl_live)

        tabs = QTabWidget()
        tabs.setStyleSheet(tab_style())

        # ── Tab 1: Subjects ───────────────────────────────────
        subjects_tab = QWidget()
        subjects_tab.setStyleSheet("background:transparent;")
        s_layout = QVBoxLayout(subjects_tab)
        s_layout.setContentsMargins(10, 10, 10, 10)
        s_layout.setSpacing(8)

        add_row = QHBoxLayout()
        self.input_subject_name = _input("Subject name...", accent=TERRACOTTA)
        self.input_subject_name.returnPressed.connect(self._add_subject)
        self.chk_lab = QCheckBox("Lab")
        self.chk_lab.setStyleSheet(checkbox_style())
        btn_add_sub = button("+ Add Subject", TERRACOTTA, CREAM)
        btn_add_sub.setFixedHeight(30)
        btn_add_sub.clicked.connect(self._add_subject)
        add_row.addWidget(self.input_subject_name, stretch=1)
        add_row.addWidget(self.chk_lab)
        add_row.addWidget(btn_add_sub)
        s_layout.addLayout(add_row)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet(scroll_area_style(bordered=False)
                                  + "QScrollArea{background:transparent;}")
        self.cards_container = QWidget()
        self.cards_container.setStyleSheet("background:transparent;")
        self.cards_layout = QVBoxLayout(self.cards_container)
        self.cards_layout.setSpacing(10)
        self.cards_layout.setContentsMargins(2, 2, 6, 2)
        self.cards_layout.addStretch()
        self.scroll.setWidget(self.cards_container)
        s_layout.addWidget(self.scroll)
        tabs.addTab(subjects_tab, "📖  Subjects")

        # ── Tab 2: Chart ──────────────────────────────────────
        chart_tab = QWidget()
        chart_tab.setStyleSheet("background:transparent;")
        c_layout = QVBoxLayout(chart_tab)
        c_layout.setContentsMargins(10, 10, 10, 10)
        self.chart = StudyChartWidget()
        self.chart.setMinimumHeight(280)
        c_layout.addWidget(self.chart)
        self.lbl_chart_summary = label("", size=9, bold=True, color=INK_SOFT)
        self.lbl_chart_summary.setAlignment(Qt.AlignmentFlag.AlignCenter)
        c_layout.addWidget(self.lbl_chart_summary)
        c_layout.addStretch()
        tabs.addTab(chart_tab, "📊  Chart")

        root.addWidget(tabs)

    def _refresh(self) -> None:
        """Reloads all subjects and chart data."""
        subjects    = self.study.get_subjects()
        live_timer  = self.study.get_live_timer()
        live_sub_id = live_timer[0] if live_timer else None

        while self.cards_layout.count() > 1:
            item = self.cards_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not subjects:
            ph = label("No subjects yet — add one above.", size=9,
                       color=INK_SOFT)
            ph.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.cards_layout.insertWidget(0, ph)

        for s in subjects:
            self.cards_layout.insertWidget(
                self.cards_layout.count() - 1,
                SubjectCard(
                    subject=s,
                    on_syllabus_update=self._on_syllabus,
                    on_ct_update=self._on_ct,
                    on_log_hours=self._on_log_hours,
                    on_start_timer=self._on_start_timer,
                    on_stop_timer=self._on_stop_timer,
                    on_delete=self._on_delete,
                    is_live_subject=(s.id == live_sub_id)
                )
            )

        self._refresh_live_label()

        bar_data   = self.study.get_hours_per_subject_last_7_days()
        trend_data = self.study.get_daily_hours_last_7_days()
        self.chart.load(bar_data, trend_data)
        total_week = sum(h for _, h in trend_data)
        self.lbl_chart_summary.setText(
            f"Total this week: {total_week:.1f}h  |  {len(subjects)} subjects tracked"
        )

    def _refresh_live_label(self) -> None:
        elapsed = self.study.get_live_elapsed()
        timer   = self.study.get_live_timer()
        if elapsed and timer:
            sub_name = next((s.name for s in self.study.get_subjects()
                             if s.id == timer[0]), "")
            self.lbl_live.setText(f"⏱  Studying {sub_name} — {elapsed} elapsed")
            self.lbl_live.setVisible(True)
        else:
            self.lbl_live.setVisible(False)

    def _on_syllabus(self, subject_id: int, pct: float) -> None:
        points = self.study.update_syllabus(subject_id, pct)
        if points > 0:
            self.on_points_earned(int(points))
        self._refresh()

    def _on_ct(self, subject_id: int, ct_num: int, mark: float) -> None:
        self.study.update_ct(subject_id, ct_num, mark)
        self._refresh()

    def _on_log_hours(self, subject_id: int, hours: float) -> None:
        self.study.log_hours(subject_id, hours)
        self._refresh()

    def _on_start_timer(self, subject_id: int) -> None:
        self.study.start_live_timer(subject_id)
        self._refresh()

    def _on_stop_timer(self) -> None:
        if self.study.stop_live_timer():
            self._refresh()

    def _on_delete(self, subject_id: int) -> None:
        self.study.delete_subject(subject_id)
        self._refresh()

    def _add_subject(self) -> None:
        name = self.input_subject_name.text().strip()
        if not name:
            return
        self.study.add_subject(name, self.chk_lab.isChecked())
        self.input_subject_name.clear()
        self.chk_lab.setChecked(False)
        self._refresh()

    def closeEvent(self, event) -> None:
        self._tick_timer.stop()
        super().closeEvent(event)
