from typing import Optional

from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session

from app.models import AuditLog
from app.enums import AuditAction, ResourceType


def create_audit_log(
    db: Session,
    organization_id: int,
    user_id: int,
    action: AuditAction,
    resource_type: ResourceType,
    resource_id: int,
    changes: Optional[dict] = None
):
    log = AuditLog(
        organization_id=organization_id,
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        changes=jsonable_encoder(changes)
    )

    db.add(log)

    return log