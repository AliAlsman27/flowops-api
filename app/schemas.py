from datetime import datetime
from pydantic import BaseModel, EmailStr, ConfigDict, Field, field_validator, AwareDatetime
from typing import Optional




from app.enums import OrganizationRole, TaskStatus, TaskPriority, AuditAction, ResourceType


class UserCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)


class UserResponse(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(
        min_length=1,
        max_length=256
    )

class OrganizationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)

    description: Optional[str] = Field(
        default=None,
        max_length=1000
    )


class OrganizationResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class MemberCreate(BaseModel):
    email: EmailStr
    role: OrganizationRole = OrganizationRole.MEMBER


class MemberResponse(BaseModel):
    user_id: int
    organization_id: int
    role: OrganizationRole
    joined_at: datetime
    user: UserResponse

    model_config = ConfigDict(from_attributes=True)

class ProjectCreate(BaseModel):
    name: str = Field(
        min_length=2,
        max_length=150
    )

    description: Optional[str] = Field(
        default=None,
        max_length=2000
    )


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(
        default=None,
        min_length=2,
        max_length=150
    )

    description: Optional[str] = Field(
        default=None,
        max_length=2000
    )


class ProjectResponse(BaseModel):
    id: int
    organization_id: int
    name: str
    description: Optional[str]
    created_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )

class TaskCreate(BaseModel):
    title: str = Field(
        min_length=2,
        max_length=200
    )

    description: Optional[str] = Field(
        default=None,
        max_length=5000
    )

    assigned_to: Optional[int] = None

    priority: TaskPriority = TaskPriority.MEDIUM

    due_date: Optional[AwareDatetime] = None


class TaskUpdate(BaseModel):
    title: Optional[str] = Field(
        default=None,
        min_length=2,
        max_length=200
    )

    description: Optional[str] = Field(
        default=None,
        max_length=5000
    )

    assigned_to: Optional[int] = None

    status: Optional[TaskStatus] = None

    priority: Optional[TaskPriority] = None

    due_date: Optional[AwareDatetime] = None


class TaskResponse(BaseModel):
    id: int
    project_id: int
    title: str
    description: Optional[str]
    assigned_to: Optional[int]
    created_by: Optional[int]
    status: TaskStatus
    priority: TaskPriority
    due_date: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )


class CommentCreate(BaseModel):
    content: str = Field(
        min_length=1,
        max_length=5000
    )

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str):
        value = value.strip()

        if not value:
            raise ValueError("Comment cannot be empty")

        return value


class CommentUpdate(CommentCreate):
    pass


class CommentAuthor(BaseModel):
    id: int
    full_name: str

    model_config = ConfigDict(from_attributes=True)


class CommentResponse(BaseModel):
    id: int
    task_id: int
    user_id: Optional[int]
    content: str
    created_at: datetime
    updated_at: datetime
    user: Optional[CommentAuthor]

    model_config = ConfigDict(from_attributes=True)

class AuditLogResponse(BaseModel):
    id: int
    organization_id: int
    user_id: Optional[int]
    action: AuditAction
    resource_type: ResourceType
    resource_id: int
    changes: Optional[dict]
    created_at: datetime

    user: Optional[CommentAuthor]

    model_config = ConfigDict(
        from_attributes=True
    )