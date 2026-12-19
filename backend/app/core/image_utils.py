"""Image validation, EXIF extraction & stripping, perceptual hashing (dHash), and privacy processing."""
from __future__ import annotations

import io
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from PIL import ExifTags, Image, ImageOps

ALLOWED_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}
_FORMAT_TO_MIME = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}


@dataclass(frozen=True)
class ExifMetadata:
    captured_at: datetime | None
    latitude: float | None
    longitude: float | None
    present: bool


def _magic_matches(data: bytes) -> str | None:
    if len(data) < 12:
        return None
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def validate_image_bytes(
    data: bytes,
    declared_mime: str | None,
    *,
    max_bytes: int,
    max_pixels: int,
) -> tuple[str, int, int]:
    """Validate file size, magic bytes, MIME allowlist, and decoded dimensions."""
    if not data:
        raise ValueError("Uploaded file is empty")
    if len(data) > max_bytes:
        raise ValueError(f"Image exceeds max allowed size ({max_bytes // (1024 * 1024)} MB)")

    detected_mime = _magic_matches(data)
    if detected_mime is None:
        raise ValueError("Unsupported or invalid image file signature. Only JPEG, PNG, and WebP are accepted.")
    if declared_mime and declared_mime.lower() not in ALLOWED_MIME_TYPES:
        raise ValueError(f"MIME type {declared_mime!r} is not allowed")

    Image.MAX_IMAGE_PIXELS = max_pixels
    try:
        with Image.open(io.BytesIO(data)) as img:
            img.verify()
        with Image.open(io.BytesIO(data)) as img:
            mime_from_pil = _FORMAT_TO_MIME.get(img.format or "")
            if mime_from_pil not in ALLOWED_MIME_TYPES:
                raise ValueError("Decoded image format is not permitted")
            w, h = img.size
            if w <= 0 or h <= 0 or w * h > max_pixels:
                raise ValueError("Image dimensions exceed safety limit")
            return mime_from_pil, w, h
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"Invalid or corrupted image file: {exc}") from exc


def _dms_to_decimal(dms: Any, ref: str) -> float | None:
    try:
        deg, minutes, seconds = (float(x) for x in dms)
        val = deg + minutes / 60.0 + seconds / 3600.0
        if ref in ("S", "W"):
            val = -val
        return val
    except Exception:
        return None


def extract_exif(data: bytes) -> ExifMetadata:
    """Best-effort extraction of EXIF capture timestamp and GPS coordinates."""
    try:
        with Image.open(io.BytesIO(data)) as img:
            exif = img.getexif()
            if not exif:
                return ExifMetadata(None, None, None, False)

            tag_map = {ExifTags.TAGS.get(k, k): v for k, v in exif.items()}
            dt_val: datetime | None = None
            raw_dt = tag_map.get("DateTimeOriginal") or tag_map.get("DateTime")
            if isinstance(raw_dt, str):
                for fmt in ("%Y:%m:%d %H:%M:%S", "%Y-%m-%d %H:%M:%S"):
                    try:
                        dt_val = datetime.strptime(raw_dt.strip(), fmt).replace(tzinfo=UTC)
                        break
                    except ValueError:
                        continue

            lat: float | None = None
            lon: float | None = None
            gps_ifd = exif.get_ifd(0x8825) if hasattr(exif, "get_ifd") else None
            if gps_ifd:
                gps_tags = {ExifTags.GPSTAGS.get(k, k): v for k, v in gps_ifd.items()}
                if "GPSLatitude" in gps_tags and "GPSLatitudeRef" in gps_tags:
                    lat = _dms_to_decimal(gps_tags["GPSLatitude"], str(gps_tags["GPSLatitudeRef"]))
                if "GPSLongitude" in gps_tags and "GPSLongitudeRef" in gps_tags:
                    lon = _dms_to_decimal(gps_tags["GPSLongitude"], str(gps_tags["GPSLongitudeRef"]))

            return ExifMetadata(
                captured_at=dt_val,
                latitude=lat,
                longitude=lon,
                present=bool(dt_val is not None or (lat is not None and lon is not None)),
            )
    except Exception:
        return ExifMetadata(None, None, None, False)


def compute_dhash(data: bytes, hash_size: int = 8) -> str:
    """Compute 64-bit perceptual difference hash (dHash) as 16-char lowercase hex string."""
    with Image.open(io.BytesIO(data)) as img:
        gray = ImageOps.exif_transpose(img).convert("L").resize(
            (hash_size + 1, hash_size),
            Image.Resampling.LANCZOS,
        )
        pixels = list(gray.get_flattened_data())
    bits = 0
    width = hash_size + 1
    for row in range(hash_size):
        offset = row * width
        for col in range(hash_size):
            bits = (bits << 1) | (1 if pixels[offset + col] > pixels[offset + col + 1] else 0)
    return f"{bits:016x}"


def compute_color_histogram(data: bytes, bins: int = 8) -> list[float]:
    """Compute normalized RGB histogram descriptor (for same-spot similarity scoring)."""
    with Image.open(io.BytesIO(data)) as img:
        rgb = ImageOps.exif_transpose(img).convert("RGB").resize((128, 128), Image.Resampling.BILINEAR)
        raw = list(rgb.get_flattened_data())
    total = float(len(raw)) or 1.0
    hist = [0.0] * (bins * 3)
    step = 256 // bins
    for r, g, b in raw:
        hist[min(bins - 1, r // step)] += 1.0
        hist[bins + min(bins - 1, g // step)] += 1.0
        hist[2 * bins + min(bins - 1, b // step)] += 1.0
    return [v / total for v in hist]


def strip_exif_and_create_display_copy(data: bytes, max_dimension: int = 1600) -> bytes:
    """Re-encode image stripping all EXIF metadata/GPS/comments for privacy-safe display."""
    with Image.open(io.BytesIO(data)) as img:
        clean = ImageOps.exif_transpose(img).convert("RGB")
        clean.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)
        # Re-creating an Image without info/exif guarantees zero EXIF leakage
        out = Image.new("RGB", clean.size)
        out.paste(clean)
        buf = io.BytesIO()
        out.save(buf, format="JPEG", quality=86, optimize=True)
        return buf.getvalue()
