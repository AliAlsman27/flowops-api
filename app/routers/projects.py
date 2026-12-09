from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Response
)

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import get_db

from app.dependencies import (
    get_organization_membership,
    get_project_access,
    require_manager
)




router = APIRouter(
    tags=["Projects"]
)

@router.post(
    "/organizations/{organization_id}/projects",
    response_model=schemas.ProjectResponse,
    status_code=201
)
def create_project(
    data: schemas.ProjectCreate,
    membership: models.Membership = Depends(
        get_organization_membership
    ),
    db: Session = Depends(get_db)
):
    require_manager(membership)

    project = models.Project(
        organization_id=membership.organization_id,
        **data.model_dump()
    )

    db.add(project)
    db.commit()
    db.refresh(project)

    return project

@router.get(
    "/organizations/{organization_id}/projects",
    response_model=list[schemas.ProjectResponse]
)
def get_projects(
    membership: models.Membership = Depends(
        get_organization_membership
    ),
    db: Session = Depends(get_db),
    limit: int = Query(10, ge=1, le=100),
    offset: int = Query(0, ge=0)
):
    statement = (
        select(models.Project)
        .where(
            models.Project.organization_id
            == membership.organization_id
        )
        .order_by(models.Project.id)
        .limit(limit)
        .offset(offset)
    )

    return db.scalars(statement).all()

@router.get(
    "/projects/{project_id}",
    response_model=schemas.ProjectResponse
)
def get_project(
    access: tuple = Depends(get_project_access)
):
    project, membership = access

    return project

@router.patch(
    "/projects/{project_id}",
    response_model=schemas.ProjectResponse
)
def update_project(
    data: schemas.ProjectUpdate,
    access: tuple = Depends(get_project_access),
    db: Session = Depends(get_db)
):
    project, membership = access

    require_manager(membership)

    updates = data.model_dump(
        exclude_unset=True
    )

    if "name" in updates and updates["name"] is None:
        raise HTTPException(
            status_code=422,
            detail="Name cannot be null"
        )

    for key, value in updates.items():
        setattr(project, key, value)

    db.commit()
    db.refresh(project)

    return project

@router.delete(
    "/projects/{project_id}",
    status_code=204
)
def delete_project(
    access: tuple = Depends(get_project_access),
    db: Session = Depends(get_db)
):
    project, membership = access

    require_manager(membership)

    db.delete(project)
    db.commit()

    return Response(status_code=204)