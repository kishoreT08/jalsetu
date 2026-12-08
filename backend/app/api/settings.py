"""
Phase M4 API Router (/api/v1/settings/...):
- Hierarchical Versioned Settings (global -> state -> gp) + Audit History
- Data-Driven Theme 4 Indicator Catalog (JSON reloadable without code changes)
- Configurable PAI Portal Export (Excel .xlsx & UTF-8 CSV + editable column mapping)
- Multilingual Translation Overrides & Machine-Review Tracking
- Future External Integration Stubs (PAI, JJM IMIS, MGNREGS — explicitly stub-only)
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
import json

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.core.tenant import TenantContext, get_tenant_context, require_authenticated_tenant
from app.models.models import Indicator, ScopedSettingVersion, TranslationOverride, User
from app.services.audit_service import log_audit_event
from app.services.integration_stubs import list_integration_stubs, run_integration_stub_dry_run
from app.services.pai_export_service import generate_pai_export_csv, generate_pai_export_excel
from app.services.settings_service import (
    list_settings_history,
    list_translation_overrides,
    load_indicator_definitions_json,
    load_pai_export_mapping_json,
    resolve_effective_settings,
    sync_indicators_from_json,
    update_scoped_settings,
    upsert_translation_override,
)

router = APIRouter()


class ScopeSettingsUpdateRequest(BaseModel):
    scope_level: str = Field(..., pattern="^(global|state|gp)$")
    scope_id: int = Field(default=0, ge=0)
    settings_patch: Dict[str, Any] = Field(...)
    change_reason: str = Field(default="Updated scoped configuration", min_length=3, max_length=255)
    effective_from: Optional[datetime] = None


class TranslationOverrideRequest(BaseModel):
    language_code: str = Field(..., min_length=2, max_length=16)
    scope_level: str = Field(default="global", pattern="^(global|state|gp)$")
    scope_id: int = Field(default=0, ge=0)
    translation_key: str = Field(..., min_length=1, max_length=120)
    translated_text: str = Field(..., min_length=1)
    is_machine_generated: bool = False


class PAIMappingUpdateRequest(BaseModel):
    scope_level: str = Field(default="global", pattern="^(global|state|gp)$")
    scope_id: int = Field(default=0, ge=0)
    mapping_version: str = Field(default="pai-export-map-custom")
    disclaimer: Optional[str] = None
    columns: List[Dict[str, str]] = Field(..., min_length=1)


@router.get("/effective")
def get_effective_settings_endpoint(
    gp_id: Optional[int] = Query(None),
    state_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Returns merged Global -> State -> GP effective settings and per-field provenance."""
    target_gp = gp_id if (gp_id and gp_id == tenant.gp_id) else tenant.gp_id
    if state_id and not gp_id:
        return resolve_effective_settings(db, gp_id=None, state_id=state_id)
    return resolve_effective_settings(db, gp_id=target_gp, state_id=state_id)


@router.get("/scope")
def inspect_scope_settings(
    scope_level: str = Query(..., pattern="^(global|state|gp)$"),
    scope_id: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["panchayat_officer", "state_admin", "admin", "super_admin"])),
):
    """Returns effective merged view AND raw override dictionary for a specific scope level."""
    s_id = 0 if scope_level == "global" else scope_id
    eff = resolve_effective_settings(
        db,
        gp_id=s_id if scope_level == "gp" else None,
        state_id=s_id if scope_level == "state" else None,
    )
    active_override = (
        db.query(ScopedSettingVersion)
        .filter(
            ScopedSettingVersion.scope_level == scope_level,
            ScopedSettingVersion.scope_id == s_id,
            ScopedSettingVersion.is_active == True,
        )
        .order_by(ScopedSettingVersion.version.desc())
        .first()
    )
    return {
        "scope_level": scope_level,
        "scope_id": s_id,
        "effective": eff["effective"],
        "provenance": eff["provenance"],
        "versions": eff["versions"],
        "raw_override": active_override.settings_json if active_override else {},
    }


@router.put("/scope")
def save_scope_settings(
    payload: ScopeSettingsUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["panchayat_officer", "state_admin", "admin", "super_admin"])),
):
    """Saves a new versioned override at Global / State / GP level with AuditLog entry."""
    return update_scoped_settings(
        db=db,
        caller=current_user,
        scope_level=payload.scope_level,
        scope_id=payload.scope_id,
        patch=payload.settings_patch,
        change_reason=payload.change_reason,
        effective_from=payload.effective_from,
    )


@router.get("/history")
def get_scope_settings_history(
    scope_level: str = Query(..., pattern="^(global|state|gp)$"),
    scope_id: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["panchayat_officer", "state_admin", "block_officer", "district_officer", "admin", "super_admin"])),
):
    return list_settings_history(db, scope_level, scope_id)


# ==================== INDICATOR DEFINITIONS JSON LOADER ====================


@router.get("/indicators/catalog")
def get_indicators_json_catalog(db: Session = Depends(get_db)):
    catalog = load_indicator_definitions_json()
    db_inds = db.query(Indicator).order_by(Indicator.number.asc()).all()
    return {
        "schema_version": catalog.get("schema_version"),
        "pai_version": catalog.get("pai_version"),
        "weight_verification_notice": catalog.get("weight_verification_notice"),
        "indicators": [
            {
                "code": ind.code,
                "number": ind.number,
                "name_en": ind.name_en,
                "name_ta": ind.name_ta,
                "name_hi": ind.name_hi,
                "category": ind.category,
                "indicator_type": ind.indicator_type,
                "unit": ind.unit,
                "target_value": ind.target_value,
                "default_weight": ind.default_weight,
                "current_weight": ind.current_weight,
                "numerator_description": ind.numerator_description,
                "denominator_description": ind.denominator_description,
                "yes_no_criteria": ind.yes_no_criteria,
                "benchmark_description": ind.benchmark_description,
            }
            for ind in db_inds
        ],
    }


@router.post("/indicators/reload")
async def reload_indicators_from_json(
    file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin", "super_admin", "state_admin"])),
):
    """Loads indicator definitions from uploaded JSON or default backend/data/pai_theme4_indicators.json without code changes."""
    custom_catalog = None
    if file is not None:
        raw = await file.read()
        try:
            custom_catalog = json.loads(raw.decode("utf-8"))
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid UTF-8 JSON indicator definition file.")
    res = sync_indicators_from_json(db, catalog=custom_catalog)
    log_audit_event(
        db=db,
        gp_id=current_user.gp_id or 1,
        action="RELOAD_INDICATORS_JSON",
        entity_type="IndicatorCatalog",
        entity_id=str(res.get("pai_version") or "pai-theme4"),
        new_values=res,
        performed_by=current_user,
    )
    db.commit()
    return res


# ==================== PAI PORTAL MAPPING & EXPORT ====================


@router.get("/pai-mapping")
def get_pai_mapping_config(
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    eff = resolve_effective_settings(db, gp_id=tenant.gp_id)["effective"]
    return eff.get("pai_export_mapping") or load_pai_export_mapping_json()


@router.put("/pai-mapping")
def update_pai_mapping_config(
    payload: PAIMappingUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["panchayat_officer", "state_admin", "admin", "super_admin"])),
):
    mapping_obj = {
        "mapping_version": payload.mapping_version,
        "disclaimer": payload.disclaimer or "Configurable column layout — verify against official PAI portal schema.",
        "columns": payload.columns,
    }
    return update_scoped_settings(
        db=db,
        caller=current_user,
        scope_level=payload.scope_level,
        scope_id=payload.scope_id,
        patch={"pai_export_mapping": mapping_obj},
        change_reason=f"Updated PAI export column mapping ({payload.mapping_version})",
    )


@router.get("/pai-export/excel")
def download_pai_portal_excel(
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Generates Excel workbook matching configurable PAI export mapping & active GP metrics."""
    buf = generate_pai_export_excel(db, tenant.gp_id)
    filename = f"JalSetu_PAI_Theme4_Portal_Export_{tenant.gp_code}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.get("/pai-export/csv")
def download_pai_portal_csv(
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Generates UTF-8 BOM CSV matching configurable PAI export mapping & active GP metrics."""
    buf = generate_pai_export_csv(db, tenant.gp_id)
    filename = f"JalSetu_PAI_Theme4_Portal_Export_{tenant.gp_code}.csv"
    return StreamingResponse(
        buf,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# ==================== TRANSLATION OVERRIDES & REVIEW ====================


@router.get("/languages/overrides")
def get_translation_overrides(
    language_code: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    return list_translation_overrides(db, language_code=language_code, gp_id=tenant.gp_id)


@router.put("/languages/overrides")
def save_translation_override(
    payload: TranslationOverrideRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["panchayat_officer", "state_admin", "admin", "super_admin"])),
):
    return upsert_translation_override(
        db=db,
        caller=current_user,
        language_code=payload.language_code,
        scope_level=payload.scope_level,
        scope_id=payload.scope_id,
        translation_key=payload.translation_key,
        translated_text=payload.translated_text,
        is_machine_generated=payload.is_machine_generated,
    )


@router.post("/languages/overrides/{override_id}/review")
def approve_machine_translation(
    override_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["panchayat_officer", "state_admin", "admin", "super_admin"])),
):
    row = db.query(TranslationOverride).filter(TranslationOverride.id == int(override_id)).first()
    if not row:
        raise HTTPException(status_code=404, detail="Translation override not found.")
    row.needs_review = False
    row.updated_by_id = current_user.id
    log_audit_event(
        db=db,
        gp_id=current_user.gp_id or 1,
        action="APPROVE_TRANSLATION_OVERRIDE",
        entity_type="TranslationOverride",
        entity_id=str(row.id),
        new_values={"language_code": row.language_code, "translation_key": row.translation_key, "needs_review": False},
        performed_by=current_user,
    )
    db.commit()
    return {"id": row.id, "needs_review": False}


# ==================== FUTURE INTEGRATION INTERFACES (STUBS ONLY) ====================


@router.get("/integrations/status")
def get_integration_stubs_status(
    current_user: User = Depends(get_current_user),
):
    return {"stub_only_notice": "External portal connectors are interface stubs only (no live sync active).", "adapters": list_integration_stubs()}


@router.post("/integrations/{provider_id}/dry-run")
def dry_run_integration_stub(
    provider_id: str,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_authenticated_tenant),
    current_user: User = Depends(require_roles(["panchayat_officer", "state_admin", "admin", "super_admin"])),
):
    return run_integration_stub_dry_run(db, provider_id, tenant.gp)
