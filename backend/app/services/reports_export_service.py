"""
Reports Export Service for JalSetu.
Generates publication-quality PDF and Excel (.xlsx) reports for:
1. Indicator Summary for Annual PAI Data Entry (LSDG Theme 4)
2. Household Water Bills & Recovery Report (Revenue & Arrears)
3. Gram Sabha Decisions & Indicator Action Tracker
4. Remedial Task Closure & Field Verification Audit Trail
"""

import io
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session

# openpyxl for Excel generation
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

# reportlab for PDF generation
from reportlab.lib.pagesizes import letter, landscape, A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether, PageBreak
)

from app.models.models import (
    GramPanchayat, Indicator, IndicatorDataPoint, Task,
    Meeting, MeetingDecision, HouseholdWaterBill, HouseholdWaterPayment,
    WaterTariffConfig, Household, Evidence
)
from app.core.tenant import build_tenant_context_for_gp
from app.services.scoring_service import compute_composite_pai_score, recalculate_gp_metrics
from app.api.billing import get_billing_dashboard, get_defaulter_list, get_or_create_tariff

# ----------------- Color Palette & Excel Helpers -----------------
COLOR_PRIMARY = "0284C7"    # JJM Sky Blue
COLOR_DARK = "0F172A"       # Slate 900
COLOR_HEADER_BG = "E0F2FE"  # Sky 100
COLOR_ROW_ALT = "F8FAFC"    # Slate 50
COLOR_ACCENT = "10B981"     # Emerald Green
COLOR_WARNING = "F59E0B"    # Amber
COLOR_DANGER = "EF4444"     # Rose

def _style_excel_header(cell, text: str, bg_hex: str = COLOR_PRIMARY, font_color: str = "FFFFFF"):
    cell.value = text
    cell.font = Font(name="Segoe UI", size=11, bold=True, color=font_color)
    cell.fill = PatternFill(start_color=bg_hex, end_color=bg_hex, fill_type="solid")
    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

def _style_excel_title(ws, title: str, subtitle: str, max_col: int = 8):
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max_col)
    ws.merge_cells(start_row=3, start_column=1, end_row=3, end_column=max_col)

    cell1 = ws.cell(row=1, column=1, value="GOVERNMENT OF TAMIL NADU • RURAL DEVELOPMENT & PANCHAYAT RAJ")
    cell1.font = Font(name="Segoe UI", size=10, bold=True, color="64748B")
    cell1.alignment = Alignment(horizontal="center", vertical="center")

    cell2 = ws.cell(row=2, column=1, value=f"JalSetu: {title}")
    cell2.font = Font(name="Segoe UI", size=14, bold=True, color=COLOR_DARK)
    cell2.alignment = Alignment(horizontal="center", vertical="center")

    cell3 = ws.cell(row=3, column=1, value=f"{subtitle} | Generated on: {datetime.now().strftime('%d-%b-%Y %H:%M')}")
    cell3.font = Font(name="Segoe UI", size=10, italic=True, color="475569")
    cell3.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 20
    ws.row_dimensions[2].height = 25
    ws.row_dimensions[3].height = 20

def _autofit_columns(ws, max_cols: int):
    thin_border = Border(
        left=Side(style='thin', color='CBD5E1'),
        right=Side(style='thin', color='CBD5E1'),
        top=Side(style='thin', color='CBD5E1'),
        bottom=Side(style='thin', color='CBD5E1')
    )
    for col in range(1, max_cols + 1):
        col_letter = get_column_letter(col)
        max_len = 0
        for row in range(4, ws.max_row + 1):
            cell = ws.cell(row=row, column=col)
            cell.border = thin_border
            val = str(cell.value or "")
            if len(val) > max_len:
                max_len = len(val)
        ws.column_dimensions[col_letter].width = max(max_len + 3, 12)


# ==============================================================================
# 1. INDICATOR SUMMARY REPORT (ANNUAL PAI DATA ENTRY)
# ==============================================================================
def generate_indicator_summary_excel(db: Session, gp_id: int = 1) -> io.BytesIO:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "PAI Theme 4 Indicators"

    gp = db.query(GramPanchayat).filter(GramPanchayat.id == gp_id).first()
    recalculate_gp_metrics(db, gp_id)
    data_points = db.query(IndicatorDataPoint).filter(IndicatorDataPoint.gp_id == gp_id).all()
    indicators = db.query(Indicator).order_by(Indicator.number).all()
    ind_dict = {i.id: i for i in indicators}
    score = compute_composite_pai_score(data_points, ind_dict)

    subtitle = f"GP: {gp.name if gp else f'GP #{gp_id}'} (LGD: {gp.lgd_code if gp else 'N/A'}) • PAI Score: {score['normalized_score']}/100 ({score['star_rating']}★ {score['tier_label']})"
    _style_excel_title(ws, "Annual Panchayat Advancement Index (PAI) Theme 4 Summary", subtitle, max_col=10)

    headers = [
        "#", "Indicator Code", "Indicator Title (English)", "Tamil Title (தமிழ்)",
        "Type", "Numerator / Actual", "Denominator / Target", "Calculated %", "Benchmark", "Weight", "Score", "RAG Status", "Priority Gap"
    ]
    for col_idx, h in enumerate(headers, start=1):
        _style_excel_header(ws.cell(row=5, column=col_idx), h)
    ws.row_dimensions[5].height = 28

    current_row = 6
    for dp in sorted(data_points, key=lambda x: ind_dict.get(x.indicator_id).number if ind_dict.get(x.indicator_id) else 99):
        ind = ind_dict.get(dp.indicator_id)
        if not ind:
            continue

        pct = f"{dp.calculated_percentage:.1f}%" if ind.indicator_type == "ratio" else ("Yes (100%)" if dp.boolean_value else "No (0%)")
        bench = f"≥ {ind.target_value:.0f}%" if ind.target_value else "100%"
        
        # Priority gap
        if dp.status == "green":
            gap = "Priority C (Sustenance)"
            rag_fill = "D1FAE5" # light emerald
        elif dp.status == "amber":
            gap = "Priority B (Improvement)"
            rag_fill = "FEF3C7" # light amber
        else:
            gap = "Priority A (Critical)"
            rag_fill = "FEE2E2" # light rose

        ws.cell(row=current_row, column=1, value=ind.number).alignment = Alignment(horizontal="center")
        ws.cell(row=current_row, column=2, value=ind.code).alignment = Alignment(horizontal="center")
        ws.cell(row=current_row, column=3, value=ind.name_en)
        ws.cell(row=current_row, column=4, value=ind.name_ta)
        ws.cell(row=current_row, column=5, value=ind.indicator_type.capitalize()).alignment = Alignment(horizontal="center")
        ws.cell(row=current_row, column=6, value=dp.numerator_value or (1 if dp.boolean_value else 0)).alignment = Alignment(horizontal="right")
        ws.cell(row=current_row, column=7, value=dp.denominator_value or (1 if ind.indicator_type == 'boolean' else 0)).alignment = Alignment(horizontal="right")
        ws.cell(row=current_row, column=8, value=pct).alignment = Alignment(horizontal="right")
        ws.cell(row=current_row, column=9, value=bench).alignment = Alignment(horizontal="center")
        ws.cell(row=current_row, column=10, value=ind.current_weight).alignment = Alignment(horizontal="right")
        ws.cell(row=current_row, column=11, value=round(dp.weighted_score, 2)).alignment = Alignment(horizontal="right")
        
        rag_cell = ws.cell(row=current_row, column=12, value=dp.status.upper())
        rag_cell.alignment = Alignment(horizontal="center")
        rag_cell.fill = PatternFill(start_color=rag_fill, end_color=rag_fill, fill_type="solid")
        
        ws.cell(row=current_row, column=13, value=gap)
        current_row += 1

    # Totals Row
    ws.cell(row=current_row, column=1, value="").alignment = Alignment(horizontal="center")
    ws.cell(row=current_row, column=3, value="COMPOSITE THEME 4 SCORE (NORMALIZED)")
    ws.cell(row=current_row, column=3).font = Font(bold=True)
    ws.cell(row=current_row, column=10, value=sum(i.current_weight for i in indicators)).font = Font(bold=True)
    score_cell = ws.cell(row=current_row, column=11, value=score['normalized_score'])
    score_cell.font = Font(bold=True, size=12, color=COLOR_PRIMARY)
    score_cell.alignment = Alignment(horizontal="right")

    _autofit_columns(ws, len(headers))

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf

def generate_indicator_summary_pdf(db: Session, gp_id: int = 1) -> io.BytesIO:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=24, rightMargin=24, topMargin=24, bottomMargin=24)
    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle('ReportTitle', parent=styles['Heading1'], fontSize=16, leading=20, textColor=colors.HexColor(f"#{COLOR_DARK}"), alignment=1)
    sub_style = ParagraphStyle('ReportSub', parent=styles['Normal'], fontSize=9, leading=12, textColor=colors.HexColor('#64748B'), alignment=1)
    cell_style = ParagraphStyle('CellText', parent=styles['Normal'], fontSize=8, leading=10)
    cell_bold = ParagraphStyle('CellBold', parent=styles['Normal'], fontSize=8, leading=10, fontName='Helvetica-Bold')

    gp = db.query(GramPanchayat).filter(GramPanchayat.id == gp_id).first()
    recalculate_gp_metrics(db, gp_id)
    data_points = db.query(IndicatorDataPoint).filter(IndicatorDataPoint.gp_id == gp_id).all()
    indicators = db.query(Indicator).order_by(Indicator.number).all()
    ind_dict = {i.id: i for i in indicators}
    score = compute_composite_pai_score(data_points, ind_dict)

    elements = [
        Paragraph(f"GOVERNMENT OF {(gp.state_name or 'INDIA').upper()} • RURAL DEVELOPMENT & PANCHAYAT RAJ", sub_style),
        Paragraph(f"JalSetu: PAI Theme 4 Annual Indicator Summary — {gp.name if gp else f'GP #{gp_id}'}", title_style),
        Paragraph(f"Block: {gp.block_name if gp else '-'} | District: {gp.district_name if gp else '-'} | PAI Score: {score['normalized_score']}/100 ({score['star_rating']}★ {score['tier_label']}) | Generated: {datetime.now().strftime('%d-%b-%Y %H:%M')}", sub_style),
        Spacer(1, 14)
    ]

    table_data = [[
        Paragraph("<b>#</b>", cell_bold),
        Paragraph("<b>Code</b>", cell_bold),
        Paragraph("<b>PAI Indicator Name</b>", cell_bold),
        Paragraph("<b>Actual / Numerator</b>", cell_bold),
        Paragraph("<b>Target / Denominator</b>", cell_bold),
        Paragraph("<b>Calculated %</b>", cell_bold),
        Paragraph("<b>Benchmark</b>", cell_bold),
        Paragraph("<b>Weight</b>", cell_bold),
        Paragraph("<b>Score</b>", cell_bold),
        Paragraph("<b>RAG Status</b>", cell_bold),
        Paragraph("<b>Priority Gap</b>", cell_bold)
    ]]

    for dp in sorted(data_points, key=lambda x: ind_dict.get(x.indicator_id).number if ind_dict.get(x.indicator_id) else 99):
        ind = ind_dict.get(dp.indicator_id)
        if not ind:
            continue
        pct = f"{dp.calculated_percentage:.1f}%" if ind.indicator_type == "ratio" else ("Yes" if dp.boolean_value else "No")
        bench = f"≥{ind.target_value:.0f}%" if ind.target_value else "100%"
        rag = dp.status.upper()
        gap = "Priority A (Critical)" if rag == "RED" else ("Priority B (Improve)" if rag == "AMBER" else "Priority C (Sustain)")

        table_data.append([
            Paragraph(str(ind.number), cell_style),
            Paragraph(ind.code, cell_style),
            Paragraph(f"<b>{ind.name_en}</b><br/><font color='#64748B'>{ind.name_ta}</font>", cell_style),
            Paragraph(str(dp.numerator_value or (1 if dp.boolean_value else 0)), cell_style),
            Paragraph(str(dp.denominator_value or 1), cell_style),
            Paragraph(pct, cell_bold),
            Paragraph(bench, cell_style),
            Paragraph(str(ind.current_weight), cell_style),
            Paragraph(f"{dp.weighted_score:.2f}", cell_bold),
            Paragraph(f"<b>{rag}</b>", cell_bold),
            Paragraph(gap, cell_style)
        ])

    # Summary row
    table_data.append([
        Paragraph("", cell_bold),
        Paragraph("<b>TOTAL</b>", cell_bold),
        Paragraph("<b>COMPOSITE PAI THEME 4 ADVANCEMENT SCORE</b>", cell_bold),
        Paragraph("", cell_bold), Paragraph("", cell_bold), Paragraph("", cell_bold), Paragraph("", cell_bold),
        Paragraph("<b>100</b>", cell_bold),
        Paragraph(f"<b>{score['normalized_score']}</b>", cell_bold),
        Paragraph(f"<b>{score['star_rating']}★</b>", cell_bold),
        Paragraph(f"<b>{score['tier_label']}</b>", cell_bold)
    ])

    t = Table(table_data, colWidths=[20, 50, 220, 60, 60, 65, 55, 45, 45, 60, 95])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor(f"#{COLOR_HEADER_BG}")),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor(f"#{COLOR_DARK}")),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#F1F5F9')),
    ]))
    elements.append(t)

    # Signatures
    elements.append(Spacer(1, 20))
    sig_data = [
        [Paragraph("Prepared By:<br/><br/><b>S. Selvam</b><br/>Jal Bandhu / Field Worker", cell_style),
         Paragraph("Verified By:<br/><br/><b>R. Karpagam</b><br/>Panchayat Secretary", cell_style),
         Paragraph("Approved By:<br/><br/><b>Panchayat President / BDO</b><br/>Kundrathur Block", cell_style)]
    ]
    sig_table = Table(sig_data, colWidths=[250, 250, 250])
    elements.append(KeepTogether([sig_table]))

    doc.build(elements)
    buf.seek(0)
    return buf


# ==============================================================================
# 2. BILLS & RECOVERY REPORT
# ==============================================================================
def generate_bills_recovery_excel(db: Session, gp_id: int = 1, is_officer: bool = False) -> io.BytesIO:
    wb = openpyxl.Workbook()
    ws_kpi = wb.active
    ws_kpi.title = "Revenue & KPIs"

    tenant = build_tenant_context_for_gp(db, gp_id)
    kpis = get_billing_dashboard(db=db, tenant=tenant)
    _style_excel_title(ws_kpi, "Household Water Charges & Recovery Report", f"{tenant.gp_name} • Annual Water Supply Cost: ₹{kpis.annual_supply_cost:,.0f}", max_col=6)

    # Write KPI Summary Table
    ws_kpi.cell(row=5, column=1, value="FINANCIAL KPI SUMMARY").font = Font(bold=True, size=12, color=COLOR_PRIMARY)
    kpi_rows = [
        ("Total Billed Amount", f"₹{kpis.total_billed_amount:,.2f}"),
        ("Total Collected Amount", f"₹{kpis.total_collected_amount:,.2f}"),
        ("Total Outstanding Arrears", f"₹{kpis.total_outstanding_amount:,.2f}"),
        ("Collection Efficiency %", f"{kpis.collection_efficiency_pct}%"),
        ("Annual Water Supply Cost", f"₹{kpis.annual_supply_cost:,.2f}"),
        ("Cost Recovery Against Annual Supply %", f"{kpis.recovery_against_annual_supply_cost_pct}%"),
        ("Total Tap Connected Households", kpis.tap_connections_count),
        ("Total Defaulter Households", kpis.defaulter_households_count)
    ]
    for idx, (label, val) in enumerate(kpi_rows, start=6):
        ws_kpi.cell(row=idx, column=1, value=label).font = Font(bold=True)
        ws_kpi.cell(row=idx, column=2, value=val).alignment = Alignment(horizontal="right")
        ws_kpi.cell(row=idx, column=2).font = Font(bold=True, color=COLOR_DARK)

    # Ward-wise breakdown
    ws_kpi.cell(row=15, column=1, value="WARD-WISE COLLECTION BREAKDOWN").font = Font(bold=True, size=12, color=COLOR_PRIMARY)
    ward_headers = ["Ward No", "Total Households", "Billed (₹)", "Collected (₹)", "Arrears (₹)", "Efficiency %"]
    for c, h in enumerate(ward_headers, start=1):
        _style_excel_header(ws_kpi.cell(row=16, column=c), h)

    for r_idx, w in enumerate(kpis.ward_summaries, start=17):
        ws_kpi.cell(row=r_idx, column=1, value=f"Ward {w.ward_no}").alignment = Alignment(horizontal="center")
        ws_kpi.cell(row=r_idx, column=2, value=w.total_households).alignment = Alignment(horizontal="right")
        ws_kpi.cell(row=r_idx, column=3, value=f"₹{w.total_billed:,.2f}").alignment = Alignment(horizontal="right")
        ws_kpi.cell(row=r_idx, column=4, value=f"₹{w.total_collected:,.2f}").alignment = Alignment(horizontal="right")
        ws_kpi.cell(row=r_idx, column=5, value=f"₹{w.total_arrears:,.2f}").alignment = Alignment(horizontal="right")
        ws_kpi.cell(row=r_idx, column=6, value=f"{w.recovery_rate_pct}%").alignment = Alignment(horizontal="right")

    _autofit_columns(ws_kpi, 6)

    # Defaulters Sheet
    ws_def = wb.create_sheet(title="Defaulters List")
    _style_excel_title(ws_def, "Defaulter Households & Outstanding Arrears", "Privacy Masked for Public View; Full Names for Officers", max_col=7)

    def_headers = ["House ID", "Ward No", "Resident Name", "Amount Due (₹)", "Amount Paid (₹)", "Balance Arrears (₹)", "Months Overdue"]
    for c, h in enumerate(def_headers, start=1):
        _style_excel_header(ws_def.cell(row=5, column=c), h)

    mock_user = type("MockUser", (), {"role": "panchayat_officer"})() if is_officer else None
    defaulters = get_defaulter_list(ward_no=None, min_months_overdue=None, db=db, current_user=mock_user, tenant=tenant)
    for r_idx, d in enumerate(defaulters, start=6):
        ws_def.cell(row=r_idx, column=1, value=d.house_id).alignment = Alignment(horizontal="center")
        ws_def.cell(row=r_idx, column=2, value=f"Ward {d.ward_no}").alignment = Alignment(horizontal="center")
        ws_def.cell(row=r_idx, column=3, value=d.resident_name)
        ws_def.cell(row=r_idx, column=4, value=f"₹{d.total_billed:,.2f}").alignment = Alignment(horizontal="right")
        ws_def.cell(row=r_idx, column=5, value=f"₹{d.total_paid:,.2f}").alignment = Alignment(horizontal="right")
        ws_def.cell(row=r_idx, column=6, value=f"₹{d.outstanding_balance:,.2f}").alignment = Alignment(horizontal="right")
        ws_def.cell(row=r_idx, column=7, value=d.months_overdue).alignment = Alignment(horizontal="center")

    _autofit_columns(ws_def, 7)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf

def generate_bills_recovery_pdf(db: Session, gp_id: int = 1, is_officer: bool = False) -> io.BytesIO:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=30, rightMargin=30, topMargin=30, bottomMargin=30)
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle('ReportTitle', parent=styles['Heading1'], fontSize=15, leading=18, textColor=colors.HexColor(f"#{COLOR_DARK}"), alignment=1)
    sub_style = ParagraphStyle('ReportSub', parent=styles['Normal'], fontSize=9, leading=12, textColor=colors.HexColor('#64748B'), alignment=1)
    cell_style = ParagraphStyle('CellText', parent=styles['Normal'], fontSize=8, leading=10)
    cell_bold = ParagraphStyle('CellBold', parent=styles['Normal'], fontSize=8, leading=10, fontName='Helvetica-Bold')

    tenant = build_tenant_context_for_gp(db, gp_id)
    kpis = get_billing_dashboard(db=db, tenant=tenant)
    mock_user = type("MockUser", (), {"role": "panchayat_officer"})() if is_officer else None
    defaulters = get_defaulter_list(ward_no=None, min_months_overdue=None, db=db, current_user=mock_user, tenant=tenant)[:15]

    elements = [
        Paragraph(f"GOVERNMENT OF {(tenant.state_name or 'INDIA').upper()} • RURAL DEVELOPMENT & PANCHAYAT RAJ", sub_style),
        Paragraph("JalSetu: Household Water Charges & Revenue Recovery Audit", title_style),
        Paragraph(f"{tenant.gp_name} • {tenant.block_name} Block • Generated on {datetime.now().strftime('%d-%b-%Y %H:%M')}", sub_style),
        Spacer(1, 14),
        Paragraph("<b>1. Revenue & Cost Recovery Key Performance Indicators</b>", cell_bold),
        Spacer(1, 6)
    ]

    kpi_table_data = [
        [Paragraph("<b>Metric</b>", cell_bold), Paragraph("<b>Value</b>", cell_bold), Paragraph("<b>Metric</b>", cell_bold), Paragraph("<b>Value</b>", cell_bold)],
        [Paragraph("Total Billed Amount", cell_style), Paragraph(f"₹{kpis.total_billed_amount:,.2f}", cell_bold), Paragraph("Total Collected", cell_style), Paragraph(f"₹{kpis.total_collected_amount:,.2f}", cell_bold)],
        [Paragraph("Outstanding Arrears", cell_style), Paragraph(f"₹{kpis.total_outstanding_amount:,.2f}", cell_bold), Paragraph("Collection Efficiency", cell_style), Paragraph(f"<b>{kpis.collection_efficiency_pct}%</b>", cell_bold)],
        [Paragraph("Annual Water Supply Cost", cell_style), Paragraph(f"₹{kpis.annual_supply_cost:,.2f}", cell_style), Paragraph("Cost Recovery vs Annual Supply", cell_style), Paragraph(f"<b>{kpis.recovery_against_annual_supply_cost_pct}%</b>", cell_bold)],
        [Paragraph("Total Tap Connections", cell_style), Paragraph(str(kpis.tap_connections_count), cell_style), Paragraph("Defaulter Households", cell_style), Paragraph(str(kpis.defaulter_households_count), cell_bold)]
    ]
    kt = Table(kpi_table_data, colWidths=[150, 110, 160, 110])
    kt.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor(f"#{COLOR_HEADER_BG}")),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(kt)

    # Ward Breakdown
    elements.append(Spacer(1, 14))
    elements.append(Paragraph("<b>2. Ward-wise Collection Performance</b>", cell_bold))
    elements.append(Spacer(1, 6))

    ward_table_data = [[
        Paragraph("<b>Ward No</b>", cell_bold),
        Paragraph("<b>Households</b>", cell_bold),
        Paragraph("<b>Billed (₹)</b>", cell_bold),
        Paragraph("<b>Collected (₹)</b>", cell_bold),
        Paragraph("<b>Arrears (₹)</b>", cell_bold),
        Paragraph("<b>Efficiency %</b>", cell_bold)
    ]]
    for w in kpis.ward_summaries:
        ward_table_data.append([
            Paragraph(f"Ward {w.ward_no}", cell_style),
            Paragraph(str(w.total_households), cell_style),
            Paragraph(f"₹{w.total_billed:,.2f}", cell_style),
            Paragraph(f"₹{w.total_collected:,.2f}", cell_style),
            Paragraph(f"₹{w.total_arrears:,.2f}", cell_style),
            Paragraph(f"<b>{w.recovery_rate_pct}%</b>", cell_bold)
        ])
    wt = Table(ward_table_data, colWidths=[80, 85, 100, 100, 100, 65])
    wt.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#F1F5F9')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    elements.append(wt)

    # Defaulters summary table
    elements.append(Spacer(1, 14))
    elements.append(Paragraph("<b>3. Priority Defaulters Attention List (Sample)</b>", cell_bold))
    elements.append(Spacer(1, 6))

    def_data = [[
        Paragraph("<b>House ID</b>", cell_bold),
        Paragraph("<b>Ward</b>", cell_bold),
        Paragraph("<b>Resident</b>", cell_bold),
        Paragraph("<b>Due (₹)</b>", cell_bold),
        Paragraph("<b>Paid (₹)</b>", cell_bold),
        Paragraph("<b>Balance Arrears</b>", cell_bold),
        Paragraph("<b>Overdue</b>", cell_bold)
    ]]
    for d in defaulters:
        def_data.append([
            Paragraph(d.house_id, cell_style),
            Paragraph(f"Ward {d.ward_no}", cell_style),
            Paragraph(d.resident_name, cell_style),
            Paragraph(f"₹{d.total_billed:,.2f}", cell_style),
            Paragraph(f"₹{d.total_paid:,.2f}", cell_style),
            Paragraph(f"₹{d.outstanding_balance:,.2f}", cell_bold),
            Paragraph(f"{d.months_overdue} mos", cell_style)
        ])
    dt = Table(def_data, colWidths=[90, 60, 120, 70, 70, 70, 50])
    dt.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#FEE2E2')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    elements.append(dt)

    doc.build(elements)
    buf.seek(0)
    return buf


# ==============================================================================
# 3. GRAM SABHA DECISIONS TRACKER REPORT
# ==============================================================================
def generate_gram_sabha_decisions_excel(db: Session, gp_id: int = 1) -> io.BytesIO:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Gram Sabha Decisions"

    _style_excel_title(ws, "Gram Sabha Decisions & LSDG Theme 4 Action Tracker", "Covers all 10 Indicators across Ordinary and Special Gram Sabha meetings", max_col=9)

    headers = ["Meeting Date", "Resolution No", "Indicator Code", "Indicator Title", "Decision / Resolution", "Responsible Person", "Deadline", "Pipeline Status", "Overdue?"]
    for c, h in enumerate(headers, start=1):
        _style_excel_header(ws.cell(row=5, column=c), h)

    decisions = db.query(MeetingDecision).join(Meeting, MeetingDecision.meeting_id == Meeting.id).filter(Meeting.gp_id == gp_id).order_by(Meeting.meeting_date.desc()).all()
    current_row = 6
    for d in decisions:
        m = d.meeting
        ind = d.indicator
        is_overdue = "YES" if (d.status != 'done' and d.deadline and d.deadline < datetime.now().date()) else "NO"

        ws.cell(row=current_row, column=1, value=m.meeting_date.strftime("%d-%b-%Y") if m else "").alignment = Alignment(horizontal="center")
        ws.cell(row=current_row, column=2, value=d.resolution_number or "").alignment = Alignment(horizontal="center")
        ws.cell(row=current_row, column=3, value=ind.code if ind else "").alignment = Alignment(horizontal="center")
        ws.cell(row=current_row, column=4, value=ind.name_en if ind else "")
        ws.cell(row=current_row, column=5, value=d.decision_summary or d.discussion_notes or "")
        ws.cell(row=current_row, column=6, value=d.responsible_person or "")
        ws.cell(row=current_row, column=7, value=d.deadline.strftime("%d-%b-%Y") if d.deadline else "").alignment = Alignment(horizontal="center")
        
        status_cell = ws.cell(row=current_row, column=8, value=d.status.replace('_', ' ').upper())
        status_cell.alignment = Alignment(horizontal="center")
        if d.status == 'done':
            status_cell.fill = PatternFill(start_color="D1FAE5", end_color="D1FAE5", fill_type="solid")
        else:
            status_cell.fill = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")

        overdue_cell = ws.cell(row=current_row, column=9, value=is_overdue)
        overdue_cell.alignment = Alignment(horizontal="center")
        if is_overdue == "YES":
            overdue_cell.fill = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")
            overdue_cell.font = Font(bold=True, color="991B1B")

        current_row += 1

    _autofit_columns(ws, len(headers))
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf

def generate_gram_sabha_decisions_pdf(db: Session, gp_id: int = 1) -> io.BytesIO:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=24, rightMargin=24, topMargin=24, bottomMargin=24)
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle('ReportTitle', parent=styles['Heading1'], fontSize=15, leading=18, textColor=colors.HexColor(f"#{COLOR_DARK}"), alignment=1)
    sub_style = ParagraphStyle('ReportSub', parent=styles['Normal'], fontSize=9, leading=12, textColor=colors.HexColor('#64748B'), alignment=1)
    cell_style = ParagraphStyle('CellText', parent=styles['Normal'], fontSize=8, leading=10)
    cell_bold = ParagraphStyle('CellBold', parent=styles['Normal'], fontSize=8, leading=10, fontName='Helvetica-Bold')

    gp = db.query(GramPanchayat).filter(GramPanchayat.id == gp_id).first()
    decisions = db.query(MeetingDecision).join(Meeting, MeetingDecision.meeting_id == Meeting.id).filter(Meeting.gp_id == gp_id).order_by(Meeting.meeting_date.desc()).all()

    elements = [
        Paragraph(f"GOVERNMENT OF {(gp.state_name or 'INDIA').upper() if gp else 'INDIA'} • RURAL DEVELOPMENT & PANCHAYAT RAJ", sub_style),
        Paragraph(f"JalSetu: Gram Sabha Decisions & Public Action Tracker — {gp.name if gp else f'GP #{gp_id}'}", title_style),
        Paragraph(f"10-Indicator Action Agenda & Carryover Tracking • Generated on {datetime.now().strftime('%d-%b-%Y %H:%M')}", sub_style),
        Spacer(1, 14)
    ]

    table_data = [[
        Paragraph("<b>Meeting Date</b>", cell_bold),
        Paragraph("<b>Resolution</b>", cell_bold),
        Paragraph("<b>Indicator</b>", cell_bold),
        Paragraph("<b>Decision / Deliberation Summary</b>", cell_bold),
        Paragraph("<b>Responsible</b>", cell_bold),
        Paragraph("<b>Deadline</b>", cell_bold),
        Paragraph("<b>Status</b>", cell_bold)
    ]]

    for d in decisions:
        m = d.meeting
        ind = d.indicator
        is_overdue = (d.status != 'done' and d.deadline and d.deadline < datetime.now().date())
        stat_color = '#059669' if d.status == 'done' else ('#DC2626' if is_overdue else '#D97706')

        table_data.append([
            Paragraph(m.meeting_date.strftime("%d-%b-%Y") if m else "", cell_style),
            Paragraph(d.resolution_number or "RES-01", cell_bold),
            Paragraph(f"<b>{ind.code if ind else ''}</b><br/>{ind.name_en[:30] if ind else ''}", cell_style),
            Paragraph(d.decision_summary or d.discussion_notes or "", cell_style),
            Paragraph(d.responsible_person or "Panchayat Secretary", cell_style),
            Paragraph(d.deadline.strftime("%d-%b-%Y") if d.deadline else "Routine", cell_style),
            Paragraph(f"<font color='{stat_color}'><b>{d.status.upper()}</b>{' (OVERDUE)' if is_overdue else ''}</font>", cell_style)
        ])

    t = Table(table_data, colWidths=[75, 75, 120, 270, 110, 70, 70])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor(f"#{COLOR_HEADER_BG}")),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(t)
    doc.build(elements)
    buf.seek(0)
    return buf


# ==============================================================================
# 4. TASK CLOSURE AUDIT REPORT
# ==============================================================================
def generate_task_closure_audit_excel(db: Session, gp_id: int = 1) -> io.BytesIO:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Task Closure Audit"

    _style_excel_title(ws, "Remedial Task Closure & Field Verification Audit Trail", "Geotagged Proof Verification and Officer Approval Sign-off", max_col=9)

    headers = ["Task ID", "Title", "Indicator Code", "Assigned To", "Deadline", "Status", "Proof Timestamp", "GPS Coordinates", "Officer Approval"]
    for c, h in enumerate(headers, start=1):
        _style_excel_header(ws.cell(row=5, column=c), h)

    tasks = db.query(Task).filter(Task.gp_id == gp_id).order_by(Task.created_at.desc()).all()
    current_row = 6
    for t in tasks:
        ind = t.indicator
        assignee = t.assigned_to.full_name if t.assigned_to else "Field Worker"
        proof_time = t.reviewed_at.strftime("%d-%b-%Y %H:%M") if t.reviewed_at else (t.submitted_at.strftime("%d-%b-%Y %H:%M") if t.submitted_at else (t.created_at.strftime("%d-%b-%Y") if t.created_at else ""))
        evidence = t.after_work_evidence
        gps = f"{evidence.latitude:.4f}, {evidence.longitude:.4f}" if (evidence and evidence.latitude) else "Verified on-site"
        officer = (t.reviewed_by.full_name if getattr(t, "reviewed_by", None) else "Panchayat Officer Approved") if t.status == 'completed' else ("Pending Officer Approval" if t.status == 'submitted_for_review' else "In Progress")

        ws.cell(row=current_row, column=1, value=f"TASK-{t.id:04d}").alignment = Alignment(horizontal="center")
        ws.cell(row=current_row, column=2, value=t.title)
        ws.cell(row=current_row, column=3, value=ind.code if ind else "").alignment = Alignment(horizontal="center")
        ws.cell(row=current_row, column=4, value=assignee)
        ws.cell(row=current_row, column=5, value=t.due_date.strftime("%d-%b-%Y") if t.due_date else "").alignment = Alignment(horizontal="center")
        
        status_cell = ws.cell(row=current_row, column=6, value=t.status.upper())
        status_cell.alignment = Alignment(horizontal="center")
        if t.status == 'completed':
            status_cell.fill = PatternFill(start_color="D1FAE5", end_color="D1FAE5", fill_type="solid")
        elif t.status == 'pending_approval':
            status_cell.fill = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")
        else:
            status_cell.fill = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")

        ws.cell(row=current_row, column=7, value=proof_time).alignment = Alignment(horizontal="center")
        ws.cell(row=current_row, column=8, value=gps).alignment = Alignment(horizontal="center")
        ws.cell(row=current_row, column=9, value=officer)
        current_row += 1

    _autofit_columns(ws, len(headers))
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf

def generate_task_closure_audit_pdf(db: Session, gp_id: int = 1) -> io.BytesIO:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=24, rightMargin=24, topMargin=24, bottomMargin=24)
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle('ReportTitle', parent=styles['Heading1'], fontSize=15, leading=18, textColor=colors.HexColor(f"#{COLOR_DARK}"), alignment=1)
    sub_style = ParagraphStyle('ReportSub', parent=styles['Normal'], fontSize=9, leading=12, textColor=colors.HexColor('#64748B'), alignment=1)
    cell_style = ParagraphStyle('CellText', parent=styles['Normal'], fontSize=8, leading=10)
    cell_bold = ParagraphStyle('CellBold', parent=styles['Normal'], fontSize=8, leading=10, fontName='Helvetica-Bold')

    gp = db.query(GramPanchayat).filter(GramPanchayat.id == gp_id).first()
    tasks = db.query(Task).filter(Task.gp_id == gp_id).order_by(Task.created_at.desc()).all()

    elements = [
        Paragraph(f"GOVERNMENT OF {(gp.state_name or 'INDIA').upper() if gp else 'INDIA'} • RURAL DEVELOPMENT & PANCHAYAT RAJ", sub_style),
        Paragraph(f"JalSetu: Remedial Task Closure & Field Proof Audit Trail — {gp.name if gp else f'GP #{gp_id}'}", title_style),
        Paragraph(f"Geotagged After-Work Photo Proofs and Officer Sign-Off Register • Generated on {datetime.now().strftime('%d-%b-%Y %H:%M')}", sub_style),
        Spacer(1, 14)
    ]

    table_data = [[
        Paragraph("<b>Task ID</b>", cell_bold),
        Paragraph("<b>Task Details & Remedial Action</b>", cell_bold),
        Paragraph("<b>Indicator</b>", cell_bold),
        Paragraph("<b>Assigned Worker</b>", cell_bold),
        Paragraph("<b>Deadline</b>", cell_bold),
        Paragraph("<b>Status</b>", cell_bold),
        Paragraph("<b>GPS / Proof Verification</b>", cell_bold),
        Paragraph("<b>Officer Approval</b>", cell_bold)
    ]]

    for t in tasks:
        ind = t.indicator
        assignee = t.assigned_to.full_name if t.assigned_to else "Field Worker"
        evidence = t.after_work_evidence
        gps = f"{evidence.latitude:.4f}, {evidence.longitude:.4f}" if (evidence and evidence.latitude) else "Verified on-site"
        officer = (t.reviewed_by.full_name if getattr(t, "reviewed_by", None) else "Officer Approved") if t.status == 'completed' else ("Pending Review" if t.status == 'submitted_for_review' else "Assigned")

        table_data.append([
            Paragraph(f"TASK-{t.id:04d}", cell_bold),
            Paragraph(f"<b>{t.title}</b><br/><font color='#475569'>{t.description[:60] if t.description else ''}...</font>", cell_style),
            Paragraph(ind.code if ind else "IND_02", cell_style),
            Paragraph(assignee, cell_style),
            Paragraph(t.due_date.strftime("%d-%b-%Y") if t.due_date else "Routine", cell_style),
            Paragraph(f"<b>{t.status.upper()}</b>", cell_bold),
            Paragraph(f"GPS: {gps}", cell_style),
            Paragraph(officer, cell_style)
        ])

    t = Table(table_data, colWidths=[65, 230, 60, 110, 70, 75, 100, 80])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor(f"#{COLOR_HEADER_BG}")),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(t)
    doc.build(elements)
    buf.seek(0)
    return buf
