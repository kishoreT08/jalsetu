# Phase 9C: JalSetu AI Chat Interface, Voice, Language & Accessibility Notes

## Summary
Phase 9C adds an accessible, role-aware, multilingual AI assistant drawer/sheet across the entire JalSetu application, backed by the Phase 9A confirm-before-write architecture and Phase 9B deterministic calculators.

## Files Created / Modified
- **Backend Models & Backup**
  - `backend/app/models/models.py`: Added `AIFeedback` table (`ai_feedback`) for storing user thumbs up/down ratings on assistant responses.
  - `backend/app/services/backup_service.py`: Registered `AIFeedback` in `ORDERED_MODELS`.
- **Backend AI Provider & API**
  - `backend/app/services/ai_provider.py`: Upgraded `detect_language_hint()` and `build_rule_based_fallback()` to generate native Tamil (`ta`), Hindi (`hi`), Tanglish (`tanglish`), and English responses backed directly by Phase 9A read tools and Phase 9B calculators (`build_indicator_advice`, `build_rwh_plan`, `build_water_budget_report`, `build_90_day_implementation_plan`), alongside explicit `data_used` lists and structured `cards` (`data_card`, `plan_card`).
  - `backend/app/api/ai.py`:
    - Added `POST /api/ai/chat/stream` (NDJSON chunked streaming wrapper with safe fallback).
    - Added `POST /api/ai/feedback` (`rating`: `up` / `down`).
    - Added optional `override_payload` on `POST /api/ai/actions/{action_id}/confirm` so inline edits in Confirm Cards pass through the same `domain_actions.py` server validation.
    - Added deterministic tap-update proposal parsing in fallback mode for authorized roles (`field_worker`, `panchayat_officer`, `admin`), while politely refusing write attempts for `resident`.
- **Frontend UI & Wiring**
  - `frontend/src/components/AssistantPanel.jsx`: Floating bottom-right FAB (`Ask JalSetu AI`), full-screen sheet on mobile / right drawer on desktop, `.tiranga-strip` accent, welcome card with 6 tappable suggestion chips, streaming message display, Data Cards, Plan Cards (`Create tasks` -> pending confirm proposals), Confirm Action Cards (`Apply`, `Edit`, `Cancel`, 10-min `Undo`), Error/Retry cards, offline banner, `"AI suggestion, please verify"` badge, expandable `"Data used"` list, Read Aloud & Voice mic (`ta-IN`, `hi-IN`, `en-IN`) reusing `frontend/src/utils/speech.js` with typed fallback banner, session-only history (`sessionStorage`) with Clear button, thumbs up/down feedback, Simple Icon-led accessibility mode toggle, and resident Complaint shortcut on write refusal.
  - `frontend/src/components/IndicatorCard.jsx`: Added per-indicator `Ask AI` button (`data-testid="ask-ai-IND_XX"`).
  - `frontend/src/components/IndicatorDetailModal.jsx`: Added `AI Suggestions` tab (`GET /api/insights/indicator-advisor/{code}`) with causes, actions, data used, and `"Open in AI Chat"`.
  - `frontend/src/components/Navbar.jsx` & `frontend/src/App.jsx`: Mounted `AssistantPanel`, wired `onAskAI` handlers, added `dataVersion` live refresh on confirm/undo, and made the top navbar responsive at `360px` width without horizontal overflow.
  - `frontend/src/context/AuthContext.jsx`: Prevented initial auto-login from overwriting an explicit user role switch.
- **Tests**
  - `backend/tests/test_phase9c_assistant.py`
  - `frontend/e2e/phase9c_assistant.spec.js`

## Verification Run Locally (Not Pushed to GitHub / Vercel / Render)
- Backend pytest (`backend/tests/test_phase9c_assistant.py`, `test_phase9b_insights.py`, `test_phase9a_ai.py`, `test_water_budget.py`, `test_backup.py`): `24 passed`.
- Production build (`npm run build --prefix frontend`): built cleanly in `2.32s`.
- Playwright E2E (`frontend/e2e/phase9c_assistant.spec.js`): `5 passed` covering `"What should we fix first?"` + `"Data used"`, Officer tap update Confirm + Apply updating Households & Audit Logs, Resident write refusal, per-indicator `Ask AI` + modal `AI Suggestions` tab, Tamil & Hindi same-language replies, and `360px` mobile viewport with voice mic, typed fallback, read-aloud, and light/dark mode toggle.
