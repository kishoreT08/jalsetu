# JalSetu (जलसेतु / ஜல்சேது)
**Smart Water Governance & PAI Theme 4 Tracking Platform for Gram Panchayats**

> **Pilot Village:** Karasangal Gram Panchayat, Kundrathur Block, Kancheepuram District, Tamil Nadu (PIN: 601301)  
> **Theme Focus:** Panchayat Advancement Index (PAI) Theme 4 — "Water Sufficient Panchayat" under Localisation of Sustainable Development Goals (LSDG)

---

## 🌟 Overview & Key Highlights

**JalSetu** is a production-grade web platform specifically designed for Gram Panchayats in India to monitor, score, and improve their water security indicators aligned with the **Jal Jeevan Mission (JJM)**, **Swachh Bharat Mission (Grameen)**, and **LSDG Theme 4**.

### 1. The 10 Core PAI Theme 4 Indicators
1. **MGNREGS NRM Spend %** (Natural Resource Management spend on water conservation, pond desilting, check dams — target ≥ 65%)
2. **Households with Functional Tap Water %** (Tap connections / Total households — target 100%)
3. **Public Buildings with Rainwater Harvesting %** (Schools, Anganwadis, GP Office with RWH / Total public buildings — target 100%)
4. **Water Bodies Desilted / Repaired %** (Ponds, eris, ooranis revived in last 3 years / Total water bodies — target 100%)
5. **100% FTK Testing of Drinking Water Sources** (Chemical & bacteriological Field Test Kit testing / Total drinking water sources)
6. **15th Finance Commission Tied Fund on Drinking Water %** (Tied grant spent on water supply & sanitation / Total tied grant — target ≥ 50%)
7. **Har Ghar Jal Certified** (Gram Sabha resolution & validation of 100% FHTC tap coverage)
8. **ODF Plus Status (SBM-G)** (Certified Model / Aspiring status with greywater soak pits)
9. **Water Budgeting Done & Approved** (Annual community demand vs supply water security plan approved by Gram Sabha)
10. **VWSC Functional** (Village Water & Sanitation Committee active with ≥ 50% women members and regular meetings)

### 2. Configurable Scoring Engine
Because official PAI indicator weights are unverified and subject to state/district tuning, Panchayat Officers and Admins can configure weights in real-time. The platform dynamically recalculates the composite score (0–100) and assigns an LSDG star tier (e.g. *5-Star: Harit Jal Panchayat*).

### 3. Citizen Privacy & Open Transparency Shield
- **Public & Villager View:** Public transparency is maintained across all 10 indicators, water quality statuses, and budgets. In the household directory, **House IDs** (e.g. `KAR-W01-H001`) are visible, while citizen personal names are strictly **masked** (e.g. `K* M*****n`).
- **Officer View:** Panchayat Officers and Admins see unmasked names for administrative verification, grievance resolution, and Har Ghar Jal certification.
- **Auditability:** Every change is recorded in an immutable `audit_logs` table (who, action, old value, new value, timestamp, IP).

### 4. Low-Literacy Usability & Trilingual Support
- **Web Speech API:** One-tap **Voice Read-Aloud (Text-to-Speech)** and **Speech-to-Text Voice Dictation** for grievance reporting in English, Tamil, and Hindi.
- **Languages:** Full `react-i18next` localized translations:
  - English (`en`)
  - Tamil (`ta` - தமிழ்) — pilot village local language
  - Hindi (`hi` - हिन्दी) — national LSDG standard
- **Accessibility:** Big icon touch targets (≥ 52px), high-contrast visual indicators, light and dark themes.

---

## 🛠️ Tech Stack

- **Frontend:** React 18, Vite, Tailwind CSS v4, Leaflet + OpenStreetMap (`react-leaflet`), `react-i18next`, `lucide-react`, Web Speech API.
- **Backend:** FastAPI (Python 3.12+), SQLAlchemy 2.0, Pydantic v2, JWT Auth (`python-jose`, `bcrypt`).
- **Database & Migrations:** MySQL with Alembic migrations (`backend/alembic/versions/001_initial_schema.py`) and zero-setup SQLite fallback (`jalsetu.db`).
- **Testing:** `pytest` (backend unit & API testing) + `Playwright` (frontend E2E testing).

---

## 🚀 Quickstart Guide

### 1. Prerequisites
- Python 3.10+
- Node.js 18+ and npm

### 2. Backend Setup
```powershell
# Navigate to project root
cd "c:\Users\kishore\Desktop\New folder"

# Activate virtual environment
.\venv\Scripts\Activate.ps1

# Seed sample pilot data for Karasangal GP
python backend\seed_data.py

# Start FastAPI server
uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```
- API Documentation (Swagger UI): [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- API ReDoc: [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)

### 3. Frontend Setup
```powershell
cd frontend
npm install
npm run dev -- --port 5173
```
- Open browser at: [http://127.0.0.1:5173](http://127.0.0.1:5173)

---

## 👥 Demo User Credentials (One-Click Role Switching)

A convenient demo switcher is located directly in the top navbar:

| Role | Username | Password | Persona & Privileges |
|---|---|---|---|
| **Resident (Villager)** | `resident_karasangal` | `password123` | Public transparency portal, masked citizen privacy (`K* M*****n`), voice assistant, leak grievance reporting |
| **Field Worker** | `worker_karasangal` | `password123` | S. Selvam (Pump Operator / Jal Bandhu) — log FTK water quality tests, inspect assets, resolve leak tickets |
| **Panchayat Officer** | `officer_karasangal` | `password123` | R. Karpagam (Panchayat Secretary) — verify indicator metrics, view unmasked names, approve Gram Sabha resolution |
| **District Admin** | `admin_karasangal` | `password123` | Kundrathur BDO / Collectorate — configure indicator scoring weights, review system audit trail |

---

## 🧪 Automated Test Suites

### 1. Backend Pytest Suite (21 tests)
Runs unit and integration tests covering JWT auth, scoring engine, configurable weights, privacy masking, FTK testing, grievances, and water budget.
```powershell
.\venv\Scripts\pytest backend\tests -v
```
**Result:** `21 passed in 8.66s`

### 2. Frontend Playwright E2E Suite (5 tests)
Runs browser automation tests across homepage loading, trilingual switching (EN/TA/HI), privacy masking verification, Leaflet map rendering, and citizen grievance ticket generation.
```powershell
cd frontend
npx playwright test
```
**Result:** `5 passed in 13.5s`

---

## 📁 Repository Structure

```
├── PROJECT_CONTEXT.md              # Context specification and pilot village details
├── README.md                       # Comprehensive platform documentation
├── backend\
│   ├── alembic\                    # Alembic migration scripts
│   │   └── versions\
│   │       └── 001_initial_schema.py
│   ├── alembic.ini
│   ├── app\
│   │   ├── api\                    # FastAPI API endpoints
│   │   │   ├── auth.py             # JWT login, register, me, demo-users
│   │   │   ├── indicators.py       # 10 indicators, metrics, weights, history
│   │   │   ├── households.py       # Masked/unmasked household directory
│   │   │   ├── assets.py           # Water assets map inventory
│   │   │   ├── water_tests.py      # FTK quality testing logs & JJM status
│   │   │   ├── grievances.py       # Citizen leak reporting & resolution
│   │   │   ├── audit.py            # Immutable audit trail inspection
│   │   │   └── reports.py          # Gram Sabha resolution & Water budget
│   │   ├── core\                   # Config, security, DB engine
│   │   ├── models\                 # SQLAlchemy normalized schema
│   │   ├── schemas\                # Pydantic v2 schemas
│   │   ├── services\               # Scoring engine & audit services
│   │   └── main.py                 # FastAPI application
│   ├── seed_data.py                # Realistic Karasangal GP seed data
│   ├── requirements.txt            # Python dependencies
│   └── tests\                      # Pytest test suite
└── frontend\
    ├── e2e\                        # Playwright E2E test specs
    ├── src\
    │   ├── components\             # UI views & accessible widgets
    │   │   ├── Navbar.jsx          # Tiranga accent, language & role switcher
    │   │   ├── ScorecardBanner.jsx # Composite score gauge & star rating
    │   │   ├── IndicatorCard.jsx   # 10 indicators with TTS read-aloud
    │   │   ├── IndicatorDetailModal.jsx # Monthly history & officer verification
    │   │   ├── WeightConfigModal.jsx    # Real-time weight configuration
    │   │   ├── WaterMap.jsx        # Leaflet + OpenStreetMap interactive map
    │   │   ├── HouseholdsView.jsx  # Privacy shield & connection lookup
    │   │   ├── WaterTestingView.jsx# FTK testing form & water safety preview
    │   │   ├── WaterBudgetView.jsx # Demand vs supply balance sheet
    │   │   ├── GrievanceView.jsx   # Voice-enabled complaint submission
    │   │   ├── AuditLogView.jsx    # Regulatory audit trail table
    │   │   └── GramSabhaReportModal.jsx # Formal resolution export
    │   ├── context\                # Auth & Theme contexts
    │   ├── i18n\                   # English, Tamil, Hindi translation dictionaries
    │   ├── utils\                  # Web Speech API (TTS & Voice recognition)
    │   ├── App.jsx                 # Main application view
    │   └── index.css               # Tailwind CSS & theme tokens
    ├── package.json
    ├── tailwind.config.js
    └── vite.config.js
```
