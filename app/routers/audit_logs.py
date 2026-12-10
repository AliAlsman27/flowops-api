from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app import models, schemas
from app.database import get_db

from app.enums import AuditAction, ResourceType

from app.dependencies import (
    get_organization_membership,
    require_manager
)


router = APIRouter(
    tags=["Audit Logs"]
)


@router.get(
    "/organizations/{organization_id}/audit-logs",
    response_model=list[schemas.AuditLogResponse]
)
def get_audit_logs(
    membership: models.Membership = Depends(
        get_organization_membership
    ),
    db: Session = Depends(get_db),
    action: Optional[AuditAction] = None,
    resource_type: Optional[ResourceType] = None,
    user_id: Optional[int] = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0)
):
    require_manager(membership)

    statement = (
        select(models.AuditLog)
        .options(joinedload(models.AuditLog.user))
        .where(
            models.AuditLog.organization_id
            == membership.organization_id
        )
    )

    if action is not None:
        statement = statement.where(
            models.AuditLog.action == action
        )

    if resource_type is not None:
        statement = statement.where(
            models.AuditLog.resource_type == resource_type
        )

    if user_id is not None:
        statement = statement.where(
            models.AuditLog.user_id == user_id
        )

    statement = (
        statement
        .order_by(models.AuditLog.id.desc())
        .limit(limit)
        .offset(offset)
    )

    return db.scalars(statement).all()