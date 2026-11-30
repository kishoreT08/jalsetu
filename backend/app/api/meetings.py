"""
JalSetu - Gram Sabha Meetings & Decision Tracker API
Features:
- Agenda covering all 10 PAI Theme 4 LSDG indicators for each meeting
- Record discussion notes, decisions, responsible person, deadline
- Status pipeline: Not discussed -> Discussed -> Decided -> In progress -> Done
- Link every decision to its indicator
- Automatic carryover of unfinished decisions into the next meeting
- Public decision tracker page with overdue flagging
"""

from datetime import datetime, date, timezone
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.core.database import get_db
from app.models.models import (
    GramPanchayat, User, Meeting, MeetingDecision, Indicator, UserRole
)
from app.schemas.schemas import (
    MeetingCreate, MeetingUpdate, MeetingDecisionUpdate,
    MeetingDecisionResponse, MeetingSummaryResponse,
    PublicDecisionTrackerResponse
)
from app.api.deps import get_current_user_optional, require_roles
from app.services.audit_service import log_audit_event

router = APIRouter()

VALID_STATUSES = ["not_discussed", "discussed", "decided", "in_progress", "done"]

def calculate_overdue(deadline: Optional[date], current_status: str):
    if not deadline or current_status == "done":
        return False, 0
    today = date.today()
    if deadline < today:
        return True, (today - deadline).days
    return False, 0

def build_decision_response(decision: MeetingDecision, indicators_map: Dict[int, Indicator], meetings_map: Dict[int, Meeting]) -> MeetingDecisionResponse:
    ind = indicators_map.get(decision.indicator_id) if decision.indicator_id else None
    carried_meeting = meetings_map.get(decision.carried_from_meeting_id) if decision.carried_from_meeting_id else None
    parent_meeting = meetings_map.get(decision.meeting_id)

    is_overdue, days_overdue = calculate_overdue(decision.deadline, decision.status)

    return MeetingDecisionResponse(
        id=decision.id,
        meeting_id=decision.meeting_id,
        meeting_title=parent_meeting.title if parent_meeting else None,
        meeting_date=parent_meeting.meeting_date if parent_meeting else None,
        meeting_type=parent_meeting.meeting_type if parent_meeting else None,
        indicator_id=decision.indicator_id,
        indicator_code=ind.code if ind else None,
        indicator_number=ind.number if ind else None,
        indicator_name_en=ind.name_en if ind else None,
        indicator_name_ta=ind.name_ta if ind else None,
        indicator_name_hi=ind.name_hi if ind else None,
        resolution_number=decision.resolution_number,
        agenda_topic=decision.agenda_topic,
        discussion_notes=decision.discussion_notes,
        decision_summary=decision.decision_summary,
        responsible_person=decision.responsible_person,
        deadline=decision.deadline,
        status=decision.status or "not_discussed",
        is_overdue=is_overdue,
        days_overdue=days_overdue,
        carried_from_meeting_id=decision.carried_from_meeting_id,
        carried_from_meeting_title=carried_meeting.title if carried_meeting else None,
        carried_from_meeting_date=carried_meeting.meeting_date if carried_meeting else None,
        is_implemented=bool(decision.is_implemented or decision.status == "done"),
        created_at=decision.created_at or datetime.now(timezone.utc)
    )

def build_meeting_summary(meeting: Meeting, indicators_map: Dict[int, Indicator], meetings_map: Dict[int, Meeting], include_decisions: bool = True) -> MeetingSummaryResponse:
    decisions_list = meeting.decisions or []
    total = len(decisions_list)
    counts = {s: 0 for s in VALID_STATUSES}
    overdue_count = 0
    carried_count = 0

    dec_responses = []
    for d in decisions_list:
        st = d.status if d.status in counts else "not_discussed"
        counts[st] += 1
        is_overdue, _ = calculate_overdue(d.deadline, d.status)
        if is_overdue:
            overdue_count += 1
        if d.carried_from_meeting_id:
            carried_count += 1
        if include_decisions:
            dec_responses.append(build_decision_response(d, indicators_map, meetings_map))

    # Sort decisions by indicator number (1 to 10)
    if include_decisions:
        dec_responses.sort(key=lambda x: (x.indicator_number or 999, x.id))

    return MeetingSummaryResponse(
        id=meeting.id,
        gp_id=meeting.gp_id,
        title=meeting.title or f"{meeting.meeting_type.replace('_', ' ').title()} - {meeting.meeting_date.strftime('%d %b %Y')}",
        meeting_type=meeting.meeting_type,
        meeting_date=meeting.meeting_date,
        location=meeting.location,
        total_attendees=meeting.total_attendees or 0,
        women_attendees=meeting.women_attendees or 0,
        minutes_text=meeting.minutes_text,
        total_decisions_count=total,
        not_discussed_count=counts["not_discussed"],
        discussed_count=counts["discussed"],
        decided_count=counts["decided"],
        in_progress_count=counts["in_progress"],
        done_count=counts["done"],
        overdue_count=overdue_count,
        carried_count=carried_count,
        created_at=meeting.created_at or datetime.now(timezone.utc),
        decisions=dec_responses if include_decisions else None
    )


@router.post("", response_model=MeetingSummaryResponse, status_code=status.HTTP_201_CREATED)
def create_meeting(
    payload: MeetingCreate,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """
    Creates a new Gram Sabha or VWSC meeting.
    Automatically initializes agenda items covering all 10 PAI Theme 4 indicators.
    Carries over unfinished decisions from previous meeting in the Gram Panchayat.
    """
    gp = db.query(GramPanchayat).first()
    gp_id = gp.id if gp else 1

    # Format title if none provided
    meeting_title = payload.title
    if not meeting_title:
        formatted_date = payload.meeting_date.strftime("%d %B %Y")
        meeting_title = f"{payload.meeting_type.replace('_', ' ').title()} - {formatted_date}"

    # Determine chairperson
    chair_id = payload.chairperson_id
    if not chair_id and current_user:
        chair_id = current_user.id

    new_meeting = Meeting(
        gp_id=gp_id,
        chairperson_id=chair_id,
        title=meeting_title,
        meeting_type=payload.meeting_type,
        meeting_date=payload.meeting_date,
        location=payload.location,
        total_attendees=payload.total_attendees or 0,
        women_attendees=payload.women_attendees or 0,
        minutes_text=payload.minutes_text
    )
    db.add(new_meeting)
    db.flush() # get new_meeting.id

    # 1. Fetch all 10 indicators
    indicators = db.query(Indicator).order_by(Indicator.number.asc()).all()

    # 2. Check for most recent previous meeting to carry over unfinished decisions
    previous_meeting = db.query(Meeting).filter(
        Meeting.gp_id == gp_id,
        Meeting.id != new_meeting.id,
        Meeting.meeting_date <= payload.meeting_date
    ).order_by(desc(Meeting.meeting_date), desc(Meeting.id)).first()

    # If no meeting strictly before, just check any other meeting
    if not previous_meeting:
        previous_meeting = db.query(Meeting).filter(
            Meeting.gp_id == gp_id,
            Meeting.id != new_meeting.id
        ).order_by(desc(Meeting.meeting_date), desc(Meeting.id)).first()

    # Map previous unfinished decisions by indicator_id
    unfinished_prev_by_ind = {}
    other_unfinished = []
    if previous_meeting:
        prev_decisions = db.query(MeetingDecision).filter(
            MeetingDecision.meeting_id == previous_meeting.id,
            MeetingDecision.status != "done"
        ).all()
        for pd in prev_decisions:
            if pd.indicator_id:
                unfinished_prev_by_ind[pd.indicator_id] = pd
            else:
                other_unfinished.append(pd)

    # 3. Create agenda covering all 10 indicators
    for ind in indicators:
        res_no = f"RES/{payload.meeting_date.year}/{new_meeting.id:02d}/IND{ind.number:02d}"
        if ind.id in unfinished_prev_by_ind:
            # Carry unfinished decision into the next meeting!
            prev_d = unfinished_prev_by_ind[ind.id]
            carried_decision = MeetingDecision(
                meeting_id=new_meeting.id,
                indicator_id=ind.id,
                resolution_number=res_no,
                agenda_topic=f"Review & Carryover: {ind.name_en}",
                discussion_notes=prev_d.discussion_notes or f"Carried over from {previous_meeting.title or 'previous Gram Sabha'}",
                decision_summary=prev_d.decision_summary or f"Follow-up on target for {ind.name_en}",
                responsible_person=prev_d.responsible_person or "Panchayat Secretary / VWSC",
                deadline=prev_d.deadline,
                status=prev_d.status if prev_d.status in VALID_STATUSES else "in_progress",
                carried_from_meeting_id=previous_meeting.id,
                is_implemented=False
            )
            db.add(carried_decision)
        else:
            # Fresh agenda item for this indicator
            fresh_decision = MeetingDecision(
                meeting_id=new_meeting.id,
                indicator_id=ind.id,
                resolution_number=res_no,
                agenda_topic=f"Action Plan & Review: {ind.name_en}",
                discussion_notes="",
                decision_summary=f"Agenda resolution scheduled to address {ind.name_en} ({ind.code}).",
                responsible_person="Panchayat Secretary / VWSC",
                deadline=None,
                status="not_discussed",
                carried_from_meeting_id=None,
                is_implemented=False
            )
            db.add(fresh_decision)

    # Also carry forward any general unfinished decisions
    for pd in other_unfinished:
        carried_general = MeetingDecision(
            meeting_id=new_meeting.id,
            indicator_id=None,
            resolution_number=f"RES/{payload.meeting_date.year}/{new_meeting.id:02d}/GEN",
            agenda_topic=pd.agenda_topic,
            discussion_notes=pd.discussion_notes,
            decision_summary=pd.decision_summary,
            responsible_person=pd.responsible_person,
            deadline=pd.deadline,
            status=pd.status,
            carried_from_meeting_id=previous_meeting.id,
            is_implemented=False
        )
        db.add(carried_general)

    db.commit()
    db.refresh(new_meeting)

    # Audit log
    if current_user:
        log_audit_event(
            db=db,
            performed_by=current_user,
            action="CREATE_GRAM_SABHA_MEETING",
            entity_type="Meeting",
            entity_id=str(new_meeting.id),
            details=f"Created meeting '{new_meeting.title}' with agenda for all 10 indicators. Carried over {len(unfinished_prev_by_ind) + len(other_unfinished)} unfinished items."
        )

    # Maps for response building
    indicators_map = {i.id: i for i in db.query(Indicator).all()}
    meetings_map = {m.id: m for m in db.query(Meeting).all()}

    return build_meeting_summary(new_meeting, indicators_map, meetings_map, include_decisions=True)


@router.get("", response_model=List[MeetingSummaryResponse])
def list_meetings(
    db: Session = Depends(get_db)
):
    """
    Lists all Gram Sabha and VWSC meetings with high-level decision & attendee metrics.
    """
    meetings = db.query(Meeting).order_by(desc(Meeting.meeting_date), desc(Meeting.id)).all()
    indicators_map = {i.id: i for i in db.query(Indicator).all()}
    meetings_map = {m.id: m for m in meetings}

    return [build_meeting_summary(m, indicators_map, meetings_map, include_decisions=False) for m in meetings]


@router.get("/{meeting_id}", response_model=MeetingSummaryResponse)
def get_meeting_detail(
    meeting_id: int,
    db: Session = Depends(get_db)
):
    """
    Returns full details for a specific meeting, including all 10+ indicator agenda items and decisions.
    """
    meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")

    indicators_map = {i.id: i for i in db.query(Indicator).all()}
    meetings_map = {m.id: m for m in db.query(Meeting).all()}

    return build_meeting_summary(meeting, indicators_map, meetings_map, include_decisions=True)


@router.put("/{meeting_id}", response_model=MeetingSummaryResponse)
def update_meeting(
    meeting_id: int,
    payload: MeetingUpdate,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """
    Updates meeting metadata (title, date, attendees, minutes notes).
    """
    meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")

    if payload.title is not None:
        meeting.title = payload.title
    if payload.meeting_type is not None:
        meeting.meeting_type = payload.meeting_type
    if payload.meeting_date is not None:
        meeting.meeting_date = payload.meeting_date
    if payload.location is not None:
        meeting.location = payload.location
    if payload.chairperson_id is not None:
        meeting.chairperson_id = payload.chairperson_id
    if payload.total_attendees is not None:
        meeting.total_attendees = payload.total_attendees
    if payload.women_attendees is not None:
        meeting.women_attendees = payload.women_attendees
    if payload.minutes_text is not None:
        meeting.minutes_text = payload.minutes_text

    db.commit()
    db.refresh(meeting)

    indicators_map = {i.id: i for i in db.query(Indicator).all()}
    meetings_map = {m.id: m for m in db.query(Meeting).all()}

    return build_meeting_summary(meeting, indicators_map, meetings_map, include_decisions=True)


@router.delete("/{meeting_id}", status_code=status.HTTP_200_OK)
def delete_meeting(
    meeting_id: int,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """
    Deletes a meeting and its decisions.
    """
    meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")

    db.delete(meeting)
    db.commit()
    return {"status": "deleted", "meeting_id": meeting_id}


@router.put("/decisions/{decision_id}", response_model=MeetingDecisionResponse)
def update_meeting_decision(
    decision_id: int,
    payload: MeetingDecisionUpdate,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """
    Updates an agenda decision item:
    - Status pipeline ('not_discussed', 'discussed', 'decided', 'in_progress', 'done')
    - Discussion notes
    - Decision summary
    - Responsible person
    - Deadline
    - Resolution number
    """
    decision = db.query(MeetingDecision).filter(MeetingDecision.id == decision_id).first()
    if not decision:
        raise HTTPException(status_code=404, detail="Meeting decision not found")

    if payload.status is not None:
        if payload.status not in VALID_STATUSES:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid status '{payload.status}'. Allowed values are: {', '.join(VALID_STATUSES)}"
            )
        decision.status = payload.status
        if payload.status == "done":
            decision.is_implemented = True
        elif payload.is_implemented is None:
            decision.is_implemented = False

    if payload.discussion_notes is not None:
        decision.discussion_notes = payload.discussion_notes
    if payload.decision_summary is not None:
        decision.decision_summary = payload.decision_summary
    if payload.responsible_person is not None:
        decision.responsible_person = payload.responsible_person
    if payload.deadline is not None:
        decision.deadline = payload.deadline
    if payload.resolution_number is not None:
        decision.resolution_number = payload.resolution_number
    if payload.is_implemented is not None:
        decision.is_implemented = payload.is_implemented

    db.commit()
    db.refresh(decision)

    # Audit log
    if current_user:
        log_audit_event(
            db=db,
            performed_by=current_user,
            action="UPDATE_MEETING_DECISION",
            entity_type="MeetingDecision",
            entity_id=str(decision.id),
            details=f"Updated decision {decision.resolution_number} to status '{decision.status}'. Responsible: {decision.responsible_person}"
        )

    indicators_map = {i.id: i for i in db.query(Indicator).all()}
    meetings_map = {m.id: m for m in db.query(Meeting).all()}

    return build_decision_response(decision, indicators_map, meetings_map)


@router.get("/decisions/public-tracker", response_model=PublicDecisionTrackerResponse)
def get_public_decision_tracker(
    indicator_id: Optional[int] = Query(None, description="Filter by indicator ID"),
    indicator_code: Optional[str] = Query(None, description="Filter by indicator code, e.g. IND_01"),
    status: Optional[str] = Query(None, description="Filter by pipeline status"),
    meeting_id: Optional[int] = Query(None, description="Filter by meeting ID"),
    overdue_only: Optional[bool] = Query(False, description="Filter only overdue decisions"),
    search: Optional[str] = Query(None, description="Search resolution, topic, notes, or responsible person"),
    db: Session = Depends(get_db)
):
    """
    Public Decision Tracker Page Endpoint:
    Accessible to all citizens without login.
    Displays all Gram Sabha resolutions, indicator linkage, status pipeline, and overdue flags.
    """
    gp = db.query(GramPanchayat).first()
    gp_name = gp.name if gp else "Karasangal Gram Panchayat"
    block_name = gp.block_name if gp else "Kundrathur"
    district_name = gp.district_name if gp else "Kancheepuram"

    indicators_map = {i.id: i for i in db.query(Indicator).all()}
    meetings_map = {m.id: m for m in db.query(Meeting).all()}

    query = db.query(MeetingDecision).join(Meeting, MeetingDecision.meeting_id == Meeting.id)

    # Filter by GP if meetings belong to GP
    if gp:
        query = query.filter(Meeting.gp_id == gp.id)

    all_decisions = query.order_by(desc(Meeting.meeting_date), desc(MeetingDecision.id)).all()

    # Pre-calculate counts across all decisions
    status_counts = {s: 0 for s in VALID_STATUSES}
    total_overdue = 0
    total_meetings = len(meetings_map)

    for d in all_decisions:
        st = d.status if d.status in status_counts else "not_discussed"
        status_counts[st] += 1
        is_od, _ = calculate_overdue(d.deadline, d.status)
        if is_od:
            total_overdue += 1

    # Apply filters
    filtered_list = []
    for d in all_decisions:
        ind = indicators_map.get(d.indicator_id) if d.indicator_id else None

        if indicator_id is not None and d.indicator_id != indicator_id:
            continue
        if indicator_code is not None and (not ind or ind.code != indicator_code):
            continue
        if status is not None and d.status != status:
            continue
        if meeting_id is not None and d.meeting_id != meeting_id:
            continue

        is_od, days_od = calculate_overdue(d.deadline, d.status)
        if overdue_only and not is_od:
            continue

        if search:
            s_lower = search.lower()
            topic = (d.agenda_topic or "").lower()
            res_no = (d.resolution_number or "").lower()
            notes = (d.discussion_notes or "").lower()
            resp_p = (d.responsible_person or "").lower()
            summary = (d.decision_summary or "").lower()
            ind_name = (ind.name_en if ind else "").lower()
            if not any(s_lower in field for field in [topic, res_no, notes, resp_p, summary, ind_name]):
                continue

        filtered_list.append(build_decision_response(d, indicators_map, meetings_map))

    return PublicDecisionTrackerResponse(
        panchayat_name=gp_name,
        block_name=block_name,
        district_name=district_name,
        total_meetings=total_meetings,
        total_decisions=len(all_decisions),
        status_counts=status_counts,
        overdue_count=total_overdue,
        decisions=filtered_list
    )


@router.post("/seed-demo", response_model=Dict[str, Any])
def seed_demo_meetings(
    db: Session = Depends(get_db)
):
    """
    Seeds 2 demo Gram Sabha meetings with realistic data across all 10 indicators,
    including carried-over decisions and overdue items for instant verification.
    """
    existing_count = db.query(Meeting).count()
    if existing_count > 0:
        return {"status": "skipped", "message": f"Already has {existing_count} meetings in database"}

    gp = db.query(GramPanchayat).first()
    gp_id = gp.id if gp else 1
    indicators = db.query(Indicator).order_by(Indicator.number.asc()).all()

    # Meeting 1: Held 45 days ago (Q1 Gram Sabha)
    m1_date = datetime.now(timezone.utc).replace(hour=10, minute=0, second=0)
    # subtract 45 days
    from datetime import timedelta
    m1_date = m1_date - timedelta(days=45)

    meeting_1 = Meeting(
        gp_id=gp_id,
        title="Gram Sabha - Q1 Water & Sanitation Review",
        meeting_type="gram_sabha",
        meeting_date=m1_date,
        location="Community Hall, Karasangal Main Road",
        total_attendees=142,
        women_attendees=68,
        minutes_text="Comprehensive review of all 10 PAI Theme 4 LSDG indicators with ward members, SHG federations, and VWSC members."
    )
    db.add(meeting_1)
    db.flush()

    # Create 10 decisions for Meeting 1 with various initial statuses
    # Let IND_01, IND_02, IND_05 be marked "done"
    # Let IND_03, IND_04, IND_06 be "in_progress" with deadline in past (overdue!)
    # Let IND_07, IND_08 be "decided"
    # Let IND_09, IND_10 be "discussed"
    m1_decisions = []
    for ind in indicators:
        res_no = f"RES/{m1_date.year}/{meeting_1.id:02d}/IND{ind.number:02d}"
        if ind.number in [1, 2, 5]:
            d = MeetingDecision(
                meeting_id=meeting_1.id,
                indicator_id=ind.id,
                resolution_number=res_no,
                agenda_topic=f"Review of {ind.name_en}",
                discussion_notes=f"Achieved benchmark target for {ind.name_en}. Field verification completed.",
                decision_summary=f"Resolved to record 100% compliance on {ind.name_en}.",
                responsible_person="Panchayat Secretary & VWSC",
                deadline=(m1_date + timedelta(days=30)).date(),
                status="done",
                is_implemented=True
            )
        elif ind.number in [3, 4]:
            # Overdue item: deadline was 10 days ago!
            d = MeetingDecision(
                meeting_id=meeting_1.id,
                indicator_id=ind.id,
                resolution_number=res_no,
                agenda_topic=f"Desilting & RWH Setup: {ind.name_en}",
                discussion_notes=f"Tender finalized for desilting Karasangal Periya Eri and retrofitting Panchayat building RWH.",
                decision_summary=f"Contractor directed to complete civil works before monsoon onset.",
                responsible_person="MGNREGS Work Overseer & Village Engineer",
                deadline=(datetime.now().date() - timedelta(days=10)), # Overdue by 10 days!
                status="in_progress",
                is_implemented=False
            )
        elif ind.number == 6:
            # Overdue item: deadline was 5 days ago!
            d = MeetingDecision(
                meeting_id=meeting_1.id,
                indicator_id=ind.id,
                resolution_number=res_no,
                agenda_topic=f"15th Finance Commission Tied Funds Allocation: {ind.name_en}",
                discussion_notes="Allocation for O&M of overhead tanks and pipeline valve replacements approved.",
                decision_summary="Panchayat President to sanction ₹4,20,000 for drinking water infrastructure.",
                responsible_person="Panchayat President / Account Officer",
                deadline=(datetime.now().date() - timedelta(days=5)), # Overdue by 5 days!
                status="in_progress",
                is_implemented=False
            )
        elif ind.number in [7, 8]:
            d = MeetingDecision(
                meeting_id=meeting_1.id,
                indicator_id=ind.id,
                resolution_number=res_no,
                agenda_topic=f"Certification & Verification: {ind.name_en}",
                discussion_notes="Field surveys completed; block verification pending.",
                decision_summary="Panchayat resolved to submit formal resolution to Block Development Officer.",
                responsible_person="Block Development Officer / VWSC",
                deadline=(datetime.now().date() + timedelta(days=20)),
                status="decided",
                is_implemented=False
            )
        else:
            d = MeetingDecision(
                meeting_id=meeting_1.id,
                indicator_id=ind.id,
                resolution_number=res_no,
                agenda_topic=f"Capacity Building & Budgeting: {ind.name_en}",
                discussion_notes="VWSC monthly roster organized; annual water budgeting sheet drafted.",
                decision_summary="Public display board to be updated at Panchayat Office entrance.",
                responsible_person="VWSC Convenor",
                deadline=(datetime.now().date() + timedelta(days=15)),
                status="discussed",
                is_implemented=False
            )
        db.add(d)
        m1_decisions.append(d)

    db.flush()

    # Now create Meeting 2: Held 5 days ago (Q2 Gram Sabha)
    # This automatically tests carryover across two meetings!
    m2_date = datetime.now(timezone.utc) - timedelta(days=5)
    meeting_2 = Meeting(
        gp_id=gp_id,
        title="Gram Sabha - Q2 Action & Follow-Up Session",
        meeting_type="gram_sabha",
        meeting_date=m2_date,
        location="Panchayat Council Hall, Karasangal",
        total_attendees=165,
        women_attendees=82,
        minutes_text="Follow-up Gram Sabha reviewing carried-over decisions from Q1 and taking urgent action on overdue items."
    )
    db.add(meeting_2)
    db.flush()

    # In Meeting 2:
    # Indicators 3, 4, 6, 7, 8, 9, 10 were NOT done in Meeting 1, so they carry forward!
    # Indicators 1, 2, 5 were DONE in Meeting 1, so they get fresh agenda items.
    for ind in indicators:
        res_no = f"RES/{m2_date.year}/{meeting_2.id:02d}/IND{ind.number:02d}"
        if ind.number in [1, 2, 5]:
            fresh_d = MeetingDecision(
                meeting_id=meeting_2.id,
                indicator_id=ind.id,
                resolution_number=res_no,
                agenda_topic=f"Maintenance of 100% Benchmark: {ind.name_en}",
                discussion_notes="Routine maintenance protocol confirmed; water supply reliability sustained.",
                decision_summary=f"Resolved to maintain zero-defect standards for {ind.name_en}.",
                responsible_person="Field Worker / Pump Operator",
                deadline=(datetime.now().date() + timedelta(days=30)),
                status="decided",
                carried_from_meeting_id=None,
                is_implemented=False
            )
            db.add(fresh_d)
        else:
            # Carried over from Meeting 1!
            prev_d = next(d for d in m1_decisions if d.indicator_id == ind.id)
            carried_d = MeetingDecision(
                meeting_id=meeting_2.id,
                indicator_id=ind.id,
                resolution_number=res_no,
                agenda_topic=f"Follow-up: {ind.name_en}",
                discussion_notes=f"Carried over from Q1 Gram Sabha: {prev_d.discussion_notes}",
                decision_summary=f"Accelerate implementation: {prev_d.decision_summary}",
                responsible_person=prev_d.responsible_person,
                deadline=prev_d.deadline, # retains deadline (so overdue items remain overdue!)
                status=prev_d.status,
                carried_from_meeting_id=meeting_1.id,
                is_implemented=False
            )
            db.add(carried_d)

    db.commit()

    return {
        "status": "seeded",
        "meetings_created": 2,
        "meeting_1_id": meeting_1.id,
        "meeting_2_id": meeting_2.id,
        "message": "Seeded 2 Gram Sabha meetings with all 10 indicators, carried decisions, and overdue items."
    }
