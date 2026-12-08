import asyncio
from contextlib import asynccontextmanager
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.core.database import Base, engine, SessionLocal
from app.core.rate_limiter import RateLimitMiddleware
from app.models.models import Indicator
from app.api import auth, indicators, households, assets, water_tests, grievances, audit, reports, evidence, billing, meetings, tasks, water_assets, supply_checks, ai, insights, gp_public, admin_gps, rollup, onboarding, imports, settings as settings_api

# Create tables if not existing
Base.metadata.create_all(bind=engine)


def ensure_database_seeded():
    """Populate Karasangal GP baseline seed data if the database is empty (e.g. fresh Vercel /tmp DB)."""
    db = SessionLocal()
    try:
        if db.query(Indicator).count() == 0:
            from seed_data import seed
            seed()
    except Exception:
        # Ignore startup race conditions across concurrent workers
        pass
    finally:
        db.close()


ensure_database_seeded()


async def _periodic_rollup_scheduler():
    """Scheduled background refresh of Theme 4 precomputed roll-up summaries."""
    interval = max(60, int(settings.ROLLUP_REFRESH_INTERVAL_SECONDS or 900))
    while True:
        await asyncio.sleep(interval)
        db = SessionLocal()
        try:
            from app.services.rollup_service import refresh_all_rollup_summaries
            refresh_all_rollup_summaries(db)
        except Exception:
            pass
        finally:
            db.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    task = None
    is_serverless = bool(os.environ.get("VERCEL") or os.environ.get("PYTEST_CURRENT_TEST"))
    if not is_serverless:
        task = asyncio.create_task(_periodic_rollup_scheduler())
    try:
        yield
    finally:
        if task is not None:
            task.cancel()


app = FastAPI(
    title=settings.PROJECT_NAME,
    description=settings.PROJECT_DESCRIPTION,
    version=settings.VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Rate limiting middleware
app.add_middleware(RateLimitMiddleware)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # Allow all for local dev & testing
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API Routers
app.include_router(auth.router, prefix=f"{settings.API_V1_STR}/auth", tags=["Authentication"])
app.include_router(indicators.router, prefix=f"{settings.API_V1_STR}/indicators", tags=["PAI Theme 4 Indicators"])
app.include_router(households.router, prefix=f"{settings.API_V1_STR}/households", tags=["Households Directory"])
app.include_router(assets.router, prefix=f"{settings.API_V1_STR}/assets", tags=["Water Assets Map"])
app.include_router(water_assets.router, prefix=f"{settings.API_V1_STR}/water-assets", tags=["Water Assets, Feeder Channels & Blockages"])
app.include_router(water_tests.router, prefix=f"{settings.API_V1_STR}/water-tests", tags=["FTK Water Quality Testing"])
app.include_router(grievances.router, prefix=f"{settings.API_V1_STR}/grievances", tags=["Citizen Grievances"])
app.include_router(evidence.router, prefix=f"{settings.API_V1_STR}/evidence", tags=["Geotagged Evidence"])
app.include_router(audit.router, prefix=f"{settings.API_V1_STR}/audit", tags=["Audit Logs"])
app.include_router(reports.router, prefix=f"{settings.API_V1_STR}/reports", tags=["Reports & Water Budget"])
app.include_router(billing.router, prefix=f"{settings.API_V1_STR}/billing", tags=["Water Billing & Revenue"])
app.include_router(meetings.router, prefix=f"{settings.API_V1_STR}/meetings", tags=["Gram Sabha & Decision Tracker"])
app.include_router(tasks.router, prefix=f"{settings.API_V1_STR}/tasks", tags=["Remedial Tasks & Proof Approvals"])
app.include_router(supply_checks.router, prefix=f"{settings.API_V1_STR}/supply-checks", tags=["Resident Daily Supply & Coverage Gap"])
app.include_router(ai.router, prefix="/api/ai", tags=["AI Assistant"])
app.include_router(ai.router, prefix=f"{settings.API_V1_STR}/ai", tags=["AI Assistant (v1)"])
app.include_router(insights.router, prefix="/api/insights", tags=["AI Insights & Planners"])
app.include_router(insights.router, prefix=f"{settings.API_V1_STR}/insights", tags=["AI Insights & Planners (v1)"])
app.include_router(gp_public.router, prefix=f"{settings.API_V1_STR}", tags=["Multi-GP Public Routes"])
app.include_router(admin_gps.router, prefix=f"{settings.API_V1_STR}/admin", tags=["Multi-GP Admin Management"])
app.include_router(rollup.router, prefix=f"{settings.API_V1_STR}/rollup", tags=["Multi-Panchayat Roll-Ups"])
app.include_router(onboarding.router, prefix=f"{settings.API_V1_STR}/onboarding", tags=["Phase M3 GP Onboarding & LGD"])
app.include_router(imports.router, prefix=f"{settings.API_V1_STR}/import", tags=["Phase M3 Bulk Data Import"])
app.include_router(settings_api.router, prefix=f"{settings.API_V1_STR}/settings", tags=["Phase M4 Settings, Localization & PAI Export"])

@app.get("/")
def root():
    return {
        "app": "JalSetu",
        "tagline": "Multi-Panchayat PAI Theme 4 Water Sufficiency Platform",
        "status": "healthy",
        "docs": "/docs",
        "version": settings.VERSION
    }

@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.get(f"{settings.API_V1_STR}/health/metrics")
def v1_health_metrics():
    from app.api.reports import api_health_metrics
    db = SessionLocal()
    try:
        return api_health_metrics(db=db)
    finally:
        db.close()

@app.get("/api/v1/health")
def api_v1_health_check():
    return {"status": "ok", "app": "JalSetu", "version": settings.VERSION}
