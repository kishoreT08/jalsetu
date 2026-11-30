from typing import Optional, Any
from sqlalchemy.orm import Session
from app.models.models import AuditLog, User

def log_audit_event(
    db: Session,
    action: str,
    entity_type: str,
    entity_id: str,
    details: Optional[Any] = None,
    old_values: Optional[Any] = None,
    new_values: Optional[Any] = None,
    performed_by: Optional[User] = None,
    ip_address: Optional[str] = None
) -> AuditLog:
    """
    Creates an immutable audit log entry for changes in audit_log table.
    """
    user_id = performed_by.id if performed_by else None
    role = performed_by.role if performed_by else "anonymous"

    if new_values is None and details is not None:
        new_values = details

    log_entry = AuditLog(
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        user_id=user_id,
        user_role=role,
        old_values=old_values,
        new_values=new_values,
        ip_address=ip_address
    )
    db.add(log_entry)
    db.commit()
    db.refresh(log_entry)
    return log_entry
