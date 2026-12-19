"""Append-only event writer (D13). Always runs inside the caller's DB transaction."""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.models.entities import Event


def append_event(
    db: Session,
    *,
    issue_id: str,
    event_type: str,
    actor_id: str | None = None,
    actor_role: str = "system",
    actor_name: str = "System",
    from_status: str | None = None,
    to_status: str | None = None,
    payload: dict[str, Any] | None = None,
) -> Event:
    evt = Event(
        issue_id=issue_id,
        type=event_type,
        actor_id=actor_id,
        actor_role=actor_role,
        actor_name=actor_name,
        from_status=from_status,
        to_status=to_status,
        payload=payload or {},
        created_at=utcnow(),
    )
    db.add(evt)
    return evt
