"""
Future External Portal Integration Interfaces (STUBS ONLY — Phase M4).

Contracts for future connectors to:
  1. Official PAI (Panchayat Advancement Index) Portal
  2. Jal Jeevan Mission (JJM IMIS) Water Quality / FHTC Portal
  3. MGNREGS NRM Works & Expenditure Portal

IMPORTANT: No live external API calls or claims of active government sync are made.
Use downloadable PAI CSV / Excel exports for official manual portal submission.
"""

from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Dict
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.models import FtkTest, GramPanchayat, Household, Task, WaterSource
from app.services.pai_export_service import build_pai_export_rows


class ExternalPortalAdapter(ABC):
    provider_id: str = "abstract"
    display_name: str = "Abstract Portal Adapter"
    is_live: bool = False
    stub_notice: str = "Stub interface only — no live integration active."

    @abstractmethod
    def status(self) -> Dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def dry_run_bundle(self, db: Session, gp: GramPanchayat) -> Dict[str, Any]:
        raise NotImplementedError


class PAIPortalStubAdapter(ExternalPortalAdapter):
    provider_id = "pai_portal"
    display_name = "Ministry of Panchayati Raj — PAI Theme 4 Portal"
    is_live = False
    stub_notice = "Stub only (no live PAI API integration). Download Excel/CSV export for manual portal entry."

    def status(self) -> Dict[str, Any]:
        return {
            "provider_id": self.provider_id,
            "display_name": self.display_name,
            "mode": "stub_only",
            "is_live": False,
            "notice": self.stub_notice,
        }

    def dry_run_bundle(self, db: Session, gp: GramPanchayat) -> Dict[str, Any]:
        export_bundle = build_pai_export_rows(db, gp.id)
        return {
            "provider_id": self.provider_id,
            "mode": "stub_dry_run",
            "is_live": False,
            "notice": self.stub_notice,
            "gp_lgd_code": gp.lgd_code,
            "indicators_prepared": len(export_bundle["rows"]),
            "mapping_version": export_bundle["mapping"].get("mapping_version"),
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "sample_rows": export_bundle["rows"][:3],
        }


class JJMIMISStubAdapter(ExternalPortalAdapter):
    provider_id = "jjm_imis"
    display_name = "Jal Jeevan Mission — IMIS (FHTC & WQMIS FTK)"
    is_live = False
    stub_notice = "Stub only (no live JJM IMIS connection). Contract prepares FHTC & FTK summary payload."

    def status(self) -> Dict[str, Any]:
        return {
            "provider_id": self.provider_id,
            "display_name": self.display_name,
            "mode": "stub_only",
            "is_live": False,
            "notice": self.stub_notice,
        }

    def dry_run_bundle(self, db: Session, gp: GramPanchayat) -> Dict[str, Any]:
        hh_total = db.query(Household).filter(Household.gp_id == gp.id).count()
        fhtc_functional = db.query(Household).filter(
            Household.gp_id == gp.id, Household.has_tap_connection == True, Household.tap_functional == True
        ).count()
        ftk_count = db.query(FtkTest).filter(FtkTest.gp_id == gp.id).count()
        src_count = db.query(WaterSource).filter(WaterSource.gp_id == gp.id).count()
        return {
            "provider_id": self.provider_id,
            "mode": "stub_dry_run",
            "is_live": False,
            "notice": self.stub_notice,
            "gp_lgd_code": gp.lgd_code,
            "payload_summary": {
                "households_recorded": hh_total,
                "functional_tap_connections": fhtc_functional,
                "water_sources": src_count,
                "ftk_tests_logged": ftk_count,
            },
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }


class MGNREGSStubAdapter(ExternalPortalAdapter):
    provider_id = "mgnregs"
    display_name = "MGNREGS NRM Works & Water Conservation Portal"
    is_live = False
    stub_notice = "Stub only (no live MGNREGS Soft/NREGASoft sync). Contract validates local NRM tasks & convergence refs."

    def status(self) -> Dict[str, Any]:
        return {
            "provider_id": self.provider_id,
            "display_name": self.display_name,
            "mode": "stub_only",
            "is_live": False,
            "notice": self.stub_notice,
        }

    def dry_run_bundle(self, db: Session, gp: GramPanchayat) -> Dict[str, Any]:
        tasks_total = db.query(Task).filter(Task.gp_id == gp.id).count()
        return {
            "provider_id": self.provider_id,
            "mode": "stub_dry_run",
            "is_live": False,
            "notice": self.stub_notice,
            "gp_lgd_code": gp.lgd_code,
            "payload_summary": {
                "remedial_nrm_tasks_count": tasks_total,
            },
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }


ADAPTERS: Dict[str, ExternalPortalAdapter] = {
    "pai_portal": PAIPortalStubAdapter(),
    "jjm_imis": JJMIMISStubAdapter(),
    "mgnregs": MGNREGSStubAdapter(),
}


def list_integration_stubs() -> list:
    return [adapter.status() for adapter in ADAPTERS.values()]


def run_integration_stub_dry_run(db: Session, provider_id: str, gp: GramPanchayat) -> Dict[str, Any]:
    adapter = ADAPTERS.get(provider_id)
    if not adapter:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown integration adapter '{provider_id}'. Available: {', '.join(ADAPTERS.keys())}",
        )
    return adapter.dry_run_bundle(db, gp)
