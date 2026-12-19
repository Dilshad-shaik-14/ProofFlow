"""Public transparency & normalized hotspot map endpoints (F11, F15, D12, D20).

Strictly excludes individual officer names and officer-level rankings.
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.schemas import PublicTransparencyOut
from app.core.database import get_db
from app.issues.hotspots import build_hotspot_geojson
from app.issues.state_machine import list_legal_transitions
from app.models.entities import Confirmation, Department, Issue, RepairClaim
from app.policy.defaults import CATEGORIES
from app.policy.service import get_policy_for_issue

router = APIRouter(prefix="/public", tags=["public"])


@router.get("/transparency", response_model=PublicTransparencyOut)
def get_public_transparency(db: Session = Depends(get_db)) -> PublicTransparencyOut:
    dept = db.execute(select(Department).order_by(Department.created_at.asc())).scalars().first()
    ward_name = dept.ward_name if dept else "Pilot Ward"

    issues = db.execute(select(Issue)).scalars().all()
    verified_count = 0
    disputed_count = 0
    recurring_count = 0
    monitoring_count = 0
    est_verified_cost = 0.0
    est_disputed_cost = 0.0

    cat_summary: dict[str, dict[str, Any]] = {
        c: {"category": c, "total": 0, "verified": 0, "disputed": 0, "recurring": 0, "estimated_cost_inr": 0.0}
        for c in CATEGORIES
    }

    for iss in issues:
        bucket = cat_summary.setdefault(
            iss.category,
            {"category": iss.category, "total": 0, "verified": 0, "disputed": 0, "recurring": 0, "estimated_cost_inr": 0.0},
        )
        bucket["total"] += 1
        if iss.reopen_count > 0:
            recurring_count += 1
            bucket["recurring"] += 1
        if iss.status == "monitoring":
            monitoring_count += 1

        latest_claim = db.execute(
            select(RepairClaim).where(RepairClaim.issue_id == iss.id).order_by(RepairClaim.claimed_at.desc())
        ).scalars().first()
        policy = get_policy_for_issue(db, iss.category, iss.department_id)
        cost = latest_claim.est_cost if latest_claim else (policy.configured_est_cost_inr if policy else 2500.0)
        bucket["estimated_cost_inr"] = round(bucket["estimated_cost_inr"] + cost, 2)

        if iss.status in ("verified", "monitoring", "closed"):
            verified_count += 1
            bucket["verified"] += 1
            est_verified_cost += cost

        has_dispute = False
        if latest_claim:
            has_dispute = bool(
                db.execute(
                    select(Confirmation.id).where(Confirmation.claim_id == latest_claim.id, Confirmation.kind == "dispute")
                ).first()
            )
        if has_dispute or iss.status == "needs_review":
            disputed_count += 1
            bucket["disputed"] += 1
            est_disputed_cost += cost

    return PublicTransparencyOut(
        ward_name=ward_name,
        total_issues=len(issues),
        verified_count=verified_count,
        disputed_count=disputed_count,
        recurring_count=recurring_count,
        monitoring_count=monitoring_count,
        estimated_verified_cost_inr=round(est_verified_cost, 2),
        estimated_disputed_cost_inr=round(est_disputed_cost, 2),
        category_summary=list(cat_summary.values()),
    )


@router.get("/hotspots")
def get_hotspot_hex_grid(
    mode: str = Query(default="recurring", pattern="^(recurring|unresolved|verified_resolved|all)$"),
    hex_radius_m: float = Query(default=200.0, ge=50.0, le=1000.0),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    issues = db.execute(select(Issue)).scalars().all()
    return build_hotspot_geojson(issues, mode=mode, hex_radius_m=hex_radius_m)


@router.get("/lifecycle")
def get_lifecycle_spec() -> dict[str, list[str]]:
    """Return the legal issue state transition graph (read-only metadata)."""
    return list_legal_transitions()
