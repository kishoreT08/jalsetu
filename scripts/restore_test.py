"""
JalSetu Phase M0 Restore Verification Script
Restores a Phase M0 backup bundle into a SEPARATE empty test database
(never overwriting production/staging) and asserts exact table-by-table row counts.

Usage:
  python scripts/restore_test.py --backup-dir <path-to-backup-folder> [--target-url sqlite:///...]
"""

import argparse
import json
import os
import sys
import tempfile
from datetime import date, datetime, time
from pathlib import Path
from typing import Any, Dict

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import create_engine, Date, DateTime, Time  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

import app.models.models as models_mod  # noqa: E402
from app.core.database import Base  # noqa: E402
from app.services.backup_service import ORDERED_MODELS  # noqa: E402


def coerce_column_value(col_type: Any, val: Any) -> Any:
    if val is None:
        return None
    if isinstance(col_type, DateTime) and isinstance(val, str):
        return datetime.fromisoformat(val)
    if isinstance(col_type, Date) and isinstance(val, str):
        return date.fromisoformat(val)
    if isinstance(col_type, Time) and isinstance(val, str):
        return time.fromisoformat(val)
    return val


def restore_and_verify(backup_dir: Path, target_url: str) -> int:
    json_path = backup_dir / "database.json"
    manifest_path = backup_dir / "manifest.json"
    if not json_path.exists() or not manifest_path.exists():
        print(f"[ERROR] Missing database.json or manifest.json in {backup_dir}", file=sys.stderr)
        return 1

    with open(json_path, "r", encoding="utf-8") as f:
        dump = json.load(f)
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    expected_counts: Dict[str, int] = manifest["row_counts"]
    tables_payload: Dict[str, Any] = dump["tables"]

    connect_args = {"check_same_thread": False} if target_url.startswith("sqlite") else {}
    engine = create_engine(target_url, connect_args=connect_args, pool_pre_ping=True)
    # Force all 35 models registered cleanly before create_all on empty test DB
    _ = models_mod.AIFeedback
    Base.metadata.create_all(bind=engine)

    Session = sessionmaker(bind=engine)
    db = Session()
    actual_counts: Dict[str, int] = {}

    try:
        # Insert parent tables first in ORDERED_MODELS dependency order
        for model in ORDERED_MODELS:
            tname = model.__tablename__
            rows = tables_payload.get(tname, [])
            if rows:
                col_types = {col.name: col.type for col in model.__table__.columns}
                objs = []
                for row in rows:
                    clean = {
                        k: coerce_column_value(col_types[k], v)
                        for k, v in row.items()
                        if k in col_types
                    }
                    objs.append(model(**clean))
                db.bulk_save_objects(objs)
                db.flush()
        db.commit()

        # Verify restored row counts in separate query pass
        mismatches = []
        print(f"{'Table':<30} | {'Original':>8} | {'Restored':>8} | Status")
        print("-" * 62)
        for model in ORDERED_MODELS:
            tname = model.__tablename__
            orig = expected_counts.get(tname, 0)
            restored = db.query(model).count()
            actual_counts[tname] = restored
            ok = orig == restored
            if not ok:
                mismatches.append((tname, orig, restored))
            print(f"{tname:<30} | {orig:>8} | {restored:>8} | {'MATCH' if ok else 'MISMATCH'}")

        print("-" * 62)
        print(
            f"{'TOTAL':<30} | {sum(expected_counts.values()):>8} | "
            f"{sum(actual_counts.values()):>8} | {'ALL MATCH' if not mismatches else 'FAILED'}"
        )
        return 1 if mismatches else 0
    finally:
        db.close()
        engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description="Restore JalSetu backup into an empty test DB and verify row counts.")
    parser.add_argument("--backup-dir", required=True, help="Path to timestamped backup folder created by scripts/backup.py")
    parser.add_argument("--target-url", default="", help="Optional SQLAlchemy DB URL for separate test DB (defaults to temp SQLite file)")
    args = parser.parse_args()

    backup_dir = Path(args.backup_dir).resolve()
    if args.target_url:
        return restore_and_verify(backup_dir, args.target_url)

    with tempfile.TemporaryDirectory(prefix="jalsetu_restore_test_") as tmp:
        test_db = Path(tmp) / "empty_restore_test.db"
        target_url = f"sqlite:///{test_db.as_posix()}"
        print(f"[RESTORE TEST] Target empty test DB: {test_db}")
        return restore_and_verify(backup_dir, target_url)


if __name__ == "__main__":
    raise SystemExit(main())
