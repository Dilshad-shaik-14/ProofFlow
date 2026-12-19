"""Celery application & Beat schedule for Docker/production deployments (D5)."""
from __future__ import annotations

from app.core.settings import get_settings

settings = get_settings()

celery_app = None

if settings.task_runner == "celery":
    from celery import Celery
    from celery.schedules import crontab

    celery_app = Celery(
        "proofflow",
        broker=settings.redis_url,
        backend=settings.redis_url,
    )
    celery_app.conf.update(
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        timezone="UTC",
        enable_utc=True,
        beat_schedule={
            "scan-escalations-and-warranty": {
                "task": "proofflow.scan_escalations",
                "schedule": crontab(minute="*/15"),
            },
        },
    )

    @celery_app.task(name="proofflow.trust_check_claim")
    def celery_trust_check_claim(claim_id: str) -> None:
        from app.workers.tasks import run_trust_check_job

        run_trust_check_job(claim_id)

    @celery_app.task(name="proofflow.scan_escalations")
    def celery_scan_escalations() -> dict[str, int]:
        from app.workers.tasks import run_escalation_scan_job

        return run_escalation_scan_job()
