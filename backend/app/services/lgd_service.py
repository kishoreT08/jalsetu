"""
Official LGD Directory Service (Seed from CSV & Re-Import, Phase M3).
"""

import csv
import io
import os
from typing import Any, Dict, List, Optional
from fastapi import HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.models import GramPanchayat, LgdDirectoryEntry

DEFAULT_LGD_CSV_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "data", "lgd_directory.csv")
)

REQUIRED_LGD_COLUMNS = {
    "state_lgd_code",
    "state_name",
    "district_lgd_code",
    "district_name",
    "block_lgd_code",
    "block_name",
    "gp_lgd_code",
    "gp_name",
    "suggested_gp_code",
}


def _decode_csv_text(raw_bytes: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8", "utf-16"):
        try:
            return raw_bytes.decode(enc)
        except UnicodeDecodeError:
            continue
    raise HTTPException(status_code=400, detail="Unsupported CSV encoding. Upload UTF-8 encoded CSV.")


def import_lgd_directory_from_bytes(db: Session, raw_bytes: bytes) -> Dict[str, Any]:
    text = _decode_csv_text(raw_bytes)
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise HTTPException(status_code=400, detail="LGD directory CSV is empty or missing headers.")
    headers = {h.strip() for h in reader.fieldnames if h}
    missing = REQUIRED_LGD_COLUMNS - headers
    if missing:
        raise HTTPException(
            status_code=400,
            detail=f"Missing required LGD columns: {', '.join(sorted(missing))}",
        )

    inserted = 0
    updated = 0
    errors: List[Dict[str, Any]] = []
    existing_by_lgd = {e.gp_lgd_code: e for e in db.query(LgdDirectoryEntry).all()}

    for line_no, row in enumerate(reader, start=2):
        gp_lgd = (row.get("gp_lgd_code") or "").strip()
        gp_name = (row.get("gp_name") or "").strip()
        suggested = (row.get("suggested_gp_code") or "").strip().upper()
        if not gp_lgd or not gp_name or not suggested:
            errors.append({"line": line_no, "error": "gp_lgd_code, gp_name, and suggested_gp_code are required."})
            continue

        entry = existing_by_lgd.get(gp_lgd)
        if entry is None:
            entry = LgdDirectoryEntry(
                state_lgd_code=(row.get("state_lgd_code") or "").strip(),
                state_name=(row.get("state_name") or "").strip(),
                district_lgd_code=(row.get("district_lgd_code") or "").strip(),
                district_name=(row.get("district_name") or "").strip(),
                block_lgd_code=(row.get("block_lgd_code") or "").strip(),
                block_name=(row.get("block_name") or "").strip(),
                gp_lgd_code=gp_lgd,
                gp_name=gp_name,
                suggested_gp_code=suggested[:12],
                is_active=True,
            )
            db.add(entry)
            existing_by_lgd[gp_lgd] = entry
            inserted += 1
        else:
            entry.state_lgd_code = (row.get("state_lgd_code") or entry.state_lgd_code).strip()
            entry.state_name = (row.get("state_name") or entry.state_name).strip()
            entry.district_lgd_code = (row.get("district_lgd_code") or entry.district_lgd_code).strip()
            entry.district_name = (row.get("district_name") or entry.district_name).strip()
            entry.block_lgd_code = (row.get("block_lgd_code") or entry.block_lgd_code).strip()
            entry.block_name = (row.get("block_name") or entry.block_name).strip()
            entry.gp_name = gp_name
            entry.suggested_gp_code = suggested[:12]
            entry.is_active = True
            updated += 1

    db.commit()
    return {
        "inserted": inserted,
        "updated": updated,
        "errors": errors,
        "total_directory_entries": db.query(LgdDirectoryEntry).filter(LgdDirectoryEntry.is_active == True).count(),
    }


def seed_lgd_directory_from_csv(db: Session, csv_path: str = DEFAULT_LGD_CSV_PATH) -> Dict[str, Any]:
    if not os.path.exists(csv_path):
        return {"inserted": 0, "updated": 0, "errors": ["LGD CSV file not found."]}
    with open(csv_path, "rb") as f:
        return import_lgd_directory_from_bytes(db, f.read())


def search_lgd_directory(
    db: Session,
    q: Optional[str] = None,
    state_name: Optional[str] = None,
    district_name: Optional[str] = None,
    only_unregistered: bool = False,
) -> List[Dict[str, Any]]:
    if db.query(LgdDirectoryEntry.id).first() is None:
        seed_lgd_directory_from_csv(db)

    query = db.query(LgdDirectoryEntry).filter(LgdDirectoryEntry.is_active == True)
    if state_name and state_name.strip():
        query = query.filter(LgdDirectoryEntry.state_name.ilike(f"%{state_name.strip()}%"))
    if district_name and district_name.strip():
        query = query.filter(LgdDirectoryEntry.district_name.ilike(f"%{district_name.strip()}%"))
    if q and q.strip():
        pat = f"%{q.strip()}%"
        query = query.filter(
            or_(
                LgdDirectoryEntry.gp_name.ilike(pat),
                LgdDirectoryEntry.gp_lgd_code.ilike(pat),
                LgdDirectoryEntry.block_name.ilike(pat),
                LgdDirectoryEntry.district_name.ilike(pat),
            )
        )

    entries = query.order_by(
        LgdDirectoryEntry.district_name.asc(),
        LgdDirectoryEntry.block_name.asc(),
        LgdDirectoryEntry.gp_name.asc(),
    ).all()

    registered_map = {
        g.lgd_code: {"gp_id": g.id, "status": g.status, "gp_code": g.gp_code}
        for g in db.query(GramPanchayat).all()
    }

    out = []
    for e in entries:
        reg = registered_map.get(e.gp_lgd_code)
        if only_unregistered and reg is not None:
            continue
        out.append({
            "id": e.id,
            "state_lgd_code": e.state_lgd_code,
            "state_name": e.state_name,
            "district_lgd_code": e.district_lgd_code,
            "district_name": e.district_name,
            "block_lgd_code": e.block_lgd_code,
            "block_name": e.block_name,
            "gp_lgd_code": e.gp_lgd_code,
            "gp_name": e.gp_name,
            "suggested_gp_code": e.suggested_gp_code,
            "already_registered": reg is not None,
            "registration_status": reg["status"] if reg else None,
        })
    return out
