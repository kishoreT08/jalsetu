# JalSetu Admin Guide: Onboarding & Managing a New Gram Panchayat

This guide explains how Block, District, State, and Super Admins onboard a new Gram Panchayat (GP), verify its data, configure regional rules, and maintain operations.

---

## 1. Prerequisites: LGD Directory Catalog

1. JalSetu ships with a sample LGD catalog CSV at `backend/app/data/lgd_directory_sample.csv`.
2. **To re-import or expand official LGD codes:**
   - Sign in as `Admin` / `Super Admin`.
   - Send `POST /api/v1/onboarding/lgd-catalog/import` with a UTF-8 CSV containing:
     `state_lgd_code, state_name, district_lgd_code, district_name, block_lgd_code, block_name, gp_lgd_code, gp_name, total_wards`
   - Public registration dropdowns (`GET /api/v1/onboarding/lgd-catalog`) filter against this catalog automatically.

---

## 2. Approving a Self-Registered Gram Panchayat

1. A GP Officer opens **Onboard / Register GP** in the JalSetu navigation bar (`/onboard` workflow):
   - Selects State, District, Block, and GP from the LGD catalog.
   - Enters officer name, mobile number, and creates an officer username/password.
   - Completes mobile verification via the OTP provider (`OtpVerification`; development/demo builds include an explicit stub banner showing the test OTP).
2. The new GP enters `status = "pending"`. While `pending`, private operational modules remain locked.
3. **Approval Steps:**
   - Sign in as **Block Officer**, **District Officer**, **State Admin**, or **Super Admin**.
   - Open the **Pending Approvals** tab inside the **Oversight Dashboard** (or call `POST /api/v1/onboarding/requests/{request_id}/decision`).
   - Verify the applicant's contact details and LGD code, then click **Approve GP** (or **Reject** with remarks).
   - Once approved:
     - The GP status changes to `"approved"`.
     - Baseline indicator structure, tariff defaults, and public slug `/gp/<lgd_code>` activate immediately with **zero** inherited records from any other village.

---

## 3. Initial GP Setup Checklist (Onboarding Wizard & Bulk Import)

Guide the newly approved GP Officer through **Onboarding Wizard -> Settings & Imports**:
1. **Profile & Wards:** Confirm GP name, LGD code, total wards, population, and active languages.
2. **Households & Assets Import:**
   - Download CSV/XLSX templates from the Import panel (`Households`, `Water Sources`, `Water Bodies`, `Public Buildings`, `Opening Bill Balances`).
   - Every template supports **UTF-8 Tamil (`தமிழ்`) and Devanagari (`हिन्दी`)** text.
   - Upload -> inspect the **Dry-Run Preview** and line-numbered error report -> click **Commit Import**.
   - Re-uploading with the same `external_key` updates records idempotently without duplicates; full batches can be rolled back from **Import History** (`POST /api/v1/import/batches/{batch_id}/rollback`).
3. **Data Quality Check:** Review the post-import **Data Quality Report** (`missing GPS`, `missing roof area`, `unlinked households`) before running water budget or RWH insights.

---

## 4. State / GP Settings, Languages & PAI Export Overrides

- **Regional Rules (`Admin -> Settings & PAI`):** Configure LPCD norms (default 55 LPCD), tariff defaults, house ID prefix pattern, annual rainfall baseline, and gap thresholds (`A < 60%`, `B = 60–84%`, `C >= 85%`) at **Global**, **State**, or **GP** scope. Every change creates an immutable version with `effective_from` and audit log entry.
- **Languages:** Add a `<lang>.json` file under `frontend/src/locales/` and manage admin overrides via `/api/v1/settings/languages/overrides`. Machine-translated strings stay flagged `needs_review` until approved.
- **PAI Portal Export Mapping:** Adjust target PAI column headers in Settings (`PUT /api/v1/settings/pai-mapping`) whenever official eGramSwaraj/PAI portal templates change.

---

## 5. Operations: Roll-Ups, Backups & Demo Reset

- **Roll-Up Refresh (`scripts` / cron):** Precomputed summaries refresh automatically on GP metric changes and periodically (`ROLLUP_REFRESH_INTERVAL_SECONDS`), or manually via:
  ```powershell
  .\venv\Scripts\python.exe backend\scripts\refresh_rollups.py
  ```
- **Monitoring:** Check `/api/v1/health/metrics` (public operational latency/cache stats) or `GET /api/v1/admin/ops-status` (Admin detailed backup & queue view).
- **Backups:** Run `.\venv\Scripts\python.exe scripts\backup.py` or trigger `POST /api/v1/audit/backup` as Admin.
- **Reset Demo Environment (Local / Staging Only):**
  ```powershell
  # Full baseline (Karasangal + Kundrathur 5-GP cluster + boundary test districts)
  .\venv\Scripts\python.exe backend\scripts\reset_demo_data.py --mode full --clean-files

  # Focused Jury Demo (1 State -> 1 District -> 1 Block -> 5 Sample GPs)
  .\venv\Scripts\python.exe backend\scripts\reset_demo_data.py --mode demo-5gp --clean-files
  ```
