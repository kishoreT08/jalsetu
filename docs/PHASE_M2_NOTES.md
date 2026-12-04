# Phase M2 Notes — Higher-Level Administrative Roles & Roll-Up Dashboards

**Branch:** `feature/multi-gp` (Local commit only — `main`, GitHub, Vercel, and Render remain untouched until explicit release command)

---

## 1. Administrative Hierarchy Roles & Scopes

Users now carry explicit `role`, `scope_level` (`gp`, `block`, `district`, `state`, `global`), and `scope_id`:

| Role | `scope_level` | Access Mode | Seeded Demo Account |
| --- | --- | --- | --- |
| `resident` | `gp` | Public portal + grievances (masked names) | `resident_karasangal` |
| `field_worker` | `gp` | Field data, FTK testing, task proofs | `worker_karasangal` |
| `panchayat_officer` / `gp_officer` | `gp` | Full GP indicator, billing, verification authority | `officer_karasangal` |
| `block_officer` | `block` | **Read-only** Block roll-up (no household PII) | `block_kundrathur` (Kundrathur Block) |
| `district_officer` | `district` | **Read-only** District & Block roll-up (no household PII) | `district_kancheepuram` (Kancheepuram) |
| `state_admin` | `state` | **Read-only** State, District & Block roll-up (no household PII) | `state_tamilnadu` (Tamil Nadu) |
| `super_admin` / `admin` | `global` | Global oversight + GP onboarding/weights | `superadmin_jalsetu` / `admin_karasangal` |

`resolve_user_scope()` and `resolve_user_allowed_gp_ids()` in `backend/app/core/tenant.py` compute all permitted GP IDs and hierarchy boundaries server-side from `User` and JWT claims — never from client parameters.

---

## 2. Privacy & Read-Only Enforcement for Higher Roles

- **API Privacy Guard:** `forbid_higher_role_household_pii()` in `backend/app/api/deps.py` rejects (`403 Forbidden`) requests from `block_officer`, `district_officer`, `state_admin`, and `super_admin` on:
  - `/api/v1/households/*`
  - `/api/v1/gp/{lgd_code}/households`
  - `/api/v1/billing/bills*`, `/defaulters`, `/payments/*/receipt`, `/export/csv`
  - `/api/v1/reports/bills-recovery/excel` & `/pdf`
  - `/api/v1/grievances`
- **Zero-PII Roll-Up Payloads:** `/api/v1/rollup/*` queries strictly precomputed indicator summary tables (`gp_theme4_summaries`, `hierarchy_rollup_summaries`, `gp_score_snapshots`) and returns zero `resident_name`, `head_name`, `phone`, `email`, or `house_id` fields.
- **Read-Only Oversight:** `require_roles(...)` blocks `block_officer`, `district_officer`, and `state_admin` from mutating child GP records (`403 Forbidden`).

---

## 3. Precomputed Summary Tables, Fair Comparison & Scale Performance

- **Database Tables (Migration `004_phase_m2_rollups_and_roles`):**
  - `gp_theme4_summaries`: Per-GP completeness %, composite score (`NULL` when empty), A/B/C tier counts, mandatory Priority A flags (`IND_02`, `IND_05`, `IND_07`), 10-indicator status JSON map, and `last_updated_at`.
  - `hierarchy_rollup_summaries`: Pre-aggregated Block, District, State, and Global totals, mean scores (reporting GPs only), completeness, Priority A/B/C sums, and ranked `weakest_indicators_json`.
  - `gp_score_snapshots`: Monthly GP score snapshots powering the **Trend Over Time** line chart.
- **Auto-Refresh + Scheduled Job:**
  - Data changes via `apply_indicator_update()`, `recalculate_gp_metrics()`, `create_gram_panchayat()`, and `update_gp_status()` automatically call `refresh_gp_summary_and_ancestors()`.
  - FastAPI lifespan runs `_periodic_rollup_scheduler()` every `ROLLUP_REFRESH_INTERVAL_SECONDS` (default `900s`), supplemented by `backend/scripts/refresh_rollups.py` and `POST /api/v1/rollup/refresh`.
- **Fair Comparison Rules:**
  - Empty GPs (`has_data = False`) show **`"No data"`** (never `0`), have **`rank = None` (`—`)**, and are **excluded** from parent averages (`avg_composite_score`).
  - Reporting GPs not updated within `STALE_GP_THRESHOLD_DAYS` (`30` days default, configurable via `?stale_days=`) are flagged `is_stale = True`.
  - Mandatory indicators (`MANDATORY_INDICATOR_CODES = ["IND_02", "IND_05", "IND_07"]`) in Priority A trigger prominent alert badges.
- **Scale Benchmark:** Verified on **500 synthetic GPs** across 10 Blocks & 2 Districts — full batch recomputation and paginated Block/District/State dashboard queries complete in well under 1–2 seconds.

---

## 4. Roll-Up API, Exports & Multilingual UI

- **API Endpoints (`backend/app/api/rollup.py`):**
  - `GET /api/v1/rollup/dashboard` (search, status filters, sorting, configurable `stale_days`, SQL pagination, drill-down `target_level`/`target_id` strictly validated inside caller scope)
  - `GET /api/v1/rollup/trends` (monthly historical Theme 4 progression)
  - `POST /api/v1/rollup/refresh`
  - `GET /api/v1/rollup/export/excel` (3-sheet workbook: Executive Summary, Weakest Indicators, GP Scorecard & 10-Indicator Heatmap)
  - `GET /api/v1/rollup/export/pdf` (Landscape A4 comparative scorecard report)
- **Frontend (`RollupDashboardView.jsx` & `i18n/index.js`):**
  - Block, District, State & Global dashboards with hierarchy drill-down cards & breadcrumbs, SVG Trend chart, Most Common Weak Indicators panel, 10-indicator color Heatmap (`IND_01`–`IND_10`), fair `"No data"` / stale / mandatory badges, `/gp/{lgd_code}` public portal drill-down, Excel/PDF export downloads, and full **English (`en`), Tamil (`ta`), and Hindi (`hi`)** translations.

---

## 5. Verification Summary

- **Backend (`.\venv\Scripts\pytest.exe backend\tests -q`):** **115 passed, 0 failed** (all 108 M0/M1/9A–9C tests + 7 Phase M2 tests covering scope isolation, PII exclusion, read-only oversight, exact 5-GP hand calculation, auto-refresh, 500-GP scale benchmark, Excel/PDF export, and reversible Alembic `004` upgrade/downgrade).
- **Frontend Build (`npm run build --prefix frontend`):** Passed cleanly.
- **Playwright E2E (`frontend/e2e/`):**
  - `phase_m2_rollup.spec.js` & `multi_gp_e2e.spec.js`: **5 passed**
  - `phase9c_assistant.spec.js` & `smoke_baseline.spec.js`: **6 passed**
