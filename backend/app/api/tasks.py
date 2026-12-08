"""
JalSetu - Task Management & Remedial Actions API
Features:
- Officer creates task for indicator gap, assigns to Field Worker / VWSC member with deadline
- Closing a task requires an after-work geotagged photo and Officer approval
- Rejected work returns to the assignee with rejection reason
- Assignee notifications (in-app alerts & stubs)
- Full audit log trail across all state transitions
"""

from datetime import datetime, date, timezone
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.core.database import get_db
from app.models.models import (
    Task, Evidence, Indicator, User, GramPanchayat, TaskNotification, UserRole
)
from app.schemas.schemas import (
    TaskCreate, TaskUpdate, TaskProofSubmit, TaskApproval, TaskRejection,
    TaskResponse, TaskNotificationResponse
)
from app.api.deps import get_current_user, get_current_user_optional, require_roles
from app.core.tenant import (
    TenantContext, get_tenant_context, require_authenticated_tenant,
    scoped_query, get_scoped_or_404
)
from app.services.audit_service import log_audit_event

router = APIRouter()

VALID_TASK_STATUSES = ["assigned", "in_progress", "submitted_for_review", "completed", "rejected"]

def calculate_task_overdue(due_date: Optional[date], current_status: str):
    if not due_date or current_status == "completed":
        return False, 0
    today = date.today()
    if due_date < today:
        return True, (today - due_date).days
    return False, 0

def format_task_response(task: Task, db: Session) -> TaskResponse:
    ind = db.query(Indicator).filter(Indicator.id == task.indicator_id).first() if task.indicator_id else None
    assignee = db.query(User).filter(User.id == task.assigned_to_id).first() if task.assigned_to_id else None
    creator = db.query(User).filter(User.id == task.created_by_id).first() if task.created_by_id else None
    reviewer = db.query(User).filter(User.id == task.reviewed_by_id).first() if task.reviewed_by_id else None
    evidence = db.query(Evidence).filter(Evidence.id == task.after_work_evidence_id).first() if task.after_work_evidence_id else None

    is_overdue, days_overdue = calculate_task_overdue(task.due_date, task.status)

    return TaskResponse(
        id=task.id,
        gp_id=task.gp_id,
        indicator_id=task.indicator_id,
        indicator_code=ind.code if ind else None,
        indicator_number=ind.number if ind else None,
        indicator_name_en=ind.name_en if ind else None,
        indicator_name_ta=ind.name_ta if ind else None,
        indicator_name_hi=ind.name_hi if ind else None,
        title=task.title,
        description=task.description,
        due_date=task.due_date,
        is_overdue=is_overdue,
        days_overdue=days_overdue,
        priority=task.priority or "medium",
        status=task.status or "assigned",
        assigned_to_id=task.assigned_to_id,
        assigned_to_name=assignee.full_name if assignee else None,
        assigned_to_role=assignee.role if assignee else None,
        created_by_id=task.created_by_id,
        created_by_name=creator.full_name if creator else "Panchayat Officer",
        after_work_evidence_id=task.after_work_evidence_id,
        after_work_evidence_url=evidence.file_url if evidence else None,
        after_work_latitude=evidence.latitude if evidence else None,
        after_work_longitude=evidence.longitude if evidence else None,
        after_work_timestamp=evidence.created_at if evidence else None,
        rejection_reason=task.rejection_reason,
        review_notes=task.review_notes,
        reviewed_by_id=task.reviewed_by_id,
        reviewed_by_name=reviewer.full_name if reviewer else None,
        reviewed_at=task.reviewed_at,
        submitted_at=task.submitted_at,
        created_at=task.created_at or datetime.now(timezone.utc),
        updated_at=task.updated_at
    )


@router.get("", response_model=List[TaskResponse])
def get_tasks(
    indicator_id: Optional[int] = Query(None, description="Filter by indicator ID"),
    indicator_code: Optional[str] = Query(None, description="Filter by indicator code, e.g. IND_03"),
    status: Optional[str] = Query(None, description="Filter by task status"),
    assigned_to_id: Optional[int] = Query(None, description="Filter by assignee user ID"),
    priority: Optional[str] = Query(None, description="Filter by priority"),
    overdue_only: Optional[bool] = Query(False, description="Filter overdue tasks"),
    skip: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=1000),
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """
    Lists tasks strictly within the active Gram Panchayat.
    """
    query = scoped_query(db, Task, tenant.gp_id)

    if indicator_code:
        ind = db.query(Indicator).filter(Indicator.code == indicator_code).first()
        if ind:
            query = query.filter(Task.indicator_id == ind.id)
        else:
            return []
    elif indicator_id:
        query = query.filter(Task.indicator_id == indicator_id)

    if status:
        query = query.filter(Task.status == status)
    if assigned_to_id:
        query = query.filter(Task.assigned_to_id == assigned_to_id)
    if priority:
        query = query.filter(Task.priority == priority)

    tasks = query.order_by(desc(Task.created_at)).offset(skip).limit(limit).all()

    results = []
    for t in tasks:
        is_od, _ = calculate_task_overdue(t.due_date, t.status)
        if overdue_only and not is_od:
            continue
        results.append(format_task_response(t, db))

    return results


@router.post("", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(
    payload: TaskCreate,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_authenticated_tenant),
    current_user: User = Depends(require_roles(["panchayat_officer", "admin", "field_worker"]))
):
    """
    When an indicator gap exists, let an Officer create a task within the active GP.
    """
    gp_id = tenant.gp_id

    # Resolve indicator
    ind_id = payload.indicator_id
    if not ind_id and payload.indicator_code:
        ind = db.query(Indicator).filter(Indicator.code == payload.indicator_code).first()
        if ind:
            ind_id = ind.id
    ind = db.query(Indicator).filter(Indicator.id == ind_id).first() if ind_id else None

    # Validate assignee belongs to the active GP
    assignee = scoped_query(db, User, gp_id).filter(User.id == payload.assigned_to_id).first()
    if not assignee:
        raise HTTPException(status_code=404, detail="Assignee user not found in active Gram Panchayat")

    new_task = Task(
        gp_id=gp_id,
        indicator_id=ind_id,
        assigned_to_id=assignee.id,
        created_by_id=current_user.id,
        title=payload.title,
        description=payload.description,
        due_date=payload.due_date,
        priority=payload.priority or "medium",
        status="assigned"
    )
    db.add(new_task)
    db.flush()

    # Notify assignee
    notification = TaskNotification(
        gp_id=gp_id,
        task_id=new_task.id,
        recipient_id=assignee.id,
        notification_type="task_assigned",
        title=f"New Task Assigned: {new_task.title}",
        message=f"You have been assigned remedial task '{new_task.title}' for {ind.name_en if ind else 'Indicator'}. Deadline: {new_task.due_date.strftime('%d %b %Y')}.",
        is_read=False
    )
    db.add(notification)
    db.commit()
    db.refresh(new_task)

    # Immutable Audit Log Trail
    log_audit_event(
        db=db,
        gp_id=gp_id,
        performed_by=current_user,
        action="CREATE_TASK",
        entity_type="Task",
        entity_id=str(new_task.id),
        details=f"Created task '{new_task.title}' assigned to {assignee.full_name} ({assignee.role}) with deadline {new_task.due_date}. Priority: {new_task.priority}."
    )

    return format_task_response(new_task, db)


@router.get("/assignees", response_model=List[Dict[str, Any]])
def get_potential_assignees(
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """
    Returns list of eligible assignees within the active Gram Panchayat.
    """
    users = scoped_query(db, User, tenant.gp_id).filter(User.is_active == True).all()
    return [
        {
            "id": u.id,
            "username": u.username,
            "full_name": u.full_name,
            "role": u.role,
            "phone": u.phone or "N/A",
            "ward_no": u.ward_no
        }
        for u in users
    ]


@router.get("/{task_id}", response_model=TaskResponse)
def get_task_detail(
    task_id: int,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    task = get_scoped_or_404(db, Task, task_id, tenant.gp_id, label="Task")
    return format_task_response(task, db)


@router.post("/{task_id}/submit-proof", response_model=TaskResponse)
def submit_task_proof(
    task_id: int,
    payload: TaskProofSubmit,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_authenticated_tenant),
    current_user: User = Depends(get_current_user)
):
    """
    Assignee submits after-work geotagged photo proof strictly within active GP.
    """
    task = get_scoped_or_404(db, Task, task_id, tenant.gp_id, label="Task")

    if not payload.file_url:
        raise HTTPException(status_code=400, detail="After-work photo URL/file is required to close a task.")
    if payload.latitude is None or payload.longitude is None:
        raise HTTPException(status_code=400, detail="Geotagged GPS coordinates (latitude, longitude) are mandatory.")

    # Create Evidence record linked to this task
    evidence_title = payload.title or f"After-Work Completion Proof: {task.title}"
    evidence = Evidence(
        gp_id=task.gp_id,
        indicator_id=task.indicator_id,
        task_id=task.id,
        uploaded_by_id=current_user.id,
        title=evidence_title,
        evidence_type="geo_tagged_image",
        file_url=payload.file_url,
        file_size_kb=payload.file_size_kb or 512,
        latitude=payload.latitude,
        longitude=payload.longitude,
        created_at=datetime.now(timezone.utc)
    )
    db.add(evidence)
    db.flush()

    # Update Task state
    task.after_work_evidence_id = evidence.id
    task.status = "submitted_for_review"
    task.submitted_at = datetime.now(timezone.utc)
    task.rejection_reason = None # Clear prior rejection reason if re-submitted

    # Notify task creator / Officer
    officer_recipient_id = task.created_by_id
    officer = db.query(User).filter(User.id == officer_recipient_id).first()
    if not officer:
        officer = db.query(User).filter(User.role == "panchayat_officer").first()
        officer_recipient_id = officer.id if officer else current_user.id

    notification = TaskNotification(
        gp_id=task.gp_id,
        task_id=task.id,
        recipient_id=officer_recipient_id,
        notification_type="proof_submitted",
        title=f"Proof Submitted for Review: {task.title}",
        message=f"{current_user.full_name} submitted geotagged after-work proof for '{task.title}'. Officer verification required to close task.",
        is_read=False
    )
    db.add(notification)
    db.commit()
    db.refresh(task)

    # Immutable Audit Log Trail
    log_audit_event(
        db=db,
        gp_id=task.gp_id,
        performed_by=current_user,
        action="SUBMIT_TASK_PROOF",
        entity_type="Task",
        entity_id=str(task.id),
        details=f"Assignee {current_user.full_name} submitted geotagged after-work photo (Lat: {payload.latitude}, Lng: {payload.longitude}). Notes: {payload.submission_notes}"
    )

    return format_task_response(task, db)


@router.post("/{task_id}/approve", response_model=TaskResponse)
def approve_task(
    task_id: int,
    payload: TaskApproval,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_authenticated_tenant),
    current_user: User = Depends(require_roles(["panchayat_officer", "admin"]))
):
    """
    Officer verifies after-work geotagged photo and officially approves / closes the task within active GP.
    """
    task = get_scoped_or_404(db, Task, task_id, tenant.gp_id, label="Task")

    if not task.after_work_evidence_id:
        raise HTTPException(
            status_code=400,
            detail="Closing a task requires an after-work geotagged photo proof submitted by the assignee."
        )

    now_utc = datetime.now(timezone.utc)
    task.status = "completed"
    task.reviewed_by_id = current_user.id
    task.reviewed_at = now_utc
    task.review_notes = payload.review_notes or "Work verified on site by Panchayat Officer. Benchmark achieved."
    task.rejection_reason = None

    # Mark the linked after-work evidence as officially verified
    evidence = db.query(Evidence).filter(Evidence.id == task.after_work_evidence_id).first()
    if evidence:
        evidence.verified_by_id = current_user.id
        evidence.verified_at = now_utc

    # Notify assignee
    if task.assigned_to_id:
        notification = TaskNotification(
            gp_id=task.gp_id,
            task_id=task.id,
            recipient_id=task.assigned_to_id,
            notification_type="task_approved",
            title=f"Task Approved & Closed: {task.title}",
            message=f"Panchayat Officer {current_user.full_name} has verified your geotagged proof and approved the work. Task is closed.",
            is_read=False
        )
        db.add(notification)

    db.commit()
    db.refresh(task)

    # Immutable Audit Log Trail
    log_audit_event(
        db=db,
        gp_id=task.gp_id,
        performed_by=current_user,
        action="APPROVE_TASK",
        entity_type="Task",
        entity_id=str(task.id),
        details=f"Officer {current_user.full_name} approved after-work proof (Evidence #{task.after_work_evidence_id}) and officially closed task '{task.title}'. Notes: {task.review_notes}"
    )

    return format_task_response(task, db)


@router.post("/{task_id}/reject", response_model=TaskResponse)
def reject_task(
    task_id: int,
    payload: TaskRejection,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_authenticated_tenant),
    current_user: User = Depends(require_roles(["panchayat_officer", "admin"]))
):
    """
    Officer rejects the work within active GP and returns it for rework.
    """
    task = get_scoped_or_404(db, Task, task_id, tenant.gp_id, label="Task")

    if not payload.rejection_reason or not payload.rejection_reason.strip():
        raise HTTPException(status_code=400, detail="Rejection reason is mandatory when returning work to assignee.")

    now_utc = datetime.now(timezone.utc)
    task.status = "rejected"
    task.reviewed_by_id = current_user.id
    task.reviewed_at = now_utc
    task.rejection_reason = payload.rejection_reason.strip()

    # Notify assignee
    if task.assigned_to_id:
        notification = TaskNotification(
            gp_id=task.gp_id,
            task_id=task.id,
            recipient_id=task.assigned_to_id,
            notification_type="task_rejected",
            title=f"Task Work Rejected: {task.title}",
            message=f"Work returned by Panchayat Officer {current_user.full_name}. Reason: {task.rejection_reason}. Please rectify and resubmit geotagged proof.",
            is_read=False
        )
        db.add(notification)

    db.commit()
    db.refresh(task)

    # Immutable Audit Log Trail
    log_audit_event(
        db=db,
        gp_id=task.gp_id,
        performed_by=current_user,
        action="REJECT_TASK",
        entity_type="Task",
        entity_id=str(task.id),
        details=f"Officer {current_user.full_name} rejected submitted work for task '{task.title}'. Reason: {task.rejection_reason}. Returned to assignee for rework."
    )

    return format_task_response(task, db)


@router.get("/notifications/my", response_model=List[TaskNotificationResponse])
def get_my_notifications(
    current_user: User = Depends(get_current_user),
    tenant: TenantContext = Depends(require_authenticated_tenant),
    db: Session = Depends(get_db)
):
    """
    Returns notifications for the current authenticated user strictly within active GP.
    """
    notifications = scoped_query(db, TaskNotification, tenant.gp_id).filter(
        TaskNotification.recipient_id == current_user.id
    ).order_by(desc(TaskNotification.created_at)).all()

    results = []
    for n in notifications:
        task = db.query(Task).filter(Task.id == n.task_id).first()
        results.append(TaskNotificationResponse(
            id=n.id,
            task_id=n.task_id,
            task_title=task.title if task else None,
            recipient_id=n.recipient_id,
            notification_type=n.notification_type,
            title=n.title,
            message=n.message,
            is_read=n.is_read,
            created_at=n.created_at
        ))
    return results


@router.post("/notifications/{notification_id}/read", response_model=Dict[str, Any])
def mark_notification_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    n = db.query(TaskNotification).filter(
        TaskNotification.id == notification_id,
        TaskNotification.recipient_id == current_user.id
    ).first()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found")
    n.is_read = True
    db.commit()
    return {"status": "success", "notification_id": notification_id, "is_read": True}
