import os
import shutil
import pytest
from app.core.database import SessionLocal
from app.services.backup_service import (
    create_backup, list_backups, restore_backup, get_backup_directory
)
from app.models.models import Household, Indicator, GramPanchayat


def test_backup_service_create_and_list():
    """Test creating a backup archive and listing it."""
    db = SessionLocal()
    test_backup_dir = os.path.join(get_backup_directory(), "test_run")
    os.makedirs(test_backup_dir, exist_ok=True)

    try:
        # Create backup
        meta = create_backup(db=db, note="Pytest automated backup", backup_dir=test_backup_dir)
        assert meta is not None
        assert meta["backup_name"].startswith("jalsetu_backup_")
        assert meta["total_tables"] > 0
        assert meta["total_records"] > 0
        assert meta["sha256_checksum"] != ""
        assert os.path.exists(os.path.join(test_backup_dir, meta["backup_name"]))

        # List backups
        backups = list_backups(backup_dir=test_backup_dir)
        assert len(backups) >= 1
        assert any(b["filename"] == meta["backup_name"] for b in backups)

    finally:
        db.close()
        # Clean up test backups directory
        if os.path.exists(test_backup_dir):
            shutil.rmtree(test_backup_dir)


def test_backup_restore_cycle():
    """Test backup, modifying data, and restoring back to original state."""
    db = SessionLocal()
    test_backup_dir = os.path.join(get_backup_directory(), "test_cycle")
    os.makedirs(test_backup_dir, exist_ok=True)

    try:
        # Initial household count
        initial_hh_count = db.query(Household).count()

        # Create backup
        meta = create_backup(db=db, note="Pre-mutation snapshot", backup_dir=test_backup_dir)
        backup_file = meta["backup_name"]

        # Insert temporary household to simulate change
        gp = db.query(GramPanchayat).first()
        temp_hh = Household(
            gp_id=gp.id if gp else 1,
            house_id="KAR-W01-HTEMP99",
            ward_no=1,
            resident_name="Test Temp Resident",
            has_tap_connection=True,
            tap_functional=True
        )
        db.add(temp_hh)
        db.commit()

        assert db.query(Household).count() == initial_hh_count + 1

        # Restore from backup
        res = restore_backup(backup_filename=backup_file, db=db, backup_dir=test_backup_dir)
        assert res["status"] == "SUCCESS"

        # Verify household count returned to initial
        assert db.query(Household).count() == initial_hh_count

    finally:
        db.close()
        if os.path.exists(test_backup_dir):
            shutil.rmtree(test_backup_dir)


def test_backup_api_rbac(client, resident_token, worker_token, officer_token, admin_token):
    """Test that backup/restore endpoints are strictly restricted to Admin role."""
    # Resident cannot create backup
    resp = client.post(
        "/api/v1/audit/backup",
        headers={"Authorization": f"Bearer {resident_token}"},
        json={"note": "Unauthorized"}
    )
    assert resp.status_code in [401, 403]

    # Field Worker cannot create backup
    resp = client.post(
        "/api/v1/audit/backup",
        headers={"Authorization": f"Bearer {worker_token}"},
        json={"note": "Unauthorized"}
    )
    assert resp.status_code in [401, 403]

    # Panchayat Officer cannot create backup (Admin only)
    resp = client.post(
        "/api/v1/audit/backup",
        headers={"Authorization": f"Bearer {officer_token}"},
        json={"note": "Unauthorized"}
    )
    assert resp.status_code in [401, 403]

    # Admin CAN create backup
    resp = client.post(
        "/api/v1/audit/backup",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"note": "Admin created backup"}
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "SUCCESS"
    assert "data" in data
    assert "backup_name" in data["data"]
    created_file = data["data"]["backup_name"]

    # Admin can list backups
    resp = client.get(
        "/api/v1/audit/backups",
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert resp.status_code == 200
    b_data = resp.json()
    assert b_data["status"] == "SUCCESS"
    assert b_data["count"] > 0
    assert any(b["filename"] == created_file for b in b_data["backups"])

    # Admin can download backup
    resp = client.get(
        f"/api/v1/audit/backups/{created_file}/download",
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/zip"
