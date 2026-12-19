"""Capture tokens, validated evidence photo uploads, and signed media delivery (D6, D8, D19)."""
from __future__ import annotations

import uuid
from datetime import timedelta

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session

from app.api.schemas import CaptureTokenIn, CaptureTokenOut, PhotoAssetOut
from app.auth.dependencies import get_current_user
from app.core.clock import utcnow
from app.core.database import get_db
from app.core.image_utils import (
    compute_color_histogram,
    compute_dhash,
    extract_exif,
    strip_exif_and_create_display_copy,
    validate_image_bytes,
)
from app.core.rate_limit import rate_limiter
from app.core.security import generate_token, hmac_digest
from app.core.settings import get_settings
from app.core.storage import LocalSignedStorage, get_storage
from app.models.entities import CaptureToken, PhotoAsset, User

router = APIRouter(tags=["media"])


@router.post("/capture-tokens", response_model=CaptureTokenOut)
def issue_capture_token(
    body: CaptureTokenIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CaptureTokenOut:
    settings = get_settings()
    raw_token = generate_token(32)
    now = utcnow()
    expires_at = now + timedelta(seconds=settings.capture_token_ttl_seconds)
    record = CaptureToken(
        token_hash=hmac_digest(raw_token),
        user_id=user.id,
        issue_id=body.issue_id,
        purpose=body.purpose,
        issued_at=now,
        expires_at=expires_at,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return CaptureTokenOut(
        token_id=record.id,
        token=raw_token,
        purpose=record.purpose,
        issue_id=record.issue_id,
        issued_at=record.issued_at,
        expires_at=record.expires_at,
        ttl_seconds=settings.capture_token_ttl_seconds,
    )


@router.post("/media/upload", response_model=PhotoAssetOut)
async def upload_evidence_photo(
    request: Request,
    file: UploadFile = File(...),
    purpose: str = Form("report"),
    issue_id: str | None = Form(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PhotoAssetOut:
    settings = get_settings()
    if purpose not in ("report", "claim", "confirm", "dispute"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid upload purpose.")

    client_ip = request.client.host if request.client else "unknown"
    allowed, retry = rate_limiter.allow(
        f"upload:{user.id}:{client_ip}",
        max_requests=settings.rate_limit_upload_per_minute,
        window_seconds=60,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Upload rate limit reached. Retry in {retry}s.",
        )

    raw_bytes = await file.read()
    try:
        detected_mime, width, height = validate_image_bytes(
            raw_bytes,
            file.content_type,
            max_bytes=settings.max_upload_bytes,
            max_pixels=settings.max_image_pixels,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    exif = extract_exif(raw_bytes)
    phash_hex = compute_dhash(raw_bytes)
    histogram = compute_color_histogram(raw_bytes)
    display_bytes = strip_exif_and_create_display_copy(raw_bytes)

    asset_id = str(uuid.uuid4())
    ext = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}.get(detected_mime, "jpg")
    original_key = f"originals/{asset_id}.{ext}"
    display_key = f"display/{asset_id}.jpg"

    storage = get_storage()
    storage.put_bytes(original_key, raw_bytes, content_type=detected_mime)
    storage.put_bytes(display_key, display_bytes, content_type="image/jpeg")

    asset = PhotoAsset(
        id=asset_id,
        original_key=original_key,
        display_key=display_key,
        mime_type=detected_mime,
        size_bytes=len(raw_bytes),
        width=width,
        height=height,
        phash_hex=phash_hex,
        color_histogram=histogram,
        exif_present=exif.present,
        exif_captured_at=exif.captured_at,
        exif_latitude=exif.latitude,
        exif_longitude=exif.longitude,
        privacy_processed=True,
        uploaded_by_user_id=user.id,
        issue_id=issue_id,
        purpose=purpose,
        created_at=utcnow(),
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)

    return PhotoAssetOut(
        id=asset.id,
        display_url=storage.signed_download_url(display_key, ttl_seconds=3600),
        mime_type=asset.mime_type,
        width=asset.width,
        height=asset.height,
        size_bytes=asset.size_bytes,
        phash_hex=asset.phash_hex,
        exif_present=asset.exif_present,
        privacy_processed=asset.privacy_processed,
    )


@router.get("/media/object")
def get_signed_local_object(
    key: str = Query(...),
    exp: int = Query(...),
    sig: str = Query(...),
) -> Response:
    if not LocalSignedStorage.verify_signature(key, exp, sig):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Signed media URL expired or invalid.")
    storage = get_storage()
    try:
        data = storage.get_bytes(key)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media object not found.") from exc
    media_type = "image/jpeg"
    if key.endswith(".png"):
        media_type = "image/png"
    elif key.endswith(".webp"):
        media_type = "image/webp"
    return Response(
        content=data,
        media_type=media_type,
        headers={"Cache-Control": "private, max-age=300", "X-Content-Type-Options": "nosniff"},
    )
