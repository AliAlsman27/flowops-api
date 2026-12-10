from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Response
)

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app import models, schemas
from app.database import get_db
from app.enums import OrganizationRole, AuditAction, ResourceType
from app.services.audit import create_audit_log


from app.dependencies import (
    get_task_access,
    get_comment_access
)


router = APIRouter(
    tags=["Comments"]
)

@router.post(
    "/tasks/{task_id}/comments",
    response_model=schemas.CommentResponse,
    status_code=201
)
def create_comment(
    data: schemas.CommentCreate,
    access: tuple = Depends(get_task_access),
    db: Session = Depends(get_db)
):
    task, membership = access

    comment = models.Comment(
        task_id=task.id,
        user_id=membership.user_id,
        content=data.content
    )

    db.add(comment)
    create_audit_log(
            db=db,
            organization_id=membership.organization_id,
            user_id=membership.user_id,
            action=AuditAction.CREATE,
            resource_type=ResourceType.COMMENT,
            resource_id=comment.id,
            changes={
                "after": {
                    "task": task.id,
                    "user_id": membership.user_id,
                    "content": data.content 
                        }
                    }
                )
    db.commit()
    db.refresh(comment)

    return comment

@router.get(
    "/tasks/{task_id}/comments",
    response_model=list[schemas.CommentResponse]
)
def get_comments(
    access: tuple = Depends(get_task_access),
    db: Session = Depends(get_db),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0)
):
    task, membership = access

    statement = (
        select(models.Comment)
        .options(joinedload(models.Comment.user))
        .where(
            models.Comment.task_id == task.id
        )
        .order_by(models.Comment.id)
        .limit(limit)
        .offset(offset)
    )

    return db.scalars(statement).all()

@router.patch(
    "/comments/{comment_id}",
    response_model=schemas.CommentResponse
)
def update_comment(
    data: schemas.CommentUpdate,
    access: tuple = Depends(get_comment_access),
    db: Session = Depends(get_db)
):
    comment, membership = access

    if comment.user_id != membership.user_id:
        raise HTTPException(
            status_code=403,
            detail="You can only edit your own comments"
        )

    comment.content = data.content

    before = comment.content
    after = data.content

    if before:
            create_audit_log(
                db=db,
                organization_id=membership.organization_id,
                user_id=membership.user_id,
                action=AuditAction.UPDATE,
                resource_type=ResourceType.COMMENT,
                resource_id=comment.id,
                changes={
                    "before": before,
                    "after": after
                }
            )
    
        

    db.commit()
    db.refresh(comment)

    return comment

@router.delete(
    "/comments/{comment_id}",
    status_code=204
)
def delete_comment(
    access: tuple = Depends(get_comment_access),
    db: Session = Depends(get_db)
):
    comment, membership = access

    is_author = (
        comment.user_id == membership.user_id
    )

    is_manager = membership.role in (
        OrganizationRole.OWNER,
        OrganizationRole.ADMIN
    )

    if not is_author and not is_manager:
        raise HTTPException(
            status_code=403,
            detail="Insufficient permissions"
        )
    create_audit_log(
                    db=db,
                    organization_id=membership.organization_id,
                    user_id=membership.user_id,
                    action=AuditAction.UPDATE,
                    resource_type=ResourceType.COMMENT,
                    resource_id=comment.id,
                    changes={
                        "before":{
                            "content": comment.content
                        } 
                    }
                )

    db.delete(comment)
    db.commit()

    return Response(status_code=204)