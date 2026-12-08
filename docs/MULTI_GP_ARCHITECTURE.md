# JalSetu Multi-Panchayat Architecture Note

> **Status Disclaimer:** Karasangal Gram Panchayat (`LGD 224150`) is the reference pilot configuration. All additional Gram Panchayats seeded in demo scripts (`Adappapattu`, `Mudichur`, `Nandambakkam`, `Somangalam`, `Vandalur`, `Oragadam`) and synthetic load-test rows contain **sample data strictly for pilot evaluation and demonstration**. JalSetu does **not** claim adoption across all Gram Panchayats in India or Tamil Nadu.

---

## 1. Administrative Hierarchy & Tenant Model

JalSetu enforces a four-tier normalized LGD-backed administrative tree (`backend/app/models/models.py`):

```text
State (states)
 └── District (districts)
      └── Block (blocks)
           └── Gram Panchayat (gram_panchayats: status = pending | approved | suspended)
                ├── Users & Multi-GP Memberships (users, user_gp_access)
                ├── Domain Operations (households, water_sources, water_bodies, tasks, evidence, ...)
                ├── Financial & Governance (water_tariff_config, household_water_bills, meetings, audit_log)
                └── AI & Files (ai_pending_actions, assistant_notes, ai_feedback, stored_files)
```

Every village-level table carries an indexed `gp_id` foreign key and composite `(gp_id, ...)` constraints/indexes (`ix_households_gp_ward`, `ix_tasks_gp_status_due`, `ix_evidence_gp_indicator`, `ix_audit_gp_timestamp`, `ix_hh_bills_gp_status_period`, `ix_ai_pending_gp_user_status`, `ix_stored_files_gp_key`).

---

## 2. Fail-Closed Request & Database Isolation

1. **Server-Resolved Tenant (`backend/app/core/tenant.py`):**
   - `get_tenant_context` / `require_authenticated_tenant` derives the active `gp_id` strictly from the signed JWT (`gp_id`) and verified `UserGPAccess` rows.
   - Any authenticated user attempting to pass a foreign `X-GP-ID`, `X-GP-LGD`, or query `gp_id` outside their allowed GPs is immediately rejected (`403 Forbidden`).
   - Pending or suspended GPs are blocked from private operational routes until approved by a Block, District, State, or Super Admin.
   - PostgreSQL connections execute `SET LOCAL app.current_gp_id` as a second-layer database boundary (`alembic/versions/003_multi_gp_foundation.py`).

2. **Privacy at Oversight Tiers (`block_officer`, `district_officer`, `state_admin`):**
   - Oversight roles see **aggregate indicator & roll-up data only** (`GET /api/v1/rollup/dashboard`, `trends`, `export/excel`, `export/pdf`).
   - Direct household, grievance, and billing endpoints invoke `forbid_higher_role_household_pii()` and return `403 Forbidden` to higher tiers.
   - Public village views mask citizen names (`mask_name()`) while leaving verified House IDs visible.

---

## 3. Tenant-Safe AI Assistant Architecture

- **Session-Only Scope (`backend/app/api/ai.py`, `backend/app/services/ai_tools.py`):**
  - Every AI tool reads `tenant.gp_id` (or `resolve_user_scope(db, user)` for oversight roles) exclusively from the server session—never from LLM arguments or chat prompt text.
- **Role-Differentiated Tool Sets:**
  - `block_officer`, `district_officer`, `state_admin` receive `OVERSIGHT_TOOL_DEFINITIONS` (`get_scope_rollup_summary`, `get_scope_gp_ranking`, `get_scope_weakest_indicators`) with **zero household PII** and zero write proposals.
  - `resident` receives GP read tools only; write attempts are refused and logged (`AI_WRITE_REFUSED`).
  - `field_worker`, `panchayat_officer`, `admin` receive GP-scoped read tools and propose-only write tools (`AIPendingAction` with 15-minute expiry, before/after Confirm Cards, and 10-minute Undo).
- **Cross-Village Refusal & Audit Logging (`_detect_cross_tenant_ai_request`):**
  - GP-scoped users or residents asking for another village/panchayat or another LGD code are refused and recorded in `audit_log` under `action = "AI_CROSS_TENANT_REFUSED"`.
- **Partitioned Cache (`backend/app/core/tenant_cache.py`):**
  - Insight & summary caches strictly embed `gp:<gp_id>` or `scope:<level>:<id>` in every key and are invalidated by `recalculate_gp_metrics(db, gp_id)`.

---

## 4. Per-GP File Storage & Signed URLs

- Uploaded evidence blobs reside under per-GP filesystem prefixes (`backend/storage/gp_<gp_id>/evidence/...` via `backend/app/core/file_security.py`).
- Metadata responses attach HMAC-SHA256 signed download URLs (`/api/v1/evidence/files/{file_key}/download?gp_id=...&exp=...&sig=...`).
- Download verification rejects expired/tampered signatures AND blocks cross-tenant session tokens (`tenant.gp_id != StoredFile.gp_id`) even if a signed URL is leaked across panchayats.

---

## 5. Configuration Cascade, Localization & PAI Export

- **Settings Inheritance (`backend/app/services/settings_service.py`):** `Global Defaults -> State Overrides -> GP Overrides`, versioned in `scoped_setting_versions` with effective dates and audit entries.
- **Data-Driven Indicators (`backend/app/data/pai_theme4_indicators.json`):** All 10 Theme 4 indicators reload cleanly from JSON; scoring weights remain configurable and carry explicit verification disclaimers against the official PAI portal.
- **Zero-Code Language Plugins (`frontend/src/locales/*.json`):** English (`en`), Tamil (`ta`), Hindi (`hi`), and extensible regional packs (`ml`, `te`, etc.) with `TranslationOverride` review status (`needs_review`).
- **Configurable PAI Export:** Downloads mapped `.xlsx` and UTF-8 BOM `.csv` workbooks per GP without PII leakage.
