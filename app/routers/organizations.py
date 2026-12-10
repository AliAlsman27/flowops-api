from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select, update
from sqlalchemy.orm import Session, joinedload
from sqlalchemy.exc import IntegrityError

from app import models, schemas
from app.database import get_db
from app.dependencies import (
    get_current_user,
    get_organization_membership
)
from app.enums import OrganizationRole
from app.services.audit import create_audit_log, AuditAction, ResourceType


router = APIRouter(
    prefix="/organizations",
    tags=["Organizations"]
)

@router.post(
    "",
    response_model=schemas.OrganizationResponse,
    status_code=201
)
def create_organization(
    data: schemas.OrganizationCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    organization = models.Organization(
        name=data.name,
        description=data.description
    )

    db.add(organization)
    db.flush()

    membership = models.Membership(
        user_id=current_user.id,
        organization_id=organization.id,
        role=OrganizationRole.OWNER
    )

    db.add(membership)
    db.refresh(organization)
    create_audit_log(
        db=db,
        organization_id=membership.organization_id,
        user_id=membership.user_id,
        action=AuditAction.CREATE,
        resource_type=ResourceType.ORGANIZATION,
        resource_id=organization.id,
        changes={
            "after": {
                "name": organization.name,
                "description": organization.description
                    }
                }
            )

    db.commit()
    

    return organization


@router.get(
    "",
    response_model=list[schemas.OrganizationResponse]
)
def get_organizations(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    statement = (
        select(models.Organization)
        .join(models.Membership)
        .where(
            models.Membership.user_id == current_user.id
        )
        .order_by(models.Organization.id)
    )

    organizations = db.scalars(statement).all()

    return organizations

@router.get(
    "/{organization_id}",
    response_model=schemas.OrganizationResponse
)
def get_organization(
    membership: models.Membership = Depends(
        get_organization_membership
    )
):
    return membership.organization


@router.get(
    "/{organization_id}/members",
    response_model=list[schemas.MemberResponse]
)
def get_members(
    membership: models.Membership = Depends(
        get_organization_membership
    ),
    db: Session = Depends(get_db)
):
    statement = (
        select(models.Membership)
        .options(joinedload(models.Membership.user))
        .where(
            models.Membership.organization_id
            == membership.organization_id
        )
    )

    return db.scalars(statement).all()

@router.post(
    "/{organization_id}/members",
    response_model=schemas.MemberResponse,
    status_code=201
)
def add_member(
    data: schemas.MemberCreate,
    membership: models.Membership = Depends(
        get_organization_membership
    ),
    db: Session = Depends(get_db)
):
    if membership.role not in [
        OrganizationRole.OWNER,
        OrganizationRole.ADMIN
    ]:
        raise HTTPException(
            status_code=403,
            detail="Insufficient permissions"
        )

    if data.role == OrganizationRole.OWNER:
        raise HTTPException(
            status_code=403,
            detail="Cannot assign owner role"
        )

    if (
        membership.role == OrganizationRole.ADMIN
        and data.role == OrganizationRole.ADMIN
    ):
        raise HTTPException(
            status_code=403,
            detail="Only owners can add admins"
        )

    user = db.scalar(
        select(models.User).where(
            models.User.email == data.email.lower()
        )
    )

    if user is None or not user.is_active:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    existing_membership = db.get(
        models.Membership,
        (user.id, membership.organization_id)
    )

    if existing_membership:
        raise HTTPException(
            status_code=409,
            detail="User is already a member"
        )

    new_membership = models.Membership(
        user_id=user.id,
        organization_id=membership.organization_id,
        role=data.role
    )

    db.add(new_membership)
    create_audit_log(
    db=db,
    organization_id=membership.organization_id,
    user_id=membership.user_id,
    action=AuditAction.CREATE,
    resource_type=ResourceType.MEMBERSHIP,
    resource_id=new_membership.user_id,
    changes={
        "after": {
            "user_id": new_membership.user_id,
            "role": new_membership.role
            }
        }
    )

    try:
        db.commit()
    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Unable to add membership"
        )

    db.refresh(new_membership)

    return new_membership

@router.delete(
    "/{organization_id}/members/{user_id}",
    status_code=204
)
def delete_member( user_id: int,
    membership: models.Membership = Depends(
        get_organization_membership
    ),
    db: Session = Depends(get_db)
):
     # Check current user's permissions
    if membership.role not in (
        OrganizationRole.OWNER,
        OrganizationRole.ADMIN
    ):
        raise HTTPException(
            status_code=403,
            detail="Insufficient permissions"
        )

    # Find the membership to delete
    target = db.get(
        models.Membership,
        (user_id, membership.organization_id)
    )

    if target is None:
        raise HTTPException(
            status_code=404,
            detail="Member not found"
        )

    # Protect organization owner
    if target.role == OrganizationRole.OWNER:
        raise HTTPException(
            status_code=403,
            detail="Cannot remove organization owner"
        )

    # Prevent admins from removing other admins
    if (
        membership.role == OrganizationRole.ADMIN
        and target.role == OrganizationRole.ADMIN
    ):
        raise HTTPException(
            status_code=403,
            detail="Only owners can remove admins"
        )

    # Unassign tasks belonging to this organization
    project_ids = select(models.Project.id).where(
        models.Project.organization_id
        == membership.organization_id
    )

    db.execute(
        update(models.Task)
        .where(
            models.Task.project_id.in_(project_ids),
            models.Task.assigned_to == user_id
        )
        .values(assigned_to=None)
    )
    create_audit_log(
    db=db,
    organization_id=membership.organization_id,
    user_id=membership.user_id,
    action=AuditAction.DELETE,
    resource_type=ResourceType.MEMBERSHIP,
    resource_id=target.user_id,
    changes={
        "before": {
            "user_id": target.user_id,
            "role": target.role
            }
        }
    )

    db.delete(target)
    db.commit()

    return Response(status_code=204)

    