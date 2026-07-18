"""
FinSight AI - Shared Utilities
Auth decorators, input validation, and export helpers used across
route blueprints.
"""

import re
import io
import csv
from functools import wraps
from flask import session, redirect, url_for, flash, jsonify, request


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required"}), 401
            flash("Please log in to continue.", "warning")
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapped


def is_valid_email(email):
    return bool(email) and bool(EMAIL_RE.match(email))


def is_valid_password(password, min_len=8):
    if not password or len(password) < min_len:
        return False, f"Password must be at least {min_len} characters."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"[0-9]", password):
        return False, "Password must contain both letters and numbers."
    return True, None


def sanitize_text(value, max_len=255):
    """Basic defensive trim - real XSS protection comes from Jinja autoescaping,
    this just guards against absurdly long payloads and stray control chars."""
    if value is None:
        return ""
    value = str(value).strip()[:max_len]
    return value


def safe_float(value, default=0.0):
    try:
        result = float(value)
        return result if result >= 0 else default
    except (TypeError, ValueError):
        return default


def transactions_to_csv(transactions):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Date", "Type", "Category", "Amount", "Description", "Merchant", "Payment Method", "Waste Class"])
    for t in transactions:
        writer.writerow([
            t.get("txn_date"), t.get("type"), t.get("category_name") or "",
            t.get("amount"), t.get("description") or "", t.get("merchant") or "",
            t.get("payment_method") or "", t.get("waste_class") or "",
        ])
    return output.getvalue()


def transactions_to_excel(transactions):
    """Return raw XLSX bytes for a transaction list, styled with a header row."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment

    wb = Workbook()
    ws = wb.active
    ws.title = "Transactions"

    headers = ["Date", "Type", "Category", "Amount", "Description", "Merchant", "Payment Method", "Waste Class"]
    ws.append(headers)
    header_fill = PatternFill(start_color="0F1720", end_color="0F1720", fill_type="solid")
    for col, _ in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col)
        cell.font = Font(bold=True, color="34D399")
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center")

    for t in transactions:
        ws.append([
            t.get("txn_date"), (t.get("type") or "").title(), t.get("category_name") or "",
            t.get("amount"), t.get("description") or "", t.get("merchant") or "",
            t.get("payment_method") or "", (t.get("waste_class") or "").title(),
        ])

    widths = [12, 10, 16, 12, 30, 18, 16, 12]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[chr(64 + i)].width = w

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.read()


def transactions_to_pdf(transactions, user, totals=None):
    """Return raw PDF bytes: a printable transaction statement."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from datetime import datetime

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, topMargin=20 * mm, bottomMargin=20 * mm,
                             leftMargin=16 * mm, rightMargin=16 * mm)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("title", parent=styles["Heading1"], textColor=colors.HexColor("#0F1720"))
    sub_style = ParagraphStyle("sub", parent=styles["Normal"], textColor=colors.HexColor("#555"))

    elements = [
        Paragraph("FinSight AI - Transaction Statement", title_style),
        Paragraph(f"Account: {user.get('full_name', '')} ({user.get('email', '')})", sub_style),
        Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}", sub_style),
        Spacer(1, 10),
    ]

    if totals:
        elements.append(Paragraph(
            f"Total Income: {totals.get('total_in', 0):,.2f} &nbsp;&nbsp; "
            f"Total Expense: {totals.get('total_out', 0):,.2f} &nbsp;&nbsp; "
            f"Net: {totals.get('total_in', 0) - totals.get('total_out', 0):,.2f}",
            sub_style,
        ))
    elements.append(Spacer(1, 12))

    data = [["Date", "Type", "Category", "Amount", "Description", "Payment"]]
    for t in transactions:
        data.append([
            t.get("txn_date", ""), (t.get("type") or "").title()[:6], (t.get("category_name") or "")[:16],
            f"{t.get('amount', 0):,.2f}", (t.get("description") or "")[:28], (t.get("payment_method") or "")[:12],
        ])

    table = Table(data, colWidths=[22 * mm, 16 * mm, 28 * mm, 22 * mm, 52 * mm, 24 * mm], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F1720")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#34D399")),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F3F5F7")]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#DDDDDD")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    elements.append(table)
    doc.build(elements)
    buf.seek(0)
    return buf.read()
