import json
from datetime import datetime, date, timezone
from app.core.database import engine, SessionLocal, Base
from app.models.models import FeederChannel, BlockageReport, WaterBody, GramPanchayat, User

def run():
    print("Creating tables for Feeder Channels and Blockage Reports...")
    Base.metadata.create_all(bind=engine)
    print("Tables created successfully.")

    db = SessionLocal()
    try:
        gp = db.query(GramPanchayat).first()
        gp_id = gp.id if gp else 1

        # Check existing feeder channels
        existing_channels = db.query(FeederChannel).count()
        if existing_channels == 0:
            print("Seeding Karasangal feeder channels (Varathu Vaikkal)...")
            periya_eri = db.query(WaterBody).filter(WaterBody.body_code == "WB-KAR-ERI-01").first()
            chithanoor_kulam = db.query(WaterBody).filter(WaterBody.body_code == "WB-KAR-KULAM-01").first()
            kuttai = db.query(WaterBody).filter(WaterBody.body_code == "WB-KAR-KUTTAI-01").first()

            channels = [
                FeederChannel(
                    gp_id=gp_id,
                    channel_code="FC-KAR-01",
                    name="Periya Eri Main Supply Feeder Channel (North Inlet)",
                    origin_name="Upper Watershed Catchment / Vandalur Hills",
                    destination_water_body_id=periya_eri.id if periya_eri else None,
                    length_meters=1450.0,
                    width_meters=3.5,
                    coordinates_json=json.dumps([
                        [12.9230, 80.0460],
                        [12.9215, 80.0470],
                        [12.9200, 80.0478],
                        [12.9188, 80.0485]
                    ]),
                    status="partially_blocked",
                    silt_depth_cm=28.0,
                    is_mgnregs_eligible=True,
                    mgnregs_work_name="Desilting & Bund Stabilization of Periya Eri North Feeder Channel (MGNREGS NRM Category I-A)",
                    estimated_person_days=320,
                    desilting_priority_rank=1,
                    last_cleared_date=date(2023, 6, 15)
                ),
                FeederChannel(
                    gp_id=gp_id,
                    channel_code="FC-KAR-02",
                    name="Chithanoor Kulam Inter-Connecting Surplus Channel",
                    origin_name="Periya Eri Surplus Weir Discharge",
                    destination_water_body_id=chithanoor_kulam.id if chithanoor_kulam else None,
                    length_meters=980.0,
                    width_meters=2.8,
                    coordinates_json=json.dumps([
                        [12.9180, 80.0480],
                        [12.9155, 80.0462],
                        [12.9130, 80.0440],
                        [12.9110, 80.0425]
                    ]),
                    status="flowing",
                    silt_depth_cm=12.0,
                    is_mgnregs_eligible=True,
                    mgnregs_work_name="Annual Weed Removal and Silt Clearing along Chithanoor Surplus Channel",
                    estimated_person_days=180,
                    desilting_priority_rank=3,
                    last_cleared_date=date(2024, 1, 20)
                ),
                FeederChannel(
                    gp_id=gp_id,
                    channel_code="FC-KAR-03",
                    name="Mettu Theru Agricultural Catchment Feeder Channel",
                    origin_name="Ward 3 Farmland Drainage Runoff",
                    destination_water_body_id=kuttai.id if kuttai else None,
                    length_meters=650.0,
                    width_meters=2.2,
                    coordinates_json=json.dumps([
                        [12.9195, 80.0415],
                        [12.9182, 80.0412],
                        [12.9172, 80.0410]
                    ]),
                    status="severely_blocked",
                    silt_depth_cm=45.0,
                    is_mgnregs_eligible=True,
                    mgnregs_work_name="Complete Desilting and Plastic Waste Extraction at Mettu Theru Channel",
                    estimated_person_days=240,
                    desilting_priority_rank=2,
                    last_cleared_date=date(2022, 10, 10)
                ),
            ]
            db.add_all(channels)
            db.commit()
            print("Seeded 3 feeder channels.")

        # Check existing blockage reports
        existing_reports = db.query(BlockageReport).count()
        if existing_reports == 0:
            print("Seeding sample blockage reports with before/after status...")
            resident = db.query(User).filter(User.role == "resident").first()
            officer = db.query(User).filter(User.role == "panchayat_officer").first()
            fc1 = db.query(FeederChannel).filter(FeederChannel.channel_code == "FC-KAR-01").first()
            fc3 = db.query(FeederChannel).filter(FeederChannel.channel_code == "FC-KAR-03").first()
            periya_eri = db.query(WaterBody).filter(WaterBody.body_code == "WB-KAR-ERI-01").first()
            kuttai = db.query(WaterBody).filter(WaterBody.body_code == "WB-KAR-KUTTAI-01").first()

            reports = [
                BlockageReport(
                    gp_id=gp_id,
                    ticket_no="BLK-2024-001",
                    reported_by_id=resident.id if resident else None,
                    citizen_name="K. Murugan (Ward 1)",
                    citizen_phone="9840112233",
                    asset_type="feeder_channel",
                    water_body_id=periya_eri.id if periya_eri else None,
                    feeder_channel_id=fc1.id if fc1 else None,
                    location_name="North Inlet Culvert at Periya Eri",
                    latitude=12.9205,
                    longitude=80.0475,
                    blockage_type="heavy_silt",
                    severity="high",
                    description="Heavy silt accumulation and thorny bushes choking the 3.5m culvert under North Ring Road. Inflow water diverted into adjacent farmland.",
                    photo_url="/evidence/karasangal_blockage_silt_before.jpg",
                    photo_size_kb=780,
                    status="reported",
                    is_cleared=False,
                    duplicate_count=3, # Merged report from 3 neighboring residents!
                    desilting_priority_score=85.0,
                    desilting_priority_rank=1,
                    is_mgnregs_nrm_eligible=True,
                    mgnregs_work_code="MGNREGS-NRM-2024-WB-01",
                    mgnregs_person_days=180,
                    estimated_cost_inr=57420.0,
                    created_at=datetime(2024, 11, 20, 10, 30, tzinfo=timezone.utc)
                ),
                BlockageReport(
                    gp_id=gp_id,
                    ticket_no="BLK-2024-002",
                    reported_by_id=resident.id if resident else None,
                    citizen_name="S. Lakshmi (Ward 3)",
                    citizen_phone="9840223344",
                    asset_type="pond",
                    water_body_id=kuttai.id if kuttai else None,
                    feeder_channel_id=fc3.id if fc3 else None,
                    location_name="Mettu Theru Cattle Pond Inlet Weir",
                    latitude=12.9172,
                    longitude=80.0410,
                    blockage_type="solid_waste",
                    severity="critical",
                    description="Severe plastic garbage and construction debris dumped along cattle pond weir. Water cannot enter pond.",
                    photo_url="/evidence/karasangal_blockage_waste_before.jpg",
                    photo_size_kb=820,
                    status="reported",
                    is_cleared=False,
                    duplicate_count=2, # Merged 2 reports
                    desilting_priority_score=90.0,
                    desilting_priority_rank=2,
                    is_mgnregs_nrm_eligible=True,
                    mgnregs_work_code="MGNREGS-NRM-2024-WB-02",
                    mgnregs_person_days=140,
                    estimated_cost_inr=44660.0,
                    created_at=datetime(2024, 11, 22, 14, 15, tzinfo=timezone.utc)
                ),
                BlockageReport(
                    gp_id=gp_id,
                    ticket_no="BLK-2024-003",
                    reported_by_id=resident.id if resident else None,
                    citizen_name="P. Annamalai (Ward 2)",
                    citizen_phone="9840334455",
                    asset_type="tank",
                    water_body_id=None,
                    feeder_channel_id=None,
                    location_name="Karasangal Southern Oorani Drainage Sluice",
                    latitude=12.9130,
                    longitude=80.0450,
                    blockage_type="invasive_weeds",
                    severity="medium",
                    description="Dense water hyacinth (Eichhornia) and prosopis roots blocking drainage sluice.",
                    photo_url="/evidence/karasangal_blockage_weeds_before.jpg",
                    photo_size_kb=690,
                    status="cleared",
                    is_cleared=True,
                    cleared_at=datetime(2024, 11, 26, 16, 45, tzinfo=timezone.utc),
                    cleared_by_id=officer.id if officer else None,
                    clearing_notes="Panchayat team with 15 MGNREGS workers completed root uprooting and de-weeding across 150m sluice channel. Water flow fully restored.",
                    after_photo_url="/evidence/karasangal_blockage_cleared_after.jpg",
                    duplicate_count=1,
                    desilting_priority_score=35.0,
                    desilting_priority_rank=4,
                    is_mgnregs_nrm_eligible=True,
                    mgnregs_work_code="MGNREGS-NRM-2024-WB-03",
                    mgnregs_person_days=60,
                    estimated_cost_inr=19140.0,
                    created_at=datetime(2024, 11, 15, 9, 0, tzinfo=timezone.utc)
                )
            ]
            db.add_all(reports)
            db.commit()
            print("Seeded 3 blockage reports (2 reported with duplicate merges, 1 cleared with before/after proof).")

    finally:
        db.close()

if __name__ == "__main__":
    run()
