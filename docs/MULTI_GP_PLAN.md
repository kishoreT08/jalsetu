# Phase M1 Implementation Plan: Multi-Panchayat Foundation (`docs/MULTI_GP_PLAN.md`)

## 1. Architecture Goals
Transform JalSetu from single-village Karasangal software into a **fail-closed multi-tenant Gram Panchayat platform**:
- Administrative hierarchy: `states` -> `districts` -> `blocks` -> `gram_panchayats` -> multi-GP `user_gp_access` + tenant-owned domain data.
- Server-derived tenant context (`gp_id`) on **every** authenticated request; public read-only GP routes (`/gp/{lgd_code}/...`) strictly scoped by resolved approved GP LGD code.
- **Zero client-supplied `gp_id` trust**: Ignore/reject spoofed `gp_id` query/body params on authenticated endpoints; support explicit GP switching only across GPs authorized for that user in `user_gp_access` (or `admin` / state/district oversight roles with explicit `X-Active-GP` / `gp_id` validation).
- Preserve all existing Karasangal (`gp_id=1`, LGD `224150`, `KAR-W01-H001`) records intact and working.

---

## 2. Database Hierarchy & Tenant Schema Design

### A. Administrative Hierarchy Tables (`models.py`)
1. **`states`**: `id`, `lgd_code` (unique), `name`, `status` (`active`/`inactive`), `created_at`.
2. **`districts`**: `id`, `state_id` (FK `states.id`, indexed), `lgd_code` (unique), `name`, `status`, `created_at`.
3. **`blocks`**: `id`, `district_id` (FK `districts.id`, indexed), `lgd_code` (unique), `name`, `status`, `created_at`.
4. **`gram_panchayats`** (extended):
   - Add `block_id` (FK `blocks.id`, nullable for backward compat then backfilled, indexed).
   - Add `gp_code` (short uppercase prefix e.g. `KAR`, `ADP`, `MDV`, `VDL` — unique, indexed).
   - Enforce `lgd_code` unique & indexed (`224150` for Karasangal).
   - Add `languages` (JSON list, e.g. `["en", "ta"]`), `status` (`pending`, `approved`, `suspended`; Karasangal = `approved`), `created_at`.
5. **`user_gp_access`**:
   - Maps users to one or more GPs cleanly: `id`, `user_id` (FK `users.id`, indexed), `gp_id` (FK `gram_panchayats.id`, indexed), `role_override` (nullable role in that GP), `is_default`, `created_at`.
   - `users.gp_id` retained as default/primary GP for backward compatibility.
6. **`stored_files`** (`files` ownership table):
   - `id`, `gp_id` (FK `gram_panchayats.id`, indexed, not null), `file_key` (unique), `file_url`, `original_filename`, `content_type`, `size_bytes`, `entity_type`, `entity_id`, `uploaded_by_id`, `created_at`.

### B. `gp_id` on Every Village Data Table
Add `gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True)` to the 10 missing tables:
- `payments`, `meeting_decisions`, `ftk_tests`, `supply_checks`, `audit_log`, `household_water_payments`, `billing_reminder_logs`, `task_notifications`, `ai_pending_actions`, `ai_feedback`.
- Replace global `unique=True` on tenant-scoped codes (`source_code`, `body_code`, `house_id`, `bill_number`, `payment_reference`, `receipt_number`, `ticket_no`, `channel_code`, `building_code`) with composite `UniqueConstraint("gp_id", <col>)` (plus house-ID alias map table or column `legacy_house_id` / prefix support so existing `KAR-W01-H001` works seamlessly).

### C. Reversible Alembic Migration (`backend/alembic/versions/003_multi_gp_foundation.py`)
- **`upgrade()`**:
  1. Create `states`, `districts`, `blocks`, `user_gp_access`, `stored_files`.
  2. Insert Tamil Nadu -> Kancheepuram -> Kundrathur hierarchy (`LGD 33`, `578`, `5628` or standard official LGD placeholders) and backfill Karasangal `gram_panchayats` row (`id=1`, `lgd_code='224150'`, `gp_code='KAR'`, `status='approved'`, `languages=['en','ta','hi']`, `block_id=1`).
  3. Add nullable `gp_id`, backfill all existing rows to `1` (`Karasangal`), add foreign keys & indexes cleanly (SQLite batch mode supported via `render_as_batch=True` in Alembic `env.py`).
  4. Migrate unique constraints to per-GP composite constraints and populate `user_gp_access` from existing `users.gp_id`.
  5. If PostgreSQL dialect is detected, emit SQL to enable Row-Level Security (`ALTER TABLE ... ENABLE ROW LEVEL SECURITY; CREATE POLICY tenant_isolation ... USING (gp_id = NULLIF(current_setting('app.current_gp_id', true), '')::int)`).
- **`downgrade()`**:
  - Drops RLS policies (if Postgres), restores pre-M1 constraints, drops newly added `gp_id` columns on the 10 tables, and drops `stored_files`, `user_gp_access`, `blocks`, `districts`, `states`.

---

## 3. Fail-Closed Server Tenant Isolation Layer (`backend/app/core/tenant.py`)

1. **`TenantContext` & `get_tenant_context` dependency**:
   - Derives `gp_id` strictly from authenticated `current_user` JWT + server DB (`user.gp_id` / `user_gp_access` verification) or active GP switch (`X-GP-LGD` / `X-GP-ID` verified against `user_gp_access`!).
   - **Never** trusts arbitrary `?gp_id=2` from request query/body unless caller holds `admin` role AND is explicitly granted multi-GP access (or raises `403 Forbidden` on cross-tenant `gp_id` attempts!). Wait — even stricter for acceptance check: *"Cross-tenant test suite: a user of GP A cannot read, edit, delete, export or search GP B's data through any endpoint, including by guessing IDs and file URLs."* Therefore:
     - Every user (even GP B's officer or admin assigned only to GP B) is strictly locked to their authorized `gp_id`(s) (`user_gp_access`). Only a user explicitly granted access to multiple GPs (or global super-admin) can switch between assigned GPs; attempting to pass another GP's `gp_id`, `LGD`, record `id`, or `file_url` returns **403 / 404**!
2. **`TenantRepository` (`scoped_query(db, model, gp_id)` + `get_scoped_or_404`)**:
   - Central helper that applies `.filter(model.gp_id == tenant.gp_id)` automatically on every query and stamps `gp_id = tenant.gp_id` on creates.
   - Fails closed if `tenant.gp_id` is `None` (`HTTP 403`).
   - Also sets PostgreSQL session variable `SET LOCAL app.current_gp_id = :gp_id` when running against Postgres for defense-in-depth RLS.
3. **File & Evidence Protection**:
   - Dedicated endpoint `GET /api/v1/files/{file_key}` / `/evidence` checks `stored_files.gp_id == tenant.gp_id` (or public approved GP scope on `/gp/{lgd_code}/...`) before serving/listing any file URL.

---

## 4. House ID Generation & Legacy Prefix Support
- New helper `generate_house_id(gp_code, ward_no, sequence_num)` -> `{GPCODE}-W{ward:02d}-H{seq:03d}` (e.g. `ADP-W01-H001`, `KAR-W01-H001`).
- Keep `households.legacy_house_id` optional column + lookup helper accepting both `{GPCODE}-Wxx-Hxxx` and legacy `KAR-...` for Karasangal cleanly.

---

## 5. Multi-GP Routing, Public Pages, Switcher & Admin Tools
- **Backend Public GP Routes (`/api/v1/gp/{lgd_code}/...` & `/api/v1/gps`)**:
  - Public directory of `approved` GPs (`GET /api/v1/gps`).
  - Public read-only GP view (`GET /api/v1/gp/{lgd_code}/scorecard`, `/households`, `/water-assets`, `/tasks`, `/decisions`) masked strictly for public residents, returning `404` if GP is `suspended` or `pending` (for non-admins).
- **Authenticated GP Switcher & Auth**:
  - `GET /api/v1/auth/my-gps` returns all GPs a user has access to via `user_gp_access`.
  - `POST /api/v1/auth/switch-gp` issues an updated JWT scoped to the selected authorized `gp_id` (and validates `user_gp_access`, denying unauthorized GPs with `403`).
- **Admin Endpoints (`/api/v1/admin/gps`, `/api/v1/admin/gps/{gp_id}/status`, `/api/v1/admin/users/assign-gp`, `/api/v1/admin/hierarchy`)**:
  - Create State / District / Block / GP (`pending`/`approved`/`suspended`). A newly created GP starts **completely empty** (`0` households, `0` sources, `0` tasks, etc. — or only initializes blank `0%` indicator rows when explicitly requested, starting with `0` domain records).
  - Assign existing/new users to one or more GPs with roles.
- **Frontend Routes & Dynamic GP Context**:
  - Support `/gp/:lgdCode/...` URL routing in `App.jsx` (and default `/` resolves active GP from session or Karasangal pilot `224150` dynamically).
  - Replace hardcoded `"Karasangal"`, `[12.9157, 80.0463]`, `1..6` wards, and `KAR-` strings across all components with active GP metadata (`gp.name`, `gp.lgd_code`, `gp.gp_code`, `gp.total_wards`, `gp.latitude`, `gp.longitude`, `gp.block_name`, `gp.district_name`, `gp.state_name`) from `AuthContext` / `GPContext`.
  - Add GP Switcher dropdown in `Navbar` for users with access to `> 1` GP + **Admin Multi-GP Console** modal/tab for creating GPs & assigning users.

---

## 6. Multi-GP Sample Seeder
- Update `backend/seed_data.py`:
  - Keep existing Karasangal (`224150`, `KAR`, `gp_id=1`) seed intact (`ensure_database_seeded`).
  - Add 3 clearly labelled sample GPs across the hierarchy (`Adappapattu GP [LGD 224151 / ADP]`, `Mudichur GP [LGD 224152 / MUD]`, `Vandalur GP [LGD 224153 / VDL]`), each with its own GP-scoped households (`ADP-W01-H001`), water assets, indicator metrics, tasks, evidence, bills, complaints, FTK tests, and per-GP demo users (`officer_adp`, `officer_mud`, `worker_adp`, `resident_adp`, plus `multi_gp_inspector` with access to multiple GPs!).

---

## 7. Verification Plan
1. **Migration Roundtrip Test**: Test `alembic upgrade head` -> verify Karasangal backfill -> `alembic downgrade pre` -> `alembic upgrade head`.
2. **Cross-Tenant Security Suite (`backend/tests/test_multi_gp_isolation.py`)**:
   - GP A user cannot read, edit, delete, export (PDF/Excel/CSV), search, or query AI tools/confirm cards for GP B's records (households, water assets, indicator points, tasks, evidence/files, bills/payments, meetings/decisions, complaints, notes, audit logs), even when forging `gp_id=2` or guessing sequential IDs / file URLs!
   - Admin creating a new GP confirms it starts completely empty.
   - Multi-GP user can switch cleanly between assigned GPs and is blocked (`403`) from unassigned GP C.
   - Existing Karasangal endpoints, reports, Phase 9A–9C AI, and Playwright E2E continue passing.
