# JalSetu Data Map (Phase M0 Safety Checkpoint)

This document maps every persistent, ephemeral, seed, file, and browser data location in JalSetu, along with environment variable names (never values).

---

## 1. Primary Relational Database (`35` SQLAlchemy ORM Tables)
Defined in `backend/app/models/models.py` and configured in `backend/app/core/config.py` + `backend/app/core/database.py`:

| Environment | Database Engine | Location / Host Source | Current Production Status |
| :--- | :--- | :--- | :--- |
| **Local Dev** | SQLite | `sqlite:///./jalsetu.db` (or `backend/jalsetu.db` when run from `backend/`) | Active local working copy |
| **Render (`render.yaml`)** | SQLite (`USE_SQLITE="true"`) or external Postgres/MySQL (`DATABASE_URL`) | Configured in `render.yaml` (`rootDir: backend`, `USE_SQLITE: "true"`). `config.py` normalizes `postgres://` -> `postgresql://` | Production backend on Render (`jalsetu-backend`); confirm in Render Dashboard whether `DATABASE_URL` overrides SQLite |
| **Vercel Serverless** *(legacy/unused SPA config)* | SQLite `/tmp/jalsetu.db` when `VERCEL` env set | `frontend/vercel.json` serves React SPA only; backend runs on Render | Not used for DB in current Vercel+Render split |
| **Docker Compose (`docker-compose.yml` / `.prod.yml`)** | MySQL 8.0 (`mysql+pymysql://...`) | Docker named volume `mysql_data` / `prod_mysql_data` on `db:3306` | Reference self-hosted setup |

### All 35 Database Tables
1. **Core GP & RBAC**: `gram_panchayats`, `users`
2. **Water Infrastructure**: `water_sources`, `water_bodies`, `feeder_channels`, `blockage_reports`, `water_level_logs`, `rainfall_configs`, `public_buildings`
3. **Households & Supply**: `households`, `supply_checks`, `daily_supply_verifications`
4. **PAI Theme 4 Scoring**: `indicators`, `indicator_data_points`, `indicator_status_log`
5. **Works, Evidence & Tasks**: `tasks`, `task_notifications`, `evidence`, `bills`, `payments`
6. **Water Quality (FTK)**: `ftk_tests`, `water_quality_alerts`, `water_testing_reminders`
7. **Billing & Revenue**: `water_tariff_config`, `household_water_bills`, `household_water_payments`, `billing_reminder_logs`
8. **Governance, Citizens & Audit**: `meetings`, `meeting_decisions`, `complaints`, `audit_log`
9. **AI Assistant & Planning (Phases 9A–9C)**: `assistant_notes`, `ai_pending_actions`, `water_budget_approvals`, `ai_feedback`

---

## 2. File Storage (Evidence, Backups, Reports)

| Data Type | Storage Path / Mechanism | Persistence Notes |
| :--- | :--- | :--- |
| **Geotagged Evidence Files** | `backend/static/evidence/` (tracked via `.gitkeep`, contents gitignored; mounted to `/app/static/evidence` in `docker-compose.prod.yml`). `backend/app/api/evidence.py` records `file_url` metadata in `evidence` table | **Production risk on free Render**: Local container disk is ephemeral across deploys/restarts unless backed by object storage or persistent disk |
| **Backup Archives (API)** | `backend/backups/` locally (`/tmp/jalsetu_backups` on Vercel; `/app/backups` in Docker prod), gitignored | Managed via `backend/app/services/backup_service.py` (`.zip` + `.meta.json` SHA-256) |
| **External Safety Backups** | Outside repo by default (`%USERPROFILE%\jalsetu_backups\<timestamp>` / `$HOME/jalsetu_backups/<timestamp>`, configurable via `JALSETU_BACKUP_OUT_DIR`) | Created by `scripts/backup.py` during M0 before any schema changes |
| **Statutory Reports (PDF / Excel / CSV)** | Generated in-memory (`io.BytesIO` / `StreamingResponse` using ReportLab & OpenPyXL) in `reports.py`, `insights.py`, and `billing.py` | No permanent server files written |

---

## 3. Seed & Static Configuration Data (Versioned in Git)
- `backend/seed_data.py`: Programmatic seed generator for pilot GP (`Karasangal Gram Panchayat`, LGD `224150`), 4 demo roles, 10 official PAI Theme 4 indicators (EN/TA/HI), water assets, sample masked households (`KAR-W01-H001`, etc.), FTK logs, billing, tasks, meetings, rainfall baseline, and public buildings.
- `backend/app/data/indicator_playbooks.json`: Structured playbooks, causes, recommended actions, and gap thresholds (`priority_a_max_pct`, `priority_b_max_pct`).
- `backend/app/data/rwh_config.json`: Roof runoff coefficients, RWH structure sizing rules, and approximate INR cost bands.
- `frontend/src/i18n/index.js`: UI translation bundles (`en`, `ta`, `hi`).

---

## 4. Browser Client Storage (`localStorage` & `sessionStorage`)

| Storage | Key | Component(s) | Purpose |
| :--- | :--- | :--- | :--- |
| `localStorage` | `jalsetu_token` | `AuthContext.jsx`, `AssistantPanel.jsx`, `ClearBlockageModal.jsx` | Persists signed JWT bearer token |
| `localStorage` | `token` | `AIInsightsView.jsx`, `WaterBudgetView.jsx`, `ReportsDownloadModal.jsx` | Secondary token lookup for export/insights requests |
| `localStorage` | `jalsetu_theme` | `ThemeContext.jsx` | User Light/Dark mode preference |
| `localStorage` | `jalsetu_offline_blockages` | `ReportBlockageModal.jsx`, `WaterMap.jsx` | Offline queue for pending blockage reports when offline |
| `sessionStorage` | `jalsetu_ai_session_v1` | `AssistantPanel.jsx` | Ephemeral session-only AI chat history (cleared on Clear button or browser close; zero PII stored) |

---

## 5. Environment Variables Used (Names Only)

### Backend (`render.yaml`, `backend/app/core/config.py`, `.env.example`)
- **Database & Runtime**: `ENVIRONMENT`, `PYTHON_VERSION`, `USE_SQLITE`, `DATABASE_URL`, `DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `MYSQL_ROOT_PASSWORD`, `MYSQL_DATABASE`, `MYSQL_USER`, `MYSQL_PASSWORD`
- **Security & Network**: `SECRET_KEY`, `ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES`, `BACKEND_CORS_ORIGINS`, `ALLOWED_HOSTS`, `RATE_LIMIT_PER_MINUTE`, `RATE_LIMIT_BURST`, `AUTH_RATE_LIMIT_PER_MINUTE`
- **Server-Side AI (never prefixed with `VITE_`)**: `AI_PROVIDER`, `AI_API_KEY`, `AI_MODEL`, `AI_REQUEST_TIMEOUT_SECONDS`, `AI_MAX_TOKENS`, `AI_MAX_INPUT_CHARS`, `AI_RATE_LIMIT_PER_MINUTE`, `GEMINI_API_KEY`, `BHASHINI_USER_ID`, `BHASHINI_API_KEY`, `BHASHINI_PIPELINE_ID`, `USE_OFFLINE_CLASSIFIER_FALLBACK`
- **Notifications & Backups**: `SMS_GATEWAY_PROVIDER`, `SMS_API_KEY`, `SMS_SENDER_ID`, `WHATSAPP_BOT_NUMBER`, `BACKUP_SCHEDULE_CRON`, `BACKUP_RETENTION_DAYS`, `BACKUP_DIR`
- **Pilot Metadata Defaults**: `PILOT_GP_NAME`, `PILOT_LGD_CODE`, `PILOT_BLOCK`, `PILOT_DISTRICT`, `PILOT_STATE`, `PILOT_LATITUDE`, `PILOT_LONGITUDE`, `PILOT_PINCODE`

### Frontend (Vercel SPA — `frontend/src/config.js`)
- `VITE_API_URL`: Points the React SPA to the backend API base URL (`https://<render-app>.onrender.com/api/v1` in production; staging Render URL in Vercel Preview).

> **Note:** No Firebase, Supabase Storage bucket, or S3 client SDK is used in the codebase (`backend/requirements.txt` and `frontend/package.json`). External hosted Postgres/MySQL (including Supabase Postgres or Render Postgres) connects solely via `DATABASE_URL` when `USE_SQLITE=false`.
