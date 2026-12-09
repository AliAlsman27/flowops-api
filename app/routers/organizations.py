from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload
from sqlalchemy.exc import IntegrityError

from app import models, schemas
from app.database import get_db
from app.dependencies import (
    get_current_user,
    get_organization_membership
)
from app.enums import OrganizationRole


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

    db.commit()
    db.refresh(organization)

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