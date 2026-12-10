from typing import Optional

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

from app.enums import (
    TaskStatus,
    TaskPriority,
    OrganizationRole,
    AuditAction,
    ResourceType
)

from app.dependencies import (
    get_project_access,
    get_task_access,
    require_manager
)
from app.services.audit import create_audit_log


router = APIRouter(
    tags=["Tasks"]
)


def validate_assignee(
    user_id: Optional[int],
    organization_id: int,
    db: Session
):
    if user_id is None:
        return

    membership = db.get(
        models.Membership,
        (user_id, organization_id)
    )

    if membership is None or not membership.user.is_active:
        raise HTTPException(
            status_code=400,
            detail="Assignee must be an active organization member"
        )

#add tasks to project
@router.post(
    "/projects/{project_id}/tasks",
    response_model=schemas.TaskResponse,
    status_code=201
)
def create_task(
    data: schemas.TaskCreate,
    access: tuple = Depends(get_project_access),
    db: Session = Depends(get_db)
):
    project, membership = access

    require_manager(membership)

    validate_assignee(
        data.assigned_to,
        project.organization_id,
        db
    )

    task = models.Task(
        project_id=project.id,
        created_by=membership.user_id,
        **data.model_dump()
    )

    db.add(task)
    db.flush()

    create_audit_log(
        db=db,
        organization_id=membership.organization_id,
        user_id=membership.user_id,
        action=AuditAction.CREATE,
        resource_type=ResourceType.TASK,
        resource_id=task.id,
        changes={
            "after": {
                "title": task.title,
                "status": task.status,
                "priority": task.priority,
                "assigned_to": task.assigned_to
            }
        }
    )
    db.commit()
    db.refresh(task)

    return task

#get tasks of project with filtering
@router.get(
    "/projects/{project_id}/tasks",
    response_model=list[schemas.TaskResponse]
)
def get_tasks(
    access: tuple = Depends(get_project_access),
    db: Session = Depends(get_db),
    status: Optional[TaskStatus] = None,
    priority: Optional[TaskPriority] = None,
    assigned_to: Optional[int] = None,
    search: Optional[str] = Query(
        None,
        max_length=100
    ),
    limit: int = Query(10, ge=1, le=100),
    offset: int = Query(0, ge=0)
):
    project, membership = access

    statement = select(models.Task).where(
        models.Task.project_id == project.id
    )

    if status is not None:
        statement = statement.where(
            models.Task.status == status
        )

    if priority is not None:
        statement = statement.where(
            models.Task.priority == priority
        )

    if assigned_to is not None:
        statement = statement.where(
            models.Task.assigned_to == assigned_to
        )

    if search:
        statement = statement.where(
            models.Task.title.icontains(
                search,
                autoescape=True
            )
        )

    statement = (
        statement
        .order_by(models.Task.id.desc())
        .limit(limit)
        .offset(offset)
    )

    return db.scalars(statement).all()
#get one task
@router.get(
    "/tasks/{task_id}",
    response_model=schemas.TaskResponse
)
def get_task(
    access: tuple = Depends(get_task_access)
):
    task, membership = access

    return task
#update task
@router.patch(
    "/tasks/{task_id}",
    response_model=schemas.TaskResponse
)
def update_task(
    data: schemas.TaskUpdate,
    access: tuple = Depends(get_task_access),
    db: Session = Depends(get_db)
):
    task, membership = access

    updates = data.model_dump(
        exclude_unset=True
    )

    if membership.role == OrganizationRole.MEMBER:

        if task.assigned_to != membership.user_id:
            raise HTTPException(
                status_code=403,
                detail="Task is not assigned to you"
            )

        if set(updates) - {"status"}:
            raise HTTPException(
                status_code=403,
                detail="Members can only update task status"
            )

    for field in ("title", "status", "priority"):
        if field in updates and updates[field] is None:
            raise HTTPException(
                status_code=422,
                detail=f"{field} cannot be null"
            )

    if "assigned_to" in updates:
        validate_assignee(
            updates["assigned_to"],
            task.project.organization_id,
            db
        )

    before = {
    key: getattr(task, key)
    for key in updates
    if getattr(task, key) != updates[key]
}

    for key in before:
        setattr(task, key, updates[key])

    after = {
        key: getattr(task, key)
        for key in before
    }

    if before:
        create_audit_log(
            db=db,
            organization_id=membership.organization_id,
            user_id=membership.user_id,
            action=AuditAction.UPDATE,
            resource_type=ResourceType.TASK,
            resource_id=task.id,
            changes={
                "before": before,
                "after": after
            }
        )

    db.commit()
    db.refresh(task)

    return task

@router.delete(
    "/tasks/{task_id}",
    status_code=204
)
def delete_task(
    access: tuple = Depends(get_task_access),
    db: Session = Depends(get_db)
):
    task, membership = access

    require_manager(membership)

    create_audit_log(
    db=db,
    organization_id=membership.organization_id,
    user_id=membership.user_id,
    action=AuditAction.DELETE,
    resource_type=ResourceType.TASK,
    resource_id=task.id,
    changes={
        "before": {
            "title": task.title,
            "status": task.status,
            "assigned_to": task.assigned_to
            }
        }
    )

    db.delete(task)
    db.commit()

    return Response(status_code=204)