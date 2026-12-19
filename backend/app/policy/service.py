"""Policy lookup helper."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import Policy
from app.policy.defaults import DEFAULT_CATEGORY_POLICIES
from app.trust.types import TrustThresholds


def get_policy_for_issue(db: Session, category: str, department_id: str) -> Policy | None:
    return db.execute(
        select(Policy).where(
            Policy.category == category,
            Policy.department_id == department_id,
        )
    ).scalar_one_or_none()


def get_effective_thresholds(policy: Policy | None, category: str) -> TrustThresholds:
    if policy and policy.thresholds:
        merged = {**DEFAULT_CATEGORY_POLICIES.get(category, {}).get("thresholds", {}), **policy.thresholds}
        merged["confirmation_window_days"] = policy.confirmation_window_days
        return TrustThresholds.from_dict(merged)
    defaults = DEFAULT_CATEGORY_POLICIES.get(category, DEFAULT_CATEGORY_POLICIES["pothole"])
    return TrustThresholds.from_dict(defaults["thresholds"])
