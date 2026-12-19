"""Authentication routes: Citizen Phone OTP + Staff Email/Password (D7)."""
from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.schemas import (
    AuthSessionOut,
    OtpRequestIn,
    OtpRequestOut,
    OtpVerifyIn,
    StaffLoginIn,
    UserOut,
)
from app.auth.dependencies import get_current_user
from app.core.clock import ensure_utc, utcnow
from app.core.database import get_db
from app.core.rate_limit import rate_limiter
from app.core.security import (
    AUTH_COOKIE_NAME,
    CSRF_COOKIE_NAME,
    constant_time_equals,
    create_access_token,
    generate_otp_code,
    generate_token,
    hmac_digest,
    verify_password,
)
from app.core.settings import get_settings
from app.models.entities import Department, OtpCode, User
from app.notify.service import send_otp

router = APIRouter(prefix="/auth", tags=["auth"])


def _normalize_phone(raw: str) -> str:
    digits = "".join(ch for ch in raw if ch.isdigit())
    if len(digits) == 10:
        return f"+91{digits}"
    if raw.startswith("+"):
        return f"+{digits}"
    return f"+{digits}"


def _set_auth_cookies(response: Response, user: User) -> str:
    settings = get_settings()
    token = create_access_token(
        user_id=user.id,
        role=user.role,
        department_id=user.department_id,
        display_name=user.display_name,
    )
    csrf_token = generate_token(24)
    max_age = settings.jwt_expire_minutes * 60
    domain = settings.cookie_domain or None

    response.set_cookie(
        key=AUTH_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=max_age,
        domain=domain,
        path="/",
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=max_age,
        domain=domain,
        path="/",
    )
    return csrf_token


def _user_out(db: Session, user: User) -> UserOut:
    dept_name = None
    if user.department_id:
        dept = db.execute(select(Department).where(Department.id == user.department_id)).scalar_one_or_none()
        dept_name = dept.name if dept else None
    return UserOut(
        id=user.id,
        role=user.role,
        display_name=user.display_name,
        phone=user.phone,
        email=user.email,
        department_id=user.department_id,
        department_name=dept_name,
    )


@router.post("/otp/request", response_model=OtpRequestOut)
def request_otp(body: OtpRequestIn, request: Request, db: Session = Depends(get_db)) -> OtpRequestOut:
    if not body.consent_accepted:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please accept the privacy and DPDP consent notice to continue.",
        )
    settings = get_settings()
    phone = _normalize_phone(body.phone)
    client_ip = request.client.host if request.client else "unknown"

    allowed, retry = rate_limiter.allow(
        f"otp:{client_ip}:{phone}",
        max_requests=settings.rate_limit_otp_per_minute,
        window_seconds=60,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many OTP requests. Retry in {retry} seconds.",
        )

    code = generate_otp_code()
    now = utcnow()
    otp = OtpCode(
        phone=phone,
        code_hash=hmac_digest(f"{phone}:{code}"),
        expires_at=now + timedelta(seconds=settings.otp_ttl_seconds),
        created_at=now,
    )
    db.add(otp)
    db.commit()
    send_otp(phone, code)

    dev_hint = code if (settings.otp_provider == "console" and settings.app_env in ("dev", "test")) else None
    return OtpRequestOut(sent=True, expires_in_seconds=settings.otp_ttl_seconds, dev_otp_hint=dev_hint)


@router.post("/otp/verify", response_model=AuthSessionOut)
def verify_otp(body: OtpVerifyIn, response: Response, db: Session = Depends(get_db)) -> AuthSessionOut:
    settings = get_settings()
    phone = _normalize_phone(body.phone)
    now = utcnow()

    otp = db.execute(
        select(OtpCode)
        .where(OtpCode.phone == phone, OtpCode.used_at.is_(None))
        .order_by(OtpCode.created_at.desc())
    ).scalars().first()
    if not otp:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No active OTP found. Request a new code.")

    if (ensure_utc(otp.expires_at) or now) < now:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="OTP has expired. Request a new code.")
    if otp.attempts >= settings.otp_max_attempts:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Maximum OTP attempts exceeded.")

    expected_hash = hmac_digest(f"{phone}:{body.code.strip()}")
    if not constant_time_equals(otp.code_hash, expected_hash):
        otp.attempts += 1
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect OTP code.")

    otp.used_at = now
    user = db.execute(select(User).where(User.phone == phone)).scalar_one_or_none()
    if not user:
        display = (body.display_name or "").strip() or f"Citizen ({phone[-4:]})"
        user = User(
            role="citizen",
            display_name=display,
            phone=phone,
            consent_accepted_at=now if body.consent_accepted else None,
        )
        db.add(user)
        db.flush()
    elif body.consent_accepted and user.consent_accepted_at is None:
        user.consent_accepted_at = now
    db.commit()
    db.refresh(user)

    csrf_token = _set_auth_cookies(response, user)
    return AuthSessionOut(
        user=_user_out(db, user),
        csrf_token=csrf_token,
        expires_in_minutes=settings.jwt_expire_minutes,
    )


@router.post("/staff/login", response_model=AuthSessionOut)
def staff_login(body: StaffLoginIn, response: Response, db: Session = Depends(get_db)) -> AuthSessionOut:
    settings = get_settings()
    email = body.email.strip().lower()
    user = db.execute(select(User).where(User.email == email, User.is_active.is_(True))).scalar_one_or_none()
    if not user or not user.password_hash or user.role not in ("officer", "admin"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    if not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")

    csrf_token = _set_auth_cookies(response, user)
    return AuthSessionOut(
        user=_user_out(db, user),
        csrf_token=csrf_token,
        expires_in_minutes=settings.jwt_expire_minutes,
    )


@router.post("/logout")
def logout(response: Response) -> dict[str, bool]:
    response.delete_cookie(AUTH_COOKIE_NAME, path="/")
    response.delete_cookie(CSRF_COOKIE_NAME, path="/")
    return {"ok": True}


@router.get("/me", response_model=AuthSessionOut)
def get_me(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> AuthSessionOut:
    settings = get_settings()
    csrf = request.cookies.get(CSRF_COOKIE_NAME) or ""
    return AuthSessionOut(
        user=_user_out(db, user),
        csrf_token=csrf,
        expires_in_minutes=settings.jwt_expire_minutes,
    )
