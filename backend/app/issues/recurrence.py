"""Recurrence matching logic (D11): same category, within radius (default 25 m), inside warranty window."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import ensure_utc
from app.models.entities import Issue, Policy
from app.trust.geo import haversine_distance_m


@dataclass(frozen=True)
class RecurrenceMatch:
    issue_id: str
    reference_code: str
    status: str
    distance_m: float
    radius_m: float
    within_warranty: bool
    warranty_until: datetime | None
    reopen_count: int


def find_matching_issue(
    db: Session,
    *,
    category: str,
    latitude: float,
    longitude: float,
    now: datetime,
    default_radius_m: float = 25.0,
) -> RecurrenceMatch | None:
    """Find the closest existing issue of the same category within recurrence radius.

    Matches:
      1) Issues currently in `monitoring` / `verified` / `closed` whose warranty window is active
         (causes warranty reopen!).
      2) Open active issues within radius (links duplicate citizen report to existing issue).
    """
    candidates = db.execute(select(Issue).where(Issue.category == category)).scalars().all()
    if not candidates:
        return None

    # Preload policies per department
    policies = {
        (p.category, p.department_id): p
        for p in db.execute(select(Policy).where(Policy.category == category)).scalars().all()
    }

    now_utc = ensure_utc(now)
    best: RecurrenceMatch | None = None

    for iss in candidates:
        policy = policies.get((iss.category, iss.department_id))
        radius = float(policy.recurrence_radius_m) if policy else default_radius_m
        dist = haversine_distance_m(latitude, longitude, iss.latitude, iss.longitude)
        if dist > radius:
            continue

        warranty_until = ensure_utc(iss.warranty_until)
        within_warranty = bool(
            iss.status in ("monitoring", "verified", "closed")
            and warranty_until is not None
            and now_utc is not None
            and now_utc <= warranty_until
        )

        # Match active issues OR recently repaired issues still inside their warranty window
        if iss.status in ("monitoring", "verified", "closed") and not within_warranty:
            continue

        candidate = RecurrenceMatch(
            issue_id=iss.id,
            reference_code=iss.reference_code,
            status=iss.status,
            distance_m=dist,
            radius_m=radius,
            within_warranty=within_warranty,
            warranty_until=warranty_until,
            reopen_count=iss.reopen_count,
        )
        if best is None or candidate.distance_m < best.distance_m:
            best = candidate

    return best
