from datetime import datetime, timezone, time, date
import enum
from sqlalchemy import (
    Column, Integer, String, Float, Boolean, DateTime, Date, Time,
    ForeignKey, Text, JSON, UniqueConstraint, Index
)
from sqlalchemy.orm import relationship
from app.core.database import Base

def utcnow():
    return datetime.now(timezone.utc)

# ----------------------------------------------------
# 0. Administrative Hierarchy: States -> Districts -> Blocks
# ----------------------------------------------------
class State(Base):
    __tablename__ = "states"

    id = Column(Integer, primary_key=True, index=True)
    lgd_code = Column(String(30), unique=True, index=True, nullable=False)
    name = Column(String(120), nullable=False)
    status = Column(String(20), nullable=False, default="active")  # active, inactive
    created_at = Column(DateTime, default=utcnow)

    districts = relationship("District", back_populates="state")


class District(Base):
    __tablename__ = "districts"

    id = Column(Integer, primary_key=True, index=True)
    state_id = Column(Integer, ForeignKey("states.id"), nullable=False, index=True)
    lgd_code = Column(String(30), unique=True, index=True, nullable=False)
    name = Column(String(120), nullable=False)
    status = Column(String(20), nullable=False, default="active")
    created_at = Column(DateTime, default=utcnow)

    state = relationship("State", back_populates="districts")
    blocks = relationship("Block", back_populates="district")


class Block(Base):
    __tablename__ = "blocks"

    id = Column(Integer, primary_key=True, index=True)
    district_id = Column(Integer, ForeignKey("districts.id"), nullable=False, index=True)
    lgd_code = Column(String(30), unique=True, index=True, nullable=False)
    name = Column(String(120), nullable=False)
    status = Column(String(20), nullable=False, default="active")
    created_at = Column(DateTime, default=utcnow)

    district = relationship("District", back_populates="blocks")
    gram_panchayats = relationship("GramPanchayat", back_populates="block")


# ----------------------------------------------------
# 1. Gram Panchayat (Tenant Root)
# ----------------------------------------------------
class GramPanchayat(Base):
    __tablename__ = "gram_panchayats"

    id = Column(Integer, primary_key=True, index=True)
    block_id = Column(Integer, ForeignKey("blocks.id"), nullable=True, index=True)
    name = Column(String(120), nullable=False)
    lgd_code = Column(String(30), unique=True, index=True, nullable=False)
    gp_code = Column(String(12), unique=True, index=True, nullable=False)  # Short prefix e.g. KAR, ADP
    block_name = Column(String(100), nullable=False, default="")
    district_name = Column(String(100), nullable=False, default="")
    state_name = Column(String(100), nullable=False, default="")
    pincode = Column(String(10), nullable=False, default="000000")
    total_population = Column(Integer, default=0)
    total_households = Column(Integer, default=0)
    total_wards = Column(Integer, default=6)
    latitude = Column(Float, default=12.9157)
    longitude = Column(Float, default=80.0463)
    languages = Column(JSON, nullable=False, default=lambda: ["en", "ta", "hi"])
    status = Column(String(20), nullable=False, default="approved", index=True)  # pending, approved, suspended
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    # Relationships
    block = relationship("Block", back_populates="gram_panchayats")
    users = relationship("User", back_populates="gram_panchayat")
    user_access = relationship("UserGPAccess", back_populates="gram_panchayat", cascade="all, delete-orphan")
    households = relationship("Household", back_populates="gram_panchayat")
    water_sources = relationship("WaterSource", back_populates="gram_panchayat")
    water_bodies = relationship("WaterBody", back_populates="gram_panchayat")
    data_points = relationship("IndicatorDataPoint", back_populates="gram_panchayat")
    tasks = relationship("Task", back_populates="gram_panchayat")
    meetings = relationship("Meeting", back_populates="gram_panchayat")
    complaints = relationship("Complaint", back_populates="gram_panchayat")


# ----------------------------------------------------
# 2. Users (Role Based Access Control + Multi-GP Access)
# ----------------------------------------------------
class UserRole(str, enum.Enum):
    RESIDENT = "resident"
    FIELD_WORKER = "field_worker"
    PANCHAYAT_OFFICER = "panchayat_officer"
    GP_OFFICER = "gp_officer"
    BLOCK_OFFICER = "block_officer"
    DISTRICT_OFFICER = "district_officer"
    STATE_ADMIN = "state_admin"
    ADMIN = "admin"
    SUPER_ADMIN = "super_admin"

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=True, index=True, default=1)
    scope_level = Column(String(20), nullable=False, default="gp", index=True)  # gp, block, district, state, global
    scope_id = Column(Integer, nullable=True, index=True)  # gp_id / block_id / district_id / state_id / None
    username = Column(String(60), unique=True, index=True, nullable=False)
    email = Column(String(120), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(120), nullable=False)
    phone = Column(String(20), nullable=True)
    role = Column(String(30), default="resident", nullable=False)
    ward_no = Column(Integer, nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    gram_panchayat = relationship("GramPanchayat", back_populates="users")
    gp_access = relationship("UserGPAccess", back_populates="user", cascade="all, delete-orphan")


class UserGPAccess(Base):
    __tablename__ = "user_gp_access"
    __table_args__ = (UniqueConstraint("user_id", "gp_id", name="uq_user_gp_access"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True)
    role_override = Column(String(30), nullable=True)
    is_default = Column(Boolean, default=False)
    created_at = Column(DateTime, default=utcnow)

    user = relationship("User", back_populates="gp_access")
    gram_panchayat = relationship("GramPanchayat", back_populates="user_access")


# ----------------------------------------------------
# 3. Water Sources (Overhead tanks, borewells, RO plants)
# ----------------------------------------------------
class WaterSource(Base):
    __tablename__ = "water_sources"
    __table_args__ = (UniqueConstraint("gp_id", "source_code", name="uq_water_source_gp_code"),)

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    source_code = Column(String(50), index=True, nullable=False) # e.g. SRC-OHT-01 or ADP-OHT-01
    external_key = Column(String(80), index=True, nullable=True)
    name = Column(String(150), nullable=False)
    source_type = Column(String(40), nullable=False) # overhead_tank, borewell, open_well, ro_plant, piped_network
    ward_no = Column(Integer, nullable=False)
    capacity_litres = Column(Float, nullable=True)
    is_functional = Column(Boolean, default=True)
    water_quality_status = Column(String(30), default="safe") # safe, needs_chlorination, unsafe
    last_tested_date = Column(DateTime, nullable=True)
    test_interval_days = Column(Integer, default=15)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    gram_panchayat = relationship("GramPanchayat", back_populates="water_sources")
    households = relationship("Household", back_populates="water_source")
    ftk_tests = relationship("FtkTest", back_populates="water_source")
    supply_checks = relationship("SupplyCheck", back_populates="water_source")

# ----------------------------------------------------
# 4. Water Bodies (Eris, Kulams, Ooranis, Check dams)
# ----------------------------------------------------
class WaterBody(Base):
    __tablename__ = "water_bodies"
    __table_args__ = (UniqueConstraint("gp_id", "body_code", name="uq_water_body_gp_code"),)

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    body_code = Column(String(50), index=True, nullable=False) # e.g. WB-ERI-01
    external_key = Column(String(80), index=True, nullable=True)
    name = Column(String(150), nullable=False)
    body_type = Column(String(40), nullable=False) # eri_lake, kulam_pond, oorani, temple_tank, check_dam
    area_hectares = Column(Float, nullable=True)
    storage_capacity_mcft = Column(Float, nullable=True)
    is_desilted = Column(Boolean, default=False)
    last_desilted_date = Column(Date, nullable=True)
    needs_repair = Column(Boolean, default=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    gram_panchayat = relationship("GramPanchayat", back_populates="water_bodies")

# ----------------------------------------------------
# 5. Households (With privacy masking)
# ----------------------------------------------------
class Household(Base):
    __tablename__ = "households"
    __table_args__ = (
        UniqueConstraint("gp_id", "house_id", name="uq_household_gp_house_id"),
        Index("ix_households_gp_ward", "gp_id", "ward_no"),
    )

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    water_source_id = Column(Integer, ForeignKey("water_sources.id"), nullable=True)
    house_id = Column(String(50), index=True, nullable=False) # e.g. KAR-W01-H001 or {GPCODE}-W01-H001
    legacy_house_id = Column(String(50), index=True, nullable=True)
    external_key = Column(String(80), index=True, nullable=True)
    resident_name = Column(String(120), nullable=False) # masked in public/resident responses
    ward_no = Column(Integer, nullable=False, index=True)
    has_tap_connection = Column(Boolean, default=True)
    tap_functional = Column(Boolean, default=True)
    daily_supply_hours = Column(Float, default=2.5)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    gram_panchayat = relationship("GramPanchayat", back_populates="households")
    water_source = relationship("WaterSource", back_populates="households")
    complaints = relationship("Complaint", back_populates="household")
    water_bills = relationship("HouseholdWaterBill", back_populates="household", cascade="all, delete-orphan")
    water_payments = relationship("HouseholdWaterPayment", back_populates="household", cascade="all, delete-orphan")

# ----------------------------------------------------
# 6. Indicators (10 PAI Theme 4 with EN, TA, HI names)
# ----------------------------------------------------
class Indicator(Base):
    __tablename__ = "indicators"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(30), unique=True, index=True, nullable=False) # IND_01 to IND_10
    number = Column(Integer, nullable=False) # 1 to 10
    name_en = Column(String(200), nullable=False)
    name_ta = Column(String(255), nullable=False) # தமிழ்
    name_hi = Column(String(255), nullable=False) # हिन्दी
    category = Column(String(100), nullable=False)
    indicator_type = Column(String(20), nullable=False) # 'ratio' or 'boolean'
    unit = Column(String(20), default="%")
    target_value = Column(Float, default=100.0)
    default_weight = Column(Float, default=10.0)
    current_weight = Column(Float, default=10.0)
    numerator_description = Column(Text, nullable=True)
    denominator_description = Column(Text, nullable=True)
    yes_no_criteria = Column(Text, nullable=True)
    benchmark_description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    data_points = relationship("IndicatorDataPoint", back_populates="indicator")
    status_logs = relationship("IndicatorStatusLog", back_populates="indicator")
    tasks = relationship("Task", back_populates="indicator")
    evidence_items = relationship("Evidence", back_populates="indicator")

# ----------------------------------------------------
# 7. Indicator Data Points (Numerator/Denominator & Booleans)
# ----------------------------------------------------
class IndicatorDataPoint(Base):
    __tablename__ = "indicator_data_points"

    id = Column(Integer, primary_key=True, index=True)
    indicator_id = Column(Integer, ForeignKey("indicators.id"), nullable=False)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    recorded_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    period_year = Column(Integer, default=2024)
    period_month = Column(Integer, default=11)
    numerator_value = Column(Float, nullable=True)
    denominator_value = Column(Float, nullable=True)
    boolean_value = Column(Boolean, nullable=True)
    calculated_percentage = Column(Float, default=0.0)
    weighted_score = Column(Float, default=0.0)
    status = Column(String(30), default="needs_improvement") # excellent, good, needs_improvement, critical
    remarks = Column(Text, nullable=True)
    recorded_at = Column(DateTime, default=utcnow)

    indicator = relationship("Indicator", back_populates="data_points")
    gram_panchayat = relationship("GramPanchayat", back_populates="data_points")
    recorded_by = relationship("User", foreign_keys=[recorded_by_id])

# ----------------------------------------------------
# 8. Indicator Status Log (History & Audit of Scores)
# ----------------------------------------------------
class IndicatorStatusLog(Base):
    __tablename__ = "indicator_status_log"

    id = Column(Integer, primary_key=True, index=True)
    indicator_id = Column(Integer, ForeignKey("indicators.id"), nullable=False)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    changed_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    old_status = Column(String(30), nullable=True)
    new_status = Column(String(30), nullable=False)
    old_score = Column(Float, nullable=True)
    new_score = Column(Float, nullable=False)
    reason = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    indicator = relationship("Indicator", back_populates="status_logs")
    changed_by = relationship("User", foreign_keys=[changed_by_id])

# ----------------------------------------------------
# 9. Tasks (Action items to improve indicators)
# ----------------------------------------------------
class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = (Index("ix_tasks_gp_status_due", "gp_id", "status", "due_date"),)

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    indicator_id = Column(Integer, ForeignKey("indicators.id"), nullable=True)
    assigned_to_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    due_date = Column(Date, nullable=True)
    priority = Column(String(20), default="medium") # low, medium, high, urgent
    status = Column(String(30), default="assigned") # assigned, in_progress, submitted_for_review, completed, rejected
    after_work_evidence_id = Column(Integer, nullable=True)
    rejection_reason = Column(Text, nullable=True)
    review_notes = Column(Text, nullable=True)
    reviewed_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    submitted_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    gram_panchayat = relationship("GramPanchayat", back_populates="tasks")
    indicator = relationship("Indicator", back_populates="tasks")
    assigned_to = relationship("User", foreign_keys=[assigned_to_id])
    created_by = relationship("User", foreign_keys=[created_by_id])
    reviewed_by = relationship("User", foreign_keys=[reviewed_by_id])
    evidence_items = relationship("Evidence", back_populates="task", foreign_keys="Evidence.task_id")
    after_work_evidence = relationship("Evidence", foreign_keys=[after_work_evidence_id], primaryjoin="Task.after_work_evidence_id == Evidence.id")
    bills = relationship("Bill", back_populates="task")
    notifications = relationship("TaskNotification", back_populates="task", cascade="all, delete-orphan")

# ----------------------------------------------------
# 10. Evidence (Geo-tagged photos, Gram Sabha resolutions)
# ----------------------------------------------------
class Evidence(Base):
    __tablename__ = "evidence"
    __table_args__ = (Index("ix_evidence_gp_indicator", "gp_id", "indicator_id"),)

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    indicator_id = Column(Integer, ForeignKey("indicators.id"), nullable=True)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=True)
    uploaded_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    verified_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    title = Column(String(150), nullable=False)
    evidence_type = Column(String(50), nullable=False) # photo, gram_sabha_resolution, test_certificate, sanction_order, geo_tagged_image
    file_url = Column(String(255), nullable=False)
    file_size_kb = Column(Integer, default=512)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    verified_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    indicator = relationship("Indicator", back_populates="evidence_items")
    task = relationship("Task", back_populates="evidence_items")
    uploaded_by = relationship("User", foreign_keys=[uploaded_by_id])
    verified_by = relationship("User", foreign_keys=[verified_by_id])

# ----------------------------------------------------
# 11. Bills (Expenditures: MGNREGS, 15th FC tied funds)
# ----------------------------------------------------
class Bill(Base):
    __tablename__ = "bills"
    __table_args__ = (UniqueConstraint("gp_id", "bill_number", name="uq_bill_gp_number"),)

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=True)
    approved_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    bill_number = Column(String(60), index=True, nullable=False)
    vendor_name = Column(String(150), nullable=False)
    scheme_name = Column(String(50), nullable=False) # mgnregs, fifteenth_finance_commission, jjm, sbm_g, own_revenue
    category = Column(String(100), nullable=False)
    amount = Column(Float, nullable=False)
    bill_date = Column(Date, nullable=False)
    is_approved = Column(Boolean, default=False)
    created_at = Column(DateTime, default=utcnow)

    task = relationship("Task", back_populates="bills")
    approved_by = relationship("User", foreign_keys=[approved_by_id])
    payments = relationship("Payment", back_populates="bill")

# ----------------------------------------------------
# 12. Payments (PFMS, bank transfers for water works)
# ----------------------------------------------------
class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (UniqueConstraint("gp_id", "payment_reference", name="uq_payment_gp_ref"),)

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    bill_id = Column(Integer, ForeignKey("bills.id"), nullable=False)
    payment_reference = Column(String(100), index=True, nullable=False)
    payment_mode = Column(String(40), default="pfms") # pfms, bank_transfer, cheque, treasury_voucher
    amount_paid = Column(Float, nullable=False)
    payment_date = Column(Date, nullable=False)
    status = Column(String(30), default="processed") # initiated, processed, failed
    created_at = Column(DateTime, default=utcnow)

    bill = relationship("Bill", back_populates="payments")

# ----------------------------------------------------
# 13. Meetings (Gram Sabha & VWSC Committees)
# ----------------------------------------------------
class Meeting(Base):
    __tablename__ = "meetings"

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    chairperson_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    title = Column(String(200), nullable=True)
    meeting_type = Column(String(40), nullable=False) # gram_sabha, vwsc, ward_sabha, panchayat_council
    meeting_date = Column(DateTime, nullable=False)
    location = Column(String(150), nullable=False)
    total_attendees = Column(Integer, default=0)
    women_attendees = Column(Integer, default=0)
    minutes_text = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    gram_panchayat = relationship("GramPanchayat", back_populates="meetings")
    chairperson = relationship("User", foreign_keys=[chairperson_id])
    decisions = relationship("MeetingDecision", back_populates="meeting", foreign_keys="MeetingDecision.meeting_id", cascade="all, delete-orphan")

# ----------------------------------------------------
# 14. Meeting Decisions (Resolutions & Action plans)
# ----------------------------------------------------
class MeetingDecision(Base):
    __tablename__ = "meeting_decisions"

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    meeting_id = Column(Integer, ForeignKey("meetings.id"), nullable=False)
    indicator_id = Column(Integer, ForeignKey("indicators.id"), nullable=True)
    resolution_number = Column(String(60), nullable=False)
    agenda_topic = Column(String(200), nullable=False)
    discussion_notes = Column(Text, nullable=True)
    decision_summary = Column(Text, nullable=True)
    responsible_person = Column(String(150), nullable=True)
    deadline = Column(Date, nullable=True)
    status = Column(String(30), default="not_discussed", nullable=False) # not_discussed, discussed, decided, in_progress, done
    carried_from_meeting_id = Column(Integer, ForeignKey("meetings.id"), nullable=True)
    is_implemented = Column(Boolean, default=False)
    created_at = Column(DateTime, default=utcnow)

    meeting = relationship("Meeting", back_populates="decisions", foreign_keys=[meeting_id])
    carried_from_meeting = relationship("Meeting", foreign_keys=[carried_from_meeting_id])
    indicator = relationship("Indicator")

# ----------------------------------------------------
# 15. Complaints (Citizen grievances with voice notes)
# ----------------------------------------------------
class Complaint(Base):
    __tablename__ = "complaints"
    __table_args__ = (UniqueConstraint("gp_id", "ticket_no", name="uq_complaint_gp_ticket"),)

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    household_id = Column(Integer, ForeignKey("households.id"), nullable=True)
    assigned_worker_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    ticket_no = Column(String(50), index=True, nullable=False)
    house_id_str = Column(String(50), nullable=False)
    ward_no = Column(Integer, nullable=False)
    citizen_phone = Column(String(20), nullable=False)
    complaint_type = Column(String(50), nullable=False) # tap_leak, low_pressure, dirty_water, broken_pipe, tanker_needed, other
    category = Column(String(50), nullable=True, default="other") # water_supply, quality, leakage, pond_channel, billing, other
    linked_indicator_code = Column(String(20), nullable=True, default="IND_02")
    routed_to_name = Column(String(100), nullable=True)
    routed_to_role = Column(String(100), nullable=True)
    classifier_source = Column(String(50), nullable=True, default="offline_keyword")
    classifier_confidence = Column(Float, nullable=True, default=1.0)
    detected_keywords = Column(String(255), nullable=True)
    description = Column(Text, nullable=False)
    audio_recording_url = Column(String(255), nullable=True)
    status = Column(String(30), default="pending") # pending, assigned, in_progress, resolved, rejected
    resolution_notes = Column(Text, nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    created_at = Column(DateTime, default=utcnow)
    resolved_at = Column(DateTime, nullable=True)

    gram_panchayat = relationship("GramPanchayat", back_populates="complaints")
    household = relationship("Household", back_populates="complaints")
    assigned_worker = relationship("User", foreign_keys=[assigned_worker_id])

# ----------------------------------------------------
# 16. FTK Tests (Field Test Kit Drinking Water Quality)
# ----------------------------------------------------
class FtkTest(Base):
    __tablename__ = "ftk_tests"

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    source_id = Column(Integer, ForeignKey("water_sources.id"), nullable=False)
    tested_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    test_date = Column(DateTime, default=utcnow)
    ph = Column(Float, default=7.2)
    turbidity_ntu = Column(Float, default=2.0)
    residual_chlorine_ppm = Column(Float, default=0.2)
    total_dissolved_solids_ppm = Column(Float, default=380.0)
    coliform_bacteria = Column(Boolean, default=False)
    chemical_status = Column(String(30), default="safe") # safe, needs_chlorination, unsafe
    overall_safe = Column(Boolean, default=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    water_source = relationship("WaterSource", back_populates="ftk_tests")
    tester = relationship("User", foreign_keys=[tested_by_id])

# ----------------------------------------------------
# 17. Supply Checks (Hours & Pressure Monitoring)
# ----------------------------------------------------
class SupplyCheck(Base):
    __tablename__ = "supply_checks"

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    source_id = Column(Integer, ForeignKey("water_sources.id"), nullable=False)
    checked_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    check_date = Column(Date, default=date.today)
    ward_no = Column(Integer, nullable=False)
    supply_start_time = Column(Time, nullable=True)
    supply_end_time = Column(Time, nullable=True)
    hours_supplied = Column(Float, default=2.5)
    pressure_status = Column(String(30), default="adequate") # adequate, low, zero
    remarks = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    water_source = relationship("WaterSource", back_populates="supply_checks")
    checker = relationship("User", foreign_keys=[checked_by_id])

# ----------------------------------------------------
# 18. Audit Log (Immutable Governance Trail)
# ----------------------------------------------------
class AuditLog(Base):
    __tablename__ = "audit_log"
    __table_args__ = (Index("ix_audit_gp_timestamp", "gp_id", "timestamp"),)

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    action = Column(String(50), nullable=False) # CREATE, UPDATE, DELETE, VERIFY, WEIGHT_CHANGE
    entity_type = Column(String(50), nullable=False)
    entity_id = Column(String(100), nullable=False)
    user_role = Column(String(40), default="anonymous")
    old_values = Column(JSON, nullable=True)
    new_values = Column(JSON, nullable=True)
    ip_address = Column(String(50), nullable=True)
    timestamp = Column(DateTime, default=utcnow)

    user = relationship("User", foreign_keys=[user_id])


# ----------------------------------------------------
# 19. Water Tariff Configuration
# ----------------------------------------------------
class WaterTariffConfig(Base):
    __tablename__ = "water_tariff_config"

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    tariff_name = Column(String(100), default="Standard Domestic Water Charge")
    monthly_rate = Column(Float, default=60.0) # INR / month per household
    commercial_rate = Column(Float, default=150.0)
    annual_supply_cost = Column(Float, default=540000.0) # Annual GP O&M / supply cost baseline
    due_days = Column(Integer, default=15) # Due within 15 days of bill generation
    is_active = Column(Boolean, default=True)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    gram_panchayat = relationship("GramPanchayat")

# ----------------------------------------------------
# 20. Household Water Bills (Monthly Water Charges)
# ----------------------------------------------------
class HouseholdWaterBill(Base):
    __tablename__ = "household_water_bills"
    __table_args__ = (
        UniqueConstraint("gp_id", "bill_number", name="uq_hh_bill_gp_number"),
        Index("ix_hh_bills_gp_status_period", "gp_id", "status", "billing_year", "billing_month"),
    )

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    household_id = Column(Integer, ForeignKey("households.id"), nullable=False, index=True)
    bill_number = Column(String(80), index=True, nullable=False)
    external_key = Column(String(80), index=True, nullable=True)
    billing_month = Column(Integer, nullable=False) # 1-12
    billing_year = Column(Integer, nullable=False)  # 2024
    bill_date = Column(Date, nullable=False)
    due_date = Column(Date, nullable=False)
    tariff_rate = Column(Float, nullable=False, default=60.0)
    arrears_amount = Column(Float, nullable=False, default=0.0)
    amount_due = Column(Float, nullable=False) # tariff_rate + arrears_amount
    amount_paid = Column(Float, nullable=False, default=0.0)
    balance_due = Column(Float, nullable=False) # amount_due - amount_paid
    status = Column(String(30), nullable=False, default="unpaid") # unpaid, partially_paid, paid
    created_at = Column(DateTime, default=utcnow)

    household = relationship("Household", back_populates="water_bills")
    payments = relationship("HouseholdWaterPayment", back_populates="bill", cascade="all, delete-orphan")
    reminder_logs = relationship("BillingReminderLog", back_populates="bill", cascade="all, delete-orphan")

# ----------------------------------------------------
# 21. Household Water Payments (Cash, UPI & Receipts)
# ----------------------------------------------------
class HouseholdWaterPayment(Base):
    __tablename__ = "household_water_payments"
    __table_args__ = (
        UniqueConstraint("gp_id", "payment_reference", name="uq_hh_pay_gp_ref"),
        UniqueConstraint("gp_id", "receipt_number", name="uq_hh_pay_gp_receipt"),
    )

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    bill_id = Column(Integer, ForeignKey("household_water_bills.id"), nullable=False, index=True)
    household_id = Column(Integer, ForeignKey("households.id"), nullable=False, index=True)
    payment_reference = Column(String(100), index=True, nullable=False)
    receipt_number = Column(String(80), index=True, nullable=False)
    payment_mode = Column(String(30), nullable=False, default="cash") # cash, upi
    upi_reference = Column(String(100), nullable=True) # e.g. UPI/432190876123 or GPay/PhonePe ref
    amount_paid = Column(Float, nullable=False)
    payment_date = Column(Date, nullable=False, default=date.today)
    collected_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    bill = relationship("HouseholdWaterBill", back_populates="payments")
    household = relationship("Household", back_populates="water_payments")
    collected_by = relationship("User", foreign_keys=[collected_by_id])

# ----------------------------------------------------
# 22. Billing Reminder Log (SMS / WhatsApp Stubs)
# ----------------------------------------------------
class BillingReminderLog(Base):
    __tablename__ = "billing_reminder_logs"

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    bill_id = Column(Integer, ForeignKey("household_water_bills.id"), nullable=False)
    household_id = Column(Integer, ForeignKey("households.id"), nullable=False)
    channel = Column(String(20), nullable=False, default="sms") # sms, whatsapp
    recipient_phone = Column(String(30), nullable=False)
    recipient_name = Column(String(120), nullable=False)
    message_text = Column(Text, nullable=False)
    provider_status = Column(String(30), default="mock_delivered") # mock_delivered, queued, failed
    sent_at = Column(DateTime, default=utcnow)

    bill = relationship("HouseholdWaterBill", back_populates="reminder_logs")
    household = relationship("Household")

# ----------------------------------------------------
# 23. Task Notifications (In-app alerts & SMS stubs)
# ----------------------------------------------------
class TaskNotification(Base):
    __tablename__ = "task_notifications"

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=False)
    recipient_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    notification_type = Column(String(50), nullable=False) # task_assigned, proof_submitted, task_approved, task_rejected
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, default=utcnow)

    task = relationship("Task", back_populates="notifications")
    recipient = relationship("User", foreign_keys=[recipient_id])


# ----------------------------------------------------
# 24. Feeder Channels (Supply channels / Varathu Vaikkal)
# ----------------------------------------------------
class FeederChannel(Base):
    __tablename__ = "feeder_channels"
    __table_args__ = (UniqueConstraint("gp_id", "channel_code", name="uq_channel_gp_code"),)

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    channel_code = Column(String(50), index=True, nullable=False) # e.g. FC-KAR-01
    name = Column(String(150), nullable=False)
    origin_name = Column(String(120), nullable=True) # e.g. "Upper Adyar Catchment / Vandalur Hills"
    destination_water_body_id = Column(Integer, ForeignKey("water_bodies.id"), nullable=True)
    length_meters = Column(Float, nullable=False, default=1200.0)
    width_meters = Column(Float, nullable=False, default=3.0)
    coordinates_json = Column(Text, nullable=True) # JSON list of [lat, lon] pairs
    status = Column(String(40), default="flowing") # flowing, partially_blocked, severely_blocked, dry
    silt_depth_cm = Column(Float, default=15.0)
    is_mgnregs_eligible = Column(Boolean, default=True)
    mgnregs_work_name = Column(String(200), nullable=True)
    estimated_person_days = Column(Integer, default=250)
    desilting_priority_rank = Column(Integer, default=1)
    last_cleared_date = Column(Date, nullable=True)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    destination_water_body = relationship("WaterBody", foreign_keys=[destination_water_body_id])
    blockage_reports = relationship("BlockageReport", back_populates="feeder_channel")


# ----------------------------------------------------
# 25. Blockage Reports & Water Body Clearance (Resident 1-Tap & Officer Review)
# ----------------------------------------------------
class BlockageReport(Base):
    __tablename__ = "blockage_reports"
    __table_args__ = (UniqueConstraint("gp_id", "ticket_no", name="uq_blockage_gp_ticket"),)

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    ticket_no = Column(String(50), index=True, nullable=False) # e.g. BLK-2024-001
    reported_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    citizen_name = Column(String(120), default="Resident")
    citizen_phone = Column(String(30), nullable=True)
    asset_type = Column(String(40), nullable=False) # pond, tank, well, feeder_channel
    water_body_id = Column(Integer, ForeignKey("water_bodies.id"), nullable=True)
    feeder_channel_id = Column(Integer, ForeignKey("feeder_channels.id"), nullable=True)
    location_name = Column(String(200), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    blockage_type = Column(String(50), nullable=False) # solid_waste, heavy_silt, invasive_weeds, bund_collapse, plastic_dump, other
    severity = Column(String(30), default="medium") # low, medium, high, critical
    description = Column(Text, nullable=False)
    photo_url = Column(String(500), nullable=False) # Mandatory Before photo
    photo_size_kb = Column(Integer, default=640)
    
    status = Column(String(30), default="reported") # reported, under_review, cleared, rejected
    is_cleared = Column(Boolean, default=False)
    cleared_at = Column(DateTime, nullable=True)
    cleared_by_id = Column(Integer, ForeignKey("users.id"), nullable=True) # Officer who verified & cleared
    clearing_notes = Column(Text, nullable=True)
    after_photo_url = Column(String(500), nullable=True) # Mandatory After photo proof
    
    # Location-based duplicate merging
    parent_blockage_id = Column(Integer, ForeignKey("blockage_reports.id"), nullable=True)
    duplicate_count = Column(Integer, default=1) # Increment when nearby reports are merged
    
    # Desilting priority & MGNREGS NRM Tagging
    desilting_priority_score = Column(Float, default=50.0)
    desilting_priority_rank = Column(Integer, nullable=True) # Rank 1, 2, 3...
    is_mgnregs_nrm_eligible = Column(Boolean, default=True)
    mgnregs_work_code = Column(String(60), nullable=True)
    mgnregs_person_days = Column(Integer, default=150)
    estimated_cost_inr = Column(Float, default=47850.0) # 150 days * 319 Rs/day

    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    water_body = relationship("WaterBody", foreign_keys=[water_body_id])
    feeder_channel = relationship("FeederChannel", back_populates="blockage_reports", foreign_keys=[feeder_channel_id])
    reported_by = relationship("User", foreign_keys=[reported_by_id])
    cleared_by = relationship("User", foreign_keys=[cleared_by_id])


# ----------------------------------------------------
# 26. Water Quality Alerts (Automatic Unsafe FTK Reading Notifications)
# ----------------------------------------------------
class WaterQualityAlert(Base):
    __tablename__ = "water_quality_alerts"

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    source_id = Column(Integer, ForeignKey("water_sources.id"), nullable=False)
    ftk_test_id = Column(Integer, ForeignKey("ftk_tests.id"), nullable=True)
    alert_type = Column(String(50), nullable=False) # coliform_contamination, ph_deviation, turbidity_hazard, chlorination_failure
    severity = Column(String(30), default="critical") # critical, high, warning
    parameter_name = Column(String(50), nullable=False) # coliform, ph, turbidity, residual_chlorine
    recorded_value = Column(String(50), nullable=False)
    safe_limit = Column(String(50), nullable=False)
    title = Column(String(150), nullable=False)
    message = Column(Text, nullable=False)
    remedial_action = Column(Text, nullable=False)
    is_resolved = Column(Boolean, default=False)
    resolved_at = Column(DateTime, nullable=True)
    resolved_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    resolution_notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    water_source = relationship("WaterSource")
    ftk_test = relationship("FtkTest")
    resolved_by = relationship("User", foreign_keys=[resolved_by_id])


# ----------------------------------------------------
# 27. Water Testing Scheduled Reminders (Bi-weekly & Routine Test Due Alerts)
# ----------------------------------------------------
class WaterTestingReminder(Base):
    __tablename__ = "water_testing_reminders"

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    source_id = Column(Integer, ForeignKey("water_sources.id"), nullable=False)
    reminder_type = Column(String(50), default="routine_bi_weekly") # routine_bi_weekly, overdue_escalation, post_alert_recheck
    recipient_name = Column(String(120), default="Jal Bandhu / VWSC Member")
    recipient_phone = Column(String(30), nullable=True)
    channel = Column(String(30), default="whatsapp_stub") # whatsapp_stub, sms_stub
    message = Column(Text, nullable=False)
    status = Column(String(30), default="dispatched") # dispatched, pending, failed
    due_date = Column(Date, nullable=False)
    created_at = Column(DateTime, default=utcnow)

    water_source = relationship("WaterSource")


# ----------------------------------------------------
# 28. Daily Resident Water Supply Verifications ("Did water come today?")
# ----------------------------------------------------
class DailySupplyVerification(Base):
    __tablename__ = "daily_supply_verifications"

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    household_id = Column(Integer, ForeignKey("households.id"), nullable=False)
    house_id_str = Column(String(50), index=True, nullable=False) # e.g. KAR-W01-H001
    ward_no = Column(Integer, index=True, nullable=False)
    verification_date = Column(Date, index=True, nullable=False)
    water_received = Column(Boolean, nullable=False) # True = Yes, water came today; False = No water
    supply_hours = Column(Float, default=2.0)
    pressure_rating = Column(String(30), default="good") # good, low, zero
    channel = Column(String(30), default="web") # web, whatsapp_stub, field_worker
    verified_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    household = relationship("Household")
    verified_by = relationship("User", foreign_keys=[verified_by_user_id])


# ----------------------------------------------------
# 29. Water Level Logs (OHTs, Borewells, Eris, Ponds)
# ----------------------------------------------------
class WaterLevelLog(Base):
    __tablename__ = "water_level_logs"

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    asset_type = Column(String(30), nullable=False)  # water_source, water_body
    asset_id = Column(Integer, nullable=False, index=True)
    asset_code = Column(String(50), nullable=False, index=True)
    asset_name = Column(String(150), nullable=False)
    level_value = Column(Float, nullable=False)
    unit = Column(String(20), default="meters")  # meters, feet, percent
    recorded_date = Column(Date, nullable=False, index=True)
    recorded_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    remarks = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    recorder = relationship("User", foreign_keys=[recorded_by_id])


# ----------------------------------------------------
# 30. Rainfall & RWH Configuration
# ----------------------------------------------------
class RainfallConfig(Base):
    __tablename__ = "rainfall_configs"

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    financial_year = Column(String(20), default="2024-2025")
    normal_annual_rainfall_mm = Column(Float, default=1210.0)
    northeast_monsoon_pct = Column(Float, default=58.0)
    southwest_monsoon_pct = Column(Float, default=35.0)
    summer_rainfall_pct = Column(Float, default=7.0)
    runoff_coefficient = Column(Float, default=0.80)
    rooftop_catchment_sqm = Column(Float, default=19200.0)
    rwh_structures_target = Column(Integer, default=8)
    rwh_structures_active = Column(Integer, default=7)
    remarks = Column(Text, nullable=True)
    updated_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


# ----------------------------------------------------
# 31. Assistant / Governance Notes
# ----------------------------------------------------
class AssistantNote(Base):
    __tablename__ = "assistant_notes"

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    indicator_code = Column(String(20), nullable=True, index=True)
    asset_code = Column(String(50), nullable=True)
    note_text = Column(Text, nullable=False)
    source = Column(String(30), default="ai_assistant")
    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=utcnow)

    author = relationship("User", foreign_keys=[created_by_id])


# ----------------------------------------------------
# 32. AI Assistant Pending Actions (Propose -> Confirm -> Undo)
# ----------------------------------------------------
class AIPendingAction(Base):
    __tablename__ = "ai_pending_actions"
    __table_args__ = (Index("ix_ai_pending_gp_user_status", "gp_id", "user_id", "status"),)

    id = Column(String(36), primary_key=True, index=True)  # UUID string
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    user_role = Column(String(40), nullable=False)
    action_type = Column(String(60), nullable=False)
    tool_name = Column(String(80), nullable=False)
    payload = Column(JSON, nullable=False)
    before_state = Column(JSON, nullable=True)
    after_state = Column(JSON, nullable=True)
    original_message = Column(Text, nullable=True)
    status = Column(String(20), default="pending", index=True)  # pending, confirmed, cancelled, expired, undone
    expires_at = Column(DateTime, nullable=False)
    confirmed_at = Column(DateTime, nullable=True)
    undo_expires_at = Column(DateTime, nullable=True)
    undone_at = Column(DateTime, nullable=True)
    applied_entity_type = Column(String(60), nullable=True)
    applied_entity_id = Column(String(100), nullable=True)
    audit_log_id = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    user = relationship("User", foreign_keys=[user_id])


# ----------------------------------------------------
# 33. Public Buildings for Rainwater Harvesting (RWH Planner)
# ----------------------------------------------------
class PublicBuilding(Base):
    __tablename__ = "public_buildings"
    __table_args__ = (UniqueConstraint("gp_id", "building_code", name="uq_building_gp_code"),)

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    building_code = Column(String(40), nullable=False, index=True)
    external_key = Column(String(80), index=True, nullable=True)
    name = Column(String(150), nullable=False)
    building_type = Column(String(50), nullable=False)  # school, anganwadi, panchayat_office, health_subcenter, community_hall
    ward_no = Column(Integer, nullable=False, default=1)
    roof_area_sqm = Column(Float, nullable=True)  # Nullable so missing-data detector flags unmeasured roofs
    roof_type = Column(String(40), default="rcc_concrete")
    has_existing_rwh = Column(Boolean, default=False)
    space_available_sqm = Column(Float, nullable=True)
    soil_note = Column(String(150), nullable=True)
    nearest_asset_code = Column(String(50), nullable=True)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


# ----------------------------------------------------
# 34. Water Budget Approvals (Indicator 9 Governance Gate)
# ----------------------------------------------------
class WaterBudgetApproval(Base):
    __tablename__ = "water_budget_approvals"

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    financial_year = Column(String(20), nullable=False, default="2024-2025")
    population = Column(Integer, nullable=False)
    lpcd_norm = Column(Float, default=55.0)
    dry_year_rainfall_reduction_pct = Column(Float, default=30.0)
    crisis_supply_disruption_pct = Column(Float, default=40.0)
    include_irrigation = Column(Boolean, default=True)
    irrigation_ml = Column(Float, nullable=True)
    livestock_ml = Column(Float, nullable=True)
    institutional_ml = Column(Float, nullable=True)
    is_approved_by_officer = Column(Boolean, default=False)
    approved_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    approved_at = Column(DateTime, nullable=True)
    evidence_id = Column(Integer, ForeignKey("evidence.id"), nullable=True)
    remarks = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow)


# ----------------------------------------------------
# 35. AI Assistant Thumbs Up/Down Feedback (Phase 9C)
# ----------------------------------------------------
class AIFeedback(Base):
    __tablename__ = "ai_feedback"

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True, default=1)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    user_role = Column(String(40), nullable=False, default="resident")
    language = Column(String(20), nullable=False, default="en")
    rating = Column(String(10), nullable=False)  # up, down
    message_excerpt = Column(Text, nullable=True)
    reply_excerpt = Column(Text, nullable=True)
    comment = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    user = relationship("User", foreign_keys=[user_id])


# ----------------------------------------------------
# 36. Stored Files & Media Ownership (Tenant-Scoped Files)
# ----------------------------------------------------
class StoredFile(Base):
    __tablename__ = "stored_files"
    __table_args__ = (Index("ix_stored_files_gp_key", "gp_id", "file_key"),)

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True)
    file_key = Column(String(120), unique=True, index=True, nullable=False)
    file_url = Column(String(255), nullable=False, index=True)
    storage_path = Column(String(255), nullable=False)
    content_type = Column(String(80), nullable=False, default="image/jpeg")
    size_bytes = Column(Integer, nullable=False, default=0)
    entity_type = Column(String(60), nullable=True)
    entity_id = Column(String(60), nullable=True)
    uploaded_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=utcnow)

    gram_panchayat = relationship("GramPanchayat")
    uploaded_by = relationship("User", foreign_keys=[uploaded_by_id])


# ----------------------------------------------------
# 37. Phase M2: Precomputed Roll-Up Summary & Trend Tables
# ----------------------------------------------------
class GPTheme4Summary(Base):
    """Precomputed GP-level PAI Theme 4 summary for fast Block/District/State roll-ups."""
    __tablename__ = "gp_theme4_summaries"

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), unique=True, nullable=False, index=True)
    block_id = Column(Integer, ForeignKey("blocks.id"), nullable=True, index=True)
    district_id = Column(Integer, ForeignKey("districts.id"), nullable=True, index=True)
    state_id = Column(Integer, ForeignKey("states.id"), nullable=True, index=True)

    lgd_code = Column(String(30), nullable=False, index=True)
    gp_code = Column(String(12), nullable=False, index=True)
    gp_name = Column(String(150), nullable=False)
    block_name = Column(String(100), nullable=False, default="")
    district_name = Column(String(100), nullable=False, default="")
    state_name = Column(String(100), nullable=False, default="")
    gp_status = Column(String(20), nullable=False, default="approved", index=True)

    has_data = Column(Boolean, nullable=False, default=False, index=True)
    indicators_reported_count = Column(Integer, nullable=False, default=0)
    data_completeness_pct = Column(Float, nullable=False, default=0.0)
    composite_score = Column(Float, nullable=True, index=True)  # NULL when has_data is False (never 0)
    star_rating = Column(Integer, nullable=True)
    tier_label = Column(String(80), nullable=False, default="No data")

    priority_a_count = Column(Integer, nullable=False, default=0)
    priority_b_count = Column(Integer, nullable=False, default=0)
    priority_c_count = Column(Integer, nullable=False, default=0)
    missing_count = Column(Integer, nullable=False, default=10)

    mandatory_priority_a_flag = Column(Boolean, nullable=False, default=False, index=True)
    mandatory_priority_a_codes = Column(JSON, nullable=False, default=list)
    indicator_statuses_json = Column(JSON, nullable=False, default=dict)

    last_updated_at = Column(DateTime, nullable=True, index=True)
    computed_at = Column(DateTime, default=utcnow, nullable=False)

    gram_panchayat = relationship("GramPanchayat")


class HierarchyRollupSummary(Base):
    """Precomputed roll-up summary per Block / District / State / Global scope."""
    __tablename__ = "hierarchy_rollup_summaries"
    __table_args__ = (UniqueConstraint("scope_level", "scope_id", name="uq_hierarchy_rollup_scope"),)

    id = Column(Integer, primary_key=True, index=True)
    scope_level = Column(String(20), nullable=False, index=True)  # block, district, state, global
    scope_id = Column(Integer, nullable=False, index=True)  # 0 for global
    scope_name = Column(String(150), nullable=False)
    parent_name = Column(String(150), nullable=True)

    total_gps = Column(Integer, nullable=False, default=0)
    reporting_gps = Column(Integer, nullable=False, default=0)
    no_data_gps = Column(Integer, nullable=False, default=0)
    avg_composite_score = Column(Float, nullable=True)  # Mean over reporting_gps ONLY (None if 0 reporting)
    avg_completeness_pct = Column(Float, nullable=False, default=0.0)

    total_priority_a = Column(Integer, nullable=False, default=0)
    total_priority_b = Column(Integer, nullable=False, default=0)
    total_priority_c = Column(Integer, nullable=False, default=0)
    mandatory_a_gp_count = Column(Integer, nullable=False, default=0)
    stale_gp_count = Column(Integer, nullable=False, default=0)

    weakest_indicators_json = Column(JSON, nullable=False, default=list)
    indicator_averages_json = Column(JSON, nullable=False, default=dict)
    computed_at = Column(DateTime, default=utcnow, nullable=False)


class GPScoreSnapshot(Base):
    """Periodic score snapshots per GP used for Block/District/State trend-over-time charts."""
    __tablename__ = "gp_score_snapshots"
    __table_args__ = (UniqueConstraint("gp_id", "period_label", name="uq_gp_score_snapshot_period"),)

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True)
    block_id = Column(Integer, nullable=True, index=True)
    district_id = Column(Integer, nullable=True, index=True)
    state_id = Column(Integer, nullable=True, index=True)

    period_label = Column(String(20), nullable=False, index=True)  # YYYY-MM
    snapshot_date = Column(Date, nullable=False, index=True)
    has_data = Column(Boolean, nullable=False, default=False)
    composite_score = Column(Float, nullable=True)
    data_completeness_pct = Column(Float, nullable=False, default=0.0)
    priority_a_count = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, default=utcnow)


# ----------------------------------------------------
# 38. Phase M3: Official LGD Directory, OTP Verification, GP Onboarding & Bulk Imports
# ----------------------------------------------------
class LgdDirectoryEntry(Base):
    """Official Local Government Directory catalog imported from CSV."""
    __tablename__ = "lgd_directory"

    id = Column(Integer, primary_key=True, index=True)
    state_lgd_code = Column(String(30), nullable=False, index=True)
    state_name = Column(String(120), nullable=False)
    district_lgd_code = Column(String(30), nullable=False, index=True)
    district_name = Column(String(120), nullable=False)
    block_lgd_code = Column(String(30), nullable=False, index=True)
    block_name = Column(String(120), nullable=False)
    gp_lgd_code = Column(String(30), unique=True, nullable=False, index=True)
    gp_name = Column(String(150), nullable=False, index=True)
    suggested_gp_code = Column(String(12), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class OtpVerification(Base):
    """Phone OTP verification challenge via OTPProvider abstraction."""
    __tablename__ = "otp_verifications"

    id = Column(Integer, primary_key=True, index=True)
    phone = Column(String(20), nullable=False, index=True)
    purpose = Column(String(40), nullable=False, default="gp_registration")
    otp_code_hash = Column(String(128), nullable=False)
    provider_name = Column(String(40), nullable=False, default="stub")
    attempts = Column(Integer, nullable=False, default=0)
    is_verified = Column(Boolean, nullable=False, default=False)
    verified_token = Column(String(100), unique=True, nullable=True, index=True)
    expires_at = Column(DateTime, nullable=False)
    verified_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow)


class GPRegistrationRequest(Base):
    """Self-service Gram Panchayat registration & Block/District approval workflow."""
    __tablename__ = "gp_registration_requests"

    id = Column(Integer, primary_key=True, index=True)
    lgd_code = Column(String(30), nullable=False, index=True)
    gp_code = Column(String(12), nullable=False, index=True)
    gp_name = Column(String(150), nullable=False)
    state_lgd_code = Column(String(30), nullable=False)
    state_name = Column(String(120), nullable=False)
    district_lgd_code = Column(String(30), nullable=False, index=True)
    district_name = Column(String(120), nullable=False)
    block_lgd_code = Column(String(30), nullable=False, index=True)
    block_name = Column(String(120), nullable=False)

    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True)
    applicant_user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    officer_name = Column(String(120), nullable=False)
    officer_email = Column(String(120), nullable=False)
    officer_phone = Column(String(20), nullable=False)
    phone_verified = Column(Boolean, nullable=False, default=False)
    privacy_notice_version = Column(String(40), nullable=False, default="DPDP-2023-M3-v1")
    languages = Column(JSON, nullable=False, default=lambda: ["en", "ta"])

    status = Column(String(20), nullable=False, default="pending", index=True)  # pending, approved, rejected, suspended
    reviewed_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    review_notes = Column(Text, nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    gram_panchayat = relationship("GramPanchayat")
    applicant_user = relationship("User", foreign_keys=[applicant_user_id])
    reviewed_by = relationship("User", foreign_keys=[reviewed_by_id])


class DataImportBatch(Base):
    """Tracks CSV/Excel dry-run previews, committed bulk imports, quality reports, and rollbacks."""
    __tablename__ = "data_import_batches"

    id = Column(Integer, primary_key=True, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True)
    uploaded_by_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    entity_type = Column(String(40), nullable=False, index=True)  # households, water_sources, water_bodies, public_buildings, opening_bills
    filename = Column(String(200), nullable=False)
    file_format = Column(String(16), nullable=False)  # csv, xlsx
    file_size_bytes = Column(Integer, nullable=False, default=0)
    conflict_mode = Column(String(20), nullable=False, default="skip")  # skip, update
    status = Column(String(20), nullable=False, default="preview", index=True)  # preview, committed, rolled_back, failed

    total_rows = Column(Integer, nullable=False, default=0)
    valid_rows = Column(Integer, nullable=False, default=0)
    error_rows = Column(Integer, nullable=False, default=0)
    inserted_count = Column(Integer, nullable=False, default=0)
    updated_count = Column(Integer, nullable=False, default=0)
    skipped_count = Column(Integer, nullable=False, default=0)

    errors_json = Column(JSON, nullable=False, default=list)
    preview_rows_json = Column(JSON, nullable=False, default=list)
    quality_report_json = Column(JSON, nullable=False, default=dict)
    staged_payload_json = Column(JSON, nullable=False, default=list)

    audit_log_id = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=utcnow)
    committed_at = Column(DateTime, nullable=True)
    rolled_back_at = Column(DateTime, nullable=True)
    rolled_back_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)

    gram_panchayat = relationship("GramPanchayat")
    uploaded_by = relationship("User", foreign_keys=[uploaded_by_id])
    rolled_back_by = relationship("User", foreign_keys=[rolled_back_by_id])


class DataImportItem(Base):
    """Row-level lineage & before-state snapshot enabling exact whole-batch rollback."""
    __tablename__ = "data_import_items"

    id = Column(Integer, primary_key=True, index=True)
    batch_id = Column(Integer, ForeignKey("data_import_batches.id"), nullable=False, index=True)
    gp_id = Column(Integer, ForeignKey("gram_panchayats.id"), nullable=False, index=True)
    entity_type = Column(String(40), nullable=False)
    record_id = Column(Integer, nullable=False, index=True)
    external_key = Column(String(80), nullable=False, index=True)
    operation = Column(String(20), nullable=False)  # insert, update
    before_state_json = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    batch = relationship("DataImportBatch")


# ----------------------------------------------------
# 39. Phase M4: Versioned Scoped Settings & Language Overrides
# ----------------------------------------------------
class ScopedSettingVersion(Base):
    """Hierarchical versioned rules & settings: global -> state -> gp overrides."""
    __tablename__ = "scoped_setting_versions"
    __table_args__ = (UniqueConstraint("scope_level", "scope_id", "version", name="uq_scoped_setting_ver"),)

    id = Column(Integer, primary_key=True, index=True)
    scope_level = Column(String(20), nullable=False, index=True)  # global, state, gp
    scope_id = Column(Integer, nullable=False, default=0, index=True)  # 0 for global
    version = Column(Integer, nullable=False, default=1)
    effective_from = Column(DateTime, default=utcnow, nullable=False, index=True)
    settings_json = Column(JSON, nullable=False, default=dict)
    change_reason = Column(String(255), nullable=True)
    updated_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True, index=True)
    created_at = Column(DateTime, default=utcnow)

    updated_by = relationship("User", foreign_keys=[updated_by_id])


class TranslationOverride(Base):
    """Per-scope admin translation overrides & machine-translation review tracking."""
    __tablename__ = "translation_overrides"
    __table_args__ = (
        UniqueConstraint("language_code", "scope_level", "scope_id", "translation_key", name="uq_trans_override"),
    )

    id = Column(Integer, primary_key=True, index=True)
    language_code = Column(String(16), nullable=False, index=True)
    scope_level = Column(String(20), nullable=False, default="global", index=True)  # global, state, gp
    scope_id = Column(Integer, nullable=False, default=0, index=True)
    translation_key = Column(String(120), nullable=False, index=True)
    translated_text = Column(Text, nullable=False)
    is_machine_generated = Column(Boolean, nullable=False, default=False)
    needs_review = Column(Boolean, nullable=False, default=False, index=True)
    updated_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    updated_by = relationship("User", foreign_keys=[updated_by_id])









