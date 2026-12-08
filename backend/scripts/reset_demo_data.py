"""
Demo Data Reset Script for JalSetu (Phase M5).

Usage:
  venv/Scripts/python.exe backend/scripts/reset_demo_data.py
  venv/Scripts/python.exe backend/scripts/reset_demo_data.py --mode demo-5gp --clean-files

DISCLAIMER:
All additional Gram Panchayats seeded beyond Karasangal Pilot contain synthetic
SAMPLE DATA strictly for testing and jury demonstration purposes. They must NOT
be represented as official live government panchayat data.
"""

import argparse
import os
import shutil
import sys

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.core.database import SessionLocal  # noqa: E402
from app.core.file_security import get_storage_root  # noqa: E402
from app.core.rate_limiter import rate_limiter  # noqa: E402
from app.core.tenant_cache import tenant_cache  # noqa: E402
from app.models.models import (  # noqa: E402
    Block,
    District,
    GPScoreSnapshot,
    GPTheme4Summary,
    GramPanchayat,
    HierarchyRollupSummary,
    IndicatorDataPoint,
    PublicBuilding,
    RainfallConfig,
    State,
    StoredFile,
    User,
    UserGPAccess,
    WaterBody,
    WaterSource,
    WaterTariffConfig,
    Household,
)
from app.services.rollup_service import refresh_all_rollup_summaries  # noqa: E402
from seed_data import seed  # noqa: E402


KUNDRATHUR_FIVE_LGDS = {"224150", "224151", "224152", "224154", "224162"}


def clean_runtime_storage() -> int:
    """Removes dynamically written runtime files in per-GP storage directories."""
    root = get_storage_root()
    removed = 0
    if os.path.exists(root):
        for entry in os.listdir(root):
            path = os.path.join(root, entry)
            if os.path.isdir(path) and entry.startswith("gp_"):
                shutil.rmtree(path, ignore_errors=True)
                removed += 1
    return removed


def reset_demo_data(mode: str = "full", clean_files: bool = False) -> dict:
    """
    Resets the database cleanly and rebuilds roll-up summaries.
    - mode="full": Resets to full multi-block baseline (Karasangal + Kundrathur 5-GP cluster + boundary GPs).
    - mode="demo-5gp": Keeps strictly 1 State (Tamil Nadu), 1 District (Kancheepuram),
      1 Block (Kundrathur), and 5 GPs (Karasangal Pilot + 4 clearly labelled sample GPs).
    """
    removed_dirs = clean_runtime_storage() if clean_files else 0
    rate_limiter.requests.clear()
    rate_limiter.tenant_requests.clear()
    rate_limiter.user_ai_requests.clear()
    tenant_cache.clear()

    seed()

    db = SessionLocal()
    try:
        if mode == "demo-5gp":
            extra_gps = db.query(GramPanchayat).filter(~GramPanchayat.lgd_code.in_(KUNDRATHUR_FIVE_LGDS)).all()
            extra_gp_ids = [g.id for g in extra_gps]
            if extra_gp_ids:
                db.query(UserGPAccess).filter(UserGPAccess.gp_id.in_(extra_gp_ids)).delete(synchronize_session=False)
                db.query(User).filter(User.gp_id.in_(extra_gp_ids), User.scope_level == "gp").delete(synchronize_session=False)
                for model_cls in (
                    GPScoreSnapshot,
                    GPTheme4Summary,
                    IndicatorDataPoint,
                    PublicBuilding,
                    RainfallConfig,
                    WaterTariffConfig,
                    StoredFile,
                    Household,
                    WaterBody,
                    WaterSource,
                ):
                    db.query(model_cls).filter(model_cls.gp_id.in_(extra_gp_ids)).delete(synchronize_session=False)
                db.query(GramPanchayat).filter(GramPanchayat.id.in_(extra_gp_ids)).delete(synchronize_session=False)
            db.query(HierarchyRollupSummary).delete(synchronize_session=False)
            # Prune non-Kundrathur blocks and non-Kancheepuram districts for strict 1-State/1-Dist/1-Block demo view
            db.query(Block).filter(Block.lgd_code != "6189").delete(synchronize_session=False)
            db.query(District).filter(District.lgd_code != "572").delete(synchronize_session=False)
            db.commit()

        refresh_summary = refresh_all_rollup_summaries(db)
        states = db.query(State).count()
        districts = db.query(District).count()
        blocks = db.query(Block).count()
        gps = db.query(GramPanchayat).order_by(GramPanchayat.id.asc()).all()
        return {
            "mode": mode,
            "states": states,
            "districts": districts,
            "blocks": blocks,
            "gram_panchayats": len(gps),
            "gp_names": [f"{g.name} ({g.lgd_code})" for g in gps],
            "cleaned_storage_dirs": removed_dirs,
            "rollup_refresh": refresh_summary,
            "disclaimer": "All sample GPs outside Karasangal Pilot contain synthetic SAMPLE DATA for demo/testing only.",
        }
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Reset JalSetu demo database to clean baseline.")
    parser.add_argument("--mode", choices=["full", "demo-5gp"], default="full")
    parser.add_argument("--clean-files", action="store_true", help="Clean runtime per-GP storage blobs.")
    args = parser.parse_args()
    summary = reset_demo_data(mode=args.mode, clean_files=args.clean_files)
    print(f"[RESET COMPLETE] Mode={summary['mode']} | States={summary['states']} | Districts={summary['districts']} | Blocks={summary['blocks']} | GPs={summary['gram_panchayats']}")
    for line in summary["gp_names"]:
        print(f"  - {line}")
    print(f"[DISCLAIMER] {summary['disclaimer']}")
