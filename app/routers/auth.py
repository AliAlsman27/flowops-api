from fastapi import APIRouter, Depends, HTTPException, status, Response
from sqlalchemy.orm import Session
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from fastapi.security import OAuth2PasswordRequestForm
from datetime import datetime, timezone

from app import models, schemas, security
from app.database import get_db
from app.services.tokens import create_token_pair
from app.dependencies import get_current_user, login_rate_limiter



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


@router.post("/login", response_model=schemas.Token, dependencies=[Depends(login_rate_limiter)])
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

    tokens = create_token_pair(
    db=db,
    user_id=user.id
    )

    db.commit()

    return tokens

@router.post(
    "/refresh",
    response_model=schemas.Token
)
def refresh_access_token(
    data: schemas.RefreshTokenRequest,
    db: Session = Depends(get_db)
):
    token_hash = security.hash_refresh_token(
        data.refresh_token
    )

    token_record = db.scalar(
        select(models.RefreshToken)
        .where(
            models.RefreshToken.token_hash == token_hash
        )
        .with_for_update()
    )

    now = datetime.now(timezone.utc)

    if (
        token_record is None
        or token_record.revoked_at is not None
        or token_record.expires_at <= now
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired refresh token"
        )

    user = db.get(
        models.User,
        token_record.user_id
    )

    if user is None or not user.is_active:
        raise HTTPException(
            status_code=401,
            detail="Invalid refresh token"
        )

    # Revoke the old refresh token
    token_record.revoked_at = now

    # Generate a new token pair
    tokens = create_token_pair(
        db=db,
        user_id=user.id,
        expires_at=token_record.expires_at
    )

    db.commit()

    return tokens

@router.post("/logout", status_code=204)
def logout(
    data: schemas.RefreshTokenRequest,
    db: Session = Depends(get_db)
):
    token_hash = security.hash_refresh_token(
        data.refresh_token
    )

    token_record = db.scalar(
        select(models.RefreshToken)
        .where(
            models.RefreshToken.token_hash == token_hash
        )
        .with_for_update()
    )

    if (
        token_record is not None
        and token_record.revoked_at is None
    ):
        token_record.revoked_at = datetime.now(
            timezone.utc
        )

        db.commit()

    return Response(status_code=204)


@router.post("/logout-all", status_code=204)
def logout_all(
    current_user: models.User = Depends(
        get_current_user
    ),
    db: Session = Depends(get_db)
):
    db.execute(
        update(models.RefreshToken)
        .where(
            models.RefreshToken.user_id
            == current_user.id,

            models.RefreshToken.revoked_at.is_(None)
        )
        .values(
            revoked_at=datetime.now(timezone.utc)
        )
    )

    db.commit()

    return Response(status_code=204)