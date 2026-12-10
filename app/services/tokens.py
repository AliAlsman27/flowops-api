from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app import models, security
from app.config import settings


def create_token_pair(
    db: Session,
    user_id: int,
    expires_at: Optional[datetime] = None
):
    access_token = security.create_access_token(
        user_id
    )

    refresh_token = security.generate_refresh_token()

    if expires_at is None:
        expires_at = (
            datetime.now(timezone.utc)
            + timedelta(
                days=settings.refresh_token_expire_days
            )
        )

    token_record = models.RefreshToken(
        user_id=user_id,
        token_hash=security.hash_refresh_token(
            refresh_token
        ),
        expires_at=expires_at
    )

    db.add(token_record)

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer"
    }