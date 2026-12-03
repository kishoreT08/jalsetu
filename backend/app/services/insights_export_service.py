"""
Phase 9B Export Service for JalSetu:
- Water Budget Generator (3 Scenarios, 12-Month Balance, VDP Plan) -> Excel (.xlsx) & PDF
- 90-Day Implementation Plan -> PDF
"""

import io
from datetime import datetime
from typing import Any, Dict

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment

from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

from app.services.reports_export_service import (
    _style_excel_title, _style_excel_header, _autofit_columns,
    COLOR_PRIMARY, COLOR_DARK, COLOR_HEADER_BG, COLOR_ROW_ALT
)


def generate_water_budget_excel(report: Dict[str, Any]) -> bytes:
    """Exports 3-scenario monthly water budget, assumptions, and VDP plan to Excel (.xlsx)."""
    wb = openpyxl.Workbook()
    ws_summary = wb.active
    ws_summary.title = "Scenario Summary"

    gp_name = report.get("panchayat_name", "Karasangal Gram Panchayat")
    fy = report.get("financial_year", "2024-2025")
    _style_excel_title(ws_summary, f"Community Water Budget ({fy})", f"{gp_name} • {report.get('label', 'AI suggestion, verify')}", max_col=6)

    row_idx = 5
    headers = ["Scenario", "Annual Demand (ML)", "Annual Supply (ML)", "Net Balance (ML)", "Deficit Months", "Storage Buffer (Days)"]
    for col, h in enumerate(headers, 1):
        _style_excel_header(ws_summary.cell(row=row_idx, column=col), h)
    ws_summary.row_dimensions[row_idx].height = 24

    row_idx += 1
    for key in ("normal", "dry_year", "crisis"):
        sc = report["scenarios"][key]
        vals = [
            key.replace("_", " ").title(),
            sc["total_annual_demand_ml"],
            sc["total_annual_supply_ml"],
            sc["net_annual_balance_ml"],
            ", ".join(sc["deficit_months"]) if sc["deficit_months"] else "None",
            sc["days_of_storage_buffer"],
        ]
        for col, v in enumerate(vals, 1):
            cell = ws_summary.cell(row=row_idx, column=col, value=v)
            cell.alignment = Alignment(horizontal="center" if col > 1 else "left", vertical="center")
        row_idx += 1

    # Assumptions section
    row_idx += 1
    _style_excel_header(ws_summary.cell(row=row_idx, column=1), "Marked Assumptions & Parameters", bg_hex="F59E0B", font_color="0F172A")
    ws_summary.merge_cells(start_row=row_idx, start_column=1, end_row=row_idx, end_column=6)
    row_idx += 1
    assumptions = report.get("assumptions") or ["All primary inputs provided explicitly."]
    for a in assumptions:
        ws_summary.cell(row=row_idx, column=1, value=a)
        ws_summary.merge_cells(start_row=row_idx, start_column=1, end_row=row_idx, end_column=6)
        row_idx += 1

    _autofit_columns(ws_summary, 6)

    # Create one sheet per scenario with 12-month breakdown
    for key in ("normal", "dry_year", "crisis"):
        sc = report["scenarios"][key]
        ws = wb.create_sheet(title=key.replace("_", " ").title()[:30])
        _style_excel_title(ws, f"{key.replace('_', ' ').title()} Monthly Balance ({fy})", sc["description"], max_col=8)
        m_headers = ["Month", "Days", "Demand (ML)", "Domestic (ML)", "Supply (ML)", "Source Yield (ML)", "Rain/Recharge (ML)", "Ending Storage (ML)"]
        for col, h in enumerate(m_headers, 1):
            _style_excel_header(ws.cell(row=5, column=col), h)
        r = 6
        for m in sc["monthly_breakdown"]:
            row_vals = [
                m["month"], m["days"], m["demand_ml"], m["domestic_ml"],
                m["supply_ml"], m["source_yield_ml"], m["rain_recharge_ml"], m["ending_storage_ml"]
            ]
            for col, v in enumerate(row_vals, 1):
                c = ws.cell(row=r, column=col, value=v)
                if m["is_deficit_month"] and col == 1:
                    c.font = Font(bold=True, color="DC2626")
            r += 1
        _autofit_columns(ws, 8)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.getvalue()


def generate_water_budget_pdf(report: Dict[str, Any]) -> bytes:
    """Exports 3-scenario monthly water budget and Draft VDP Water Security Plan to PDF."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), rightMargin=28, leftMargin=28, topMargin=28, bottomMargin=28)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("WBTitle", parent=styles["Heading1"], fontSize=15, textColor=colors.HexColor("#0284C7"), spaceAfter=4)
    sub_style = ParagraphStyle("WBSub", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#475569"), spaceAfter=10)
    sec_style = ParagraphStyle("WBSec", parent=styles["Heading2"], fontSize=11, textColor=colors.HexColor("#0F172A"), spaceBefore=8, spaceAfter=4)
    body_style = ParagraphStyle("WBBody", parent=styles["Normal"], fontSize=8.5, leading=11)

    elements = []
    gp_name = report.get("panchayat_name", "Karasangal Gram Panchayat")
    fy = report.get("financial_year", "2024-2025")
    elements.append(Paragraph(f"JalSetu Water Budget Generator (Indicator 9) — {gp_name}", title_style))
    elements.append(Paragraph(f"FY {fy} | {report.get('label', 'AI suggestion, verify')} | Generated: {datetime.now().strftime('%d-%b-%Y')}", sub_style))

    # Scenarios table
    elements.append(Paragraph("Three-Scenario Annual Comparison", sec_style))
    sc_rows = [["Scenario", "Demand (ML)", "Supply (ML)", "Net (ML)", "Deficit Months", "Storage (Days)"]]
    for key in ("normal", "dry_year", "crisis"):
        sc = report["scenarios"][key]
        sc_rows.append([
            key.replace("_", " ").title(),
            str(sc["total_annual_demand_ml"]),
            str(sc["total_annual_supply_ml"]),
            str(sc["net_annual_balance_ml"]),
            ", ".join(sc["deficit_months"]) if sc["deficit_months"] else "None",
            str(sc["days_of_storage_buffer"]),
        ])
    t_sc = Table(sc_rows, colWidths=[110, 90, 90, 90, 260, 100])
    t_sc.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0284C7")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
    ]))
    elements.append(t_sc)

    # Normal scenario 12-month breakdown
    elements.append(Paragraph("Normal Year Month-by-Month Balance (ML)", sec_style))
    m_rows = [["Month", "Demand", "Supply", "Source Yield", "Rain/RWH", "Net", "End Storage", "Deficit?"]]
    for m in report["scenarios"]["normal"]["monthly_breakdown"]:
        m_rows.append([
            m["month"], str(m["demand_ml"]), str(m["supply_ml"]),
            str(m["source_yield_ml"]), str(m["rain_recharge_ml"]),
            str(m["net_balance_ml"]), str(m["ending_storage_ml"]),
            "YES" if m["is_deficit_month"] else "No",
        ])
    t_m = Table(m_rows, colWidths=[70, 85, 85, 95, 95, 85, 110, 75])
    t_m.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F766E")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
    ]))
    elements.append(t_m)

    # Draft VDP Security Plan & Governance Gate
    vdp = report.get("draft_vdp_water_security_plan", {})
    elements.append(Paragraph(vdp.get("title", "Draft Water Security Plan"), sec_style))
    for s in vdp.get("sections", []):
        elements.append(Paragraph(f"<b>{s['heading']}:</b> {s['text']}", body_style))

    gov = report.get("governance_status", {})
    elements.append(Spacer(1, 8))
    elements.append(Paragraph(
        f"<b>Governance Gate (Indicator 9):</b> Officer Approved = {gov.get('is_approved_by_officer')} | "
        f"Verified Evidence = {gov.get('has_verified_evidence')} | Rule: {gov.get('rule_note')}",
        body_style
    ))

    doc.build(elements)
    buf.seek(0)
    return buf.getvalue()


def generate_implementation_plan_pdf(plan: Dict[str, Any]) -> bytes:
    """Exports the 90-day implementation plan with weekly milestones, owners, and funding routes to PDF."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), rightMargin=28, leftMargin=28, topMargin=28, bottomMargin=28)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("IPTitle", parent=styles["Heading1"], fontSize=15, textColor=colors.HexColor("#0284C7"), spaceAfter=4)
    sub_style = ParagraphStyle("IPSub", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#475569"), spaceAfter=10)
    cell_style = ParagraphStyle("IPCell", parent=styles["Normal"], fontSize=7.8, leading=10)

    elements = [
        Paragraph("JalSetu 90-Day Implementation Plan (PAI Theme 4)", title_style),
        Paragraph(
            f"Generated: {plan.get('generated_date')} | Label: {plan.get('label', 'AI suggestion, verify')} | "
            f"Data Used: {', '.join(plan.get('data_used', []))}",
            sub_style
        ),
    ]

    rows = [["Week Window", "Indicator (Tier)", "Milestone Action", "Owner Role", "Resources", "Dependencies", "Funding Route"]]
    for ms in plan.get("milestones", []):
        rows.append([
            Paragraph(f"{ms['week_window']}<br/>({ms['due_date']})", cell_style),
            Paragraph(f"{ms['indicator_code']} (Tier {ms['gap_tier']})", cell_style),
            Paragraph(ms["title"], cell_style),
            Paragraph(ms["owner_role"], cell_style),
            Paragraph(ms.get("resources", ""), cell_style),
            Paragraph(ms.get("dependencies", ""), cell_style),
            Paragraph(ms.get("funding_route", ""), cell_style),
        ])

    t = Table(rows, colWidths=[80, 75, 165, 75, 120, 110, 145])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0284C7")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8.5),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
    ]))
    elements.append(t)
    doc.build(elements)
    buf.seek(0)
    return buf.getvalue()
