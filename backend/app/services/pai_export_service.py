"""
Configurable Official PAI Data Entry Export Service (Phase M4).

Generates Excel (.xlsx) and UTF-8 CSV exports of PAI Theme 4 indicator data points
per Gram Panchayat using the configurable column layout in backend/data/pai_export_mapping.json
(or scope-overridden mapping). Includes explicit verification disclaimers.
"""

import csv
import io
from typing import Any, Dict, List, Optional
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from sqlalchemy.orm import Session

from app.models.models import GramPanchayat, Indicator, IndicatorDataPoint
from app.services.scoring_service import calculate_metric_achievement
from app.services.settings_service import load_pai_export_mapping_json, resolve_effective_settings


def _priority_tier(ach_pct: float, ind_type: str, bool_val: Optional[bool], tier_a: float, tier_b: float) -> str:
    if ind_type == "boolean":
        return "Priority C" if bool_val else "Priority A"
    if ach_pct < tier_a:
        return "Priority A"
    if ach_pct < tier_b:
        return "Priority B"
    return "Priority C"


def build_pai_export_rows(db: Session, gp_id: int) -> Dict[str, Any]:
    gp = db.query(GramPanchayat).filter(GramPanchayat.id == int(gp_id)).first()
    if not gp:
        raise ValueError("Gram Panchayat not found.")

    eff_bundle = resolve_effective_settings(db, gp_id=gp.id)
    effective = eff_bundle["effective"]
    mapping = effective.get("pai_export_mapping") or load_pai_export_mapping_json()
    weights = effective.get("indicator_weights") or {}
    targets = effective.get("indicator_targets") or {}
    gap_tiers = effective.get("gap_tiers") or {}
    tier_a = float(gap_tiers.get("tier_a_max_exclusive", 60.0))
    tier_b = float(gap_tiers.get("tier_b_max_exclusive", 85.0))
    fy = effective.get("financial_year", "2024-2025")

    indicators = db.query(Indicator).order_by(Indicator.number.asc()).all()
    dp_by_ind = {
        dp.indicator_id: dp
        for dp in db.query(IndicatorDataPoint).filter(IndicatorDataPoint.gp_id == gp.id).all()
    }

    rows: List[Dict[str, Any]] = []
    for ind in indicators:
        dp = dp_by_ind.get(ind.id)
        eff_target = float(targets.get(ind.code, ind.target_value))
        eff_weight = float(weights.get(ind.code, ind.current_weight))

        if dp is None:
            raw_pct = None
            ach_pct = None
            weighted_sc = None
            gap_tier = "No data"
            num_val = None
            den_val = None
            yes_no = None
            remarks = "No data reported"
            rec_at = ""
        else:
            raw_val, ach, _ = calculate_metric_achievement(
                ind,
                dp.numerator_value or 0.0,
                dp.denominator_value or 0.0,
                dp.boolean_value or False,
                target_override=eff_target,
            )
            raw_pct = raw_val
            ach_pct = ach
            weighted_sc = round((ach / 100.0) * eff_weight, 2)
            gap_tier = _priority_tier(ach, ind.indicator_type, dp.boolean_value, tier_a, tier_b)
            num_val = dp.numerator_value if ind.indicator_type == "ratio" else ""
            den_val = dp.denominator_value if ind.indicator_type == "ratio" else ""
            yes_no = ("Yes" if dp.boolean_value else "No") if ind.indicator_type == "boolean" else ""
            remarks = dp.remarks or ""
            rec_at = dp.recorded_at.isoformat()[:19] if dp.recorded_at else ""

        rows.append({
            "state_name": gp.state_name,
            "district_name": gp.district_name,
            "block_name": gp.block_name,
            "gp_lgd_code": gp.lgd_code,
            "gp_code": gp.gp_code,
            "gp_name": gp.name,
            "financial_year": fy,
            "indicator_code": ind.code,
            "indicator_number": ind.number,
            "indicator_name_en": ind.name_en,
            "indicator_name_ta": ind.name_ta,
            "indicator_name_hi": ind.name_hi,
            "indicator_type": ind.indicator_type,
            "numerator_value": num_val,
            "denominator_value": den_val,
            "yes_no_value": yes_no,
            "raw_percentage": raw_pct if raw_pct is not None else "",
            "target_value": eff_target,
            "achievement_pct": ach_pct if ach_pct is not None else "",
            "configured_weight": eff_weight,
            "weighted_score": weighted_sc if weighted_sc is not None else "",
            "gap_tier": gap_tier,
            "remarks": remarks,
            "recorded_at": rec_at,
        })

    return {
        "gp": gp,
        "mapping": mapping,
        "rows": rows,
        "notice": effective.get("weight_verification_notice"),
        "disclaimer": mapping.get("disclaimer"),
    }


def generate_pai_export_csv(db: Session, gp_id: int) -> io.BytesIO:
    bundle = build_pai_export_rows(db, gp_id)
    cols = bundle["mapping"].get("columns") or []

    s_io = io.StringIO()
    writer = csv.writer(s_io)
    writer.writerow([c["header"] for c in cols])
    for row in bundle["rows"]:
        writer.writerow([row.get(c["source"], "") for c in cols])

    raw = ("\ufeff" + s_io.getvalue()).encode("utf-8")
    return io.BytesIO(raw)


def generate_pai_export_excel(db: Session, gp_id: int) -> io.BytesIO:
    bundle = build_pai_export_rows(db, gp_id)
    gp = bundle["gp"]
    cols = bundle["mapping"].get("columns") or []

    wb = openpyxl.Workbook()
    ws_notice = wb.active
    ws_notice.title = "PAI Verification Notice"
    ws_notice["A1"] = f"JalSetu PAI Theme 4 Portal Data Export — {gp.name} (LGD {gp.lgd_code})"
    ws_notice["A1"].font = Font(name="Segoe UI", size=13, bold=True, color="0284C7")
    ws_notice["A3"] = "IMPORTANT VERIFICATION NOTICE"
    ws_notice["A3"].font = Font(name="Segoe UI", size=11, bold=True, color="B45309")
    ws_notice["A4"] = bundle["notice"] or "To be verified against the official PAI portal."
    ws_notice["A5"] = bundle["disclaimer"] or "Column mapping is configurable to match official PAI portal format."
    ws_notice["A7"] = f"Mapping Version: {bundle['mapping'].get('mapping_version', 'pai-export-map-v1.0')}"
    ws_notice.column_dimensions["A"].width = 96

    ws_data = wb.create_sheet("Theme 4 Portal Data")
    thin = Border(
        left=Side(style="thin", color="CBD5E1"),
        right=Side(style="thin", color="CBD5E1"),
        top=Side(style="thin", color="CBD5E1"),
        bottom=Side(style="thin", color="CBD5E1"),
    )
    for c_i, col in enumerate(cols, start=1):
        cell = ws_data.cell(row=1, column=c_i, value=col["header"])
        cell.font = Font(name="Segoe UI", size=10, bold=True, color="FFFFFF")
        cell.fill = PatternFill(start_color="0284C7", end_color="0284C7", fill_type="solid")
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = thin
        ws_data.column_dimensions[openpyxl.utils.get_column_letter(c_i)].width = 22

    for r_i, row in enumerate(bundle["rows"], start=2):
        for c_i, col in enumerate(cols, start=1):
            val = row.get(col["source"], "")
            cell = ws_data.cell(row=r_i, column=c_i, value=val)
            cell.border = thin

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf
