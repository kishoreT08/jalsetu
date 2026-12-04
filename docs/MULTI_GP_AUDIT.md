# JalSetu Multi-GP Audit Report (`docs/MULTI_GP_AUDIT.md`)

Comprehensive audit of everything currently hardcoded to **Karasangal Gram Panchayat** (`gp_id=1`, LGD `224150`) and single-tenant assumptions across the backend, database schema, scripts, and frontend.

---

## 1. Tables Missing `gp_id` or Tenant Constraints (`backend/app/models/models.py`)

Out of `35` tables, **`10` village-data tables lack `gp_id`**:
1. `payments`
2. `meeting_decisions`
3. `ftk_tests`
4. `supply_checks`
5. `audit_log`
6. `household_water_payments`
7. `billing_reminder_logs`
8. `task_notifications`
9. `ai_pending_actions`
10. `ai_feedback`

*(Plus there is no `stored_files` / `gp_files` table tracking uploaded static file ownership per GP, and hierarchy tables `states`, `districts`, `blocks` do not exist yet.)*

### Global `UNIQUE` Constraints Requiring `(gp_id, ...)` Composite Uniqueness
The following columns currently enforce global `unique=True`, which would fail if two GPs use similar local codes:
- `water_sources.source_code`
- `water_bodies.body_code`
- `households.house_id`
- `bills.bill_number`
- `payments.payment_reference`
- `complaints.ticket_no`
- `household_water_bills.bill_number`
- `household_water_payments.payment_reference`, `household_water_payments.receipt_number`
- `feeder_channels.channel_code`
- `blockage_reports.ticket_no`
- `public_buildings.building_code`

---

## 2. Hardcoded Pilot Metadata, Coordinates, Wards & House IDs

### Backend Config & Core
- `backend/app/core/config.py`: `PILOT_GP_NAME="Karasangal Gram Panchayat"`, `PILOT_BLOCK="Kundrathur"`, `PILOT_DISTRICT="Kancheepuram"`, `PILOT_STATE="Tamil Nadu"`, `PILOT_LATITUDE=12.9157`, `PILOT_LONGITUDE=80.0463`, `PILOT_PINCODE="601301"`, default `SECRET_KEY`.
- `backend/app/core/sanitization.py`: Fallback validation / sample strings referencing Karasangal.

### Backend Routers (`gp_id = 1` defaults, unauthenticated/client-trusted `gp_id`, Karasangal literals)
- `backend/app/api/indicators.py`: Accepts `gp_id: int = 1` from query params (`get_current_metrics`, `get_composite_score`), hardcodes `gp_id == 1` on `update_metric` / `update_weights`.
- `backend/app/api/households.py`: Queries `Household` without `gp_id` filter on list/detail endpoints.
- `backend/app/api/assets.py`: Queries `WaterSource` & `WaterBody` without `gp_id` filter.
- `backend/app/api/water_assets.py`: Hardcodes Karasangal names/lat-lon fallbacks (`12.9157, 80.0463`) and skips strict `gp_id` enforcement on feeder channels/blockages/IDs.
- `backend/app/api/water_tests.py`: Queries `WaterSource`, `FtkTest`, `WaterQualityAlert`, `WaterTestingReminder` without session `gp_id` filtering (`gp_id=1` hardcoded on creates).
- `backend/app/api/supply_checks.py`: Hardcodes `gp_id == 1` and Karasangal ward range checks.
- `backend/app/api/billing.py`: Hardcodes `gp_id == 1`, `"Karasangal GP Standard Domestic Water Tariff"`, `annual_supply_cost=540000.0`, `"Karasangal Gram Panchayat"`, `"Kundrathur"`, `"Kancheepuram"`.
- `backend/app/api/evidence.py`: Hardcodes `gp_id = 1`, `file_url` `/evidence/karasangal_...`, default lat/lon `(12.9157, 80.0463)`, and unauthenticated `GET /evidence` across all GPs.
- `backend/app/api/grievances.py`: Hardcodes `Ward number must be between 1 and 6 for Karasangal GP`, coordinate bounds check specifically for Karasangal/TN (`12.9157, 80.0463`), and `gp_id=1`.
- `backend/app/api/meetings.py`: Hardcodes `gp_id == 1` across `Meeting` / `MeetingDecision` queries and creates.
- `backend/app/api/tasks.py`: Hardcodes `gp_id == 1` and fetches `Task` by raw `task_id` without tenant ownership check.
- `backend/app/api/audit.py`: Queries `AuditLog` globally without `gp_id` scoping!
- `backend/app/api/reports.py`: Accepts client-controlled `gp_id: int = 1` on all Excel/PDF/Water Budget/Gram Sabha resolution endpoints; hardcodes `"Karasangal Gram Panchayat"`, `"224150"`, `"Kundrathur"`, `"Kancheepuram"`, `"601301"`, `"Surface Water (Karasangal Periya Eri & Ponds)"`, and `WaterBody.gp_id == 1`.
- `backend/app/api/insights.py`: Accepts client-controlled `gp_id: int = 1` on read endpoints and hardcodes `gp_id=1` on `POST /indicator-advisor/{ref}/propose-tasks`, `PUT /rwh-planner/rainfall`, and `POST /water-budget/approve`.
- `backend/app/api/ai.py`: Fallback tap parser matches `(KAR-W\d{2}-H\d{3})` only and defaults to `"KAR-W01-H001"`, without GP-code awareness or session `gp_id` scoping on `Household` / `AIPendingAction` / `AuditLog`.
- `backend/app/api/auth.py`: Hardcodes `"resident_karasangal"`, `"worker_karasangal"`, `"officer_karasangal"`, `"admin_karasangal"`, `"District Admin (Kancheepuram)"`.

### Backend Services
- `backend/app/services/scoring_service.py`: Defaults `gp_id=1` without failing closed if GP missing.
- `backend/app/services/domain_actions.py`: Hardcodes `gp_id = 1` in `apply_indicator_update`, `apply_household_tap_update`, `apply_water_level_record`, `apply_create_task`, `apply_add_note`, `undo_ai_action`.
- `backend/app/services/ai_tools.py`: All 9 read tools and 5 propose tools default `gp_id=1` instead of requiring `current_user`'s active `gp_id` (no GP cross-tenant filtering on `Household`, `WaterSource`, `WaterBody`, `Task`, `MeetingDecision`, `AuditLog`).
- `backend/app/services/ai_provider.py`: System prompt says `"for Karasangal Gram Panchayat"` instead of reading active GP name/LGD from DB.
- `backend/app/services/insights_calculators.py`: Falls back to `"Karasangal Gram Panchayat"` and defaults `gp_id=1`; `build_indicator_advice` assumes single-GP water levels and buildings unless scoped by `gp_id`.
- `backend/app/services/reports_export_service.py` & `insights_export_service.py`: Hardcoded Karasangal/Kundrathur/Kancheepuram banner strings in PDF/Excel headers (`28` matches in `reports_export_service.py`).
- `backend/app/services/notification_service.py`: Hardcoded Karasangal GP Tamil/Hindi/English SMS & WhatsApp templates.
- `backend/app/services/backup_service.py`: Hardcodes `GramPanchayat.id == 1` in backup metadata.

### Seed & Migration Scripts
- `backend/seed_data.py`: `142` matches specific to Karasangal only (wards 1–6, `KAR-W01-H001`, Periya Eri, etc.).

### Frontend Components & i18n
- `frontend/src/App.jsx`: Calls `score?gp_id=1`; hardcoded footer `"Pilot Village: Karasangal Gram Panchayat, Kundrathur block, Kancheepuram, Tamil Nadu"`.
- `frontend/src/i18n/index.js`: Hardcoded `pilotGP`, `"House ID (e.g. KAR-W01-H001)"` (EN/TA/HI), `"Karasangal Village Water Asset Map"`.
- `frontend/src/context/AuthContext.jsx`: Hardcodes `username: 'resident_karasangal'`.
- `frontend/src/components/`:
  - `AssistantPanel.jsx`: Welcome says `"Ask me about Karasangal Panchayat water data"`.
  - `BillingDashboardView.jsx`, `BillRunModal.jsx`, `PaymentReceiptModal.jsx`, `TariffConfigModal.jsx`, `SendRemindersModal.jsx`: Hardcode `gp_id=1`, `"Karasangal..."`, `KAR-W01-H001`.
  - `WaterMap.jsx`: `KARASANGAL_CENTER = [12.9157, 80.0463]`, hardcoded vector SVG schematic & titles `"Karasangal GP"`.
  - `EvidenceUploadModal.jsx`, `SubmitTaskProofModal.jsx`, `ReportBlockageModal.jsx`, `ClearBlockageModal.jsx`, `TasksRemedialView.jsx`: Hardcoded `[12.9157, 80.0463]` coordinates and `/evidence/karasangal_...` URLs.
  - `CoverageGapView.jsx`, `GrievanceView.jsx`, `HouseholdsView.jsx`: Hardcoded wards `1..6` and `KAR-` placeholder IDs.
  - `ReportsDownloadModal.jsx`, `GramSabhaReportModal.jsx`, `WaterBudgetView.jsx`, `ScorecardBanner.jsx`, `PublicDecisionTrackerView.jsx`, `PrivacyNoticeModal.jsx`: Hardcode `gp_id=1`, `"Karasangal"`, `"Kundrathur"`, `"Kancheepuram"`.

---

## 3. Recommended Resolution Path
Move all GP-specific names, hierarchy (`state`, `district`, `block`), LGD code, prefix code (e.g. `KAR`), ward count (`total_wards`), center coordinates (`latitude`, `longitude`), rainfall baseline, and languages into `gram_panchayats` + `rainfall_configs` + `gp_prefix` metadata, served via authenticated/public active-GP context rather than constants.
