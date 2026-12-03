# Phase 9B Implementation Notes — Deterministic Insights, RWH Planner, Water Budget & 90-Day Plan

## 1. Key Principle Enforced
**All numerical calculations live in tested Python code (`backend/app/services/insights_calculators.py`).**  
The Phase 9A `AIProvider` is strictly optional and used only to polish narrative summaries around pre-computed metrics—never to perform arithmetic or fabricate numbers. Every recommendation includes a `"data_used"` trace list and an explicit `"AI suggestion, verify"` label.

---

## 2. Deliverables Added / Updated

| Deliverable | File Path | Details |
|---|---|---|
| **Indicator Playbooks** | `backend/app/data/indicator_playbooks.json` | Configurable gap thresholds (`A < 60%`, `B = 60–84.9%`, `C >= 85%`) + causes, actions, roles, timelines, risks, and funding routes tagged *"verify eligibility with the Block office"* for all 10 PAI indicators |
| **RWH & Cost Config** | `backend/app/data/rwh_config.json` | Roof-type runoff coefficients, structure sizing rules, approximate cost ranges, and rainfall source disclaimers |
| **New DB Models** | `backend/app/models/models.py` | `PublicBuilding` (nullable roof/yard dimensions for missing-data detection) & `WaterBudgetApproval` (Officer + Evidence gate for Indicator 9) |
| **Calculation Engines** | `backend/app/services/insights_calculators.py` | Pure functions for gap tiers, missing-data detection, RWH litres & Litres/INR ranking, water level trends, 3-scenario monthly water budget, indicator advisor, and 90-day milestones |
| **Exports (PDF & Excel)** | `backend/app/services/insights_export_service.py` | `generate_water_budget_excel`, `generate_water_budget_pdf`, `generate_implementation_plan_pdf` |
| **Phase 9B REST API** | `backend/app/api/insights.py` | Mounted at `/api/insights/*` and `/api/v1/insights/*` |
| **Frontend Integration** | `frontend/src/components/AIInsightsView.jsx`, `frontend/src/components/WaterBudgetView.jsx` | Interactive Advisor + confirmable task proposals, ranked RWH table, 90-Day Plan, 3-scenario Water Budget charts/tables, PDF/Excel downloads, Officer approval gate |
| **Automated Tests** | `backend/tests/test_phase9b_insights.py` | Hand-calculated verification of `100 x 900 x 0.8 = 72,000 L/yr`, tier boundaries `60`/`85`, deficit months, missing inputs, falling water level recharge priority, and approval gate |

---

## 3. Endpoints Added
- `GET /api/insights/missing-data`
- `GET /api/insights/indicator-advisor/{indicator_ref}`
- `POST /api/insights/indicator-advisor/{indicator_ref}/propose-tasks` *(outputs Phase 9A confirmable pending actions)*
- `GET /api/insights/rwh-planner`
- `PUT /api/insights/rwh-planner/rainfall`
- `PUT /api/insights/rwh-planner/buildings/{building_code}`
- `GET /api/insights/water-budget-generator` & `POST /api/insights/water-budget-generator`
- `POST /api/insights/water-budget-generator/approve` *(rejects without `evidence_id`)*
- `GET /api/insights/water-budget-generator/pdf` & `/excel`
- `GET /api/insights/implementation-plan` & `/propose-tasks` & `/pdf`
