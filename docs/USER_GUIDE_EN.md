# JalSetu User Guide (English)

Welcome to **JalSetu** — the Multi-Panchayat PAI Theme 4 (Water Sufficient Village) Planning, Tracking & Citizen Transparency Platform.

> **Sample Data Note:** Karasangal Gram Panchayat (`LGD 224150`) serves as the baseline pilot dataset. Additional demonstration panchayats contain labelled **sample data** for evaluation and training.

---

## 1. Switching Language & Accessibility Modes

- **Language Selector (Top Navigation Bar):** Switch instantly between **English (`EN`)**, **Tamil (`தமிழ்`)**, **Hindi (`हिन्दी`)**, and installed regional language packs (e.g., Malayalam, Telugu).
- **Theme Mode:** Toggle Light / Dark mode from the top bar.
- **Voice Input & Read-Aloud:** Use the microphone button (`en-IN`, `ta-IN`, `hi-IN`) inside the AI Assistant and tap **Read Aloud** on any assistant card to hear replies spoken aloud.

---

## 2. Public & Resident View (`Resident`)

No login is required to view public village transparency data, or sign in as a Resident to track household grievances and supply:
1. **Scorecard & 10 Indicators:** Inspect the Theme 4 normalized score (`/100`), star rating, Priority A/B/C status badges, and verified evidence proofs.
2. **Did Water Come Today? (Supply Check):** Submit daily water supply feedback for your ward.
3. **File a Grievance:** Report broken taps, supply disruptions, or turbid water in **Grievance Desk** and track ticket resolution status.
4. **Ask JalSetu AI:** Tap the bottom-right **Ask JalSetu AI** button to ask questions like *"What should we fix first?"*, *"Explain indicator 5"*, or ask in Tamil/Hindi/Tanglish. Residents have read-only data access.

---

## 3. Field Worker (`Field Worker`)

Sign in as a Field Worker to log ground updates:
1. **Households & Tap Status:** Verify household FHTC status (`functional`, `non_functional`, `no_connection`) and daily supply hours using masked House IDs (`GP-W01-H001`).
2. **FTK Water Quality Testing:** Log pH, turbidity, residual chlorine, TDS, and coliform results; out-of-range values trigger instant quality alerts.
3. **Geotagged Evidence & Tasks:** Complete assigned remedial tasks by uploading before/after geotagged photos (stored securely per GP with signed download URLs).
4. **Propose Updates via AI Chat:** Ask the AI Assistant to prepare a household tap update or water level entry, inspect the before/after **Confirm Card**, and click **Apply** (or **Edit** / **Cancel**).

---

## 4. Gram Panchayat Officer (`Panchayat Officer`)

GP Officers manage day-to-day village operations and Theme 4 certification:
1. **Update Indicators & Approve Tasks:** Verify field worker photo proofs, approve Water Budget (Indicator 9) with linked Gram Sabha/officer evidence, and audit logs.
2. **Bulk Onboarding & Data Import:** Open **Onboarding & Import** to download UTF-8 CSV/Excel templates for households, water sources, water bodies, public buildings, and opening billing balances. Always preview the **Dry-Run** check before committing; you can roll back any batch if needed.
3. **Insights, RWH Planner & 90-Day Roadmap:** Review gap tiers, rank public buildings by rainwater harvest potential (`Litres / ₹`), download PDF/Excel Water Budget chapters, and click **Create tasks from this plan** -> confirm task cards.
4. **PAI Export:** Under **Settings & PAI Export**, download formatted `.xlsx` and UTF-8 `.csv` workbooks matching configurable PAI portal columns.

---

## 5. Block, District & State Officers (`Oversight Dashboard`)

Higher-tier officers supervise child Gram Panchayats read-only without exposing personal resident details:
1. **Roll-Up Scorecards & Heatmap:** Compare GPs side by side, inspect indicator-by-indicator RAG status across the block/district, and identify the most common weak indicators.
2. **Fair Reporting Rules:** GPs with no submitted data show **"No data"** (never 0) and are excluded from averages. GPs inactive for >30 days are flagged **Stale**, and mandatory gaps (`IND_02`, `IND_05`, `IND_07`) highlight **Priority A Alert**.
3. **Pending GP Approvals:** Review newly registered GPs, verify their LGD codes and OTP-verified officer details, and approve or reject them.
4. **Oversight AI Assistant:** Ask questions across your block or district (e.g., *"Summarize our block's weakest indicators"*) using aggregate-only roll-up tools. Cross-block or individual household PII queries are blocked for privacy.
