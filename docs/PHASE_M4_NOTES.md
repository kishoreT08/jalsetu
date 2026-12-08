# Phase M4 Notes — State & GP Rules Hierarchy, Plugin Languages & PAI Portal Export

**Branch:** `feature/multi-gp` (Local commit only — `main`, GitHub, Vercel, and Render remain untouched until explicit release command)

---

## 1. Hierarchical Versioned Settings (`Global -> State -> GP`)

- **Model & Reversible Migration:** `ScopedSettingVersion` (`scoped_setting_versions`) in [models.py](file:///C:/Users/kishore/Desktop/New%20folder/backend/app/models/models.py) and [006_phase_m4_settings_and_i18n.py](file:///C:/Users/kishore/Desktop/New%20folder/backend/alembic/versions/006_phase_m4_settings_and_i18n.py).
- **Precedence (`resolve_effective_settings()` in [settings_service.py](file:///C:/Users/kishore/Desktop/New%20folder/backend/app/services/settings_service.py)):**
  - `Default JSON Baseline -> Global Override (scope_id=0) -> State Override -> GP Override`
  - Returns effective merged configuration along with per-field `provenance` (`default`, `global`, `state`, `gp`).
- **Covered Configurable Fields:**
  - `default_language`, `enabled_languages`, `financial_year`, `lpcd_norm`, `rainfall_default_mm`, `house_id_format`
  - `gap_tiers` (`tier_a_max_exclusive`, `tier_b_max_exclusive`)
  - `water_tariff` (`monthly_domestic`, `monthly_commercial`, `annual_supply_cost`, `due_days`)
  - `indicator_weights`, `indicator_targets`, `indicator_definitions`, `pai_export_mapping`
- **Versioning, Isolation & Audit:**
  - Every `PUT /api/v1/settings/scope` creates a monotonically incremented `version` with `effective_from`, `change_reason`, and `AuditLog` (`UPDATE_SCOPED_SETTINGS`), recalculating scores and roll-ups strictly for affected GPs without modifying unrelated GPs or states.
  - Neutral baseline defaults — zero Tamil Nadu-specific hardcoding.

---

## 2. Data-Driven 10 Theme 4 Indicators JSON

- **Catalog File:** [pai_theme4_indicators.json](file:///C:/Users/kishore/Desktop/New%20folder/backend/data/pai_theme4_indicators.json) stores all 10 Theme 4 indicators (`IND_01`–`IND_10`) with `indicator_type` (`ratio`/`boolean`), `target_value`, `default_weight`, multilingual names (`en`/`ta`/`hi`), `numerator_description`, `denominator_description`, `yes_no_criteria`, and explicit verification disclaimer:
  - *"Indicative Theme 4 scoring weights — to be verified against the official PAI portal before statutory submission."*
- `seed_data.py` and `POST /api/v1/settings/indicators/reload` load/sync definitions directly from JSON cleanly via `sync_indicators_from_json()`.
- [scoring_service.py](file:///C:/Users/kishore/Desktop/New%20folder/backend/app/services/scoring_service.py) and [rollup_service.py](file:///C:/Users/kishore/Desktop/New%20folder/backend/app/services/rollup_service.py) consume configured per-GP `indicator_targets`, `indicator_weights`, and `gap_tiers` rather than hardcoded thresholds.

---

## 3. Modular Plugin Language System & Translation Overrides

- **Zero-Code Language Plugins (`frontend/src/i18n/index.js` & `locales/*.json`):**
  - [en.json](file:///C:/Users/kishore/Desktop/New%20folder/frontend/src/i18n/locales/en.json), [ta.json](file:///C:/Users/kishore/Desktop/New%20folder/frontend/src/i18n/locales/ta.json), and [hi.json](file:///C:/Users/kishore/Desktop/New%20folder/frontend/src/i18n/locales/hi.json) are auto-discovered via Vite `import.meta.glob('./locales/*.json', { eager: true })`.
  - Dropping any new JSON pack (e.g. `ml.json`, `te.json`, `kn.json`, `mr.json`, `bn.json`) immediately adds it to [Navbar.jsx](file:///C:/Users/kishore/Desktop/New%20folder/frontend/src/components/Navbar.jsx) with automatic English fallback and `needsReview` visual flag for machine-translated packs.
- **State Default Language & Admin Overrides:**
  - `TranslationOverride` (`translation_overrides`) lets admins override keys per scope/language (`PUT /api/v1/settings/languages/overrides`), tracks `is_machine_generated` / `needs_review`, and provides explicit review approval (`POST /api/v1/settings/languages/overrides/{id}/review`).
  - [AuthContext.jsx](file:///C:/Users/kishore/Desktop/New%20folder/frontend/src/context/AuthContext.jsx) loads scoped overrides and applies state/GP `default_language`.

---

## 4. Configurable PAI Portal Export & Integration Stubs

- **Column Mapping & Export ([pai_export_mapping.json](file:///C:/Users/kishore/Desktop/New%20folder/backend/data/pai_export_mapping.json), [pai_export_service.py](file:///C:/Users/kishore/Desktop/New%20folder/backend/app/services/pai_export_service.py)):**
  - `GET /api/v1/settings/pai-export/excel` (multi-sheet `.xlsx`: `PAI Verification Notice` + `Theme 4 Portal Data`) and `GET /api/v1/settings/pai-export/csv` (UTF-8 BOM `.csv`).
  - Exports exact `numerator_value`, `denominator_value`, `yes_no_value`, computed ratios, targets, and unverified indicative scores matching live GP metrics.
- **Future External Integration Interfaces ([integration_stubs.py](file:///C:/Users/kishore/Desktop/New%20folder/backend/app/services/integration_stubs.py)):**
  - `PAIPortalStubAdapter`, `JJMIMISStubAdapter`, and `MGNREGSStubAdapter` strictly report `is_live: false`, `mode: "stub_only"`, and dry-run contract previews without claiming live integrations.
- **Admin UI:** [SettingsAdminView.jsx](file:///C:/Users/kishore/Desktop/New%20folder/frontend/src/components/SettingsAdminView.jsx).

---

## 5. Verification Summary

- **Backend Test Suite (`.\venv\Scripts\pytest.exe backend\tests -q`):** **123 passed, 0 failed**, including [test_phase_m4_settings_pai_i18n.py](file:///C:/Users/kishore/Desktop/New%20folder/backend/tests/test_phase_m4_settings_pai_i18n.py) (GP isolation for tariff/tier overrides, version history + AuditLog, JSON indicator reload, Excel & CSV PAI exports matching live Karasangal scorecard values, translation overrides + review flag, integration stubs, and reversible Alembic `006` upgrade/downgrade).
- **Frontend Production Build (`npm run build --prefix frontend`):** Passed cleanly.
- **Playwright E2E (`--workers=1`):** [phase_m4_settings_pai.spec.js](file:///C:/Users/kishore/Desktop/New%20folder/frontend/e2e/phase_m4_settings_pai.spec.js) & [smoke_baseline.spec.js](file:///C:/Users/kishore/Desktop/New%20folder/frontend/e2e/smoke_baseline.spec.js): **3 passed** (verified live drop-in Malayalam `ml.json` auto-appearing in Navbar with zero code changes, English fallback, versioned settings UI, PAI export disclaimer, Integration Stubs panel, and baseline smoke).
