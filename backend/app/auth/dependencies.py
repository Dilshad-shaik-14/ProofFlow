"""Authentication & RBAC dependencies (D7: Phone OTP for citizens, Argon2id email/password for staff)."""
from __future__ import annotations

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import (
    AUTH_COOKIE_NAME,
    CSRF_COOKIE_NAME,
    CSRF_HEADER_NAME,
    constant_time_equals,
    decode_access_token,
)
from app.models.entities import User

_UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def _extract_token(request: Request) -> tuple[str | None, bool]:
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip(), False
    cookie_token = request.cookies.get(AUTH_COOKIE_NAME)
    if cookie_token:
        return cookie_token, True
    return None, False


def _enforce_csrf(request: Request) -> None:
    if request.method.upper() not in _UNSAFE_METHODS:
        return
    csrf_cookie = request.cookies.get(CSRF_COOKIE_NAME)
    csrf_header = request.headers.get(CSRF_HEADER_NAME)
    if not csrf_cookie or not csrf_header or not constant_time_equals(csrf_cookie, csrf_header):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF validation failed. Include matching X-CSRF-Token header.",
        )


def get_optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    token, from_cookie = _extract_token(request)
    if not token:
        return None
    payload = decode_access_token(token)
    if not payload:
        return None
    if from_cookie:
        _enforce_csrf(request)
    user = db.execute(select(User).where(User.id == payload["sub"], User.is_active.is_(True))).scalar_one_or_none()
    return user


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token, from_cookie = _extract_token(request)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired or invalid")
    if from_cookie:
        _enforce_csrf(request)
    user = db.execute(select(User).where(User.id == payload["sub"], User.is_active.is_(True))).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")
    return user


def require_roles(*roles: str):
    def _dep(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role}' is not permitted for this action.",
            )
        return user

    return _dep


def ensure_department_access(user: User, department_id: str) -> None:
    """Enforce department isolation: officers and admins cannot cross departments."""
    if user.role in ("officer", "admin") and user.department_id and user.department_id != department_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: issue belongs to another department.",
        )
