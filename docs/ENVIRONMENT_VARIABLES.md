# JalSetu Environment Variables Reference

Configure these environment variables separately for the **Frontend (Vercel)** and **Backend (Render / Python ASGI Server)**.

> **CRITICAL SECURITY RULE:**  
> NEVER prefix backend secrets (`SECRET_KEY`, `DATABASE_URL`, `AI_API_KEY`, OTP provider keys) with `VITE_`, `NEXT_PUBLIC_`, or `REACT_APP_`. Client build bundlers inline `VITE_*` variables directly into public JavaScript bundles.

---

## 1. Frontend Environment Variables (Vercel / Vite)

Set in **Vercel -> Project -> Settings -> Environment Variables** (or local `frontend/.env`):

| Variable Name | Required | Example / Default Value | Purpose |
|---|---|---|---|
| `VITE_API_URL` | Yes (Prod) | `https://your-backend.onrender.com/api/v1` (Local: `http://127.0.0.1:8001/api/v1`) | Base URL of the FastAPI backend API. Defaults in code to `http://localhost:8000/api/v1` if unset locally. |

---

## 2. Backend Environment Variables (Render / Docker / `.env`)

Set in **Render Dashboard -> Environment** (or local `backend/.env`):

| Variable Name | Required | Default Value | Purpose |
|---|---|---|---|
| `DATABASE_URL` | Yes (Prod) | `sqlite:///./jalsetu.db` | Database connection URI. Use Managed PostgreSQL (`postgresql://...`) in production for full row-level isolation & concurrency. |
| `SECRET_KEY` | Yes (Prod) | Dev fallback key | Cryptographic signing key for JWT auth tokens and **HMAC-SHA256 signed evidence file URLs**. MUST be a strong random string in production. |
| `ALGORITHM` | No | `HS256` | JWT signing algorithm. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | `1440` (24h) | Auth session lifetime in minutes. |
| `AI_PROVIDER` | No | `anthropic` | Server-side AI provider identifier. |
| `AI_API_KEY` | No | `""` (empty) | Anthropic API key (`sk-ant-...`). When left empty, JalSetu automatically uses its deterministic, data-backed multilingual rule engine. |
| `AI_MODEL` | No | `claude-3-5-sonnet-latest` | Model ID passed to the AI provider. |
| `AI_REQUEST_TIMEOUT_SECONDS` | No | `20.0` | Max external AI request timeout before fallback triggers. |
| `AI_MAX_TOKENS` | No | `1024` | Max output token budget per assistant turn. |
| `AI_MAX_INPUT_CHARS` | No | `2000` | Server-side input length guard against prompt stuffing. |
| `AI_RATE_LIMIT_PER_MINUTE` | No | `20` | Per-user sliding-window request cap for `/api/v1/ai/chat`. |
| `STALE_GP_THRESHOLD_DAYS` | No | `30` | Days of inactivity before a GP is flagged stale in Block/District roll-ups. |
| `ROLLUP_REFRESH_INTERVAL_SECONDS` | No | `900` | Periodic background refresh interval (15 min) for precomputed Theme 4 roll-up tables. |
| `MANDATORY_INDICATOR_CODES` | No | `IND_02,IND_05,IND_07` | Mandatory indicators highlighted in red Priority A alerts on Oversight dashboards. |
| `OTP_PROVIDER` | No | `stub` | Phone OTP backend (`stub` returns demo code for testing; swap for SMS gateway in production). |
| `VERCEL` | Platform-set | Unset locally | Automatically sets serverless mode (`/tmp` writable paths, disables long-lived scheduler loop). |

---

## 3. Verifying Production Separation

Before deploying:
1. Run `npm run build --prefix frontend` and verify `SECRET_KEY` / `AI_API_KEY` never appear anywhere inside `frontend/dist/`.
2. Verify CORS origins in `backend/app/main.py` are tightened to your exact Vercel domain before public rollout.
3. Confirm `GET /api/v1/health/metrics` returns `"db_connected": true` and low `db_latency_ms`.
