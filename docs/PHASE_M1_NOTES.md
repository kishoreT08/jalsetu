# Phase M1: Multi-Panchayat Foundation & Tenant Isolation — Implementation Notes

**Branch:** `feature/multi-gp` (base checkpoint: `pre-multi-gp`)  
**Pilot GP Preserved:** Karasangal Gram Panchayat (`gp_id=1`, `lgd_code="224150"`, `gp_code="KAR"`)

---

## 1. Administrative Hierarchy & Schema Changes

1. **Hierarchy Tables Added (`backend/app/models/models.py`):**
   - `states` (`lgd_code`, `name`, `status`, `created_at`)
   - `districts` (`state_id` FK, `lgd_code`, `name`, `status`, `created_at`)
   - `blocks` (`district_id` FK, `lgd_code`, `name`, `status`, `created_at`)
   - `gram_panchayats` extended with `block_id` FK, unique `gp_code` prefix (e.g. `KAR`, `ADP`, `MUD`, `VDL`), unique `lgd_code`, `languages` (JSON), `status` (`pending` | `approved` | `suspended`), and `created_at`.
2. **Multi-GP Membership & File Ownership Tables:**
   - `user_gp_access` (`user_id`, `gp_id`, `is_default`, `created_at`) allowing authorized officers/inspectors/admins to access and switch across specific GPs.
   - `stored_files` (`gp_id`, `file_key`, `file_url`, `storage_path`, `content_type`, `size_bytes`, `entity_type`, `entity_id`, `uploaded_by_id`) enforcing tenant ownership of uploaded files & evidence lookups (`/api/v1/evidence/files/{file_key}`).
3. **Tenant Ownership (`gp_id`) Across All Village-Data Tables:**
   - Added indexed `gp_id` foreign keys to the 10 previously unscoped tables: `payments`, `meeting_decisions`, `ftk_tests`, `supply_checks`, `audit_log`, `household_water_payments`, `billing_reminder_logs`, `task_notifications`, `ai_pending_actions`, and `ai_feedback`.
   - Added `legacy_house_id` on `households` and converted tenant-scoped unique keys (`house_id`, `source_code`, `body_code`, `bill_number`, `ticket_no`, `receipt_number`, `channel_code`, `building_code`) to `(gp_id, ...)` composites.
4. **Reversible Migration (`backend/alembic/versions/003_multi_gp_foundation.py`):**
   - Upgrades cleanly from `002_add_meeting_decisions_pipeline`, backfilling all existing pilot records to Karasangal (`gp_id=1`, `gp_code='KAR'`), enabling `render_as_batch=True` for SQLite compatibility, and conditionally enabling PostgreSQL Row-Level Security (`CREATE POLICY gp_tenant_isolation`) on Postgres backends.
   - Downgrades cleanly back to `002_add_meeting_decisions_pipeline`.

---

## 2. Fail-Closed Server-Side Tenant Isolation (`backend/app/core/tenant.py`)

- `get_tenant_context` and `require_authenticated_tenant` derive the active `gp_id` strictly from the authenticated user's server-verified JWT claim (`gp_id`) validated against `user_gp_access`.
- `_check_client_gp_mismatch` fails closed with **`403 Forbidden`** if any authenticated request includes a mismatched `?gp_id=` query parameter or `X-GP-ID` header.
- Unauthenticated workspace requests default strictly to the approved pilot GP and block cross-tenant `?gp_id=` probing (`401 Unauthorized`).
- PostgreSQL RLS session GUC `app.current_gp_id` is applied automatically via `SET` when running against PostgreSQL.
- `scoped_query`, `get_scoped_or_404`, and `resolve_household_in_gp` enforce tenant isolation across all routers, export services (`reports_export_service.py`, `insights_export_service.py`), calculators (`insights_calculators.py`), and AI tools (`ai_tools.py`, `domain_actions.py`, `ai_provider.py`).

---

## 3. House IDs, Multi-GP Routing & Admin Tools

- **House ID Format:** New households auto-generate `{GPCODE}-W{ward:02d}-H{seq:03d}` (`generate_house_id`); existing `KAR-W01-H001` IDs resolve seamlessly via `legacy_house_id` alias support (`resolve_household_in_gp`).
- **Public Multi-GP Routes (`backend/app/api/gp_public.py`):**
  - `GET /api/v1/gps` (approved GPs only)
  - `GET /api/v1/gp/{lgd_code}` + `/scorecard`, `/households` (masked), `/water-assets`, `/tasks`, `/decisions` (returns `404` for `pending` or `suspended` GPs)
- **Admin Multi-GP Routes (`backend/app/api/admin_gps.py`):**
  - `GET /api/v1/admin/hierarchy`, `POST /api/v1/admin/states`, `/districts`, `/blocks`
  - `GET / POST /api/v1/admin/gps` (newly created GPs start completely **empty**: 0 households, water assets, bills, or tasks)
  - `PUT /api/v1/admin/gps/{gp_id}/status` (`pending` / `approved` / `suspended`)
  - `GET /api/v1/admin/users`, `POST /api/v1/admin/users/assign-gp`
- **Multi-GP Auth Switcher (`backend/app/api/auth.py`):**
  - `GET /api/v1/auth/my-gps` and `POST /api/v1/auth/switch-gp` verifying `UserGPAccess` and issuing a new GP-scoped JWT.

---

## 4. Seed Data & Frontend De-Hardcoding

- **Upgraded Seed (`backend/seed_data.py`):**
  - Preserves Pilot **Karasangal GP** (`224150` / `KAR`) untouched.
  - Adds **3 clearly labelled sample GPs**:
    - `Adappapattu Gram Panchayat (Sample Data)` (`224151` / `ADP`, officers/workers: `officer_adp` / `worker_adp`)
    - `Mudichur Gram Panchayat (Sample Data)` (`224152` / `MUD`, `officer_mud` / `worker_mud`)
    - `Vandalur Gram Panchayat (Sample Data)` (`224153` / `VDL`, `officer_vdl` / `worker_vdl`)
  - Adds multi-GP inspector **`inspector_kundrathur`** (password `password123`) authorized for `KAR`, `ADP`, and `MUD` (excluded from `VDL`).
- **Frontend De-hardcoded (`frontend/src/`):**
  - `AuthContext.jsx` tracks `activeGp`, `allowedGps`, `publicGps`, `gpVersion`, `/gp/{lgd_code}` URL routing (`PublicGPPage.jsx`), and GP switching.
  - Removed hardcoded `?gp_id=1` / `gp_id: 1` query/body params across `App.jsx`, `BillingDashboardView.jsx`, `BillRunModal.jsx`, `GramSabhaReportModal.jsx`, `ReportsDownloadModal.jsx`, `TariffConfigModal.jsx`.
  - Parameterized GP name, LGD code, coordinates, ward counts, house ID placeholders, and map centers across `Navbar.jsx`, `ScorecardBanner.jsx`, `WaterMap.jsx`, `HouseholdsView.jsx`, `CoverageGapView.jsx`, `GrievanceView.jsx`, `WaterBudgetView.jsx`, `EvidenceUploadModal.jsx`, `AssistantPanel.jsx`, and `i18n/index.js`.
  - Added `AdminGPModal.jsx` for Admin hierarchy, empty GP creation, GP status toggling, and user GP assignment.
