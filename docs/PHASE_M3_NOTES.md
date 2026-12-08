# Phase M3 Notes — Panchayat Self-Onboarding & Bulk Data Import

**Branch:** `feature/multi-gp` (Local commit only — `main`, GitHub, Vercel, and Render remain untouched until explicit release command)

---

## 1. Official LGD Directory, Phone OTP & Registration Workflow

- **LGD Directory CSV Catalog (`backend/data/lgd_directory.csv` & `backend/app/services/lgd_service.py`):**
  - Stores hierarchical `state_lgd_code`, `district_lgd_code`, `block_lgd_code`, `gp_lgd_code`, `gp_name`, and `suggested_gp_code` in `lgd_directory`.
  - Seeded automatically during `seed_data.py` and re-importable anytime via `POST /api/v1/onboarding/lgd-directory/import` by `admin`, `super_admin`, `state_admin`, or `district_officer`.
  - Public search endpoint `GET /api/v1/onboarding/lgd-directory` flags already-registered GPs and supports `only_unregistered=true`.
- **OTP Verification Abstraction (`backend/app/services/otp_service.py`):**
  - `OTPProvider` ABC with default `StubOTPProvider` (selected via `OTP_PROVIDER=stub`, hashing codes with SHA-256 + `SECRET_KEY` in `otp_verifications` and issuing short-lived verified tokens upon `/otp/verify`).
- **Self-Registration & Scoped Approvals (`backend/app/api/onboarding.py`):**
  - `POST /api/v1/onboarding/register` validates the verified phone token, rejects any Aadhaar/personal govt ID payload fields, requires explicit DPDP privacy acknowledgment, creates `GramPanchayat(status="pending")`, `User`, `UserGPAccess`, and `GPRegistrationRequest`, and logs `REGISTER_GP_REQUEST` in `AuditLog`.
  - **Fail-Closed Pending Lockout (`backend/app/core/tenant.py`):** Both `get_tenant_context()` and `require_authenticated_tenant()` reject `pending` GPs (`403 Forbidden`) across all production endpoints; only `GET /api/v1/onboarding/my-status` is accessible prior to approval.
  - **Jurisdiction-Scoped Approval:** Block Officers (`block_officer`), District Officers (`district_officer`), State Admins (`state_admin`), and Super/System Admins review `GET /api/v1/onboarding/requests` and execute `POST /api/v1/onboarding/requests/{id}/decision` (`approve`, `reject`, `suspend`), logged to `AuditLog` (`APPROVE_GP_REGISTRATION`, `REJECT_GP_REGISTRATION`, `SUSPEND_GP_REGISTRATION`) with immediate roll-up summary refresh.

---

## 2. Guided Onboarding Wizard (`backend/app/api/onboarding.py` & `OnboardingWizardView.jsx`)

Mobile-friendly, multilingual (`en`, `ta`, `hi`) 8-step readiness checklist & setup console (accessible only after GP approval):
1. GP Profile & Languages (`PUT /api/v1/onboarding/wizard/profile-wards`)
2. Wards & Population
3. Households Bulk Import
4. Water Sources & Water Bodies Bulk Import
5. Public Buildings (RWH) Bulk Import
6. Baseline 10 Indicator Values (`POST /api/v1/onboarding/wizard/baseline-indicators`)
7. Water Tariff Configuration (`POST /api/v1/onboarding/wizard/tariff`)
8. Staff Onboarding (`POST /api/v1/onboarding/wizard/invite-staff`)

---

## 3. Templates, Validation & Bulk Import Engine (`backend/app/services/import_service.py`, `backend/app/api/imports.py`)

- **Downloadable Templates (`GET /api/v1/import/templates/{entity_type}?format=csv|xlsx`):**
  - Covered entities: `households`, `water_sources`, `water_bodies`, `public_buildings`, `opening_bills`.
  - `.csv` exports with UTF-8 BOM (`\ufeff`); `.xlsx` exports with dedicated `Instructions` + `Data Template` sheets containing headers and realistic examples.
- **Validation, Encoding & Privacy Limits:**
  - Accepts `.csv` (`utf-8-sig`, `utf-8`, `utf-16`) and `.xlsx` (`openpyxl`), preserving **Tamil (தமிழ்)** and **Devanagari (हिन्दी)** characters intact.
  - Enforces file size (`MAX_IMPORT_FILE_SIZE_BYTES = 5 MB`) and row count (`MAX_IMPORT_ROWS = 5000`) caps.
  - Blocks any uploaded file containing government ID headers (`aadhaar`, `aadhar_no`, `uidai`, `pan_no`, `voter_id`, `ration_card`).
- **Dry-Run Preview, Data Quality Report, Idempotency & Batch Rollback:**
  - `POST /api/v1/import/preview`: validates every row without mutating target tables, returning exact **1-based spreadsheet line errors**, sample parsed rows, and a **Data Quality Report** (`missing_wards`, `duplicate_house_ids`, `duplicate_keys_in_file`, `impossible_values`, `households_without_ward`).
  - `POST /api/v1/import/commit`: blocks commit (`400 Bad Request`) if any error exists; commits clean batches with explicit `conflict_mode` (`skip` by default so existing records are never silently overwritten, or `update` for idempotent re-sync by `external_key`); records `COMMIT_BULK_IMPORT` in `AuditLog`.
  - `POST /api/v1/import/batches/{batch_id}/rollback`: reverses all batch inserts (deletes inserted rows) and restores exact pre-import column values (`before_state_json`) for updates, logging `ROLLBACK_IMPORT_BATCH`.

---

## 4. Verification Summary

- **Reversible Alembic Migration:** [005_phase_m3_onboarding_and_imports.py](file:///C:/Users/kishore/Desktop/New%20folder/backend/alembic/versions/005_phase_m3_onboarding_and_imports.py) (`upgrade` -> `downgrade` -> verified on SQLite).
- **Backend Test Suite (`.\venv\Scripts\pytest.exe backend\tests -q`):** **119 passed, 0 failed**, including [test_phase_m3_onboarding_imports.py](file:///C:/Users/kishore/Desktop/New%20folder/backend/tests/test_phase_m3_onboarding_imports.py) (covering 100-row household CSV with 5 deliberate errors, fix & commit, Tamil/Devanagari Unicode round-trip, idempotent re-import with 0 duplicates, full-batch rollback, pending lockout, approval audit, privacy rejection, all 5 templates, and migration 005).
- **Frontend Production Build (`npm run build --prefix frontend`):** Passed cleanly.
- **Playwright E2E (`--workers=1`):**
  - [phase_m3_onboarding.spec.js](file:///C:/Users/kishore/Desktop/New%20folder/frontend/e2e/phase_m3_onboarding.spec.js): **1 passed** (end-to-end UI registration via LGD search + OTP stub -> pending banner -> Block Officer approval -> CSV error detection -> clean Tamil/Devanagari import -> whole-batch rollback).
  - [phase_m2_rollup.spec.js](file:///C:/Users/kishore/Desktop/New%20folder/frontend/e2e/phase_m2_rollup.spec.js), [multi_gp_e2e.spec.js](file:///C:/Users/kishore/Desktop/New%20folder/frontend/e2e/multi_gp_e2e.spec.js), and [smoke_baseline.spec.js](file:///C:/Users/kishore/Desktop/New%20folder/frontend/e2e/smoke_baseline.spec.js): **6 passed** prior to the final strict-mode test selector fix in M3 E2E.
