# Phase M5 Implementation Notes — Tenant-Safe AI & Files, Demo Reset, Scale & Handover

> **Important Attribution & Sample Data Disclaimer:**  
> Karasangal Gram Panchayat (`LGD 224150`, Kundrathur Block, Kancheepuram District, Tamil Nadu) represents the pilot baseline. All additional Gram Panchayats (`Adappapattu`, `Mudichur`, `Kavanoor`, `Somangalam`, `Vandalur`, `Oragadam`) and synthetic load-test entries contain **sample data strictly for testing and demonstration**. JalSetu does **not** claim production adoption across all panchayats.

---

## 1. Key Deliverables Added & Hardened

| Area | Files Modified / Created | Summary |
|---|---|---|
| **AI Assistant Tenant Safety** | `backend/app/api/ai.py`, `backend/app/services/ai_tools.py`, `backend/app/services/ai_provider.py`, `backend/app/core/tenant_cache.py`, `backend/app/services/scoring_service.py`, `backend/app/api/insights.py` | Strictly resolves `gp_id` and oversight `scope_level`/`scope_id` from server session (`resolve_user_scope`, `require_authenticated_tenant`). Higher roles (`block_officer`, `district_officer`, `state_admin`) receive aggregate-only roll-up tools (`get_scope_rollup_summary`, `get_scope_gp_ranking`, `get_scope_weakest_indicators`) with zero household PII. Cross-village prompts from GP users/residents are refused cleanly and written to `audit_log` (`AI_CROSS_TENANT_REFUSED`). `TenantScopedCache` partitions advisor/summary cache keys strictly by `gp:<gp_id>` and invalidates automatically on score recalculation. Offline fallback also supports confirmed indicator updates (`propose_update_indicator`) and tap updates (`propose_update_household_tap`). |
| **Per-GP File Storage & Signed URLs** | `backend/app/core/file_security.py`, `backend/app/api/evidence.py`, `backend/app/schemas/schemas.py` | Stores evidence blobs inside per-GP directories (`storage/gp_<gp_id>/evidence/...`), blocks path traversal, emits HMAC-SHA256 signed download URLs (`/api/v1/evidence/files/{file_key}/download?gp_id=...&exp=...&sig=...`), enforces `POST /api/v1/evidence/upload` binary limits (5 MB, `.jpg/.jpeg/.png/.webp/.pdf`), and rejects cross-tenant file access (`403`) or tampered/expired URLs (`403`). |
| **Tenant Boundary Guards & Pagination** | `backend/app/core/tenant.py`, `backend/app/api/households.py`, `tasks.py`, `grievances.py`, `billing.py`, `water_tests.py`, `admin_gps.py` | Enforces `X-GP-LGD` + `X-GP-ID` mismatch `403` checks; adds safe `skip` / `limit` pagination across domain list endpoints. |
| **Database Indexes & Scale** | `backend/app/models/models.py`, `backend/alembic/versions/007_phase_m5_scale_and_ops.py` | Adds reversible composite `(gp_id, ...)` indexes (`ix_households_gp_ward`, `ix_tasks_gp_status_due`, `ix_evidence_gp_indicator`, `ix_audit_gp_timestamp`, `ix_hh_bills_gp_status_period`, `ix_ai_pending_gp_user_status`, `ix_stored_files_gp_key`). |
| **Per-Tenant Rate Limiting & Monitoring** | `backend/app/core/rate_limiter.py`, `backend/app/api/reports.py`, `backend/app/api/admin_gps.py`, `backend/app/main.py` | Dual sliding-window limiter per client IP and per `gp_id` tenant (`tenant_requests`), plus `GET /api/v1/health/metrics` and `GET /api/v1/admin/ops-status` reporting DB latency, GP statuses, roll-up refresh timestamps, backup count, cache metrics, and rate-limiter buckets. |
| **Demo Data & Reset Script** | `backend/seed_data.py`, `backend/scripts/reset_demo_data.py` | Added 5th sample GP inside Kundrathur Block (`Kavanoor Gram Panchayat (Sample Data)`, LGD `224162`) alongside Karasangal (`224150`), Adappapattu (`224151`), Mudichur (`224152`), and Somangalam (`224154`). Reset script supports `--mode full` (with cross-district test boundaries) and `--mode demo-5gp` (**1 State -> 1 District -> 1 Block -> 5 Sample GPs**), plus `--clean-files`. |
| **Handover Documentation** | `docs/MULTI_GP_ARCHITECTURE.md`, `docs/ADMIN_ONBOARDING_GUIDE.md`, `docs/USER_GUIDE_EN.md`, `docs/USER_GUIDE_TA.md`, `docs/ENVIRONMENT_VARIABLES.md` | Full architecture, admin onboarding, English/Tamil user guides, and Vercel/Render env var split guide. |

---

## 2. Measured 500-GP Scale Benchmark Results (`backend/scripts/load_test_500_gps.py`)

Measured in isolated SQLite storage with `500` synthetic approved GPs (`1` State, `5` Districts, `25` Blocks, `4,750` `IndicatorDataPoint` rows, `4,750` `Household` rows, with 5% left as `"No data"`):

- **Precomputed Full Roll-Up Refresh (`500` GPs):** `540.19 ms`
- **State Roll-Up Dashboard (`500` GPs, paginated 50/page):** p50 = `14.37 ms`, p95 = `19.78 ms`
- **Block Roll-Up Dashboard (`20` GPs):** p50 = `8.20 ms`, p95 = `18.10 ms`
- **Indexed GP Household Query:** p50 = `0.97 ms`, p95 = `2.52 ms`

### Documented Operational Limits
- Single SQLite file works smoothly for single-instance demos and ~500 GPs of read-heavy precomputed roll-ups; production multi-officer concurrency must use PostgreSQL (`DATABASE_URL`) with row-level `SET LOCAL app.current_gp_id`.
- Uploaded evidence binary size is capped at `5 MB` per file (`.jpg`, `.jpeg`, `.png`, `.webp`, `.pdf`), stored locally or ephemeral `/tmp` in serverless mode unless backed by persistent S3/object storage.
- In-memory `InMemoryRateLimiter` and `TenantScopedCache` apply per server process (move to Redis if scaling horizontally across multiple backend workers).
- Live Anthropic LLM calls require setting server-only `AI_API_KEY`; without it, deterministic rule-based multilingual fallback serves verified DB figures cleanly.

---

## 3. Local Verification Run (Branch `feature/multi-gp`, Not Pushed)

- **Backend Pytest (`.\venv\Scripts\pytest.exe backend\tests -q --tb=short`):** **`130 passed`** (including all Phase M1–M4 + Phase 9A–9C tests and new `backend/tests/test_phase_m5_security_scale.py`).
- **Frontend Production Build (`npm run build --prefix frontend`):** **`✓ built in 6.67s`**.
- **Playwright End-to-End (`frontend/e2e/phase_m5_handover_e2e.spec.js` & `smoke_baseline.spec.js` against localhost `5173` + `8001`):** **`2 passed (22.3s)`**, verifying new GP registration (`Salamangalam 224161`) -> Block Officer approval -> CSV household import -> Officer AI Assistant indicator update (`Confirm` -> `Apply`) -> Block Officer Roll-Up Dashboard reflecting updated `100.0` score.
