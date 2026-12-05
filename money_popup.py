# money_popup.py
# ─────────────────────────────────────────────────────────────
# PURPOSE: Popup window for money management.
# Shows running balance, input for income/expense,
# scrollable transaction log, and monthly report export.
# Styled with the shared cream/ink theme (theme.py).
# ─────────────────────────────────────────────────────────────

from __future__ import annotations
from datetime import date, timedelta

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLineEdit, QPushButton, QScrollArea, QComboBox
)

from money import MoneyManager, Transaction
from theme import (
    CREAM, PAPER, INK, INK_SOFT, TERRACOTTA, TEAL, MUSTARD,
    rgb, window_style, label, header, style_card, input_style,
    combo_style, button, ghost_button_style, scroll_area_style
)


class MoneyPopup(QWidget):
    """
    Full money management popup.

    Sections:
      1. Balance display (large, teal/terracotta)
      2. Input row — label + amount + Income/Expense buttons
      3. Scrollable transaction log (newest first, deletable)
      4. Monthly report export row
    """

    def __init__(self, money: MoneyManager) -> None:
        super().__init__()
        self.money = money
        self.setWindowTitle("৳  Money Manager")
        self.setMinimumSize(480, 600)
        self.setWindowFlags(
            Qt.WindowType.Window |
            Qt.WindowType.WindowStaysOnTopHint
        )
        self.setStyleSheet(window_style())
        self._build_ui()
        self._refresh()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        root.addWidget(header("৳  Money Manager", color=MUSTARD.darker(125)))

        # ── Balance card ──────────────────────────────────────
        balance_card = QWidget()
        style_card(balance_card, bg=PAPER, radius=14, name="balanceCard")
        balance_layout = QVBoxLayout(balance_card)
        balance_layout.setContentsMargins(16, 12, 16, 12)

        balance_layout.addWidget(label("Current Balance", size=9,
                                       color=INK_SOFT))
        self.lbl_balance = label("৳0.00", size=26, bold=True, color=TEAL,
                                 display=True)
        self.lbl_balance.setAlignment(Qt.AlignmentFlag.AlignCenter)
        balance_layout.addWidget(self.lbl_balance)

        today_row = QHBoxLayout()
        self.lbl_today_in  = label("↑ Today: ৳0.00", size=9, bold=True,
                                   color=TEAL)
        self.lbl_today_out = label("↓ Today: ৳0.00", size=9, bold=True,
                                   color=TERRACOTTA)
        today_row.addWidget(self.lbl_today_in)
        today_row.addStretch()
        today_row.addWidget(self.lbl_today_out)
        balance_layout.addLayout(today_row)
        root.addWidget(balance_card)

        # ── Input card ────────────────────────────────────────
        input_card = QWidget()
        style_card(input_card, bg=PAPER, radius=14, name="inputCard")
        input_layout = QVBoxLayout(input_card)
        input_layout.setContentsMargins(14, 12, 14, 12)
        input_layout.setSpacing(8)

        input_layout.addWidget(label("Add Transaction", size=11, bold=True,
                                     color=TERRACOTTA, display=True))

        self.input_label = QLineEdit()
        self.input_label.setPlaceholderText("Description (e.g. Rickshaw, Salary)...")
        self.input_label.setStyleSheet(input_style(MUSTARD))
        input_layout.addWidget(self.input_label)

        amount_row = QHBoxLayout()
        amount_row.setSpacing(8)

        self.input_amount = QLineEdit()
        self.input_amount.setPlaceholderText("Amount in ৳ (e.g. 150)...")
        self.input_amount.setStyleSheet(input_style(MUSTARD))
        self.input_amount.returnPressed.connect(
            lambda: self._submit(income=True)
        )

        self.btn_income = button("+ Income", TEAL, CREAM, size=10)
        self.btn_income.setFixedHeight(34)
        self.btn_income.clicked.connect(lambda: self._submit(income=True))

        self.btn_expense = button("− Expense", TERRACOTTA, CREAM, size=10)
        self.btn_expense.setFixedHeight(34)
        self.btn_expense.clicked.connect(lambda: self._submit(income=False))

        amount_row.addWidget(self.input_amount, stretch=1)
        amount_row.addWidget(self.btn_income)
        amount_row.addWidget(self.btn_expense)
        input_layout.addLayout(amount_row)
        root.addWidget(input_card)

        # ── Transaction log ───────────────────────────────────
        root.addWidget(label("Transaction Log", size=11, bold=True,
                             color=TERRACOTTA, display=True))

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet(scroll_area_style())
        self.log_container = QWidget()
        self.log_layout    = QVBoxLayout(self.log_container)
        self.log_layout.setSpacing(5)
        self.log_layout.setContentsMargins(8, 8, 8, 8)
        self.log_layout.addStretch()
        self.scroll.setWidget(self.log_container)
        root.addWidget(self.scroll)

        # ── Monthly report export ─────────────────────────────
        report_row = QHBoxLayout()
        self.combo_month = QComboBox()
        self.combo_month.setStyleSheet(combo_style())
        d = date.today().replace(day=1)
        for _ in range(12):   # last 12 months
            self.combo_month.addItem(d.strftime("%B %Y"),
                                     userData=(d.year, d.month))
            d = (d - timedelta(days=1)).replace(day=1)

        self.btn_export = button("📄 Export Report", MUSTARD, INK)
        self.btn_export.clicked.connect(self._export_report)

        report_row.addWidget(label("Export:", size=9, color=INK_SOFT))
        report_row.addWidget(self.combo_month)
        report_row.addStretch()
        report_row.addWidget(self.btn_export)
        root.addLayout(report_row)

    def _refresh(self) -> None:
        """Reloads balance and transaction log."""
        balance = self.money.get_balance()
        color = TEAL if balance >= 0 else TERRACOTTA
        self.lbl_balance.setText(f"৳{balance:,.2f}")
        self.lbl_balance.setStyleSheet(
            f"color:{rgb(color)};background:transparent;border:none;"
        )

        today = date.today().isoformat()
        all_t = self.money.get_all_transactions()
        today_in  = sum(t.amount for t in all_t
                        if t.amount > 0 and t.created_at[:10] == today)
        today_out = sum(abs(t.amount) for t in all_t
                        if t.amount < 0 and t.created_at[:10] == today)
        self.lbl_today_in.setText(f"↑ Today: ৳{today_in:,.2f}")
        self.lbl_today_out.setText(f"↓ Today: ৳{today_out:,.2f}")

        while self.log_layout.count() > 1:
            item = self.log_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not all_t:
            ph = label("No transactions yet.", size=9, color=INK_SOFT)
            ph.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.log_layout.insertWidget(0, ph)
            return

        for t in all_t:
            self.log_layout.insertWidget(
                self.log_layout.count() - 1, self._make_transaction_row(t)
            )

    def _make_transaction_row(self, t: Transaction) -> QWidget:
        row = QWidget()
        style_card(row, bg=PAPER, radius=10)
        layout = QHBoxLayout(row)
        layout.setContentsMargins(12, 6, 6, 6)
        layout.setSpacing(8)

        left = QVBoxLayout()
        left.setSpacing(1)
        left.addWidget(label(t.date_label(), size=8, color=INK_SOFT))
        lbl_desc = label(t.label or "(no description)", size=10)
        lbl_desc.setWordWrap(True)
        left.addWidget(lbl_desc)

        right = QVBoxLayout()
        right.setSpacing(2)
        right.setAlignment(Qt.AlignmentFlag.AlignRight)

        color = TEAL if t.amount > 0 else TERRACOTTA
        lbl_amt = label(t.display_amount(), size=11, bold=True, color=color)
        lbl_amt.setAlignment(Qt.AlignmentFlag.AlignRight)

        btn_del = QPushButton("✕")
        btn_del.setFixedSize(20, 20)
        btn_del.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_del.setStyleSheet(ghost_button_style(TERRACOTTA, size=9))
        btn_del.setToolTip("Delete this entry")
        btn_del.clicked.connect(lambda checked, tid=t.id: self._delete(tid))

        right.addWidget(lbl_amt)
        right.addWidget(btn_del, alignment=Qt.AlignmentFlag.AlignRight)

        layout.addLayout(left, stretch=1)
        layout.addLayout(right)
        return row

    def _submit(self, income: bool) -> None:
        amount_text = self.input_amount.text().strip()
        label_text  = self.input_label.text().strip()
        if not amount_text:
            return
        try:
            amount = float(amount_text.replace(",", ""))
        except ValueError:
            self.input_amount.clear()
            self.input_amount.setPlaceholderText("Invalid amount — numbers only")
            return

        if income:
            self.money.add_income(amount, label_text)
        else:
            self.money.add_expense(amount, label_text)

        self.input_amount.clear()
        self.input_label.clear()
        self._refresh()

    def _delete(self, transaction_id: int) -> None:
        self.money.delete_transaction(transaction_id)
        self._refresh()

    def _export_report(self) -> None:
        """Generates and saves the monthly report, then shows the file."""
        data = self.combo_month.currentData()
        if not data:
            return
        year, month = data
        filepath = self.money.export_monthly_report(year, month)

        self.btn_export.setText("✅  PDF Saved!")
        QTimer.singleShot(2500, lambda: self.btn_export.setText("📄 Export Report"))

        import subprocess
        subprocess.Popen(f'explorer /select,"{filepath}"')
