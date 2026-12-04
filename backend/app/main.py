from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.core.database import Base, engine, SessionLocal
from app.core.rate_limiter import RateLimitMiddleware
from app.models.models import Indicator
from app.api import auth, indicators, households, assets, water_tests, grievances, audit, reports, evidence, billing, meetings, tasks, water_assets, supply_checks, ai, insights, gp_public, admin_gps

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

app = FastAPI(
    title=settings.PROJECT_NAME,
    description=settings.PROJECT_DESCRIPTION,
    version=settings.VERSION,
    docs_url="/docs",
    redoc_url="/redoc"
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

@app.get("/api/v1/health")
def api_v1_health_check():
    return {"status": "ok", "app": "JalSetu", "version": settings.VERSION}
