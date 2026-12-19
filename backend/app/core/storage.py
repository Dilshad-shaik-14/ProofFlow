"""Object storage abstraction: S3/MinIO in production, HMAC-signed local storage in dev."""
from __future__ import annotations

import hashlib
import hmac
from pathlib import Path
from typing import Protocol
from urllib.parse import urlencode

from app.core.clock import utcnow
from app.core.settings import get_settings


class ObjectStorage(Protocol):
    def put_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None: ...
    def get_bytes(self, key: str) -> bytes: ...
    def exists(self, key: str) -> bool: ...
    def signed_download_url(self, key: str, ttl_seconds: int = 300) -> str: ...
    def healthcheck(self) -> bool: ...


def _safe_key(key: str) -> str:
    normalized = key.replace("\\", "/").lstrip("/")
    if ".." in normalized.split("/") or not normalized:
        raise ValueError(f"Invalid storage key: {key!r}")
    return normalized


class LocalSignedStorage:
    """Stores private originals and privacy-processed copies on disk with HMAC-signed URLs."""

    def __init__(self, root_dir: Path | None = None) -> None:
        self._root = (root_dir or get_settings().storage_root).resolve()
        self._root.mkdir(parents=True, exist_ok=True)

    @property
    def root(self) -> Path:
        return self._root

    def _resolve(self, key: str) -> Path:
        safe = _safe_key(key)
        target = (self._root / safe).resolve()
        if not str(target).startswith(str(self._root)):
            raise ValueError("Path traversal blocked")
        return target

    def put_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        target = self._resolve(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    def get_bytes(self, key: str) -> bytes:
        return self._resolve(key).read_bytes()

    def exists(self, key: str) -> bool:
        return self._resolve(key).is_file()

    @staticmethod
    def sign_key(key: str, exp: int) -> str:
        secret = get_settings().jwt_secret.encode("utf-8")
        msg = f"{_safe_key(key)}:{exp}".encode()
        return hmac.new(secret, msg, hashlib.sha256).hexdigest()

    @staticmethod
    def verify_signature(key: str, exp: int, sig: str) -> bool:
        if exp < int(utcnow().timestamp()):
            return False
        expected = LocalSignedStorage.sign_key(key, exp)
        return hmac.compare_digest(expected, sig)

    def signed_download_url(self, key: str, ttl_seconds: int = 900) -> str:
        safe = _safe_key(key)
        exp = int(utcnow().timestamp()) + ttl_seconds
        sig = self.sign_key(safe, exp)
        return f"/api/v1/media/object?{urlencode({'key': safe, 'exp': exp, 'sig': sig})}"

    def healthcheck(self) -> bool:
        return self._root.exists() and self._root.is_dir()


class S3ObjectStorage:
    """S3-compatible storage adapter (MinIO locally, AWS S3 India region in production)."""

    def __init__(self) -> None:
        import boto3
        from botocore.config import Config

        settings = get_settings()
        self._bucket = settings.s3_bucket
        self._client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint,
            aws_access_key_id=settings.s3_access_key,
            aws_secret_access_key=settings.s3_secret_key,
            region_name=settings.s3_region,
            config=Config(signature_version="s3v4"),
        )

    def put_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        self._client.put_object(
            Bucket=self._bucket,
            Key=_safe_key(key),
            Body=data,
            ContentType=content_type,
        )

    def get_bytes(self, key: str) -> bytes:
        resp = self._client.get_object(Bucket=self._bucket, Key=_safe_key(key))
        return resp["Body"].read()

    def exists(self, key: str) -> bool:
        try:
            self._client.head_object(Bucket=self._bucket, Key=_safe_key(key))
            return True
        except Exception:
            return False

    def signed_download_url(self, key: str, ttl_seconds: int = 900) -> str:
        return self._client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self._bucket, "Key": _safe_key(key)},
            ExpiresIn=ttl_seconds,
        )

    def healthcheck(self) -> bool:
        try:
            self._client.head_bucket(Bucket=self._bucket)
            return True
        except Exception:
            return False


_storage_instance: ObjectStorage | None = None


def get_storage() -> ObjectStorage:
    global _storage_instance
    if _storage_instance is None:
        settings = get_settings()
        if settings.storage_backend == "s3":
            _storage_instance = S3ObjectStorage()
        else:
            _storage_instance = LocalSignedStorage()
    return _storage_instance


def reset_storage() -> None:
    global _storage_instance
    _storage_instance = None
