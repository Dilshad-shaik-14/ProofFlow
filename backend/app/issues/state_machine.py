"""Legal 10-state issue lifecycle machine with atomic append-only event logging (page 11)."""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.events.service import append_event
from app.models.entities import Issue

STATES = (
    "reported",
    "triaged",
    "assigned",
    "in_progress",
    "repair_claimed",
    "verification",
    "verified",
    "monitoring",
    "needs_review",
    "closed",
)

# Exact legal transitions matching PDF page 11 diagram (10 states, 2 loops back)
LEGAL_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "reported": ("triaged",),
    "triaged": ("assigned",),
    "assigned": ("in_progress", "repair_claimed"),
    "in_progress": ("repair_claimed",),
    "repair_claimed": ("verification",),
    "verification": ("verified", "needs_review"),
    "verified": ("monitoring", "needs_review", "reported"),
    "monitoring": ("closed", "needs_review", "reported"),
    "needs_review": ("verified", "in_progress"),
    "closed": ("reported",),
}


class InvalidTransitionError(ValueError):
    """Raised when an attempted issue state transition is not permitted."""


def list_legal_transitions() -> dict[str, list[str]]:
    return {state: list(targets) for state, targets in LEGAL_TRANSITIONS.items()}


def can_transition(from_status: str, to_status: str) -> bool:
    return to_status in LEGAL_TRANSITIONS.get(from_status, ())


def transition_issue(
    db: Session,
    issue: Issue,
    to_status: str,
    *,
    event_type: str,
    actor_id: str | None = None,
    actor_role: str = "system",
    actor_name: str = "System",
    payload: dict[str, Any] | None = None,
) -> Issue:
    """Apply a legal state transition and append its event in the same DB transaction."""
    from_status = issue.status
    if not can_transition(from_status, to_status):
        raise InvalidTransitionError(
            f"Illegal state transition from '{from_status}' to '{to_status}'. "
            f"Allowed: {LEGAL_TRANSITIONS.get(from_status, ())}"
        )
    issue.status = to_status
    append_event(
        db,
        issue_id=issue.id,
        event_type=event_type,
        actor_id=actor_id,
        actor_role=actor_role,
        actor_name=actor_name,
        from_status=from_status,
        to_status=to_status,
        payload=payload,
    )
    return issue
