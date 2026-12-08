# JalSetu Baseline Test Record (Phase M0 — Pre-Multi-GP)

Recorded on **2026-12-03** before any schema migration (`M1`).

---

## 1. Backend Pytest Suite
1. **Full Backend Suite Run** (`.\venv\Scripts\pytest.exe backend/tests -v`):
   - **Result**: `101 passed, 3 failed` (`104` total collected, `291.95s`).
   - **Cause of the 3 Failures**: In-memory IP rate-limit bleed (`HTTP 429 Too Many Requests`). `backend/tests/test_phase9a_ai.py::test_ai_rate_limit_and_size_protection` intentionally saturates the `127.0.0.1` `/api/ai` sliding window without clearing `rate_limiter` afterward, causing 3 subsequent tests calling `/api/ai/actions/{id}/confirm` or `/api/ai/feedback` without `X-Test-Bypass-Rate-Limit` to receive `429` within 60 seconds:
     - `test_phase9b_insights.py::test_indicator_advisor_data_used_and_create_tasks_with_confirmation`
     - `test_phase9c_assistant.py::test_phase9c_officer_tap_confirm_with_edit_and_resident_refusal`
     - `test_phase9c_assistant.py::test_phase9c_stream_and_feedback`
2. **Isolated Phase 9B + 9C Verification** (`.\venv\Scripts\pytest.exe backend/tests/test_phase9b_insights.py backend/tests/test_phase9c_assistant.py -v`):
   - **Result**: **`11 passed` (`0` failed, `33.65s`)** — all indicator advisor, RWH planner, water budget, AI chat stream, confirm/edit, resident refusal, and feedback assertions pass cleanly.

---

## 2. Frontend Smoke & Phase 9C E2E Tests (Playwright)
Run sequentially (`--workers=1`) against local Vite (`127.0.0.1:5173`) + FastAPI (`127.0.0.1:8001`):
- **`frontend/e2e/smoke_baseline.spec.js` + `frontend/e2e/phase9c_assistant.spec.js`**:
  - **Result**: **`6 passed` (`0` failed, `30.7s`)**
  - Verified live data on:
    - **Scorecard & 10 Indicators** (`Karasangal Gram Panchayat`, `IND_01`–`IND_10`)
    - **Households Directory** (`KAR-W01-H001`)
    - **Water Assets Map** (`.leaflet-container`)
    - **Remedial Tasks** (`IND_0*` tasks rendered)
    - **AI Assistant** (`What should we fix first?`, Officer tap update Confirm Card -> Apply, Resident polite refusal + complaint shortcut, `Ask AI` + `AI Suggestions` tab, Tamil & Hindi replies, `360px` viewport voice mic + typed fallback + Read Aloud + Light/Dark toggle).

*(Note: When running legacy specs `jalsetu.spec.js`, `tasks_workflow.spec.js`, and `water_map_blockages.spec.js` back-to-back without `X-Test-Bypass-Rate-Limit`, `12/17` passed and rapid repeated `/api/v1/auth/login` calls tripped the 10-requests/min auth rate limit.)*

---

## 3. Local Backup & Empty-DB Restore Baseline
- **Backup Script**: `scripts/backup.py` -> exported to `C:\Users\kishore\jalsetu_backups\jalsetu_m0_20261203_094931` (outside git working tree).
- **Restore Verification**: `scripts/restore_test.py` against a clean temporary SQLite database.
- **Row Count Result**: **`35 / 35` tables matched (`189` original rows == `189` restored rows)**.
