"""
JalSetu Phase M0 Backup Script
Exports ALL data stores to a timestamped folder OUTSIDE the repository:
  1. SQL Database:
     - Native dump via pg_dump / mysqldump / sqlite3.Connection.backup when available
     - Portable cross-engine JSON snapshot (all 35 ORM tables via ORDERED_MODELS) + SHA-256 checksums
  2. Seed JSON & configuration files (backend/app/data/*.json, backend/seed_data.py)
  3. Uploaded evidence files (backend/static/evidence/)

Security:
  - Reads connection strings only from environment variables (DATABASE_URL, USE_SQLITE).
  - Never prints secrets or credentials.
  - Default output directory is outside the git working tree: ~/jalsetu_backups/<timestamp>.
"""

import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from datetime import date, datetime, time, timezone
from pathlib import Path
from typing import Any, Dict, List
from urllib.parse import urlparse

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import create_engine, inspect  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.services.backup_service import ORDERED_MODELS  # noqa: E402


def redact_url(url: str) -> str:
    """Masks passwords inside DB connection URLs before writing logs or manifests."""
    return re.sub(r"://([^:@]+):([^@]+)@", r"://\1:***@", url)


def resolve_db_url() -> str:
    """Determines active database URL from env vars without mutating settings."""
    env_url = os.getenv("DATABASE_URL", "").strip()
    use_sqlite_env = os.getenv("USE_SQLITE")
    if use_sqlite_env is not None:
        use_sqlite = use_sqlite_env.lower() in ("true", "1", "t")
    elif env_url:
        use_sqlite = False
    else:
        use_sqlite = settings.USE_SQLITE

    if use_sqlite:
        # Resolve sqlite:///./jalsetu.db relative to REPO_ROOT if it exists there, else BACKEND_DIR
        sqlite_path = REPO_ROOT / "jalsetu.db"
        if not sqlite_path.exists() and (BACKEND_DIR / "jalsetu.db").exists():
            sqlite_path = BACKEND_DIR / "jalsetu.db"
        return os.getenv("SQLITE_URL_OVERRIDE") or f"sqlite:///{sqlite_path.as_posix()}"

    url = env_url or settings.DATABASE_URL
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    return url


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def serialize_val(val: Any) -> Any:
    if isinstance(val, (datetime, date, time)):
        return val.isoformat()
    if hasattr(val, "value"):
        return val.value
    return val


def export_portable_json(db_url: str, out_json: Path) -> Dict[str, int]:
    """Exports every table in ORDERED_MODELS into portable JSON and returns row counts."""
    connect_args = {"check_same_thread": False} if db_url.startswith("sqlite") else {}
    engine = create_engine(db_url, connect_args=connect_args, pool_pre_ping=True)
    Session = sessionmaker(bind=engine)
    session = Session()

    table_data: Dict[str, List[Dict[str, Any]]] = {}
    row_counts: Dict[str, int] = {}

    try:
        for model in ORDERED_MODELS:
            tname = model.__tablename__
            cols = [c.key for c in inspect(model).mapper.column_attrs]
            rows = session.query(model).all()
            serialized = [
                {c: serialize_val(getattr(r, c)) for c in cols}
                for r in rows
            ]
            table_data[tname] = serialized
            row_counts[tname] = len(serialized)
    finally:
        session.close()
        engine.dispose()

    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(
            {
                "exported_at_utc": datetime.now(timezone.utc).isoformat(),
                "table_order": [m.__tablename__ for m in ORDERED_MODELS],
                "row_counts": row_counts,
                "tables": table_data,
            },
            f,
            indent=2,
            ensure_ascii=False,
        )
    return row_counts


def run_native_dump(db_url: str, backup_dir: Path) -> str:
    """Runs pg_dump / mysqldump / sqlite3 hot backup if matching binary/file exists."""
    if db_url.startswith("sqlite:///"):
        raw_path = db_url.replace("sqlite:///", "", 1)
        src = Path(raw_path)
        if not src.exists():
            raise FileNotFoundError(f"SQLite source database not found at {src}")
        dst = backup_dir / "db_native_sqlite.db"
        src_conn = sqlite3.connect(str(src))
        dst_conn = sqlite3.connect(str(dst))
        try:
            src_conn.backup(dst_conn)
        finally:
            dst_conn.close()
            src_conn.close()
        return dst.name

    if db_url.startswith("postgresql"):
        pg_dump = shutil.which("pg_dump")
        if pg_dump:
            dst = backup_dir / "db_native_postgres.sql"
            clean_url = db_url.replace("postgresql+psycopg2://", "postgresql://", 1)
            subprocess.run(
                [pg_dump, "--no-owner", "--no-privileges", "-f", str(dst), clean_url],
                check=True,
            )
            return dst.name
        return "skipped:pg_dump_not_installed (portable database.json exported)"

    if db_url.startswith("mysql"):
        mysqldump = shutil.which("mysqldump")
        if mysqldump:
            parsed = urlparse(db_url.replace("mysql+pymysql://", "mysql://", 1))
            dst = backup_dir / "db_native_mysql.sql"
            env = os.environ.copy()
            if parsed.password:
                env["MYSQL_PWD"] = parsed.password
            cmd = [
                mysqldump,
                "-h", parsed.hostname or "localhost",
                "-P", str(parsed.port or 3306),
                "-u", parsed.username or "root",
                "--single-transaction",
                parsed.path.lstrip("/"),
            ]
            with open(dst, "wb") as out_f:
                subprocess.run(cmd, env=env, stdout=out_f, check=True)
            return dst.name
        return "skipped:mysqldump_not_installed (portable database.json exported)"

    return "skipped:unsupported_scheme"


def copy_seed_and_evidence(backup_dir: Path) -> Dict[str, Any]:
    """Copies seed JSON configs and uploaded static/evidence folder."""
    seed_out = backup_dir / "seed_and_config"
    seed_out.mkdir(parents=True, exist_ok=True)
    data_dir = BACKEND_DIR / "app" / "data"
    copied_seed: List[str] = []
    if data_dir.exists():
        for p in data_dir.glob("*.json"):
            shutil.copy2(p, seed_out / p.name)
            copied_seed.append(p.name)
    seed_py = BACKEND_DIR / "seed_data.py"
    if seed_py.exists():
        shutil.copy2(seed_py, seed_out / "seed_data.py")
        copied_seed.append("seed_data.py")

    ev_src = BACKEND_DIR / "static" / "evidence"
    ev_out = backup_dir / "evidence_files"
    ev_out.mkdir(parents=True, exist_ok=True)
    copied_evidence: List[str] = []
    if ev_src.exists():
        for item in ev_src.rglob("*"):
            if item.is_file() and item.name != ".gitkeep":
                rel = item.relative_to(ev_src)
                target = ev_out / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(item, target)
                copied_evidence.append(rel.as_posix())

    return {"seed_files": copied_seed, "evidence_files": copied_evidence}


def main() -> int:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    base_out = Path(
        os.getenv("JALSETU_BACKUP_OUT_DIR") or (Path.home() / "jalsetu_backups")
    ).resolve()

    # Safety check: refuse if target sits inside tracked repo directory
    if REPO_ROOT in base_out.parents or base_out == REPO_ROOT:
        print(
            f"[ERROR] Backup output directory ({base_out}) must be OUTSIDE the repository ({REPO_ROOT}).",
            file=sys.stderr,
        )
        return 1

    backup_dir = base_out / f"jalsetu_m0_{timestamp}"
    backup_dir.mkdir(parents=True, exist_ok=True)

    db_url = resolve_db_url()
    redacted_db = redact_url(db_url)
    print(f"[BACKUP] Source DB: {redacted_db}")
    print(f"[BACKUP] Target Dir: {backup_dir}")

    native_result = run_native_dump(db_url, backup_dir)
    json_path = backup_dir / "database.json"
    row_counts = export_portable_json(db_url, json_path)
    files_info = copy_seed_and_evidence(backup_dir)

    manifest = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_db_redacted": redacted_db,
        "native_dump": native_result,
        "database_json_sha256": sha256_file(json_path),
        "total_tables": len(row_counts),
        "total_rows": sum(row_counts.values()),
        "row_counts": row_counts,
        **files_info,
    }
    manifest_path = backup_dir / "manifest.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    print(f"[BACKUP] Exported {manifest['total_tables']} tables ({manifest['total_rows']} total rows).")
    print(f"[BACKUP] Native dump: {native_result}")
    print(f"[BACKUP] Manifest saved: {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
