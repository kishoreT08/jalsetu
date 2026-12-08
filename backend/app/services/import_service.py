"""
Bulk Data Import Engine & Template Generator (Phase M3).

Supports:
- 5 Entity Types: households, water_sources, water_bodies, public_buildings, opening_bills
- UTF-8 / UTF-8-SIG / UTF-16 CSV and .xlsx workbooks (preserving Tamil & Devanagari text)
- Downloadable templates with multi-lingual Instructions + Example row
- File extension, size, row limit, and privacy checks (rejects Aadhaar / govt IDs)
- Dry-run preview with 1-based line-level error reporting
- Data Quality Report: missing wards, duplicate keys/house IDs, impossible values, missing ward tags
- Idempotent re-import via external_key (default conflict_mode='skip', explicit 'update' supported)
- Whole-batch atomic rollback restoring prior state / removing inserted records + AuditLog
"""

import csv
from datetime import date, datetime, timedelta, timezone
import io
import os
import re
from typing import Any, Dict, List, Optional, Tuple
from fastapi import HTTPException, status
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.tenant import TenantContext, generate_house_id
from app.models.models import (
    DataImportBatch,
    DataImportItem,
    GramPanchayat,
    Household,
    HouseholdWaterBill,
    PublicBuilding,
    User,
    WaterBody,
    WaterSource,
)
from app.services.audit_service import log_audit_event
from app.services.rollup_service import refresh_gp_summary_and_ancestors

FORBIDDEN_PRIVACY_COLUMNS = {
    "aadhaar",
    "aadhar",
    "aadhaar_no",
    "aadhar_no",
    "uidai",
    "pan",
    "pan_no",
    "voter_id",
    "epic_no",
    "ration_card",
    "passport_no",
}

ENTITY_TEMPLATES: Dict[str, Dict[str, Any]] = {
    "households": {
        "title": "Households & Tap Connections Template",
        "instructions": [
            "1. Keep row 1 header names exact. Save CSV as UTF-8 (Tamil/Hindi text preserved) or Excel (.xlsx).",
            "2. Required columns: external_key, ward_no, resident_name. Optional house_id auto-generates if left blank.",
            "3. Booleans accept true/false, yes/no, 1/0. daily_supply_hours must be 0 to 24.",
            "4. PRIVACY RULE: Do NOT add Aadhaar, Voter ID, PAN, or Bank columns — such files are rejected.",
        ],
        "headers": [
            "external_key",
            "house_id",
            "ward_no",
            "resident_name",
            "has_tap_connection",
            "tap_functional",
            "daily_supply_hours",
            "water_source_code",
            "latitude",
            "longitude",
        ],
        "example": [
            "EXT-HH-001",
            "MNV-W01-H001",
            1,
            "குமார் / रमेश कुमार",
            "true",
            "true",
            2.5,
            "WS-OHT-01",
            12.9157,
            80.0463,
        ],
    },
    "water_sources": {
        "title": "Drinking Water Sources Template",
        "instructions": [
            "1. source_type must be one of: overhead_tank, borewell, open_well, ro_plant, piped_network, handpump.",
            "2. water_quality_status: safe, needs_chlorination, unsafe.",
            "3. Required: external_key, source_code, name, source_type, ward_no, latitude, longitude.",
        ],
        "headers": [
            "external_key",
            "source_code",
            "name",
            "source_type",
            "ward_no",
            "capacity_litres",
            "is_functional",
            "water_quality_status",
            "latitude",
            "longitude",
        ],
        "example": [
            "EXT-WS-001",
            "WS-OHT-01",
            "Main Overhead Tank (Ward 1)",
            "overhead_tank",
            1,
            60000,
            "true",
            "safe",
            12.9162,
            80.0468,
        ],
    },
    "water_bodies": {
        "title": "Surface Water Bodies & Desilting Template",
        "instructions": [
            "1. body_type must be one of: eri_lake, kulam_pond, oorani, temple_tank, check_dam.",
            "2. Required: external_key, body_code, name, body_type, latitude, longitude.",
        ],
        "headers": [
            "external_key",
            "body_code",
            "name",
            "body_type",
            "area_hectares",
            "storage_capacity_mcft",
            "is_desilted",
            "needs_repair",
            "latitude",
            "longitude",
        ],
        "example": [
            "EXT-WB-001",
            "WB-ERI-01",
            "Periya Eri Lake",
            "eri_lake",
            18.5,
            12.4,
            "false",
            "true",
            12.9185,
            80.0421,
        ],
    },
    "public_buildings": {
        "title": "Public Buildings (RWH Rooftop Planner) Template",
        "instructions": [
            "1. building_type: school, anganwadi, panchayat_office, health_subcenter, community_hall.",
            "2. roof_type: rcc_concrete, metal_sheet, tiled, asbestos.",
            "3. Required: external_key, building_code, name, building_type, ward_no.",
        ],
        "headers": [
            "external_key",
            "building_code",
            "name",
            "building_type",
            "ward_no",
            "roof_area_sqm",
            "roof_type",
            "has_existing_rwh",
            "space_available_sqm",
            "nearest_asset_code",
        ],
        "example": [
            "EXT-BLD-001",
            "BLD-SCH-01",
            "Panchayat Union Middle School",
            "school",
            1,
            420.0,
            "rcc_concrete",
            "false",
            45.0,
            "WS-OHT-01",
        ],
    },
    "opening_bills": {
        "title": "Opening Household Water Bill Balances Template",
        "instructions": [
            "1. Each row must reference an existing house_id in this GP (import households first).",
            "2. Required: external_key, house_id, bill_number, billing_month, billing_year, tariff_rate, arrears_amount, amount_paid.",
            "3. status: unpaid, partially_paid, paid.",
        ],
        "headers": [
            "external_key",
            "house_id",
            "bill_number",
            "billing_month",
            "billing_year",
            "tariff_rate",
            "arrears_amount",
            "amount_paid",
            "status",
        ],
        "example": [
            "EXT-BILL-001",
            "MNV-W01-H001",
            "OB-202411-001",
            11,
            2024,
            60.0,
            120.0,
            60.0,
            "partially_paid",
        ],
    },
}

VALID_SOURCE_TYPES = {"overhead_tank", "borewell", "open_well", "ro_plant", "piped_network", "handpump"}
VALID_QUALITY_STATUSES = {"safe", "needs_chlorination", "unsafe"}
VALID_BODY_TYPES = {"eri_lake", "kulam_pond", "oorani", "temple_tank", "check_dam"}
VALID_BUILDING_TYPES = {"school", "anganwadi", "panchayat_office", "health_subcenter", "community_hall"}
VALID_ROOF_TYPES = {"rcc_concrete", "metal_sheet", "tiled", "asbestos"}
VALID_BILL_STATUSES = {"unpaid", "partially_paid", "paid"}


def _parse_bool(val: Any, default: Optional[bool] = None) -> Optional[bool]:
    if val is None or str(val).strip() == "":
        return default
    if isinstance(val, bool):
        return val
    s = str(val).strip().lower()
    if s in {"true", "1", "yes", "y"}:
        return True
    if s in {"false", "0", "no", "n"}:
        return False
    return None


def _parse_float(val: Any) -> Optional[float]:
    if val is None or str(val).strip() == "":
        return None
    try:
        return float(str(val).strip())
    except ValueError:
        return None


def _parse_int(val: Any) -> Optional[int]:
    if val is None or str(val).strip() == "":
        return None
    try:
        f = float(str(val).strip())
        if not f.is_integer():
            return None
        return int(f)
    except ValueError:
        return None


def generate_import_template(entity_type: str, file_format: str = "csv") -> Tuple[io.BytesIO, str, str]:
    tpl = ENTITY_TEMPLATES.get(entity_type)
    if not tpl:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported entity_type '{entity_type}'. Valid: {', '.join(ENTITY_TEMPLATES.keys())}",
        )

    fmt = (file_format or "csv").lower()
    if fmt == "xlsx":
        wb = openpyxl.Workbook()
        ws_inst = wb.active
        ws_inst.title = "Instructions"
        ws_inst["A1"] = f"JalSetu Import Template — {tpl['title']}"
        ws_inst["A1"].font = Font(name="Segoe UI", size=13, bold=True, color="0284C7")
        for idx, line in enumerate(tpl["instructions"], start=3):
            ws_inst.cell(row=idx, column=1, value=line)
        ws_inst.column_dimensions["A"].width = 95

        ws_data = wb.create_sheet("Data Template")
        for c_i, col in enumerate(tpl["headers"], start=1):
            cell = ws_data.cell(row=1, column=c_i, value=col)
            cell.font = Font(name="Segoe UI", size=10, bold=True, color="FFFFFF")
            cell.fill = PatternFill(start_color="0284C7", end_color="0284C7", fill_type="solid")
            cell.alignment = Alignment(horizontal="center")
            ws_data.column_dimensions[openpyxl.utils.get_column_letter(c_i)].width = 22
        for c_i, ex_val in enumerate(tpl["example"], start=1):
            ws_data.cell(row=2, column=c_i, value=ex_val)

        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        return (
            buf,
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            f"JalSetu_Template_{entity_type}.xlsx",
        )

    if fmt == "csv":
        s_io = io.StringIO()
        writer = csv.writer(s_io)
        writer.writerow(tpl["headers"])
        writer.writerow(tpl["example"])
        # UTF-8 BOM ensures Excel opens Tamil/Devanagari cleanly without mojibake
        raw = ("\ufeff" + s_io.getvalue()).encode("utf-8")
        return io.BytesIO(raw), "text/csv; charset=utf-8", f"JalSetu_Template_{entity_type}.csv"

    raise HTTPException(status_code=400, detail="Template format must be 'csv' or 'xlsx'.")


def _decode_and_parse_rows(filename: str, raw_bytes: bytes) -> Tuple[str, List[str], List[Tuple[int, Dict[str, Any]]]]:
    ext = os.path.splitext(filename or "")[1].lower()
    if ext not in {".csv", ".xlsx"}:
        raise HTTPException(
            status_code=400,
            detail="Invalid file type. Only UTF-8 .csv and Excel .xlsx files are accepted.",
        )

    if len(raw_bytes) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(raw_bytes) > settings.MAX_IMPORT_FILE_SIZE_BYTES:
        max_mb = round(settings.MAX_IMPORT_FILE_SIZE_BYTES / (1024 * 1024), 1)
        raise HTTPException(status_code=400, detail=f"File exceeds maximum allowed size ({max_mb} MB).")

    rows_out: List[Tuple[int, Dict[str, Any]]] = []
    headers: List[str] = []

    if ext == ".csv":
        text = None
        for enc in ("utf-8-sig", "utf-8", "utf-16"):
            try:
                text = raw_bytes.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        if text is None:
            raise HTTPException(status_code=400, detail="Unable to decode CSV. Please save as UTF-8.")

        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames:
            raise HTTPException(status_code=400, detail="CSV is missing a header row.")
        headers = [str(h).strip().lower() for h in reader.fieldnames if h is not None]
        for line_no, raw_row in enumerate(reader, start=2):
            norm = {(k.strip().lower() if k else ""): (v.strip() if isinstance(v, str) else v) for k, v in raw_row.items()}
            if not any(v is not None and str(v).strip() != "" for v in norm.values()):
                continue
            rows_out.append((line_no, norm))
        file_fmt = "csv"
    else:
        try:
            wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), data_only=True, read_only=True)
        except Exception:
            raise HTTPException(status_code=400, detail="Corrupt or unreadable Excel (.xlsx) workbook.")
        sheet_name = "Data Template" if "Data Template" in wb.sheetnames else wb.sheetnames[0]
        ws = wb[sheet_name]
        iter_rows = ws.iter_rows(values_only=True)
        try:
            raw_hdr = next(iter_rows)
        except StopIteration:
            raise HTTPException(status_code=400, detail="Excel sheet is empty.")
        headers = [str(c).strip().lower() if c is not None else "" for c in raw_hdr]
        for line_no, vals in enumerate(iter_rows, start=2):
            if not vals or not any(v is not None and str(v).strip() != "" for v in vals):
                continue
            norm = {}
            for idx, col_name in enumerate(headers):
                if not col_name:
                    continue
                val = vals[idx] if idx < len(vals) else None
                norm[col_name] = val.strip() if isinstance(val, str) else val
            rows_out.append((line_no, norm))
        wb.close()
        file_fmt = "xlsx"

    if len(rows_out) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file contains zero data rows.")
    if len(rows_out) > settings.MAX_IMPORT_ROWS:
        raise HTTPException(
            status_code=400,
            detail=f"Row count ({len(rows_out)}) exceeds maximum allowed ({settings.MAX_IMPORT_ROWS}).",
        )

    forbidden_hit = FORBIDDEN_PRIVACY_COLUMNS.intersection(set(headers))
    if forbidden_hit:
        raise HTTPException(
            status_code=400,
            detail=f"Privacy violation: government ID columns ({', '.join(sorted(forbidden_hit))}) are not collected or allowed.",
        )

    return file_fmt, headers, rows_out


def preview_bulk_import(
    db: Session,
    tenant: TenantContext,
    current_user: User,
    entity_type: str,
    filename: str,
    raw_bytes: bytes,
    conflict_mode: str = "skip",
) -> Dict[str, Any]:
    if entity_type not in ENTITY_TEMPLATES:
        raise HTTPException(status_code=400, detail=f"Unsupported entity_type '{entity_type}'.")
    if conflict_mode not in {"skip", "update"}:
        raise HTTPException(status_code=400, detail="conflict_mode must be 'skip' or 'update'.")

    file_fmt, headers, raw_rows = _decode_and_parse_rows(filename, raw_bytes)
    gp = tenant.gp
    max_wards = max(1, int(gp.total_wards or 6))

    errors: List[Dict[str, Any]] = []
    staged_rows: List[Dict[str, Any]] = []
    preview_rows: List[Dict[str, Any]] = []

    duplicate_keys_in_file: List[Dict[str, Any]] = []
    duplicate_house_ids: List[Dict[str, Any]] = []
    impossible_values: List[Dict[str, Any]] = []
    households_without_ward: List[Dict[str, Any]] = []
    seen_ext_keys: set = set()
    seen_natural_keys: set = set()
    imported_wards: set = set()

    # Pre-load existing keys in active GP ONLY (fail-closed tenant boundary)
    existing_ext: Dict[str, Any] = {}
    existing_nat: Dict[str, Any] = {}
    sources_by_code = {s.source_code.upper(): s for s in db.query(WaterSource).filter(WaterSource.gp_id == gp.id).all()}
    hh_by_hid = {h.house_id.upper(): h for h in db.query(Household).filter(Household.gp_id == gp.id).all()}

    if entity_type == "households":
        for row_obj in hh_by_hid.values():
            if row_obj.external_key:
                existing_ext[row_obj.external_key.upper()] = row_obj.id
            existing_nat[row_obj.house_id.upper()] = row_obj.id
    elif entity_type == "water_sources":
        for s in sources_by_code.values():
            if s.external_key:
                existing_ext[s.external_key.upper()] = s.id
            existing_nat[s.source_code.upper()] = s.id
    elif entity_type == "water_bodies":
        for wb_row in db.query(WaterBody).filter(WaterBody.gp_id == gp.id).all():
            if wb_row.external_key:
                existing_ext[wb_row.external_key.upper()] = wb_row.id
            existing_nat[wb_row.body_code.upper()] = wb_row.id
    elif entity_type == "public_buildings":
        for b in db.query(PublicBuilding).filter(PublicBuilding.gp_id == gp.id).all():
            if b.external_key:
                existing_ext[b.external_key.upper()] = b.id
            existing_nat[b.building_code.upper()] = b.id
    elif entity_type == "opening_bills":
        for bill in db.query(HouseholdWaterBill).filter(HouseholdWaterBill.gp_id == gp.id).all():
            if bill.external_key:
                existing_ext[bill.external_key.upper()] = bill.id
            existing_nat[bill.bill_number.upper()] = bill.id

    ward_seq_counters: Dict[int, int] = {}

    def add_err(line_no: int, ext_key: str, field: str, message: str):
        errors.append({
            "line_number": line_no,
            "external_key": ext_key,
            "field": field,
            "message": message,
        })

    for line_no, row in raw_rows:
        ext_key = str(row.get("external_key") or "").strip()
        if not ext_key:
            add_err(line_no, "", "external_key", "external_key is required for idempotent imports.")
            continue
        ext_upper = ext_key.upper()
        if ext_upper in seen_ext_keys:
            add_err(line_no, ext_key, "external_key", f"Duplicate external_key '{ext_key}' within uploaded file.")
            duplicate_keys_in_file.append({"line_number": line_no, "key": ext_key})
            continue
        seen_ext_keys.add(ext_upper)

        row_errors_before = len(errors)
        parsed_payload: Optional[Dict[str, Any]] = None
        nat_key_upper = ""

        if entity_type == "households":
            res_name = str(row.get("resident_name") or "").strip()
            if not res_name:
                add_err(line_no, ext_key, "resident_name", "resident_name is required.")

            ward_no = _parse_int(row.get("ward_no"))
            if ward_no is None:
                add_err(line_no, ext_key, "ward_no", "ward_no must be an integer.")
                households_without_ward.append({"line_number": line_no, "external_key": ext_key})
            elif ward_no < 1 or ward_no > max_wards:
                add_err(line_no, ext_key, "ward_no", f"ward_no ({ward_no}) outside GP range 1..{max_wards}.")
                impossible_values.append({"line_number": line_no, "field": "ward_no", "value": ward_no})
            else:
                imported_wards.add(ward_no)

            supply_hours = _parse_float(row.get("daily_supply_hours"))
            if supply_hours is None:
                supply_hours = 2.0
            elif supply_hours < 0 or supply_hours > 24:
                add_err(line_no, ext_key, "daily_supply_hours", f"Impossible daily_supply_hours '{supply_hours}' (must be 0..24).")
                impossible_values.append({"line_number": line_no, "field": "daily_supply_hours", "value": supply_hours})

            has_tap = _parse_bool(row.get("has_tap_connection"), default=True)
            if has_tap is None:
                add_err(line_no, ext_key, "has_tap_connection", "Invalid boolean for has_tap_connection.")
            tap_func = _parse_bool(row.get("tap_functional"), default=True)
            if tap_func is None:
                add_err(line_no, ext_key, "tap_functional", "Invalid boolean for tap_functional.")

            lat = _parse_float(row.get("latitude"))
            lon = _parse_float(row.get("longitude"))
            if lat is not None and not (6.0 <= lat <= 37.5):
                add_err(line_no, ext_key, "latitude", f"Latitude {lat} out of bounds [6.0..37.5].")
                impossible_values.append({"line_number": line_no, "field": "latitude", "value": lat})
            if lon is not None and not (68.0 <= lon <= 97.5):
                add_err(line_no, ext_key, "longitude", f"Longitude {lon} out of bounds [68.0..97.5].")
                impossible_values.append({"line_number": line_no, "field": "longitude", "value": lon})

            raw_hid = str(row.get("house_id") or "").strip().upper()
            if not raw_hid and ward_no is not None and 1 <= ward_no <= max_wards:
                if ward_no not in ward_seq_counters:
                    ward_seq_counters[ward_no] = db.query(Household).filter(
                        Household.gp_id == gp.id, Household.ward_no == ward_no
                    ).count()
                ward_seq_counters[ward_no] += 1
                raw_hid = generate_house_id(gp.gp_code, ward_no, ward_seq_counters[ward_no])

            if raw_hid:
                if raw_hid in seen_natural_keys:
                    add_err(line_no, ext_key, "house_id", f"Duplicate house_id '{raw_hid}' in uploaded file.")
                    duplicate_house_ids.append({"line_number": line_no, "house_id": raw_hid})
                seen_natural_keys.add(raw_hid)
            nat_key_upper = raw_hid

            ws_code = str(row.get("water_source_code") or "").strip().upper()
            ws_id = sources_by_code[ws_code].id if ws_code in sources_by_code else None

            if len(errors) == row_errors_before:
                parsed_payload = {
                    "external_key": ext_key,
                    "house_id": raw_hid,
                    "ward_no": ward_no,
                    "resident_name": res_name,
                    "has_tap_connection": bool(has_tap),
                    "tap_functional": bool(tap_func),
                    "daily_supply_hours": supply_hours,
                    "water_source_id": ws_id,
                    "latitude": lat,
                    "longitude": lon,
                }

        elif entity_type == "water_sources":
            s_code = str(row.get("source_code") or "").strip().upper()
            name = str(row.get("name") or "").strip()
            s_type = str(row.get("source_type") or "").strip().lower()
            q_stat = str(row.get("water_quality_status") or "safe").strip().lower()
            ward_no = _parse_int(row.get("ward_no"))
            cap = _parse_float(row.get("capacity_litres"))
            is_func = _parse_bool(row.get("is_functional"), default=True)
            lat = _parse_float(row.get("latitude"))
            lon = _parse_float(row.get("longitude"))

            if not s_code:
                add_err(line_no, ext_key, "source_code", "source_code is required.")
            elif s_code in seen_natural_keys:
                add_err(line_no, ext_key, "source_code", f"Duplicate source_code '{s_code}'.")
            seen_natural_keys.add(s_code)
            nat_key_upper = s_code

            if not name:
                add_err(line_no, ext_key, "name", "name is required.")
            if s_type not in VALID_SOURCE_TYPES:
                add_err(line_no, ext_key, "source_type", f"Invalid source_type '{s_type}'.")
            if q_stat not in VALID_QUALITY_STATUSES:
                add_err(line_no, ext_key, "water_quality_status", f"Invalid water_quality_status '{q_stat}'.")
            if ward_no is None or ward_no < 1 or ward_no > max_wards:
                add_err(line_no, ext_key, "ward_no", f"ward_no must be in 1..{max_wards}.")
            if cap is not None and cap < 0:
                add_err(line_no, ext_key, "capacity_litres", "capacity_litres cannot be negative.")
                impossible_values.append({"line_number": line_no, "field": "capacity_litres", "value": cap})
            if lat is None or not (6.0 <= lat <= 37.5):
                add_err(line_no, ext_key, "latitude", "Valid latitude (6.0..37.5) required.")
            if lon is None or not (68.0 <= lon <= 97.5):
                add_err(line_no, ext_key, "longitude", "Valid longitude (68.0..97.5) required.")
            if is_func is None:
                add_err(line_no, ext_key, "is_functional", "Invalid boolean for is_functional.")

            if len(errors) == row_errors_before:
                parsed_payload = {
                    "external_key": ext_key,
                    "source_code": s_code,
                    "name": name,
                    "source_type": s_type,
                    "ward_no": ward_no,
                    "capacity_litres": cap,
                    "is_functional": bool(is_func),
                    "water_quality_status": q_stat,
                    "latitude": lat,
                    "longitude": lon,
                }

        elif entity_type == "water_bodies":
            b_code = str(row.get("body_code") or "").strip().upper()
            name = str(row.get("name") or "").strip()
            b_type = str(row.get("body_type") or "").strip().lower()
            area = _parse_float(row.get("area_hectares"))
            mcft = _parse_float(row.get("storage_capacity_mcft"))
            desilted = _parse_bool(row.get("is_desilted"), default=False)
            repair = _parse_bool(row.get("needs_repair"), default=False)
            lat = _parse_float(row.get("latitude"))
            lon = _parse_float(row.get("longitude"))

            if not b_code:
                add_err(line_no, ext_key, "body_code", "body_code is required.")
            elif b_code in seen_natural_keys:
                add_err(line_no, ext_key, "body_code", f"Duplicate body_code '{b_code}'.")
            seen_natural_keys.add(b_code)
            nat_key_upper = b_code

            if not name:
                add_err(line_no, ext_key, "name", "name is required.")
            if b_type not in VALID_BODY_TYPES:
                add_err(line_no, ext_key, "body_type", f"Invalid body_type '{b_type}'.")
            if area is not None and area < 0:
                add_err(line_no, ext_key, "area_hectares", "area_hectares cannot be negative.")
            if mcft is not None and mcft < 0:
                add_err(line_no, ext_key, "storage_capacity_mcft", "storage_capacity_mcft cannot be negative.")
            if lat is None or not (6.0 <= lat <= 37.5):
                add_err(line_no, ext_key, "latitude", "Valid latitude required.")
            if lon is None or not (68.0 <= lon <= 97.5):
                add_err(line_no, ext_key, "longitude", "Valid longitude required.")

            if len(errors) == row_errors_before:
                parsed_payload = {
                    "external_key": ext_key,
                    "body_code": b_code,
                    "name": name,
                    "body_type": b_type,
                    "area_hectares": area,
                    "storage_capacity_mcft": mcft,
                    "is_desilted": bool(desilted),
                    "needs_repair": bool(repair),
                    "latitude": lat,
                    "longitude": lon,
                }

        elif entity_type == "public_buildings":
            bld_code = str(row.get("building_code") or "").strip().upper()
            name = str(row.get("name") or "").strip()
            b_type = str(row.get("building_type") or "").strip().lower()
            ward_no = _parse_int(row.get("ward_no"))
            roof_area = _parse_float(row.get("roof_area_sqm"))
            roof_type = str(row.get("roof_type") or "rcc_concrete").strip().lower()
            has_rwh = _parse_bool(row.get("has_existing_rwh"), default=False)
            space = _parse_float(row.get("space_available_sqm"))
            nearest = str(row.get("nearest_asset_code") or "").strip() or None

            if not bld_code:
                add_err(line_no, ext_key, "building_code", "building_code is required.")
            elif bld_code in seen_natural_keys:
                add_err(line_no, ext_key, "building_code", f"Duplicate building_code '{bld_code}'.")
            seen_natural_keys.add(bld_code)
            nat_key_upper = bld_code

            if not name:
                add_err(line_no, ext_key, "name", "name is required.")
            if b_type not in VALID_BUILDING_TYPES:
                add_err(line_no, ext_key, "building_type", f"Invalid building_type '{b_type}'.")
            if roof_type not in VALID_ROOF_TYPES:
                add_err(line_no, ext_key, "roof_type", f"Invalid roof_type '{roof_type}'.")
            if ward_no is None or ward_no < 1 or ward_no > max_wards:
                add_err(line_no, ext_key, "ward_no", f"ward_no must be in 1..{max_wards}.")
            if roof_area is not None and roof_area < 0:
                add_err(line_no, ext_key, "roof_area_sqm", "roof_area_sqm cannot be negative.")
            if space is not None and space < 0:
                add_err(line_no, ext_key, "space_available_sqm", "space_available_sqm cannot be negative.")

            if len(errors) == row_errors_before:
                parsed_payload = {
                    "external_key": ext_key,
                    "building_code": bld_code,
                    "name": name,
                    "building_type": b_type,
                    "ward_no": ward_no,
                    "roof_area_sqm": roof_area,
                    "roof_type": roof_type,
                    "has_existing_rwh": bool(has_rwh),
                    "space_available_sqm": space,
                    "nearest_asset_code": nearest,
                }

        elif entity_type == "opening_bills":
            hid = str(row.get("house_id") or "").strip().upper()
            bill_no = str(row.get("bill_number") or "").strip().upper()
            b_month = _parse_int(row.get("billing_month"))
            b_year = _parse_int(row.get("billing_year"))
            tariff = _parse_float(row.get("tariff_rate"))
            arrears = _parse_float(row.get("arrears_amount"))
            paid = _parse_float(row.get("amount_paid"))
            b_stat = str(row.get("status") or "unpaid").strip().lower()

            if hid not in hh_by_hid:
                add_err(line_no, ext_key, "house_id", f"Household '{hid}' does not exist in {gp.name}.")
            if not bill_no:
                add_err(line_no, ext_key, "bill_number", "bill_number is required.")
            elif bill_no in seen_natural_keys:
                add_err(line_no, ext_key, "bill_number", f"Duplicate bill_number '{bill_no}'.")
            seen_natural_keys.add(bill_no)
            nat_key_upper = bill_no

            if b_month is None or not (1 <= b_month <= 12):
                add_err(line_no, ext_key, "billing_month", "billing_month must be 1..12.")
            if b_year is None or not (2000 <= b_year <= 2100):
                add_err(line_no, ext_key, "billing_year", "billing_year must be valid (2000..2100).")
            if tariff is None or tariff < 0:
                add_err(line_no, ext_key, "tariff_rate", "tariff_rate must be non-negative.")
            if arrears is None or arrears < 0:
                add_err(line_no, ext_key, "arrears_amount", "arrears_amount must be non-negative.")
            if paid is None or paid < 0:
                add_err(line_no, ext_key, "amount_paid", "amount_paid must be non-negative.")
            if b_stat not in VALID_BILL_STATUSES:
                add_err(line_no, ext_key, "status", f"Invalid status '{b_stat}'.")
            if tariff is not None and arrears is not None and paid is not None and paid > (tariff + arrears):
                add_err(line_no, ext_key, "amount_paid", "amount_paid cannot exceed total amount_due (tariff + arrears).")
                impossible_values.append({"line_number": line_no, "field": "amount_paid", "value": paid})

            if len(errors) == row_errors_before:
                total_due = round(float(tariff) + float(arrears), 2)
                bal = round(max(0.0, total_due - float(paid)), 2)
                parsed_payload = {
                    "external_key": ext_key,
                    "household_id": hh_by_hid[hid].id,
                    "house_id": hid,
                    "bill_number": bill_no,
                    "billing_month": b_month,
                    "billing_year": b_year,
                    "tariff_rate": tariff,
                    "arrears_amount": arrears,
                    "amount_due": total_due,
                    "amount_paid": paid,
                    "balance_due": bal,
                    "status": "paid" if bal == 0 else b_stat,
                }

        if parsed_payload is not None:
            matched_id = existing_ext.get(ext_upper) or (existing_nat.get(nat_key_upper) if nat_key_upper else None)
            if matched_id is not None:
                action = "existing_update" if conflict_mode == "update" else "existing_skip"
                if entity_type == "households" and nat_key_upper in existing_nat:
                    duplicate_house_ids.append({"line_number": line_no, "house_id": nat_key_upper, "matched_existing": True})
            else:
                action = "insert"

            staged_item = {
                "line_number": line_no,
                "action": action,
                "matched_id": matched_id,
                "payload": parsed_payload,
            }
            staged_rows.append(staged_item)
            if len(preview_rows) < 25:
                preview_rows.append({
                    "line_number": line_no,
                    "action": action,
                    **{k: v for k, v in parsed_payload.items() if k != "water_source_id"},
                })

    # Compute missing wards report for households
    missing_wards: List[int] = []
    if entity_type == "households":
        db_wards = {r[0] for r in db.query(Household.ward_no).filter(Household.gp_id == gp.id).distinct().all()}
        covered = db_wards.union(imported_wards)
        missing_wards = [w for w in range(1, max_wards + 1) if w not in covered]

    quality_report = {
        "missing_wards": missing_wards,
        "duplicate_house_ids": duplicate_house_ids,
        "duplicate_keys_in_file": duplicate_keys_in_file,
        "impossible_values": impossible_values,
        "households_without_ward": households_without_ward,
        "existing_matches_count": sum(1 for r in staged_rows if r["action"] != "insert"),
        "planned_inserts_count": sum(1 for r in staged_rows if r["action"] == "insert"),
    }

    batch = DataImportBatch(
        gp_id=gp.id,
        uploaded_by_id=current_user.id,
        entity_type=entity_type,
        filename=filename,
        file_format=file_fmt,
        file_size_bytes=len(raw_bytes),
        conflict_mode=conflict_mode,
        status="preview",
        total_rows=len(raw_rows),
        valid_rows=len(staged_rows),
        error_rows=len(errors),
        errors_json=errors,
        preview_rows_json=preview_rows,
        quality_report_json=quality_report,
        staged_payload_json=staged_rows,
    )
    db.add(batch)
    db.commit()
    db.refresh(batch)

    return _serialize_batch(batch, include_staged=False)


def _snapshot_model(obj: Any, fields: List[str]) -> Dict[str, Any]:
    return {f: getattr(obj, f) for f in fields}


def commit_import_batch(
    db: Session,
    tenant: TenantContext,
    current_user: User,
    batch_id: int,
    conflict_mode: Optional[str] = None,
) -> Dict[str, Any]:
    batch = (
        db.query(DataImportBatch)
        .filter(DataImportBatch.id == int(batch_id), DataImportBatch.gp_id == tenant.gp_id)
        .first()
    )
    if not batch:
        raise HTTPException(status_code=404, detail="Import batch not found in active Gram Panchayat.")
    if batch.status != "preview":
        raise HTTPException(status_code=400, detail=f"Batch #{batch.id} has already been processed (status: {batch.status}).")
    if batch.error_rows > 0:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot commit import batch with {batch.error_rows} validation error(s). Please fix the rows and re-upload.",
        )

    eff_mode = (conflict_mode or batch.conflict_mode or "skip").lower()
    if eff_mode not in {"skip", "update"}:
        raise HTTPException(status_code=400, detail="conflict_mode must be 'skip' or 'update'.")
    batch.conflict_mode = eff_mode

    inserted = 0
    updated = 0
    skipped = 0
    now_naive = datetime.now(timezone.utc).replace(tzinfo=None)

    model_cfg = {
        "households": (Household, ["house_id", "external_key", "ward_no", "resident_name", "has_tap_connection", "tap_functional", "daily_supply_hours", "water_source_id", "latitude", "longitude"]),
        "water_sources": (WaterSource, ["source_code", "external_key", "name", "source_type", "ward_no", "capacity_litres", "is_functional", "water_quality_status", "latitude", "longitude"]),
        "water_bodies": (WaterBody, ["body_code", "external_key", "name", "body_type", "area_hectares", "storage_capacity_mcft", "is_desilted", "needs_repair", "latitude", "longitude"]),
        "public_buildings": (PublicBuilding, ["building_code", "external_key", "name", "building_type", "ward_no", "roof_area_sqm", "roof_type", "has_existing_rwh", "space_available_sqm", "nearest_asset_code"]),
        "opening_bills": (HouseholdWaterBill, ["household_id", "bill_number", "external_key", "billing_month", "billing_year", "tariff_rate", "arrears_amount", "amount_due", "amount_paid", "balance_due", "status"]),
    }
    cls, fields = model_cfg[batch.entity_type]

    for entry in (batch.staged_payload_json or []):
        payload = entry["payload"]
        matched_id = entry.get("matched_id")
        ext_key = payload["external_key"]

        # Re-check DB match cleanly inside active GP to enforce idempotency even under repeated commits
        existing = None
        if matched_id:
            existing = db.query(cls).filter(cls.id == matched_id, cls.gp_id == tenant.gp_id).first()
        if existing is None:
            existing = db.query(cls).filter(cls.gp_id == tenant.gp_id, cls.external_key == ext_key).first()

        if existing is not None:
            if eff_mode == "skip":
                skipped += 1
                continue
            before_state = _snapshot_model(existing, fields)
            for f in fields:
                if f in payload:
                    setattr(existing, f, payload[f])
            db.flush()
            db.add(DataImportItem(
                batch_id=batch.id,
                gp_id=tenant.gp_id,
                entity_type=batch.entity_type,
                record_id=existing.id,
                external_key=ext_key,
                operation="update",
                before_state_json=before_state,
            ))
            updated += 1
        else:
            kwargs = {f: payload[f] for f in fields if f in payload}
            kwargs["gp_id"] = tenant.gp_id
            if batch.entity_type == "opening_bills":
                b_date = date(int(payload["billing_year"]), int(payload["billing_month"]), 1)
                kwargs["bill_date"] = b_date
                kwargs["due_date"] = b_date + timedelta(days=15)
            obj = cls(**kwargs)
            db.add(obj)
            db.flush()
            db.add(DataImportItem(
                batch_id=batch.id,
                gp_id=tenant.gp_id,
                entity_type=batch.entity_type,
                record_id=obj.id,
                external_key=ext_key,
                operation="insert",
                before_state_json=None,
            ))
            inserted += 1

    batch.status = "committed"
    batch.inserted_count = inserted
    batch.updated_count = updated
    batch.skipped_count = skipped
    batch.committed_at = now_naive
    # Clear large staged payload post-commit while retaining lineage in DataImportItem
    batch.staged_payload_json = []

    audit = log_audit_event(
        db=db,
        gp_id=tenant.gp_id,
        action="COMMIT_BULK_IMPORT",
        entity_type="DataImportBatch",
        entity_id=str(batch.id),
        new_values={
            "entity_type": batch.entity_type,
            "filename": batch.filename,
            "conflict_mode": eff_mode,
            "inserted": inserted,
            "updated": updated,
            "skipped": skipped,
        },
        performed_by=current_user,
    )
    batch.audit_log_id = audit.id
    db.commit()
    db.refresh(batch)

    try:
        refresh_gp_summary_and_ancestors(db, tenant.gp_id)
    except Exception:
        pass

    return _serialize_batch(batch, include_staged=False)


def rollback_import_batch(
    db: Session,
    tenant: TenantContext,
    current_user: User,
    batch_id: int,
) -> Dict[str, Any]:
    batch = (
        db.query(DataImportBatch)
        .filter(DataImportBatch.id == int(batch_id), DataImportBatch.gp_id == tenant.gp_id)
        .first()
    )
    if not batch:
        raise HTTPException(status_code=404, detail="Import batch not found in active Gram Panchayat.")
    if batch.status != "committed":
        raise HTTPException(status_code=400, detail=f"Only committed batches can be rolled back (current: {batch.status}).")

    cls_map = {
        "households": Household,
        "water_sources": WaterSource,
        "water_bodies": WaterBody,
        "public_buildings": PublicBuilding,
        "opening_bills": HouseholdWaterBill,
    }
    cls = cls_map[batch.entity_type]

    items = (
        db.query(DataImportItem)
        .filter(DataImportItem.batch_id == batch.id, DataImportItem.gp_id == tenant.gp_id)
        .order_by(DataImportItem.id.desc())
        .all()
    )

    deleted_count = 0
    restored_count = 0
    for item in items:
        row_obj = db.query(cls).filter(cls.id == item.record_id, cls.gp_id == tenant.gp_id).first()
        if not row_obj:
            continue
        if item.operation == "insert":
            db.delete(row_obj)
            deleted_count += 1
        elif item.operation == "update" and isinstance(item.before_state_json, dict):
            for k, v in item.before_state_json.items():
                setattr(row_obj, k, v)
            restored_count += 1

    batch.status = "rolled_back"
    batch.rolled_back_at = datetime.now(timezone.utc).replace(tzinfo=None)
    batch.rolled_back_by_id = current_user.id

    log_audit_event(
        db=db,
        gp_id=tenant.gp_id,
        action="ROLLBACK_IMPORT_BATCH",
        entity_type="DataImportBatch",
        entity_id=str(batch.id),
        old_values={"inserted": batch.inserted_count, "updated": batch.updated_count},
        new_values={"status": "rolled_back", "deleted_records": deleted_count, "restored_records": restored_count},
        performed_by=current_user,
    )
    db.commit()
    db.refresh(batch)

    try:
        refresh_gp_summary_and_ancestors(db, tenant.gp_id)
    except Exception:
        pass

    data = _serialize_batch(batch, include_staged=False)
    data["rollback_summary"] = {"deleted_records": deleted_count, "restored_records": restored_count}
    return data


def list_import_batches(db: Session, gp_id: int, limit: int = 30) -> List[Dict[str, Any]]:
    rows = (
        db.query(DataImportBatch)
        .filter(DataImportBatch.gp_id == gp_id)
        .order_by(DataImportBatch.id.desc())
        .limit(limit)
        .all()
    )
    return [_serialize_batch(b, include_staged=False) for b in rows]


def _serialize_batch(batch: DataImportBatch, include_staged: bool = False) -> Dict[str, Any]:
    out = {
        "batch_id": batch.id,
        "gp_id": batch.gp_id,
        "entity_type": batch.entity_type,
        "filename": batch.filename,
        "file_format": batch.file_format,
        "file_size_bytes": batch.file_size_bytes,
        "conflict_mode": batch.conflict_mode,
        "status": batch.status,
        "total_rows": batch.total_rows,
        "valid_rows": batch.valid_rows,
        "error_rows": batch.error_rows,
        "inserted_count": batch.inserted_count,
        "updated_count": batch.updated_count,
        "skipped_count": batch.skipped_count,
        "errors": batch.errors_json or [],
        "preview_rows": batch.preview_rows_json or [],
        "quality_report": batch.quality_report_json or {},
        "can_commit": batch.status == "preview" and batch.error_rows == 0,
        "can_rollback": batch.status == "committed",
        "created_at": batch.created_at.isoformat() if batch.created_at else None,
        "committed_at": batch.committed_at.isoformat() if batch.committed_at else None,
        "rolled_back_at": batch.rolled_back_at.isoformat() if batch.rolled_back_at else None,
    }
    if include_staged:
        out["staged_payload"] = batch.staged_payload_json or []
    return out
