# PROJECT CONTEXT: JalSetu (जलसेतु / ஜல்சேது)
**Smart Water Governance & PAI Theme 4 Tracking Platform for Gram Panchayats**

## 1. Pilot Panchayat Information
- **Gram Panchayat (GP):** Karasangal GP
- **Block:** Kundrathur Block
- **District:** Kancheepuram
- **State:** Tamil Nadu, India
- **Focus Area:** Panchayat Advancement Index (PAI) Theme 4 — "Water Sufficient Panchayat" under Localisation of Sustainable Development Goals (LSDG).

---

## 2. Technical Stack
- **Frontend:** React 18 / Vite / Tailwind CSS
- **Interactive Geospatial:** Leaflet + OpenStreetMap (Water sources, overhead tanks, tap connections, RWH structures)
- **Internationalization (i18n):** `react-i18next` supporting **English (en)**, **Tamil (ta - தமிழ்)**, and **Hindi (hi - हिन्दी)**
- **Low-literacy Features:** Web Speech API for voice queries and read-aloud (TTS), intuitive high-contrast icon buttons, simplified visual metrics
- **Backend:** FastAPI (Python 3.12+), Pydantic v2, SQLAlchemy 2.0
- **Database & Migrations:** MySQL 8+ with Alembic migrations (with automatic SQLite fallback for zero-dependency local development/testing)
- **Authentication & Security:** JWT Auth (HMAC-SHA256), Role-Based Access Control (RBAC), password hashing (bcrypt/argon2)
- **Testing:** Backend unit & API testing with `pytest`, Frontend E2E / browser flows with `playwright`

---

## 3. The 10 PAI Theme 4 Indicators (Water Sufficient Panchayat)
Every indicator is tracked as **Numerator / Denominator** (or **Yes / No** status with qualitative evidence/dates), with timestamped historical audit logs:

1. **MGNREGS NRM Spend %**:
   - Spend on Natural Resource Management (water harvesting, pond renovation, check dams) vs total MGNREGS expenditure.
2. **Households with Functional Tap Water %**:
   - Total households with tap connections / Total households in GP.
3. **Public Buildings with Rainwater Harvesting (RWH) %**:
   - Schools, Anganwadis, Panchayat Office, Health sub-centers with functional RWH / Total public buildings.
4. **Water Bodies Desilted & Repaired %**:
   - Ponds, eris, ooranis, and temple tanks desilted or revived in the past 3 years / Total water bodies.
5. **100% FTK (Field Test Kit) Testing of Drinking Water Sources**:
   - Drinking water sources tested using chemical & bacteriological Field Test Kits per cycle / Total drinking water sources.
6. **15th Finance Commission Tied Fund for Water & Sanitation %**:
   - Tied grant utilized on drinking water supply, rainwater harvesting & water recycling (target ≥ 50%) / Total 15th FC tied grant allocation.
7. **Har Ghar Jal Certified**:
   - Gram Sabha resolution and certified status of 100% tap water coverage (Yes/No with Gram Sabha date and certification certificate link).
8. **ODF Plus Status (Open Defecation Free Plus)**:
   - GP certified under Swachh Bharat Mission Grameen (Aspiring, Rising, or Model category / Yes/No).
9. **Water Budgeting Prepared & Approved**:
   - Annual community water security plan and water budgeting approved by Gram Sabha (Yes/No with annual demand vs supply balance sheet).
10. **VWSC (Village Water & Sanitation Committee) Functional**:
    - Functional VWSC with monthly meetings, active maintenance bank account, and at least 50% women representation (Yes/No with meeting registers and member composition).

### Configurable Scoring Weights
Because official PAI indicator weights can be tuned by state/central Panchayati Raj guidelines, the platform provides a **Configurable Scoring Engine** allowing Panchayat Officers and Admins to customize weights (default summing to 100) and evaluate overall GP readiness score and Star Rating (e.g. Bronze, Silver, Gold, Harit Jal GP).

---

## 4. User Roles & Access Control
1. **Resident (Public Citizen):**
   - Public Village Transparency Portal: Real-time GP score, live water supply schedule, water quality status.
   - **Privacy Shield:** Only anonymized House IDs (e.g., `KAR-W02-H045`) are shown; citizen personal names are strictly masked.
   - Accessibility: Big icon navigation, voice search, one-click read-aloud TTS in Tamil, Hindi, and English.
   - Resident Grievance / Request submission (e.g., tap leak, pipeline burst, water shortage) with tracking ticket ID.
2. **Field Worker (Jal Bandhu / Pump Operator / ASHA / VWSC Member):**
   - Mobile-first field inspection interface.
   - Log water test results (FTK kit: pH, turbidity, chlorine, nitrates, coliform bacteria).
   - Update water supply status, log pipeline maintenance, verify tap connections.
3. **Panchayat Officer (Panchayat Secretary / President / BDO):**
   - Full GP administrative control & verification.
   - View unmasked citizen records and household directories.
   - Review and approve field worker test submissions and grievance resolutions.
   - Generate official Gram Sabha & PAI reports, edit indicator metrics.
4. **Admin (District / System Administrator):**
   - Manage user accounts, role delegations, and GP structural metadata.
   - Configure indicator scoring weights, audit logs inspection, database backups.

---

## 5. Architectural & Design Principles
- **Transparency with Citizen Privacy:** Full public visibility of all village water assets, budgets, and testing without compromising resident privacy.
- **Auditability:** Every metric change, data entry, and approval is logged in an immutable `audit_logs` table (who, what, old value, new value, timestamp).
- **Usability for Low-Literacy Villagers:** Intuitive visual status icons (green check, red alert, blue drop), high-contrast touch targets, one-tap voice input & audio playback.
- **Design Aesthetic:** Jal Jeevan Mission official style with a modern clean palette (deep blue `#0284c7`, teal water `#0f766e`, vibrant tricolour saffron/green accents, accessible contrast WCAG AAA compliant, Dark/Light theme).
- **Extensible & Production Ready:** Clean separation of concerns (API routers, services, models, schemas), comprehensive seed data for Karasangal GP, and test suites.
