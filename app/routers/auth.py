from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app import models, schemas, security
from app.database import get_db
from fastapi.security import OAuth2PasswordRequestForm


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


@router.post(
    "/register",
    response_model=schemas.UserResponse,
    status_code=status.HTTP_201_CREATED
)
def register(
    user: schemas.UserCreate,
    db: Session = Depends(get_db)
):
    email = user.email.lower()

    existing_user = db.scalar(
        select(models.User).where(
            models.User.email == email
        )
    )

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    new_user = models.User(
        full_name=user.full_name,
        email=email,
        password_hash=security.hash_password(user.password)
    )

    db.add(new_user)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Unable to register user"
        )

    db.refresh(new_user)

    return new_user

DUMMY_HASH = security.hash_password("dummy-password")


@router.post("/login", response_model=schemas.Token)
def login(
    credentials: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    user = db.scalar(
        select(models.User).where(
            models.User.email == credentials.username.lower()
        )
    )

    valid_password = security.verify_password(
        credentials.password,
        user.password_hash if user else DUMMY_HASH
    )

    if not user or not valid_password or not user.is_active:
        raise HTTPException(
            status_code=401,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"}
        )

    access_token = security.create_access_token(user.id)

    return {
        "access_token": access_token,
        "token_type": "bearer"
    }