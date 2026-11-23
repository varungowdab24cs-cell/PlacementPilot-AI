from secrets import compare_digest
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError
from sqlalchemy.orm import Session

from backend.app.core.security import decode_access_token
from backend.app.core.config import Settings, get_settings
from backend.app.database import get_db
from backend.app.models import Student

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def require_catalog_admin_key(
    key: Annotated[str | None, Header(alias="X-Catalog-Admin-Key")] = None,
    settings: Settings = Depends(get_settings),
) -> None:
    configured_key = settings.catalog_admin_api_key
    if not configured_key.strip():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Catalog writes are unavailable",
        )
    if key is None or not compare_digest(
        key.encode("utf-8"), configured_key.encode("utf-8")
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Catalog write access required",
        )


def get_current_student(
    token: Annotated[str, Depends(oauth2_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> Student:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        student_id = decode_access_token(token)
    except InvalidTokenError:
        raise credentials_exception from None

    student = db.get(Student, student_id)
    if student is None:
        raise credentials_exception
    return student
