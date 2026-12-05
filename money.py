# money.py
# ─────────────────────────────────────────────────────────────
# PURPOSE: Tracks money transactions (income and expenses).
# Running total — never resets automatically.
# Monthly report exported as a .txt file.
# Currency: BDT (৳)
# ─────────────────────────────────────────────────────────────

import sqlite3
from datetime import datetime, date
from dataclasses import dataclass
from typing import List, Tuple, Optional



@dataclass
class Transaction:
    id: int
    amount: float          # positive = income, negative = expense
    label: str             # description e.g. "Rickshaw", "Freelance payment"
    created_at: str        # ISO timestamp

    def date_label(self) -> str:
        dt = datetime.fromisoformat(self.created_at)
        return dt.strftime("%a, %d %b %Y — %H:%M")

    def is_income(self) -> bool:
        return self.amount > 0

    def display_amount(self) -> str:
        sign = "+" if self.amount > 0 else ""
        return f"{sign}৳{abs(self.amount):,.2f}"


class MoneyManager:
    """
    Manages all financial transactions.

    Table: money_log
        id         : auto pk
        amount     : positive=income, negative=expense
        label      : description of the transaction
        created_at : ISO timestamp
    """

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection
        self._create_table()

    def _create_table(self) -> None:
        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS money_log (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                amount     REAL    NOT NULL,
                label      TEXT    NOT NULL DEFAULT '',
                created_at TEXT    NOT NULL
            );
        """)
        self.connection.commit()

    def add_income(self, amount: float, label: str = "") -> Transaction:
        """Logs a positive income transaction."""
        return self._log(abs(amount), label)

    def add_expense(self, amount: float, label: str = "") -> Transaction:
        """Logs a negative expense transaction."""
        return self._log(-abs(amount), label)

    def _log(self, amount: float, label: str) -> Transaction:
        now = datetime.now().isoformat()
        cursor = self.connection.execute(
            "INSERT INTO money_log (amount, label, created_at) VALUES (?, ?, ?);",
            (amount, label.strip(), now)
        )
        self.connection.commit()
        return Transaction(
            id=cursor.lastrowid,
            amount=amount,
            label=label.strip(),
            created_at=now
        )

    def delete_transaction(self, transaction_id: int) -> None:
        """Permanently removes a single transaction."""
        self.connection.execute(
            "DELETE FROM money_log WHERE id = ?;", (transaction_id,)
        )
        self.connection.commit()

    def get_balance(self) -> float:
        """Returns the current running total balance."""
        cursor = self.connection.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM money_log;"
        )
        return cursor.fetchone()[0]

    def get_all_transactions(self, limit: int = 200) -> List[Transaction]:
        """Returns transactions newest first."""
        cursor = self.connection.execute(
            "SELECT id, amount, label, created_at FROM money_log "
            "ORDER BY created_at DESC LIMIT ?;",
            (limit,)
        )
        return [
            Transaction(id=r[0], amount=r[1], label=r[2], created_at=r[3])
            for r in cursor.fetchall()
        ]

    def get_transactions_for_month(
        self, year: int, month: int
    ) -> List[Transaction]:
        """Returns all transactions for a given month."""
        prefix = f"{year}-{month:02d}"
        cursor = self.connection.execute(
            "SELECT id, amount, label, created_at FROM money_log "
            "WHERE created_at LIKE ? ORDER BY created_at ASC;",
            (f"{prefix}%",)
        )
        return [
            Transaction(id=r[0], amount=r[1], label=r[2], created_at=r[3])
            for r in cursor.fetchall()
        ]

    def get_daily_summary(
        self, year: int, month: int
    ) -> List[Tuple[str, float, float]]:
        """
        Returns a per-day summary for a given month.
        Each tuple: (date_str, total_income, total_expense)
        """
        transactions = self.get_transactions_for_month(year, month)
        daily: dict = {}
        for t in transactions:
            day = t.created_at[:10]
            if day not in daily:
                daily[day] = [0.0, 0.0]
            if t.amount > 0:
                daily[day][0] += t.amount
            else:
                daily[day][1] += abs(t.amount)

        return [
            (day, inc, exp)
            for day, (inc, exp) in sorted(daily.items())
        ]

    def export_monthly_report(self, year: int, month: int) -> str:
        """
        Generates a styled PDF monthly report and saves it.
        Returns the file path of the saved report.
        """
        from reportlab.lib.pagesizes import A4
        from reportlab.lib import colors
        from reportlab.lib.units import cm
        from reportlab.platypus import (
            SimpleDocTemplate, Table, TableStyle,
            Paragraph, Spacer
        )
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.enums import TA_CENTER, TA_RIGHT
        import calendar
        import os

        month_name  = datetime(year, month, 1).strftime("%B %Y")
        daily       = self.get_daily_summary(year, month)
        transactions = self.get_transactions_for_month(year, month)

        total_income  = sum(t.amount for t in transactions if t.amount > 0)
        total_expense = sum(abs(t.amount) for t in transactions if t.amount < 0)
        net           = total_income - total_expense

        filename = f"money_report_{year}_{month:02d}.pdf"
        filepath = os.path.join(os.path.dirname(__file__), filename)

        doc = SimpleDocTemplate(
            filepath,
            pagesize=A4,
            rightMargin=2*cm, leftMargin=2*cm,
            topMargin=2*cm,   bottomMargin=2*cm
        )

        # ── Styles ────────────────────────────────────────────
        styles = getSampleStyleSheet()

        style_title = ParagraphStyle(
            "title",
            fontSize=20, fontName="Helvetica-Bold",
            textColor=colors.HexColor("#50C878"),
            spaceAfter=6, alignment=TA_CENTER
        )
        style_subtitle = ParagraphStyle(
            "subtitle",
            fontSize=11, fontName="Helvetica",
            textColor=colors.HexColor("#8CB496"),
            spaceAfter=16, alignment=TA_CENTER
        )
        style_section = ParagraphStyle(
            "section",
            fontSize=12, fontName="Helvetica-Bold",
            textColor=colors.HexColor("#50C878"),
            spaceBefore=16, spaceAfter=8
        )

        # ── Colors ────────────────────────────────────────────
        BG_DARK    = colors.HexColor("#0C120E")
        BG_PANEL   = colors.HexColor("#141E16")
        BG_ROW_ALT = colors.HexColor("#18281A")
        EMERALD    = colors.HexColor("#50C878")
        GOLD       = colors.HexColor("#FFC850")
        RED        = colors.HexColor("#DC5A5A")
        WHITE      = colors.HexColor("#DCF5E6")
        MUTED      = colors.HexColor("#8CB496")

        elements = []

        # ── Header ────────────────────────────────────────────
        elements.append(Paragraph("৳ Money Report", style_title))
        elements.append(Paragraph(month_name, style_subtitle))

        # ── Summary cards row (as a 3-column table) ───────────
        summary_data = [
            [
                Paragraph(
                    f"<font color='#8CB496' size=9>Total Income</font><br/>"
                    f"<font color='#50C878' size=14><b>৳{total_income:,.2f}</b></font>",
                    styles["Normal"]
                ),
                Paragraph(
                    f"<font color='#8CB496' size=9>Total Expense</font><br/>"
                    f"<font color='#DC5A5A' size=14><b>৳{total_expense:,.2f}</b></font>",
                    styles["Normal"]
                ),
                Paragraph(
                    f"<font color='#8CB496' size=9>Net Balance</font><br/>"
                    f"<font color='{'#50C878' if net >= 0 else '#DC5A5A'}' size=14>"
                    f"<b>৳{net:,.2f}</b></font>",
                    styles["Normal"]
                ),
            ]
        ]
        summary_table = Table(summary_data, colWidths=[5.5*cm, 5.5*cm, 5.5*cm])
        summary_table.setStyle(TableStyle([
            ("BACKGROUND",  (0,0), (-1,-1), BG_PANEL),
            ("ROWBACKGROUNDS", (0,0), (-1,-1), [BG_PANEL]),
            ("BOX",         (0,0), (0,-1), 0.5, EMERALD),
            ("BOX",         (1,0), (1,-1), 0.5, RED),
            ("BOX",         (2,0), (2,-1), 0.5,
             EMERALD if net >= 0 else RED),
            ("ROUNDEDCORNERS", [6]),
            ("TOPPADDING",  (0,0), (-1,-1), 10),
            ("BOTTOMPADDING",(0,0), (-1,-1), 10),
            ("LEFTPADDING", (0,0), (-1,-1), 12),
            ("ALIGN",       (0,0), (-1,-1), "CENTER"),
            ("VALIGN",      (0,0), (-1,-1), "MIDDLE"),
        ]))
        elements.append(summary_table)
        elements.append(Spacer(1, 0.4*cm))

        # ── Daily summary table ───────────────────────────────
        elements.append(Paragraph("Daily Summary", style_section))

        daily_header = [
            Paragraph("<b>Date</b>",    styles["Normal"]),
            Paragraph("<b>Income</b>",  styles["Normal"]),
            Paragraph("<b>Expense</b>", styles["Normal"]),
            Paragraph("<b>Net</b>",     styles["Normal"]),
        ]
        daily_rows = [daily_header]

        for day_str, inc, exp in daily:
            dt     = datetime.strptime(day_str, "%Y-%m-%d")
            net_d  = inc - exp
            color  = "#50C878" if net_d >= 0 else "#DC5A5A"
            daily_rows.append([
                Paragraph(
                    f"<font color='#DCF5E6'>{dt.strftime('%a, %d %b')}</font>",
                    styles["Normal"]
                ),
                Paragraph(
                    f"<font color='#50C878'>৳{inc:,.2f}</font>",
                    styles["Normal"]
                ),
                Paragraph(
                    f"<font color='#DC5A5A'>৳{exp:,.2f}</font>",
                    styles["Normal"]
                ),
                Paragraph(
                    f"<font color='{color}'>৳{net_d:,.2f}</font>",
                    styles["Normal"]
                ),
            ])

        daily_table = Table(
            daily_rows,
            colWidths=[4.5*cm, 4.5*cm, 4.5*cm, 4.5*cm]
        )
        daily_table.setStyle(TableStyle([
            ("BACKGROUND",    (0,0), (-1,0),  EMERALD),
            ("TEXTCOLOR",     (0,0), (-1,0),  BG_DARK),
            ("FONTNAME",      (0,0), (-1,0),  "Helvetica-Bold"),
            ("FONTSIZE",      (0,0), (-1,-1), 9),
            ("ROWBACKGROUNDS",(0,1), (-1,-1), [BG_PANEL, BG_ROW_ALT]),
            ("TEXTCOLOR",     (0,1), (-1,-1), WHITE),
            ("GRID",          (0,0), (-1,-1), 0.3,
             colors.HexColor("#284030")),
            ("TOPPADDING",    (0,0), (-1,-1), 6),
            ("BOTTOMPADDING", (0,0), (-1,-1), 6),
            ("LEFTPADDING",   (0,0), (-1,-1), 8),
            ("ALIGN",         (1,0), (-1,-1), "RIGHT"),
        ]))
        elements.append(daily_table)
        elements.append(Spacer(1, 0.4*cm))

        # ── Full transaction log ──────────────────────────────
        elements.append(Paragraph("Transaction Log", style_section))

        tx_header = [
            Paragraph("<b>Date & Time</b>", styles["Normal"]),
            Paragraph("<b>Description</b>", styles["Normal"]),
            Paragraph("<b>Amount</b>",      styles["Normal"]),
        ]
        tx_rows = [tx_header]

        for t in sorted(transactions, key=lambda x: x.created_at):
            dt       = datetime.fromisoformat(t.created_at)
            color    = "#50C878" if t.amount > 0 else "#DC5A5A"
            sign     = "+" if t.amount > 0 else "−"
            label    = t.label if t.label else "(no description)"
            tx_rows.append([
                Paragraph(
                    f"<font color='#DCF5E6'>{dt.strftime('%d %b %H:%M')}</font>",
                    styles["Normal"]
                ),
                Paragraph(
                    f"<font color='#DCF5E6'>{label}</font>",
                    styles["Normal"]
                ),
                Paragraph(
                    f"<font color='{color}'>"
                    f"{sign}৳{abs(t.amount):,.2f}</font>",
                    styles["Normal"]
                ),
            ])

        tx_table = Table(
            tx_rows,
            colWidths=[4*cm, 9*cm, 4*cm]
        )
        tx_table.setStyle(TableStyle([
            ("BACKGROUND",    (0,0), (-1,0),  EMERALD),
            ("TEXTCOLOR",     (0,0), (-1,0),  BG_DARK),
            ("FONTNAME",      (0,0), (-1,0),  "Helvetica-Bold"),
            ("FONTSIZE",      (0,0), (-1,-1), 9),
            ("ROWBACKGROUNDS",(0,1), (-1,-1), [BG_PANEL, BG_ROW_ALT]),
            ("TEXTCOLOR",     (0,1), (-1,-1), WHITE),
            ("GRID",          (0,0), (-1,-1), 0.3,
             colors.HexColor("#284030")),
            ("TOPPADDING",    (0,0), (-1,-1), 6),
            ("BOTTOMPADDING", (0,0), (-1,-1), 6),
            ("LEFTPADDING",   (0,0), (-1,-1), 8),
            ("ALIGN",         (2,0), (-1,-1), "RIGHT"),
        ]))
        elements.append(tx_table)

        # ── Footer ────────────────────────────────────────────
        elements.append(Spacer(1, 0.6*cm))
        elements.append(Paragraph(
            f"Generated on {datetime.now().strftime('%d %b %Y at %H:%M')} "
            f"— Today's Quest Overlay",
            ParagraphStyle(
                "footer", fontSize=8,
                textColor=MUTED, alignment=TA_CENTER
            )
        ))

        doc.build(elements)
        return filepath