import jwt
from jwt.exceptions import InvalidTokenError

from fastapi import Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import User, Membership, Project, Task, Comment
from app.security import ALGORITHM
from app.enums import OrganizationRole
from app.services.rate_limit import check_rate_limit


oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="auth/login"
)


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
):
    credentials_exception = HTTPException(
        status_code=401,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"}
    )

    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[ALGORITHM],
            options={"require": ["sub", "exp"]}
        )

        user_id = int(payload["sub"])

    except (InvalidTokenError, ValueError, TypeError):
        raise credentials_exception

    user = db.get(User, user_id)

    if user is None or not user.is_active:
        raise credentials_exception

    return user

def get_organization_membership(
    organization_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    membership = db.get(
        Membership,
        (current_user.id, organization_id)
    )

    if membership is None:
        raise HTTPException(
            status_code=404,
            detail="Organization not found"
        )

    return membership


def require_manager(
    membership: Membership
):
    if membership.role not in (
        OrganizationRole.OWNER,
        OrganizationRole.ADMIN
    ):
        raise HTTPException(
            status_code=403,
            detail="Insufficient permissions"
        )



def get_project_access(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    project = db.get(Project, project_id)

    if project is None:
        raise HTTPException(
            status_code=404,
            detail="Project not found"
        )

    membership = db.get(
        Membership,
        (current_user.id, project.organization_id)
    )

    if membership is None:
        raise HTTPException(
            status_code=404,
            detail="Project not found"
        )

    return project, membership


def get_task_access(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    task = db.get(Task, task_id)

    if task is None:
        raise HTTPException(
            status_code=404,
            detail="Task not found"
        )

    membership = db.get(
        Membership,
        (
            current_user.id,
            task.project.organization_id
        )
    )

    if membership is None:
        raise HTTPException(
            status_code=404,
            detail="Task not found"
        )

    return task, membership

def get_comment_access(
    comment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    comment = db.get(Comment, comment_id)

    if comment is None:
        raise HTTPException(
            status_code=404,
            detail="Comment not found"
        )

    organization_id = (
        comment.task.project.organization_id
    )

    membership = db.get(
        Membership,
        (current_user.id, organization_id)
    )

    if membership is None:
        raise HTTPException(
            status_code=404,
            detail="Comment not found"
        )

    return comment, membership

def login_rate_limiter(request: Request):

    client_ip = (
        request.client.host
        if request.client
        else "unknown"
    )

    key = f"flowops:rate_limit:login:{client_ip}"

    check_rate_limit(
        key=key,
        limit=settings.login_rate_limit,
        window=settings.login_rate_window_seconds
    )