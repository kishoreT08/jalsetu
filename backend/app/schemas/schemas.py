from datetime import datetime, date, time
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, EmailStr, Field

# ----------------- User & Auth Schemas -----------------
class UserLogin(BaseModel):
    username: str
    password: str

class UserCreate(BaseModel):
    username: str
    email: EmailStr
    password: str
    full_name: str
    phone: Optional[str] = None
    role: str = "resident"
    ward_no: Optional[int] = None

class GramPanchayatResponse(BaseModel):
    id: int
    block_id: Optional[int] = None
    name: str
    lgd_code: Optional[str] = None
    gp_code: Optional[str] = None
    block_name: str
    district_name: str
    state_name: str
    pincode: str
    total_population: int
    total_households: int
    total_wards: int
    latitude: float
    longitude: float
    languages: Optional[List[str]] = ["en", "ta", "hi"]
    status: str = "approved"
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class UserResponse(BaseModel):
    id: int
    gp_id: Optional[int] = None
    scope_level: str = "gp"
    scope_id: Optional[int] = None
    username: str
    email: str
    full_name: str
    phone: Optional[str] = None
    role: str
    ward_no: Optional[int] = None
    is_active: bool
    active_gp: Optional[GramPanchayatResponse] = None
    allowed_gps: List[GramPanchayatResponse] = []

    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse
    active_gp: Optional[GramPanchayatResponse] = None
    allowed_gps: List[GramPanchayatResponse] = []

class TokenData(BaseModel):
    sub: Optional[str] = None
    role: Optional[str] = None
    gp_id: Optional[int] = None
    scope_level: Optional[str] = None
    scope_id: Optional[int] = None

# ----------------- Indicator Schemas (With EN, TA, HI names) -----------------
class IndicatorResponse(BaseModel):
    id: int
    code: str
    number: int
    name_en: str
    name_ta: str
    name_hi: str
    category: str
    indicator_type: str # 'ratio' or 'boolean'
    unit: str
    target_value: float
    default_weight: float
    current_weight: float
    numerator_description: Optional[str] = None
    denominator_description: Optional[str] = None
    yes_no_criteria: Optional[str] = None
    benchmark_description: Optional[str] = None

    class Config:
        from_attributes = True

class IndicatorDataPointResponse(BaseModel):
    id: int
    indicator_id: int
    gp_id: int
    indicator_code: str
    indicator_number: int
    name_en: str
    name_ta: str
    name_hi: str
    category: str
    indicator_type: str
    unit: str
    target_value: float
    weight: float
    numerator_value: Optional[float] = None
    denominator_value: Optional[float] = None
    boolean_value: Optional[bool] = None
    raw_value: float
    achievement_percentage: float
    weighted_score: float
    status: str
    period_year: int
    period_month: int
    remarks: Optional[str] = None
    recorded_by_name: Optional[str] = None
    recorded_at: datetime

    class Config:
        from_attributes = True

class IndicatorDataPointUpdate(BaseModel):
    indicator_code: Optional[str] = None
    numerator_value: Optional[float] = None
    denominator_value: Optional[float] = None
    boolean_value: Optional[bool] = None
    remarks: Optional[str] = None

class IndicatorWeightItem(BaseModel):
    indicator_code: str
    weight: float = Field(..., ge=0, le=100)

class IndicatorWeightsUpdateRequest(BaseModel):
    weights: List[IndicatorWeightItem]
    reason: Optional[str] = "Panchayat governance review"

class IndicatorStatusLogResponse(BaseModel):
    id: int
    indicator_id: int
    gp_id: int
    old_status: Optional[str] = None
    new_status: str
    old_score: Optional[float] = None
    new_score: float
    reason: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

class CompositeScoreResponse(BaseModel):
    total_score: float # 0 - 100
    star_rating: int # 1 to 5 stars
    tier_label: str
    total_weight_assigned: float
    normalized_score: float
    indicators_count: int
    achieved_indicators: int
    needs_action_count: int
    metrics: List[IndicatorDataPointResponse]

# ----------------- Household Schemas -----------------
class HouseholdResponse(BaseModel):
    id: int
    house_id: str
    resident_name: str # Masked for Residents/Public, Unmasked for Officers/Admins
    is_name_masked: bool = True
    ward_no: int
    has_tap_connection: bool
    tap_functional: bool
    daily_supply_hours: float
    water_source_id: Optional[int] = None
    water_source_name: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None

    class Config:
        from_attributes = True

class HouseholdCreate(BaseModel):
    house_id: Optional[str] = None
    resident_name: str
    ward_no: int
    has_tap_connection: bool = True
    tap_functional: bool = True
    daily_supply_hours: float = 2.5
    water_source_id: Optional[int] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None

# ----------------- Water Sources & Water Bodies Schemas -----------------
class WaterSourceResponse(BaseModel):
    id: int
    source_code: str
    name: str
    source_type: str
    ward_no: int
    capacity_litres: Optional[float] = None
    is_functional: bool
    latitude: float
    longitude: float

    class Config:
        from_attributes = True

class WaterBodyResponse(BaseModel):
    id: int
    body_code: str
    name: str
    body_type: str
    area_hectares: Optional[float] = None
    storage_capacity_mcft: Optional[float] = None
    is_desilted: bool
    last_desilted_date: Optional[date] = None
    needs_repair: bool
    latitude: float
    longitude: float

    class Config:
        from_attributes = True

# ----------------- Tasks & Evidence Schemas -----------------
class TaskCreate(BaseModel):
    indicator_id: Optional[int] = None
    indicator_code: Optional[str] = None
    assigned_to_id: int
    title: str
    description: Optional[str] = None
    due_date: date
    priority: str = "medium" # low, medium, high, urgent

class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    due_date: Optional[date] = None
    priority: Optional[str] = None
    status: Optional[str] = None
    assigned_to_id: Optional[int] = None

class TaskProofSubmit(BaseModel):
    file_url: str
    file_size_kb: Optional[int] = 512
    latitude: float
    longitude: float
    submission_notes: str
    title: Optional[str] = "After-Work Completion Proof"

class TaskApproval(BaseModel):
    review_notes: Optional[str] = "Work verified on site by Panchayat Officer. Benchmark achieved."

class TaskRejection(BaseModel):
    rejection_reason: str

class TaskResponse(BaseModel):
    id: int
    gp_id: int
    indicator_id: Optional[int] = None
    indicator_code: Optional[str] = None
    indicator_number: Optional[int] = None
    indicator_name_en: Optional[str] = None
    indicator_name_ta: Optional[str] = None
    indicator_name_hi: Optional[str] = None
    title: str
    description: Optional[str] = None
    due_date: Optional[date] = None
    is_overdue: bool = False
    days_overdue: int = 0
    priority: str
    status: str # assigned, in_progress, submitted_for_review, completed, rejected
    assigned_to_id: Optional[int] = None
    assigned_to_name: Optional[str] = None
    assigned_to_role: Optional[str] = None
    created_by_id: int
    created_by_name: Optional[str] = None
    after_work_evidence_id: Optional[int] = None
    after_work_evidence_url: Optional[str] = None
    after_work_latitude: Optional[float] = None
    after_work_longitude: Optional[float] = None
    after_work_timestamp: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    review_notes: Optional[str] = None
    reviewed_by_id: Optional[int] = None
    reviewed_by_name: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    submitted_at: Optional[datetime] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class TaskNotificationResponse(BaseModel):
    id: int
    task_id: int
    task_title: Optional[str] = None
    recipient_id: int
    notification_type: str
    title: str
    message: str
    is_read: bool = False
    created_at: datetime

    class Config:
        from_attributes = True

class EvidenceCreate(BaseModel):
    indicator_id: Optional[int] = None
    indicator_code: Optional[str] = None
    task_id: Optional[int] = None
    title: str
    evidence_type: str = "geo_tagged_image" # photo, geo_tagged_image, gram_sabha_resolution, test_certificate, sanction_order
    file_url: Optional[str] = None
    file_size_kb: Optional[int] = 512
    latitude: Optional[float] = None
    longitude: Optional[float] = None

class EvidenceResponse(BaseModel):
    id: int
    gp_id: int
    indicator_id: Optional[int] = None
    indicator_code: Optional[str] = None
    indicator_name: Optional[str] = None
    task_id: Optional[int] = None
    title: str
    evidence_type: str
    file_url: str
    signed_url: Optional[str] = None
    storage_prefix: Optional[str] = None
    file_size_kb: int
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    uploaded_by_id: Optional[int] = None
    uploaded_by_name: Optional[str] = None
    verified_by_id: Optional[int] = None
    verified_by_name: Optional[str] = None
    is_verified: bool = False
    verified_at: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True

# ----------------- Bills & Payments Schemas -----------------
class BillResponse(BaseModel):
    id: int
    gp_id: int
    task_id: Optional[int] = None
    bill_number: str
    vendor_name: str
    scheme_name: str
    category: str
    amount: float
    bill_date: date
    is_approved: bool
    created_at: datetime

    class Config:
        from_attributes = True

class PaymentResponse(BaseModel):
    id: int
    bill_id: int
    payment_reference: str
    payment_mode: str
    amount_paid: float
    payment_date: date
    status: str
    created_at: datetime

    class Config:
        from_attributes = True

# ----------------- Meetings & Decisions Schemas -----------------
class MeetingResponse(BaseModel):
    id: int
    gp_id: int
    meeting_type: str
    meeting_date: datetime
    location: str
    total_attendees: int
    women_attendees: int
    minutes_text: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

class MeetingDecisionResponse(BaseModel):
    id: int
    meeting_id: int
    indicator_id: Optional[int] = None
    resolution_number: str
    agenda_topic: str
    decision_summary: str
    is_implemented: bool
    created_at: datetime

    class Config:
        from_attributes = True

# ----------------- Complaints Schemas -----------------
# ----------------- Complaints Schemas -----------------
class ComplaintCreate(BaseModel):
    house_id_str: Optional[str] = None
    house_id: Optional[str] = None
    ward_no: int
    citizen_phone: str
    complaint_type: Optional[str] = None
    issue_type: Optional[str] = None
    category: Optional[str] = None
    description: str
    audio_recording_url: Optional[str] = None
    audio_note: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None

    def get_house_id(self) -> str:
        return self.house_id_str or self.house_id or "UNKNOWN"

    def get_complaint_type(self) -> str:
        return self.complaint_type or self.issue_type or self.category or "water_supply"

    def get_audio_url(self) -> Optional[str]:
        return self.audio_recording_url or self.audio_note

class ComplaintUpdate(BaseModel):
    status: str
    resolution_notes: Optional[str] = None
    assigned_worker_id: Optional[int] = None

class ComplaintClassifyRequest(BaseModel):
    text: str
    provider: Optional[str] = "offline_keyword"

class ComplaintClassifyResponse(BaseModel):
    category: str
    confidence: float
    linked_indicator_code: str
    linked_indicator_name: str
    routed_officer_name: str
    routed_officer_role: str
    assigned_worker_id: Optional[int] = None
    source: str
    explanation: str
    detected_keywords: List[str] = []

class ComplaintResponse(BaseModel):
    id: int
    ticket_no: str
    house_id_str: str
    house_id: Optional[str] = None
    ward_no: int
    citizen_phone: str
    complaint_type: str
    issue_type: Optional[str] = None
    category: Optional[str] = None
    linked_indicator_code: Optional[str] = None
    routed_to_name: Optional[str] = None
    routed_to_role: Optional[str] = None
    classifier_source: Optional[str] = None
    classifier_confidence: Optional[float] = None
    detected_keywords: Optional[str] = None
    description: str
    audio_recording_url: Optional[str] = None
    audio_note: Optional[str] = None
    status: str
    resolution_notes: Optional[str] = None
    assigned_worker_id: Optional[int] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    created_at: datetime
    resolved_at: Optional[datetime] = None

    class Config:
        from_attributes = True

GrievanceCreate = ComplaintCreate
GrievanceUpdate = ComplaintUpdate
GrievanceResponse = ComplaintResponse

# ----------------- FTK Tests & Supply Checks Schemas -----------------
class FtkTestCreate(BaseModel):
    source_id: Optional[int] = None
    asset_id: Optional[int] = None
    ph: float = Field(..., ge=0, le=14)
    turbidity_ntu: float = Field(..., ge=0)
    residual_chlorine_ppm: float = Field(..., ge=0)
    total_dissolved_solids_ppm: Optional[float] = 350.0
    coliform_bacteria: Optional[bool] = False
    coliform_present: Optional[bool] = False
    notes: Optional[str] = None

    def get_source_id(self) -> int:
        return self.source_id or self.asset_id or 1

    def get_coliform(self) -> bool:
        return bool(self.coliform_bacteria or self.coliform_present)

class FtkTestResponse(BaseModel):
    id: int
    source_id: int
    source_name: Optional[str] = None
    tested_by_id: int
    tester_name: Optional[str] = None
    test_date: datetime
    ph: float
    turbidity_ntu: float
    residual_chlorine_ppm: float
    total_dissolved_solids_ppm: Optional[float] = None
    coliform_bacteria: bool
    coliform_present: Optional[bool] = None
    chemical_status: str
    overall_status: Optional[str] = None
    overall_safe: bool
    notes: Optional[str] = None

    class Config:
        from_attributes = True
    tester_name: Optional[str] = None
    test_date: datetime
    ph: float
    turbidity_ntu: float
    residual_chlorine_ppm: float
    total_dissolved_solids_ppm: Optional[float] = None
    coliform_bacteria: bool
    chemical_status: str
    overall_safe: bool
    notes: Optional[str] = None

    class Config:
        from_attributes = True

class SupplyCheckCreate(BaseModel):
    source_id: int
    ward_no: int
    check_date: date
    hours_supplied: float
    pressure_status: str = "adequate"
    remarks: Optional[str] = None

class SupplyCheckResponse(BaseModel):
    id: int
    source_id: int
    source_name: Optional[str] = None
    checked_by_id: int
    check_date: date
    ward_no: int
    hours_supplied: float
    pressure_status: str
    remarks: Optional[str] = None

    class Config:
        from_attributes = True

# ----------------- Audit Log Schemas -----------------
class AuditLogResponse(BaseModel):
    id: int
    action: str
    entity_type: str
    entity_id: str
    user_id: Optional[int] = None
    user_role: str
    old_values: Optional[Any] = None
    new_values: Optional[Any] = None
    ip_address: Optional[str] = None
    timestamp: datetime

    class Config:
        from_attributes = True

# ----------------- Water Tariff & Billing Schemas -----------------
class WaterTariffConfigResponse(BaseModel):
    id: int
    gp_id: int
    tariff_name: str
    monthly_rate: float
    commercial_rate: float
    annual_supply_cost: float
    due_days: int
    is_active: bool
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class WaterTariffConfigUpdate(BaseModel):
    tariff_name: Optional[str] = None
    monthly_rate: Optional[float] = None
    commercial_rate: Optional[float] = None
    annual_supply_cost: Optional[float] = None
    due_days: Optional[int] = None
    is_active: Optional[bool] = None

class BillGenerateRequest(BaseModel):
    billing_month: int = Field(..., ge=1, le=12, description="Billing month (1-12)")
    billing_year: int = Field(..., ge=2020, le=2030, description="Billing year (e.g. 2024)")
    due_days: Optional[int] = 15
    ward_no: Optional[int] = None

class HouseholdWaterBillResponse(BaseModel):
    id: int
    gp_id: int
    household_id: int
    house_id: str
    resident_name: str
    is_name_masked: bool = True
    ward_no: int
    bill_number: str
    billing_month: int
    billing_year: int
    billing_period: str
    bill_date: date
    due_date: date
    tariff_rate: float
    arrears_amount: float
    amount_due: float
    amount_paid: float
    balance_due: float
    status: str
    created_at: datetime

    class Config:
        from_attributes = True

class WaterPaymentCreate(BaseModel):
    bill_id: int
    amount_paid: float = Field(..., gt=0, description="Amount paid in INR")
    payment_mode: str = Field("cash", description="'cash' or 'upi'")
    upi_reference: Optional[str] = None
    notes: Optional[str] = None

class HouseholdWaterPaymentResponse(BaseModel):
    id: int
    bill_id: int
    household_id: int
    house_id: str
    payment_reference: str
    receipt_number: str
    payment_mode: str
    upi_reference: Optional[str] = None
    amount_paid: float
    payment_date: date
    collected_by_id: Optional[int] = None
    collected_by_name: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

class PaymentReceiptResponse(BaseModel):
    receipt_number: str
    payment_reference: str
    payment_date: date
    payment_mode: str
    upi_reference: Optional[str] = None
    amount_paid: float
    bill_number: str
    billing_period: str
    household_id: int
    house_id: str
    resident_name: str
    is_name_masked: bool
    ward_no: int
    bill_amount_due: float
    previous_paid: float
    current_paid: float
    balance_remaining: float
    bill_status: str
    collected_by_name: Optional[str] = "Panchayat Office"
    panchayat_name: str = "Karasangal Gram Panchayat"
    block_name: str = "Kundrathur"
    district_name: str = "Kancheepuram"

class DefaulterHouseholdResponse(BaseModel):
    household_id: int
    house_id: str
    resident_name: str
    is_name_masked: bool
    ward_no: int
    has_tap_connection: bool
    unpaid_bills_count: int
    total_billed: float
    total_paid: float
    outstanding_balance: float
    latest_bill_number: Optional[str] = None
    latest_bill_id: Optional[int] = None
    oldest_due_date: Optional[date] = None
    months_overdue: int

class WardDefaulterSummary(BaseModel):
    ward_no: int
    total_households: int
    tap_connections: int
    defaulters_count: int
    defaulter_rate_pct: float
    total_billed: float
    total_collected: float
    total_arrears: float
    recovery_rate_pct: float

class MonthlyBillingTrend(BaseModel):
    month_year: str
    billing_year: int
    billing_month: int
    total_billed: float
    total_collected: float
    total_balance: float
    recovery_pct: float
    bills_count: int
    paid_count: int

class BillingSummaryResponse(BaseModel):
    panchayat_name: str
    tariff_monthly_rate: float
    annual_supply_cost: float
    total_households: int
    tap_connections_count: int
    total_bills_generated: int
    total_billed_amount: float
    total_collected_amount: float
    total_outstanding_amount: float
    collection_efficiency_pct: float
    recovery_against_annual_supply_cost_pct: float
    defaulter_households_count: int
    paid_bills_count: int
    partially_paid_bills_count: int
    unpaid_bills_count: int
    ward_summaries: List[WardDefaulterSummary]
    monthly_trends: List[MonthlyBillingTrend]

class BillingReminderRequest(BaseModel):
    bill_ids: Optional[List[int]] = None
    all_defaulters: Optional[bool] = False
    channel: str = Field("sms", description="'sms' or 'whatsapp'")
    language: str = Field("en", description="'en', 'ta', or 'hi'")

class BillingReminderResponse(BaseModel):
    total_sent: int
    channel: str
    language: str
    dispatched_reminders: List[Dict[str, Any]]

# ----------------- Gram Sabha Meetings & Decision Tracker Schemas -----------------
class MeetingCreate(BaseModel):
    title: Optional[str] = None
    meeting_type: str = "gram_sabha"
    meeting_date: datetime
    location: str = "Gram Panchayat Office Hall, Karasangal"
    chairperson_id: Optional[int] = None
    total_attendees: Optional[int] = 0
    women_attendees: Optional[int] = 0
    minutes_text: Optional[str] = None

class MeetingUpdate(BaseModel):
    title: Optional[str] = None
    meeting_type: Optional[str] = None
    meeting_date: Optional[datetime] = None
    location: Optional[str] = None
    chairperson_id: Optional[int] = None
    total_attendees: Optional[int] = None
    women_attendees: Optional[int] = None
    minutes_text: Optional[str] = None

class MeetingDecisionUpdate(BaseModel):
    status: Optional[str] = None # 'not_discussed', 'discussed', 'decided', 'in_progress', 'done'
    discussion_notes: Optional[str] = None
    decision_summary: Optional[str] = None
    responsible_person: Optional[str] = None
    deadline: Optional[date] = None
    resolution_number: Optional[str] = None
    is_implemented: Optional[bool] = None

class MeetingDecisionResponse(BaseModel):
    id: int
    meeting_id: int
    meeting_title: Optional[str] = None
    meeting_date: Optional[datetime] = None
    meeting_type: Optional[str] = None
    indicator_id: Optional[int] = None
    indicator_code: Optional[str] = None
    indicator_number: Optional[int] = None
    indicator_name_en: Optional[str] = None
    indicator_name_ta: Optional[str] = None
    indicator_name_hi: Optional[str] = None
    resolution_number: str
    agenda_topic: str
    discussion_notes: Optional[str] = None
    decision_summary: Optional[str] = None
    responsible_person: Optional[str] = None
    deadline: Optional[date] = None
    status: str
    is_overdue: bool = False
    days_overdue: int = 0
    carried_from_meeting_id: Optional[int] = None
    carried_from_meeting_title: Optional[str] = None
    carried_from_meeting_date: Optional[datetime] = None
    is_implemented: bool = False
    created_at: datetime

    class Config:
        from_attributes = True

class MeetingSummaryResponse(BaseModel):
    id: int
    gp_id: int
    title: Optional[str] = None
    meeting_type: str
    meeting_date: datetime
    location: str
    total_attendees: int
    women_attendees: int
    minutes_text: Optional[str] = None
    total_decisions_count: int = 0
    not_discussed_count: int = 0
    discussed_count: int = 0
    decided_count: int = 0
    in_progress_count: int = 0
    done_count: int = 0
    overdue_count: int = 0
    carried_count: int = 0
    created_at: datetime
    decisions: Optional[List[MeetingDecisionResponse]] = None

    class Config:
        from_attributes = True

class PublicDecisionTrackerResponse(BaseModel):
    panchayat_name: str
    block_name: str
    district_name: str
    total_meetings: int
    total_decisions: int
    status_counts: Dict[str, int]
    overdue_count: int
    decisions: List[MeetingDecisionResponse]

# ----------------- Feeder Channels & Blockage Reports Schemas -----------------
class FeederChannelCreate(BaseModel):
    channel_code: str
    name: str
    origin_name: Optional[str] = None
    destination_water_body_id: Optional[int] = None
    length_meters: float
    width_meters: float
    coordinates_json: Optional[str] = None
    status: Optional[str] = "flowing"
    silt_depth_cm: Optional[float] = 10.0
    is_mgnregs_eligible: Optional[bool] = True
    mgnregs_work_name: Optional[str] = None
    estimated_person_days: Optional[int] = 200

class FeederChannelResponse(BaseModel):
    id: int
    gp_id: int
    channel_code: str
    name: str
    origin_name: Optional[str] = None
    destination_water_body_id: Optional[int] = None
    destination_water_body_name: Optional[str] = None
    length_meters: float
    width_meters: float
    coordinates_json: Optional[str] = None
    status: str
    silt_depth_cm: float
    is_mgnregs_eligible: bool
    mgnregs_work_name: Optional[str] = None
    estimated_person_days: int
    desilting_priority_rank: int
    last_cleared_date: Optional[date] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class BlockageReportCreate(BaseModel):
    asset_type: str = Field(..., description="pond, tank, well, feeder_channel")
    water_body_id: Optional[int] = None
    feeder_channel_id: Optional[int] = None
    location_name: str
    latitude: float
    longitude: float
    blockage_type: str = Field(..., description="solid_waste, heavy_silt, invasive_weeds, bund_collapse, plastic_dump, other")
    severity: str = Field("medium", description="low, medium, high, critical")
    description: str
    photo_url: str = Field(..., description="Mandatory Before photo of blockage")
    photo_size_kb: Optional[int] = 512
    citizen_name: Optional[str] = "Resident"
    citizen_phone: Optional[str] = None

class BlockageClearanceRequest(BaseModel):
    after_photo_url: str = Field(..., description="Mandatory after-clearing photo proof")
    clearing_notes: str = Field(..., description="Officer sign-off and clearing report")
    mgnregs_person_days_used: Optional[int] = None

class BlockageReportResponse(BaseModel):
    id: int
    gp_id: int
    ticket_no: str
    reported_by_id: Optional[int] = None
    citizen_name: str
    citizen_phone: Optional[str] = None
    asset_type: str
    water_body_id: Optional[int] = None
    water_body_name: Optional[str] = None
    feeder_channel_id: Optional[int] = None
    feeder_channel_name: Optional[str] = None
    location_name: str
    latitude: float
    longitude: float
    blockage_type: str
    severity: str
    description: str
    photo_url: str
    photo_size_kb: int
    status: str
    is_cleared: bool
    cleared_at: Optional[datetime] = None
    cleared_by_id: Optional[int] = None
    cleared_by_name: Optional[str] = None
    clearing_notes: Optional[str] = None
    after_photo_url: Optional[str] = None
    parent_blockage_id: Optional[int] = None
    duplicate_count: int = 1
    desilting_priority_score: float
    desilting_priority_rank: Optional[int] = None
    is_mgnregs_nrm_eligible: bool
    mgnregs_work_code: Optional[str] = None
    mgnregs_person_days: int
    estimated_cost_inr: float
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class DesiltingPriorityItemResponse(BaseModel):
    rank: int
    asset_id: int
    asset_type: str
    asset_name: str
    asset_code: str
    current_status: str
    total_blockage_reports: int
    active_blockages: int
    silt_depth_cm: Optional[float] = None
    priority_score: float
    is_mgnregs_nrm_candidate: bool
    mgnregs_work_name: str
    mgnregs_estimated_person_days: int
    estimated_budget_inr: float
    action_required: str
    latitude: float
    longitude: float

class SentinelNdwiLayerResponse(BaseModel):
    panchayat_name: str
    block_name: str
    district_name: str
    satellite_mission: str
    pass_timestamp: str
    resolution_meters: int
    ndwi_formula: str
    total_water_spread_hectares: float
    total_full_capacity_hectares: float
    saturation_percentage: float
    features: List[Dict[str, Any]]


# ----------------- Water Quality Alerts Schemas -----------------
class WaterQualityAlertResponse(BaseModel):
    id: int
    gp_id: int
    source_id: int
    source_code: Optional[str] = None
    source_name: Optional[str] = None
    ward_no: Optional[int] = None
    ftk_test_id: Optional[int] = None
    alert_type: str
    severity: str
    parameter_name: str
    recorded_value: str
    safe_limit: str
    title: str
    message: str
    remedial_action: str
    is_resolved: bool
    resolved_at: Optional[datetime] = None
    resolved_by_id: Optional[int] = None
    resolved_by_name: Optional[str] = None
    resolution_notes: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

class WaterQualityAlertResolve(BaseModel):
    resolution_notes: str = Field(..., description="Remedial action taken, e.g. super chlorination, bleaching")
    action_taken: Optional[str] = "super_chlorination"
    retest_scheduled: Optional[bool] = True


# ----------------- Water Testing Reminders Schemas -----------------
class WaterTestingReminderCreate(BaseModel):
    source_id: int
    reminder_type: Optional[str] = "routine_bi_weekly"
    recipient_name: Optional[str] = "Jal Bandhu / VWSC Member"
    recipient_phone: Optional[str] = "+919840112233"
    channel: Optional[str] = "whatsapp_stub"
    due_date: Optional[date] = None

class WaterTestingReminderResponse(BaseModel):
    id: int
    gp_id: int
    source_id: int
    source_code: Optional[str] = None
    source_name: Optional[str] = None
    ward_no: Optional[int] = None
    reminder_type: str
    recipient_name: str
    recipient_phone: Optional[str] = None
    channel: str
    message: str
    status: str
    due_date: date
    created_at: datetime

    class Config:
        from_attributes = True


# ----------------- Source Testing Status & 100% Progress Bar -----------------
class WaterTestingSourceStatusResponse(BaseModel):
    source_id: int
    source_code: str
    name: str
    source_type: str
    ward_no: int
    is_functional: bool
    water_quality_status: str
    last_tested_date: Optional[datetime] = None
    test_interval_days: int
    next_due_date: Optional[date] = None
    days_until_due: Optional[int] = None
    is_overdue: bool
    active_alert_count: int
    total_tests_logged: int
    latest_ph: Optional[float] = None
    latest_turbidity: Optional[float] = None
    latest_chlorine: Optional[float] = None
    latest_coliform: Optional[bool] = None

class Ftk100PercentProgressBarResponse(BaseModel):
    cycle_name: str
    total_functional_sources: int
    tested_sources_in_cycle: int
    untested_sources_in_cycle: int
    testing_progress_percent: float
    target_percent: float = 100.0
    is_100_percent_achieved: bool
    safe_sources_count: int
    unsafe_sources_count: int
    needs_chlorination_count: int
    overdue_sources_count: int
    active_alerts_count: int
    cycle_end_date: date
    days_remaining_in_cycle: int


# ----------------- Resident Daily Supply Verification Schemas -----------------
class DailySupplyVerificationCreate(BaseModel):
    household_id: Optional[int] = None
    house_id_str: str = Field(..., description="e.g. KAR-W01-H001")
    water_received: bool = Field(..., description="True if water received today, False if dry/no water")
    supply_hours: Optional[float] = 2.0
    pressure_rating: Optional[str] = "good"
    channel: Optional[str] = "web"
    notes: Optional[str] = None

class DailySupplyVerificationResponse(BaseModel):
    id: int
    gp_id: int
    household_id: int
    house_id_str: str
    ward_no: int
    verification_date: date
    water_received: bool
    supply_hours: float
    pressure_rating: str
    channel: str
    verified_by_user_id: Optional[int] = None
    notes: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

class WhatsAppSupplyMessageStub(BaseModel):
    sender_phone: str = Field(..., description="Citizen WhatsApp phone number e.g. +919840123456")
    message_text: str = Field(..., description="Message like 'YES KAR-W01-H001' or 'NO KAR-W01-H002'")

class WhatsAppSupplyStubResponse(BaseModel):
    status: str
    parsed_house_id: str
    water_received: bool
    ward_no: int
    reply_message: str
    verification_id: Optional[int] = None


# ----------------- Coverage Gap View Schemas -----------------
class WardCoverageGapItem(BaseModel):
    ward_no: int
    total_households: int
    official_tap_connections: int
    official_tap_percent: float
    verified_water_received: int
    verified_no_water: int
    verified_supply_percent: float
    reliability_gap_percent: float
    status: str # normal, attention_needed, critical_deficit

class CoverageGapResponse(BaseModel):
    verification_date: date
    total_households: int
    official_tap_connections: int
    official_coverage_percent: float
    verified_supply_today_count: int
    water_received_today_count: int
    water_not_received_today_count: int
    unreported_today_count: int
    verified_supply_percent: float
    reliability_gap_percent: float
    ward_breakdown: List[WardCoverageGapItem]
    dry_households_attention_list: List[Dict[str, Any]]



