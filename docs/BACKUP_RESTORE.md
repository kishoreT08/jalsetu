# JalSetu Backup & Restore Guide (Phase M0)

## What Is Backed Up
Running `scripts/backup.py` exports a timestamped snapshot **outside the repository** (`%USERPROFILE%\jalsetu_backups\jalsetu_m0_<UTC_TIMESTAMP>` by default, or `$JALSETU_BACKUP_OUT_DIR`):
1. **Relational Database (`35` tables)**:
   - Native hot dump when supported:
     - **SQLite**: `sqlite3` online backup API -> `db_native_sqlite.db`
     - **PostgreSQL / Supabase / Render Postgres**: `pg_dump --no-owner --no-privileges` (when `pg_dump` is in `PATH` and `DATABASE_URL` is set) -> `db_native_postgres.sql`
     - **MySQL 8.0**: `mysqldump --single-transaction` (when `mysqldump` is in `PATH` and `DATABASE_URL` is set) -> `db_native_mysql.sql`
   - **Portable JSON snapshot** (`database.json`): All 35 SQLAlchemy ORM tables serialized in foreign-key parent-first order (`ORDERED_MODELS`), verifiable via `manifest.json` (`database_json_sha256` and exact per-table row counts).
2. **Seed & Config Files (`seed_and_config/`)**: `indicator_playbooks.json`, `rwh_config.json`, `seed_data.py`.
3. **Uploaded Evidence (`evidence_files/`)**: Full copy of `backend/static/evidence/` (excluding `.gitkeep`).

---

## How to Run a Backup (Never Prints Secrets)
```powershell
# Local SQLite (default):
.\venv\Scripts\python.exe scripts/backup.py

# Staging or Production PostgreSQL / MySQL (set env vars ONLY in shell, never in git):
$env:USE_SQLITE="false"
$env:DATABASE_URL="postgresql://user:pass@host:5432/dbname"
.\venv\Scripts\python.exe scripts/backup.py
```

---

## How to Test / Restore into an Empty Database
Never test a restore against the live production database. Always target a separate empty database first:
```powershell
# Option 1: Verify into an isolated temporary SQLite test DB (safe dry run):
.\venv\Scripts\python.exe scripts/restore_test.py --backup-dir "C:\Users\kishore\jalsetu_backups\jalsetu_m0_20261203_094931"

# Option 2: Hydrate a dedicated Staging PostgreSQL / MySQL / SQLite database:
.\venv\Scripts\python.exe scripts/restore_test.py --backup-dir "C:\Users\kishore\jalsetu_backups\jalsetu_m0_20261203_094931" --target-url "$env:STAGING_DATABASE_URL"
```

### Verified Local Restore Test Result (`2026-12-03`)
- **Backup Location**: `C:\Users\kishore\jalsetu_backups\jalsetu_m0_20261203_094931`
- **Target Tested**: Empty temp SQLite DB (`empty_restore_test.db`)
- **Total Tables**: `35 / 35`
- **Total Rows Verified**: **`189` original == `189` restored (`ALL MATCH`)**
  - Key table counts: `gram_panchayats=1`, `users=4`, `water_sources=5`, `water_bodies=4`, `feeder_channels=3`, `households=10`, `indicators=10`, `indicator_data_points=10`, `indicator_status_log=10`, `tasks=3`, `evidence=2`, `bills=2`, `payments=2`, `meetings=2`, `meeting_decisions=20`, `complaints=2`, `ftk_tests=3`, `supply_checks=2`, `water_tariff_config=1`, `household_water_bills=27`, `household_water_payments=23`, `blockage_reports=3`, `water_quality_alerts=2`, `water_testing_reminders=2`, `daily_supply_verifications=9`, `water_level_logs=3`, `rainfall_configs=1`, `ai_pending_actions=4`, `public_buildings=8`, `water_budget_approvals=1`, `audit_log=10`.
