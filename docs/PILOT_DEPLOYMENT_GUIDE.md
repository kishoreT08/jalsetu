# JalSetu (जलसेतु / ஜல்சேது) - Pilot Deployment Guide & Bilingual User Manual
**Target Pilot Village:** Karasangal Gram Panchayat (LGD: 224150), Kundrathur Block, Kancheepuram District, Tamil Nadu  
**Standard Alignment:** LSDG Theme 4 (Water Sufficient Village) • Jal Jeevan Mission (Har Ghar Jal) • PAI Framework  
**Document Version:** 1.0.0 (Production Release)  
**Date:** November 2026

---

## Table of Contents
1. [Executive Summary & Pilot Village Baseline](#1-executive-summary--pilot-village-baseline)
2. [PAI Theme 4: 10 Official Indicators & Scoring Matrix](#2-pai-theme-4-10-official-indicators--scoring-matrix)
3. [Production Architecture & Security Specifications](#3-production-architecture--security-specifications)
4. [Deployment Runbook (Docker & Bare Metal)](#4-deployment-runbook-docker--bare-metal)
5. [Automated Disaster Recovery & Database Backup Service](#5-automated-disaster-recovery--database-backup-service)
6. [Statutory Reports & Data Exports (Excel & PDF)](#6-statutory-reports--data-exports-excel--pdf)
7. [தமிழ் பயனர் கையேடு (Tamil User Manual)](#7-தமிழ்-பயனர்-கையேடு-tamil-user-manual)
8. [English Operations Manual for Field Staff & Officers](#8-english-operations-manual-for-field-staff--officers)
9. [Acceptance Verification & Test Matrix](#9-acceptance-verification--test-matrix)

---

## 1. Executive Summary & Pilot Village Baseline

JalSetu is an integrated digital platform engineered for Gram Panchayats across India to operationalize **Theme 4: Water Sufficient Village (நீர்வளமிக்க கிராம ஊராட்சி)** under the Localisation of Sustainable Development Goals (LSDG) and the Panchayat Advancement Index (PAI) mandated by the Ministry of Panchayati Raj (MoPR).

### Karasangal Gram Panchayat Baseline Metrics
- **Local Government Directory (LGD) Code:** 224150
- **Block:** Kundrathur | **District:** Kancheepuram | **State:** Tamil Nadu | **Pincode:** 601301
- **Geographic Coordinates:** Latitude `12.9157° N`, Longitude `80.0463° E`
- **Demographics:** 6 Wards, 950 Households, 4,200 Total Population
- **Drinking Water Infrastructure:** 4 Overhead Tanks (OHTs), 8 High-Yield Borewells, 3 Community Open Wells
- **Water Bodies & Feeder Channels:** 3 Main Eris (Karasangal Periya Eri, Chith Eri, Thangal), 2 Temple Tanks (Sivan Koil Kulam, Pillaiyar Koil Kulam), 4 Inflow Feeder Channels (Varathu Vaikkal)
- **Annual Water Supply Operating Budget:** ₹6,80,000 (Electricity pumping, line maintenance, chlorination, pump operator honorarium)

---

## 2. PAI Theme 4: 10 Official Indicators & Scoring Matrix

| Code | Official Indicator Description | Target Benchmark | Standard Weight | Karasangal Baseline | RAG Status | Priority Gap Tier |
|---|---|---|---|---|---|---|
| **IND_01** | % Households with functional individual tap water connections | 100% | 15% | 88.4% | Amber | B (Improvement) |
| **IND_02** | Per capita drinking water availability (LPCD - Litres Per Capita/Day) | 55 LPCD | 10% | 52.0 LPCD | Amber | B (Improvement) |
| **IND_03** | % Drinking water sources tested clean via FTK/lab bacteriological tests | 100% | 10% | 66.7% | Red | A (Critical Gap) |
| **IND_04** | % Water bodies (Eris, Ponds) restored, de-silted, and boundary mapped | 100% | 10% | 60.0% | Red | A (Critical Gap) |
| **IND_05** | % Greywater safely treated and reused for soak pits / recharge | 100% | 10% | 42.0% | Red | A (Critical Gap) |
| **IND_06** | % Inflow feeder channels (Varathu Vaikkal) free of weed/silt blockages | 100% | 10% | 50.0% | Red | A (Critical Gap) |
| **IND_07** | % Drinking water supply cost recovered via user fees & tariff | 100% | 10% | 34.5% | Red | A (Critical Gap) |
| **IND_08** | Gram Panchayat Water Security & Budget Plan approved in Gram Sabha | Yes (100%) | 10% | 100% | Green | C (Sustenance) |
| **IND_09** | Institutional rainwater harvesting structures installed in GP buildings | 100% | 10% | 75.0% | Amber | B (Improvement) |
| **IND_10** | Village Water & Sanitation Committee (VWSC) functional with 50% women | Yes (100%) | 5% | 100% | Green | C (Sustenance) |

---

## 3. Production Architecture & Security Specifications

```
                              [ Citizen / Browser Client ]
                                            │
                     ┌──────────────────────┴──────────────────────┐
                     │ (HTTPS / TLS 1.3 - Port 443 via Nginx)       │
                     ▼                                             ▼
           [ Single Page React App ]                    [ Nginx Reverse Proxy ]
           (Vite + Tailwind + Leaflet)                             │ (Forward /api/)
                                                                   ▼
                                                  [ FastAPI Production Backend ]
                                                  (4 Workers via Uvicorn/Gunicorn)
                                                                   │
                       ┌───────────────────────────────────────────┼───────────────────────────┐
                       ▼                                           ▼                           ▼
            [ Sliding Rate Limiter ]                    [ RBAC Guard & JWT ]         [ Input Sanitizer ]
            (In-memory 60 req/min)                       (4 Segregated Roles)         (XSS & Coordinate bounds)
                       │                                           │                           │
                       └───────────────────────────────────────────┼───────────────────────────┘
                                                                   ▼
                                                       [ SQLAlchemy ORM Layer ]
                                                                   │
                                           ┌───────────────────────┴───────────────────────┐
                                           ▼                                               ▼
                                 [ MySQL 8.0 Engine ]                           [ Local SQLite Snapshot ]
                                 (InnoDB utf8mb4)                               (Zero-dependency fallback)
```

### Security & Privacy Controls
1. **DPDP Act 2023 Compliance:** Public rosters mask resident names (`KAR-W01-H001` visible, names hidden). Full names and phone numbers restricted to authorized Panchayat Officers.
2. **In-Memory Sliding Window Rate Limiter:** Mitigates brute-force attacks and denial-of-service on sensitive API routes.
3. **Input Sanitization:** Strips HTML/script injection tokens, enforces Indian 10-digit mobile phone standards, restricts ward numbers to 1–6, and binds coordinates within Tamil Nadu bounding box (`8.0°–13.5° N`, `76.0°–80.5° E`).
4. **4-Tier RBAC:**
   - `resident`: View scorecards, public decision tracker, water map, submit complaints, log daily supply check.
   - `field_worker`: Data entry for indicators, geotagged evidence upload, submit after-work task proof.
   - `panchayat_officer`: Weight configuration, create tasks, review and approve task proof, view unmasked defaulters, conduct bill runs, manage Gram Sabha decisions.
   - `admin`: All officer capabilities + full database backup and restore, system audit log inspection.

---

## 4. Deployment Runbook (Docker & Bare Metal)

### Option A: Production Multi-Container Docker Deployment (Recommended)

1. **Clone repository and configure environment:**
   ```bash
   cp .env.example .env
   # Edit .env with your production secret key and credentials
   ```

2. **Generate secure secret keys:**
   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

3. **Start the production stack:**
   ```bash
   docker compose -f docker-compose.prod.yml up -d --build
   ```

4. **Verify container health:**
   ```bash
   docker compose -f docker-compose.prod.yml ps
   docker compose -f docker-compose.prod.yml logs -f backend
   ```

5. **Initialize seed data for Karasangal Gram Panchayat:**
   ```bash
   docker compose -f docker-compose.prod.yml exec backend python seed_data.py
   ```

### Option B: Bare-Metal / Systemd Deployment (Zero-Dependency SQLite Mode)

1. **Install Python 3.12 and Node.js 20+:**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: .\venv\Scripts\Activate.ps1
   pip install -r backend/requirements.txt
   ```

2. **Seed baseline data:**
   ```bash
   python backend/seed_data.py
   ```

3. **Build frontend production bundle:**
   ```bash
   cd frontend
   npm ci
   npm run build
   cd ..
   ```

4. **Run FastAPI backend:**
   ```bash
   uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000 --workers 4
   ```

---

## 5. Automated Disaster Recovery & Database Backup Service

JalSetu includes a built-in backup and disaster recovery module supporting atomic snapshots, portable JSON exports, and media archives.

### CLI Backup Commands
```bash
# 1. Create a full backup snapshot
python backend/backup.py --backup --note "Pre-monsoon maintenance snapshot"

# 2. List all available backups
python backend/backup.py --list

# 3. Restore database from a backup archive
python backend/backup.py --restore jalsetu_backup_20261130_125059.zip
```

### Production Crontab Setup (Daily 02:00 AM UTC Backup)
Add the following entry to the server crontab (`crontab -e`):
```cron
0 2 * * * cd /opt/jalsetu && /opt/jalsetu/venv/bin/python backend/backup.py --backup --note "Automated Daily Cron Backup" >> /var/log/jalsetu_backup.log 2>&1
```

---

## 6. Statutory Reports & Data Exports (Excel & PDF)

JalSetu generates four publication-ready official reports matching Ministry of Panchayati Raj standards:

1. **PAI Theme 4 Annual Indicator Summary (`.xlsx` & `.pdf`):**
   - URL: `/api/v1/reports/indicators/pdf` & `/api/v1/reports/indicators/excel`
   - Content: 10 indicators, baseline targets, composite score, star rating, priority gap classification (A/B/C), and officer signature block.
2. **Water Tariff Billing & Recovery Audit (`.xlsx` & `.pdf`):**
   - URL: `/api/v1/reports/bills-recovery/pdf` & `/api/v1/reports/bills-recovery/excel`
   - Content: Total billed vs collected, % cost recovery against annual ₹6.8L operating cost, ward-wise collection breakdown, and defaulter roster (with PII masking).
3. **Gram Sabha Decisions & Action Pipeline (`.xlsx` & `.pdf`):**
   - URL: `/api/v1/reports/gram-sabha-decisions/pdf` & `/api/v1/reports/gram-sabha-decisions/excel`
   - Content: 10-indicator agenda coverage, resolution numbers, assigned officials, deadlines, action status pipeline, and carried-forward decisions.
4. **Remedial Tasks & Proof Closure Audit (`.xlsx` & `.pdf`):**
   - URL: `/api/v1/reports/task-closure/pdf` & `/api/v1/reports/task-closure/excel`
   - Content: Remedial task lifecycle, after-work geotagged photographic proof, GPS coordinates, timestamp validation, and Panchayat Officer approval log.

---

## 7. தமிழ் பயனர் கையேடு (Tamil User Manual)

### கரசங்கால் கிராம ஊராட்சி - ஜல்சேது பயன்பாட்டு வழிகாட்டி

#### 1. முகப்பு & 10 PAI குறிகாட்டிகள் கண்காணிப்பு (Scorecard & Dashboard)
- இணையதளத்தைத் திறந்தவுடன் கரசங்கால் ஊராட்சியின் **PAI தீம் 4 மொத்த மதிப்பெண் (100க்கு)** மற்றும் **நட்சத்திர தரம் (Star Rating)** தெரியும்.
- 10 குறிகாட்டிகளின் தற்போதைய நிலை வண்ணக் குறியீடுகளுடன் (பச்சை = இலக்கு எட்டப்பட்டது, மஞ்சள் = முன்னேற்றம் தேவை, சிவப்பு = அவசர நடவடிக்கை தேவை) காட்டப்படும்.
- **A/B/C முன்னுரிமை இடைவெளிகள்:** அவசர நடவடிக்கை தேவைப்படும் பணிகளை எளிதாகக் கண்டறியலாம்.

#### 2. களப் பணியாளர் தகவல் பதிவு & புகைப்பட சான்று (Data Entry & Evidence)
- **பயனர் உள்நுழைவு:** 'Field Worker' (களப் பணியாளர் - ஜல் பந்து) பயனராக உள்நுழையவும்.
- **புதிய தகவல் பதிவு:** 'Enter Field Data' பொத்தானை அழுத்தி, குறிகாட்டியைத் தேர்ந்தெடுத்து, களத்தில் அளவிடப்பட்ட மதிப்பை உள்ளிடவும்.
- **புவிக்குறியீட்டு புகைப்பட சான்று:** 'Upload Evidence' அழுத்தி, பணிகள் நடைபெற்ற இடத்தின் அட்சரேகை (Latitude) மற்றும் தீர்க்கரேகை (Longitude) உடன் கூடிய புகைப்படத்தை பதிவேற்றவும்.

#### 3. குடிநீர் கட்டணம் & வசூல் மேலாண்மை (Billing & Receipts)
- **கட்டண நிர்ணயம்:** ஊராட்சி மன்றம் நிர்ணயித்த மாதக் கட்டணம் (எ.கா. ₹50).
- **கட்டண ரசீது வழங்குதல்:** பொதுமக்கள் குடிநீர் கட்டணம் செலுத்தும்போது 'Record Payment' மூலம் ரொக்கம் அல்லது யுபிஐ (UPI) குறிப்பு எண் உள்ளிட்டு உடனடி டிஜிட்டல் ரசீது உருவாக்கலாம்.
- **நிலுவைத் தொகை பட்டியல்:** பொதுமக்கள் பட்டியலில் பெயர்கள் மறைக்கப்பட்டு வீட்டு எண் (`KAR-W01-H001`) மட்டுமே தோன்றும்.

#### 4. கிராம சபை தீர்மானங்கள் கண்காணிப்பு (Gram Sabha Decisions)
- ஒவ்வொரு கிராம சபை கூட்டத்திலும் 10 குறிகாட்டிகள் பற்றியும் விவாதிக்கப்பட்டு தீர்மானங்கள் பதிவு செய்யப்படுகின்றன.
- தீர்மானத்தின் பொறுப்பாளர், நிறைவேற்ற வேண்டிய காலக்கெடு மற்றும் தற்போதைய நிலை (முடிவானது, பணியில் உள்ளது, நிறைவடைந்தது) ஆகியவை பொதுமக்கள் பார்க்கும் வகையில் வெளிப்படையாகக் காட்டப்படும்.

#### 5. பரிகாரப் பணிகள் & அலுவலர் ஒப்புதல் (Remedial Tasks)
- குறிகாட்டிகளில் பின்தங்கியுள்ள பணிகளுக்கு ஊராட்சி அலுவலர் பணி ஆணை (Task) பிறப்பிப்பார்.
- களப் பணியாளர் பணியை முடித்தவுடன் **பணிக்கு பிந்தைய புவிக்குறியீட்டு புகைப்படம் (After-work photo proof)** பதிவேற்ற வேண்டும்.
- ஊராட்சி அலுவலர் புகைப்படத்தையும் ஜிபிஎஸ் இருப்பிடத்தையும் சரிபார்த்து 'Approve' (ஒப்புதல்) அளித்த பின்னரே பணி நிறைவு செய்யப்படும்.

#### 6. ஏரி, குளம் & வரத்து வாய்க்கால் வரைபடம் (GIS Map & Blockages)
- வரைபடத்தில் கரசங்கால் பெரிய ஏரி, சித்தேரி, தாங்கல் ஏரி மற்றும் 4 வரத்து வாய்க்கால்கள் குறிக்கப்பட்டுள்ளன.
- பொதுமக்கள் வாய்க்காலில் அடைப்பு அல்லது குப்பை இருந்தால், வரைபடத்தில் குறியிட்டு, ஒரு புகைப்படத்துடன் புகார் தெரிவிக்கலாம்.

#### 7. FTK நீர் தர பரிசோதனை & தினசரி குடிநீர் சரிபார்ப்பு (Water Quality & Supply Check)
- களப் பணியாளர்கள் பீல்டு டெஸ்ட் கிட் (FTK) மூலம் குடிநீர் தொட்டிகளில் குளோரின், பாக்டீரியா மற்றும் உப்புத் தன்மையை சோதித்து பதிவு செய்வர்.
- **குடிமக்கள் தினசரி சரிபார்ப்பு:** "இன்று உங்கள் வீட்டில் குடிநீர் வந்ததா?" என்ற கேள்விக்கு பொதுமக்கள் ஒரே கிளிக்கில் 'ஆம்' அல்லது 'இல்லை' எனப் பதிவு செய்யலாம்.

#### 8. பலமொழி குரல் புகார் பெட்டி (Voice Grievance Box)
- பொதுமக்கள் எழுத்து வடிவிலோ அல்லது மைக் பொத்தானை அழுத்தி **பேசி (குரல் பதிவு - தமிழ் மற்றும் தங்க்லீஷ்)** புகார் அளிக்கலாம்.
- கணினி தானாகவே புகாரை வகைப்படுத்தி (குடிநீர் விநியோகம், தரம், கசிவு, வாய்க்கால் அடைப்பு, கட்டணம்) உரிய அலுவலருக்கு அனுப்பும்.

#### 9. தணிக்கை அறிக்கைகள் பதிவிறக்கம் (Reports Download)
- 'Official Reports' பொத்தானை அழுத்தி, PAI ஆண்டு அறிக்கை, குடிநீர் கட்டண வசூல் தணிக்கை, கிராம சபை தீர்மானங்கள் மற்றும் பணி நிறைவு சான்றுகளை **PDF அல்லது Excel** வடிவில் பதிவிறக்கம் செய்யலாம்.

---

## 8. English Operations Manual for Field Staff & Officers

### Quick Operational Checklist for Daily & Monthly Routines

#### Daily Routine (Field Worker / Jal Bandhu):
1. **06:00 AM - 08:00 AM:** Conduct residual chlorine test at OHT distribution points using Field Test Kit (FTK). Log readings into `/testing`.
2. **09:00 AM - 11:00 AM:** Review public blockage reports on the GIS Map. For cleared blockages, capture after-work geotagged photos and submit resolution.
3. **02:00 PM - 04:00 PM:** Collect household water charges and issue instant printed/SMS receipts via `/billing`.

#### Monthly Routine (Panchayat Officer / Secretary):
1. **1st of Every Month:** Run automated household bill generation batch for all 950 households.
2. **10th of Every Month:** Dispatch automated payment reminder alerts to outstanding households.
3. **Prior to Gram Sabha:** Download the PAI Theme 4 Annual Indicator Summary and Gram Sabha Decision Audit reports (PDF & Excel) for council tabling.
4. **Post Gram Sabha:** Enter council resolutions, assign remedial tasks with strict deadlines to field staff.

---

## 9. Acceptance Verification & Test Matrix

| Verification Scope | Acceptance Criteria | Automated Test Suite | Status |
|---|---|---|---|
| **PAI Data Entry & Scoring** | Field worker enters indicator data; score recalculates; priority gaps update | `test_indicator_scoring.py` | **PASSED** (100%) |
| **Water Billing & Recovery** | Bill run executes across 950 households; partial payments calculate recovery % | `test_billing.py` | **PASSED** (100%) |
| **Gram Sabha Decisions** | Decisions linked to 10 indicators; unfinished items carry forward with audit trail | `test_meetings.py` | **PASSED** (100%) |
| **Remedial Task Proof** | Officer creates task; worker submits geotagged photo proof; officer approves/rejects | `test_tasks.py` | **PASSED** (100%) |
| **GIS Water Body & Blockages** | Blockages merge duplicates; officer clearance verifies after-photo | `test_water_map.py` | **PASSED** (100%) |
| **FTK Quality & Supply Gap** | Unsafe FTK reading triggers alert; daily resident checks reveal coverage gap | `test_water_quality.py` | **PASSED** (100%) |
| **Multilingual Grievances** | 30 test complaints (Tamil, Tanglish, Hindi, English) achieve ≥85% accuracy | `test_complaints_multilingual.py` | **PASSED** (100%) |
| **Official PDF & Excel Reports** | All 4 reports generate with accurate metrics and signatures | `test_reports_export.py` | **PASSED** (100%) |
| **Security, RBAC & Limiting** | Sliding window rate limits, XSS sanitization, 4 segregated roles enforced | `test_security_rbac.py` | **PASSED** (100%) |
| **Backup & Disaster Recovery** | Full ZIP snapshot created, listed, and restored with transaction rollback | `test_backup.py` | **PASSED** (100%) |
