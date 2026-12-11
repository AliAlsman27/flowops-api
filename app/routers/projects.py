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
from app.services.audit import create_audit_log
from app.enums import AuditAction, ResourceType
from app.services.cache import (
    get_cache,
    set_cache,
    delete_cache_pattern,
    invalidate_project_cache

    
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
    db.flush()

    create_audit_log(
        db=db,
        organization_id=membership.organization_id,
        user_id=membership.user_id,
        action=AuditAction.CREATE,
        resource_type=ResourceType.PROJECT,
        resource_id=project.id,
        changes={
            "after": {
                "name": project.name,
                "description": project.description
            }
        }
    )

    db.commit()
    db.refresh(project)

    invalidate_project_cache(
    membership.organization_id
    )

    return project

@router.get(
    "/organizations/{organization_id}/projects",
    response_model=list[schemas.ProjectResponse]
)
def get_projects(
    response: Response,
    membership: models.Membership = Depends(
        get_organization_membership
    ),
    db: Session = Depends(get_db),
    limit: int = Query(10, ge=1, le=100),
    offset: int = Query(0, ge=0)
):
    cache_key = (
        f"flowops:org:{membership.organization_id}"
        f":projects:{limit}:{offset}"
    )

    # 1. Check Redis
    cached_data = get_cache(cache_key)

    if cached_data is not None:
        response.headers["X-Cache"] = "HIT"
        return cached_data

    # 2. Query PostgreSQL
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

    projects = db.scalars(statement).all()

    # 3. Convert ORM objects into response data
    result = [
        schemas.ProjectResponse.model_validate(project)
        .model_dump(mode="json")
        for project in projects
    ]

    # 4. Save the response in Redis
    set_cache(cache_key, result)

    response.headers["X-Cache"] = "MISS"

    return result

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

    before = {
    key: getattr(project, key)
    for key in updates
    if getattr(project, key) != updates[key]
}

    for key in before:
        setattr(project, key, updates[key])

    after = {
        key: getattr(project, key)
        for key in before
    }

    if before:
        create_audit_log(
            db=db,
            organization_id=membership.organization_id,
            user_id=membership.user_id,
            action=AuditAction.UPDATE,
            resource_type=ResourceType.PROJECT,
            resource_id=project.id,
            changes={
                "before": before,
                "after": after
            }
        )

    db.commit()
    db.refresh(project)

    invalidate_project_cache(
    membership.organization_id
    )

    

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

    create_audit_log(
    db=db,
    organization_id=membership.organization_id,
    user_id=membership.user_id,
    action=AuditAction.DELETE,
    resource_type=ResourceType.PROJECT,
    resource_id=project.id,
    changes={
        "before": {
            "name": project.name,
            "description": project.description
            }
        }
    )

    db.delete(project)
    db.commit()

    invalidate_project_cache(
    membership.organization_id
    )

    return Response(status_code=204)

