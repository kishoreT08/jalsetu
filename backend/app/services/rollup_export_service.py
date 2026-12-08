"""
Roll-Up Export Service (Excel & PDF) for Multi-Panchayat Dashboards (Phase M2).

Exports strictly aggregated & indicator-level data for Block / District / State / Global scopes.
Zero household-level PII or resident names are ever queried or written.
GPs with no data display "No data" (never 0) and "—" for rank.
"""

import io
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.services.rollup_service import query_scoped_rollup_dashboard


COLOR_PRIMARY = "0284C7"
COLOR_TEAL = "0D9488"
COLOR_DARK = "0F172A"
COLOR_SLATE_BG = "F8FAFC"
COLOR_ALERT_BG = "FEE2E2"
COLOR_WARN_BG = "FEF3C7"
COLOR_GOOD_BG = "DCFCE7"


def _header_cell(cell, text: str, bg: str = COLOR_PRIMARY) -> None:
    cell.value = text
    cell.font = Font(name="Segoe UI", size=10, bold=True, color="FFFFFF")
    cell.fill = PatternFill(start_color=bg, end_color=bg, fill_type="solid")
    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def _auto_fit_columns(ws, min_width: int = 10, max_width: int = 38) -> None:
    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            val = str(cell.value or "")
            if len(val) > max_len:
                max_len = len(val)
        ws.column_dimensions[col_letter].width = max(min_width, min(max_width, max_len + 3))


def generate_rollup_excel(
    db: Session,
    caller_scope_level: str,
    caller_scope_id: Optional[int],
    target_level: Optional[str] = None,
    target_id: Optional[int] = None,
    filter_status: str = "all",
    stale_days: Optional[int] = None,
) -> io.BytesIO:
    """Generates a multi-sheet Excel workbook containing Summary KPIs, Weakest Indicators, and GP Scorecard Matrix."""
    data = query_scoped_rollup_dashboard(
        db=db,
        caller_scope_level=caller_scope_level,
        caller_scope_id=caller_scope_id,
        target_level=target_level,
        target_id=target_id,
        page=1,
        page_size=200,
        filter_status=filter_status,
        sort_by="score_desc",
        stale_days=stale_days,
    )
    # Fetch remaining pages cleanly if scope contains >200 GPs
    all_gps: List[Dict[str, Any]] = list(data["gps"])
    total_pages = data["pagination"]["total_pages"]
    for p in range(2, total_pages + 1):
        extra = query_scoped_rollup_dashboard(
            db=db,
            caller_scope_level=caller_scope_level,
            caller_scope_id=caller_scope_id,
            target_level=target_level,
            target_id=target_id,
            page=p,
            page_size=200,
            filter_status=filter_status,
            sort_by="score_desc",
            stale_days=stale_days,
        )
        all_gps.extend(extra["gps"])

    scope = data["scope"]
    wb = openpyxl.Workbook()

    # Sheet 1: Executive Scope Summary
    ws1 = wb.active
    ws1.title = "Executive Summary"
    ws1.merge_cells("A1:E1")
    ws1["A1"] = f"JalSetu — PAI Theme 4 Multi-Panchayat Roll-Up ({scope['scope_name']})"
    ws1["A1"].font = Font(name="Segoe UI", size=14, bold=True, color=COLOR_PRIMARY)
    ws1["A2"] = f"Scope Level: {scope['scope_level'].upper()} | Stale Threshold: {scope['stale_threshold_days']} days | Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}"
    ws1["A2"].font = Font(name="Segoe UI", size=9, color="475569")

    kpi_rows = [
        ("Total Approved GPs", scope["total_gps"]),
        ("Reporting GPs (Ranked)", scope["reporting_gps"]),
        ("No-Data GPs (Excluded from Avg & Rank)", scope["no_data_gps"]),
        ("Average Theme 4 Score (Reporting GPs Only)", scope["avg_composite_score"] if scope["avg_composite_score"] is not None else "No data"),
        ("Average Data Completeness (%)", f"{scope['avg_data_completeness_pct']}%"),
        (f"Stale GPs (Not updated > {scope['stale_threshold_days']} days)", scope["stale_gps"]),
        ("Mandatory Indicator Priority A Alerts (IND_02 / IND_05 / IND_07)", scope["mandatory_alert_gps"]),
        ("Total Priority A / B / C Indicator Gaps", f"A: {scope['total_priority_a']} | B: {scope['total_priority_b']} | C: {scope['total_priority_c']}"),
    ]
    _header_cell(ws1.cell(row=4, column=1), "Roll-Up Metric", COLOR_DARK)
    _header_cell(ws1.cell(row=4, column=2), "Value", COLOR_DARK)
    for idx, (label, val) in enumerate(kpi_rows, start=5):
        ws1.cell(row=idx, column=1, value=label).font = Font(bold=True)
        ws1.cell(row=idx, column=2, value=val)

    # Child Units Table (if District / State / Global)
    row_cursor = 15
    if data["child_units"]:
        ws1.cell(row=row_cursor, column=1, value="Sub-Unit Comparison Roll-Up").font = Font(size=12, bold=True, color=COLOR_TEAL)
        row_cursor += 1
        c_headers = ["Unit Name", "Level", "Total GPs", "Reporting GPs", "No-Data GPs", "Avg Score", "Completeness %", "Mandatory A Alerts"]
        for c_i, h in enumerate(c_headers, start=1):
            _header_cell(ws1.cell(row=row_cursor, column=c_i), h, COLOR_TEAL)
        for cu in data["child_units"]:
            row_cursor += 1
            vals = [
                cu["scope_name"],
                cu["scope_level"].title(),
                cu["total_gps"],
                cu["reporting_gps"],
                cu["no_data_gps"],
                cu["avg_composite_score"] if cu["avg_composite_score"] is not None else "No data",
                f"{cu['avg_data_completeness_pct']}%",
                cu["mandatory_alert_gps"],
            ]
            for c_i, v in enumerate(vals, start=1):
                ws1.cell(row=row_cursor, column=c_i, value=v)

    _auto_fit_columns(ws1)

    # Sheet 2: Weakest Indicators Ranking
    ws2 = wb.create_sheet("Weakest Indicators")
    w_headers = ["Indicator Code", "Indicator Name", "Mandatory", "Reporting GPs", "Priority A Count", "Priority B Count", "Priority C Count", "Avg Achievement %"]
    for c_i, h in enumerate(w_headers, start=1):
        _header_cell(ws2.cell(row=1, column=c_i), h, COLOR_PRIMARY)
    for r_i, wi in enumerate(data["weakest_indicators"], start=2):
        vals = [
            wi["code"],
            wi["name"],
            "Yes" if wi["mandatory"] else "No",
            wi["reported_count"],
            wi["priority_a_count"],
            wi["priority_b_count"],
            wi["priority_c_count"],
            f"{wi['avg_achievement_pct']}%" if wi["avg_achievement_pct"] is not None else "No data",
        ]
        for c_i, v in enumerate(vals, start=1):
            ws2.cell(row=r_i, column=c_i, value=v)
    _auto_fit_columns(ws2)

    # Sheet 3: Full GP Scorecard & Indicator Heatmap (Zero PII)
    ws3 = wb.create_sheet("GP Scorecard & Heatmap")
    ind_codes = [f"IND_{i:02d}" for i in range(1, 11)]
    g_headers = [
        "Rank", "LGD Code", "GP Name", "Block", "District",
        "Theme 4 Score", "Completeness %", "Pri A", "Pri B", "Pri C",
        "Stale Flag", "Mandatory Pri A Alert", "Last Updated (UTC)",
    ] + ind_codes

    for c_i, h in enumerate(g_headers, start=1):
        _header_cell(ws3.cell(row=1, column=c_i), h, COLOR_DARK)

    thin = Border(left=Side(style="thin", color="CBD5E1"), right=Side(style="thin", color="CBD5E1"), top=Side(style="thin", color="CBD5E1"), bottom=Side(style="thin", color="CBD5E1"))
    for r_i, gp in enumerate(all_gps, start=2):
        base_vals = [
            gp["rank"] if gp["rank"] is not None else "—",
            gp["lgd_code"],
            gp["name"],
            gp["block_name"],
            gp["district_name"],
            gp["composite_score"] if gp["has_data"] and gp["composite_score"] is not None else "No data",
            f"{gp['data_completeness_pct']}%",
            gp["priority_a_count"],
            gp["priority_b_count"],
            gp["priority_c_count"],
            "Stale" if gp["is_stale"] else "OK",
            ", ".join(gp["mandatory_priority_a_codes"]) if gp["mandatory_priority_a_flag"] else "None",
            gp["last_updated_at"][:10] if gp["last_updated_at"] else "No data",
        ]
        for c_i, v in enumerate(base_vals, start=1):
            cell = ws3.cell(row=r_i, column=c_i, value=v)
            cell.border = thin

        statuses = gp.get("indicator_statuses") or {}
        for offset, code in enumerate(ind_codes):
            cell = ws3.cell(row=r_i, column=14 + offset)
            st_entry = statuses.get(code, {})
            tier = st_entry.get("tier", "NO_DATA")
            pct = st_entry.get("pct")
            cell.value = "No data" if tier == "NO_DATA" or pct is None else f"{tier} ({pct}%)"
            cell.border = thin
            cell.alignment = Alignment(horizontal="center")
            if tier == "A":
                cell.fill = PatternFill(start_color=COLOR_ALERT_BG, end_color=COLOR_ALERT_BG, fill_type="solid")
            elif tier == "B":
                cell.fill = PatternFill(start_color=COLOR_WARN_BG, end_color=COLOR_WARN_BG, fill_type="solid")
            elif tier == "C":
                cell.fill = PatternFill(start_color=COLOR_GOOD_BG, end_color=COLOR_GOOD_BG, fill_type="solid")

    _auto_fit_columns(ws3)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def generate_rollup_pdf(
    db: Session,
    caller_scope_level: str,
    caller_scope_id: Optional[int],
    target_level: Optional[str] = None,
    target_id: Optional[int] = None,
    filter_status: str = "all",
    stale_days: Optional[int] = None,
) -> io.BytesIO:
    """Generates a Landscape PDF summary report for Block / District / State / Global roll-up (Zero PII)."""
    data = query_scoped_rollup_dashboard(
        db=db,
        caller_scope_level=caller_scope_level,
        caller_scope_id=caller_scope_id,
        target_level=target_level,
        target_id=target_id,
        page=1,
        page_size=200,
        filter_status=filter_status,
        sort_by="score_desc",
        stale_days=stale_days,
    )
    scope = data["scope"]
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), rightMargin=24, leftMargin=24, topMargin=24, bottomMargin=24)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("RollupTitle", parent=styles["Heading1"], fontSize=15, textColor=colors.HexColor("#0284C7"))
    sub_style = ParagraphStyle("RollupSub", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#475569"))

    story: List[Any] = [
        Paragraph(f"JalSetu — PAI Theme 4 {scope['scope_level'].title()} Roll-Up Report: {scope['scope_name']}", title_style),
        Paragraph(
            f"Aggregated Indicator Overview (Zero Household PII) | Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} | "
            f"Reporting GPs: {scope['reporting_gps']}/{scope['total_gps']} | No-Data GPs: {scope['no_data_gps']} | "
            f"Stale (> {scope['stale_threshold_days']}d): {scope['stale_gps']} | Mandatory Priority A Alerts: {scope['mandatory_alert_gps']}",
            sub_style,
        ),
        Spacer(1, 10),
    ]

    # Top KPI summary row
    avg_disp = f"{scope['avg_composite_score']:.1f}" if scope["avg_composite_score"] is not None else "No data"
    kpi_table = Table(
        [
            ["Avg Score (Reporting Only)", "Avg Data Completeness", "Total Priority A", "Total Priority B", "Total Priority C", "Mandatory A Alerts"],
            [avg_disp, f"{scope['avg_data_completeness_pct']}%", scope["total_priority_a"], scope["total_priority_b"], scope["total_priority_c"], scope["mandatory_alert_gps"]],
        ],
        colWidths=[130, 125, 100, 100, 100, 120],
    )
    kpi_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#F8FAFC")),
    ]))
    story.extend([kpi_table, Spacer(1, 12)])

    # GP Comparison Matrix (showing fair "No data" and alerts)
    gp_rows = [["Rank", "LGD Code", "Gram Panchayat", "Block", "Score", "Compl. %", "A / B / C", "Mandatory Alert", "Last Updated"]]
    for gp in data["gps"][:100]:
        score_str = f"{gp['composite_score']:.1f}" if gp["has_data"] and gp["composite_score"] is not None else "No data"
        rank_str = str(gp["rank"]) if gp["rank"] is not None else "—"
        mand_str = ", ".join(gp["mandatory_priority_a_codes"]) if gp["mandatory_priority_a_flag"] else "OK"
        upd_str = gp["last_updated_at"][:10] if gp["last_updated_at"] else "No data"
        if gp["is_stale"]:
            upd_str += " (Stale)"
        gp_rows.append([
            rank_str,
            gp["lgd_code"],
            gp["name"][:28],
            gp["block_name"][:18],
            score_str,
            f"{gp['data_completeness_pct']}%",
            f"{gp['priority_a_count']} / {gp['priority_b_count']} / {gp['priority_c_count']}",
            mand_str,
            upd_str,
        ])

    gp_table = Table(gp_rows, colWidths=[38, 65, 145, 95, 58, 58, 70, 115, 90], repeatRows=1)
    gp_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0284C7")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("ALIGN", (0, 0), (1, -1), "CENTER"),
        ("ALIGN", (4, 0), (6, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
    ]))
    story.append(gp_table)

    doc.build(story)
    buf.seek(0)
    return buf
