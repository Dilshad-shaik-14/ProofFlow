"""Outbound notifications adapter (console log in dev/test; SMS/email in staging/prod)."""
from __future__ import annotations

import logging
from typing import Any

from app.core.settings import get_settings

logger = logging.getLogger("proofflow.notify")


def send_otp(phone: str, code: str) -> None:
    settings = get_settings()
    if settings.otp_provider == "console" or settings.app_env in ("dev", "test"):
        logger.info("DEV OTP generated", extra={"event": "otp_issued", "path": f"phone={phone[-4:]}"})
        return
    # Placeholder for production SMS gateway (e.g. MSG91 / Twilio / NIC SMS with monthly cost cap)
    logger.warning("SMS provider configured but integration hook not attached")


def notify_department(department_id: str, subject: str, message: str, meta: dict[str, Any] | None = None) -> None:
    logger.info(
        f"Department notification [{department_id}]: {subject} — {message}",
        extra={"event": "dept_notification", "issue_id": (meta or {}).get("issue_id")},
    )


def notify_citizen(user_id: str, subject: str, message: str, meta: dict[str, Any] | None = None) -> None:
    logger.info(
        f"Citizen notification [{user_id}]: {subject} — {message}",
        extra={"event": "citizen_notification", "issue_id": (meta or {}).get("issue_id")},
    )
