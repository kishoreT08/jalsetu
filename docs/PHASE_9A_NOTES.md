# Phase 9A Implementation Notes — AI Assistant Backend with Safe Data Tools

## 1. Architecture & Files Added / Updated

| Component | Path | Purpose |
|---|---|---|
| **Planning Document** | `docs/PHASE_9_PLAN.md` | Pre-implementation codebase inspection findings & architecture plan |
| **Database Models** | `backend/app/models/models.py` | Added `WaterLevelLog`, `RainfallConfig`, `AssistantNote`, and `AIPendingAction` |
| **Shared Domain Services** | `backend/app/services/domain_actions.py` | Single validated mutation path shared by UI APIs and AI confirmation + undo |
| **Indicator API Refactor** | `backend/app/api/indicators.py` | Wired `update_indicator_metric` through `apply_indicator_update` (now enforces `numerator <= denominator`) |
| **AI Provider Layer** | `backend/app/services/ai_provider.py` | `AIProvider` ABC, `AnthropicProvider` (Messages API + tool use), prompt-injection detector, multilingual rule-based fallback |
| **Safe AI Tools** | `backend/app/services/ai_tools.py` | 9 masked read tools + 5 propose-only write tools with server RBAC & audit logging |
| **AI REST Endpoints** | `backend/app/api/ai.py` | `/api/ai/chat`, `/api/ai/actions`, `/confirm`, `/cancel`, `/undo` (also mounted under `/api/v1/ai`) |
| **Rate Limiting & Config** | `backend/app/core/rate_limiter.py`, `backend/app/core/config.py` | Per-IP and per-user sliding window limits, max input/tokens, timeouts |
| **Backup Integration** | `backend/app/services/backup_service.py` | Included all 4 new Phase 9A tables in `ORDERED_MODELS` |
| **Seed Baseline** | `backend/seed_data.py` | Added baseline `RainfallConfig` and sample `WaterLevelLog` entries |
| **Automated Tests** | `backend/tests/test_phase9a_ai.py` | End-to-end verification of RBAC, secrets hygiene, confirm/undo, invalid value rejection, prompt injection, fallback, rate limiting |

---

## 2. Environment Variables (Server-Side Only)

Configure in **Render Dashboard → Environment** (or backend `.env`). **Never** add `VITE_`, `NEXT_PUBLIC_`, or `REACT_APP_` prefixes, and **never** set `AI_API_KEY` on a client-side static Vercel build unless used inside a Vercel server-only function:

- `AI_PROVIDER`: `"anthropic"` (interface supports adding `"gemini"` or other providers implementing `AIProvider`)
- `AI_API_KEY`: Server-side Anthropic API key (`sk-ant-...`) — leave empty locally to exercise the rule-based fallback
- `AI_MODEL`: `"claude-3-5-sonnet-latest"` (or preferred Claude model ID)
- `AI_REQUEST_TIMEOUT_SECONDS`: `"20.0"`
- `AI_MAX_TOKENS`: `"1024"`
- `AI_MAX_INPUT_CHARS`: `"2000"`
- `AI_RATE_LIMIT_PER_MINUTE`: `"20"`

### Note for Vercel vs Render Setup
- In our split deployment (**Vercel** = static React Vite frontend in `frontend/`, **Render** = FastAPI backend in `backend/`):
  - Set **`AI_PROVIDER`**, **`AI_API_KEY`**, and **`AI_MODEL`** in **Render** (never in Vercel frontend env vars).
  - If you ever host an API serverless function directly on Vercel, set `AI_PROVIDER`, `AI_API_KEY`, and `AI_MODEL` in Vercel Environment Variables **without** `VITE_` / `NEXT_PUBLIC_` / `REACT_APP_` prefixes so Vercel keeps them out of client JS bundles.

---

## 3. API Endpoints Reference

- `POST /api/ai/chat` — Conversational AI turn with tool calling, PII scrubbing, prompt-injection block, per-user/IP rate limits, token usage logging, and rule-based fallback.
- `GET /api/ai/actions` — Lists pending/recent proposals for the authenticated user.
- `POST /api/ai/actions/{action_id}/confirm` — Validates & commits a pending proposal within 15 minutes using the shared UI service layer; logs `AuditLog` (`source: "ai_assistant"`, `original_message`, `before`, `after`).
- `POST /api/ai/actions/{action_id}/cancel` — Cancels a pending proposal without touching domain data.
- `POST /api/ai/actions/{action_id}/undo` — Reverts a confirmed action within 10 minutes and writes an `AI_ACTION_UNDONE` audit entry.
