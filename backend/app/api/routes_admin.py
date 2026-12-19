"""Department admin routes: review queue, policy settings, officers, escalations, dashboard (F6, F9, F10, F14)."""
from __future__ import annotations

import statistics
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes_issues import _is_issue_overdue, _media_url, build_issue_detail
from app.api.schemas import (
    DashboardStatsOut,
    EscalationOut,
    IssueDetailOut,
    OfficerSummaryOut,
    PolicyOut,
    PolicyUpdateIn,
    ReviewDecisionIn,
    ReviewQueueItemOut,
)
from app.auth.dependencies import ensure_department_access, require_roles
from app.core.clock import ensure_utc, utcnow
from app.core.database import get_db
from app.events.service import append_event
from app.issues.state_machine import InvalidTransitionError, can_transition, transition_issue
from app.models.entities import (
    Appeal,
    Confirmation,
    Department,
    Escalation,
    Issue,
    Policy,
    RepairClaim,
    Report,
    User,
    Verification,
)
from app.policy.defaults import CATEGORIES
from app.policy.service import get_policy_for_issue
from app.workers.tasks import scan_escalations_and_timers

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/officers", response_model=list[OfficerSummaryOut])
def list_officers(
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> list[OfficerSummaryOut]:
    stmt = select(User).where(User.role == "officer", User.is_active.is_(True))
    if admin.department_id:
        stmt = stmt.where(User.department_id == admin.department_id)
    officers = db.execute(stmt).scalars().all()
    out: list[OfficerSummaryOut] = []
    for o in officers:
        dept = db.execute(select(Department).where(Department.id == o.department_id)).scalar_one_or_none() if o.department_id else None
        out.append(
            OfficerSummaryOut(
                id=o.id,
                display_name=o.display_name,
                email=o.email,
                department_id=o.department_id,
                department_name=dept.name if dept else None,
            )
        )
    return out


@router.get("/review-queue", response_model=list[ReviewQueueItemOut])
def get_review_queue(
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> list[ReviewQueueItemOut]:
    stmt = select(Issue).where(Issue.status == "needs_review").order_by(Issue.updated_at.desc())
    if admin.department_id:
        stmt = stmt.where(Issue.department_id == admin.department_id)
    issues = db.execute(stmt).scalars().all()

    items: list[ReviewQueueItemOut] = []
    for iss in issues:
        claim = db.execute(
            select(RepairClaim).where(RepairClaim.issue_id == iss.id).order_by(RepairClaim.claimed_at.desc())
        ).scalars().first()
        if not claim:
            continue
        ver = db.execute(
            select(Verification).where(Verification.claim_id == claim.id).order_by(Verification.decided_at.desc())
        ).scalars().first()
        first_report = db.execute(
            select(Report).where(Report.issue_id == iss.id).order_by(Report.received_at.asc())
        ).scalars().first()
        dept = db.execute(select(Department).where(Department.id == iss.department_id)).scalar_one_or_none()
        officer = db.execute(select(User).where(User.id == claim.officer_id)).scalar_one_or_none()
        has_dispute = bool(
            db.execute(
                select(Confirmation.id).where(Confirmation.claim_id == claim.id, Confirmation.kind == "dispute")
            ).first()
        )
        has_appeal = bool(
            db.execute(select(Appeal.id).where(Appeal.claim_id == claim.id, Appeal.status == "open")).first()
        )

        items.append(
            ReviewQueueItemOut(
                claim_id=claim.id,
                issue_id=iss.id,
                reference_code=iss.reference_code,
                title=iss.title,
                category=iss.category,
                ward_name=iss.ward_name,
                department_name=dept.name if dept else "Department",
                officer_name=officer.display_name if officer else "Field Officer",
                verdict=ver.verdict if ver else "needs_review",
                reasons=ver.reasons if ver else ["Flagged for human review"],
                signals=ver.signals if ver else {},
                thresholds=ver.thresholds if ver else {},
                code_version=ver.code_version if ver else "trust-v1.0.0",
                claimed_at=claim.claimed_at,
                before_photo_url=_media_url(first_report.photo_key if first_report else None),
                after_photo_url=_media_url(claim.photo_key),
                has_dispute=has_dispute,
                has_open_appeal=has_appeal,
            )
        )
    return items


@router.post("/claims/{claim_id}/decision", response_model=IssueDetailOut)
def record_review_decision(
    claim_id: str,
    body: ReviewDecisionIn,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> IssueDetailOut:
    claim = db.execute(select(RepairClaim).where(RepairClaim.id == claim_id)).scalar_one_or_none()
    if not claim:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repair claim not found.")
    issue = db.execute(select(Issue).where(Issue.id == claim.issue_id)).scalar_one()
    ensure_department_access(admin, issue.department_id)

    now = utcnow()
    latest_ver = db.execute(
        select(Verification).where(Verification.claim_id == claim.id).order_by(Verification.decided_at.desc())
    ).scalars().first()

    # Record admin decision as a new Verification row (preserving original engine verdict)
    new_verdict = "verified" if body.decision == "accept" else "needs_review"
    new_subtype = "admin_accepted" if body.decision == "accept" else "rejected_reinspect"
    db.add(
        Verification(
            claim_id=claim.id,
            signals=latest_ver.signals if latest_ver else {},
            thresholds=latest_ver.thresholds if latest_ver else {},
            code_version=latest_ver.code_version if latest_ver else "human-review",
            verdict=new_verdict,
            verified_subtype=new_subtype,
            reasons=[body.note.strip()],
            decided_by=admin.display_name,
            decision_note=body.note.strip(),
            decided_at=now,
        )
    )

    # Resolve any open appeals on this claim
    open_appeals = db.execute(
        select(Appeal).where(Appeal.claim_id == claim.id, Appeal.status == "open")
    ).scalars().all()
    for ap in open_appeals:
        ap.status = "resolved"

    try:
        if body.decision == "accept":
            transition_issue(
                db,
                issue,
                "verified",
                event_type="admin_review_accepted",
                actor_id=admin.id,
                actor_role=admin.role,
                actor_name=admin.display_name,
                payload={"claim_id": claim.id, "note": body.note.strip()},
            )
            issue.verified_at = now
            policy = get_policy_for_issue(db, issue.category, issue.department_id)
            warranty_days = policy.warranty_days if policy else 90
            issue.warranty_until = now + timedelta(days=warranty_days)
            if can_transition(issue.status, "monitoring"):
                transition_issue(
                    db,
                    issue,
                    "monitoring",
                    event_type="warranty_monitoring_started",
                    actor_role="system",
                    actor_name="Warranty Tracker",
                    payload={"warranty_days": warranty_days, "warranty_until": issue.warranty_until.isoformat()},
                )
        else:
            transition_issue(
                db,
                issue,
                "in_progress",
                event_type="admin_review_rejected_reinspect",
                actor_id=admin.id,
                actor_role=admin.role,
                actor_name=admin.display_name,
                payload={"claim_id": claim.id, "note": body.note.strip()},
            )
    except InvalidTransitionError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    db.commit()
    db.refresh(issue)
    return build_issue_detail(db, issue)


@router.get("/escalations", response_model=list[EscalationOut])
def list_escalations(
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> list[EscalationOut]:
    rows = db.execute(select(Escalation).order_by(Escalation.fired_at.desc())).scalars().all()
    out: list[EscalationOut] = []
    for es in rows:
        iss = db.execute(select(Issue).where(Issue.id == es.issue_id)).scalar_one_or_none()
        if not iss:
            continue
        if admin.department_id and iss.department_id != admin.department_id:
            continue
        out.append(
            EscalationOut(
                id=es.id,
                issue_id=es.issue_id,
                reference_code=iss.reference_code,
                kind=es.kind,
                level=es.level,
                due_at=es.due_at,
                fired_at=es.fired_at,
                message=es.message,
            )
        )
    return out


@router.post("/escalations/scan")
def trigger_escalation_scan(
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    return scan_escalations_and_timers(db)


@router.get("/policies", response_model=list[PolicyOut])
def list_policies(
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> list[PolicyOut]:
    stmt = select(Policy).order_by(Policy.category.asc())
    if admin.department_id:
        stmt = stmt.where(Policy.department_id == admin.department_id)
    policies = db.execute(stmt).scalars().all()
    out: list[PolicyOut] = []
    for p in policies:
        dept = db.execute(select(Department).where(Department.id == p.department_id)).scalar_one_or_none()
        out.append(
            PolicyOut(
                id=p.id,
                category=p.category,
                department_id=p.department_id,
                department_name=dept.name if dept else "Department",
                warranty_days=p.warranty_days,
                recurrence_radius_m=p.recurrence_radius_m,
                assign_deadline_h=p.assign_deadline_h,
                resolve_deadline_h=p.resolve_deadline_h,
                confirmation_window_days=p.confirmation_window_days,
                retention_days=p.retention_days,
                configured_est_cost_inr=p.configured_est_cost_inr,
                thresholds=p.thresholds,
                updated_at=p.updated_at,
            )
        )
    return out


@router.patch("/policies/{policy_id}", response_model=PolicyOut)
def update_policy(
    policy_id: str,
    body: PolicyUpdateIn,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> PolicyOut:
    policy = db.execute(select(Policy).where(Policy.id == policy_id)).scalar_one_or_none()
    if not policy:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Policy not found.")
    ensure_department_access(admin, policy.department_id)

    changes: dict[str, object] = {}
    for field_name in (
        "warranty_days",
        "recurrence_radius_m",
        "assign_deadline_h",
        "resolve_deadline_h",
        "confirmation_window_days",
        "retention_days",
        "configured_est_cost_inr",
    ):
        val = getattr(body, field_name)
        if val is not None:
            setattr(policy, field_name, val)
            changes[field_name] = val
    if body.thresholds is not None:
        policy.thresholds = {**policy.thresholds, **body.thresholds}
        changes["thresholds"] = body.thresholds

    policy.updated_at = utcnow()
    # Log policy updates on one representative issue only if none exists? Keep policy update atomic.
    db.commit()
    db.refresh(policy)
    dept = db.execute(select(Department).where(Department.id == policy.department_id)).scalar_one_or_none()

    # Record policy change note if any issue belongs to this category
    any_issue = db.execute(
        select(Issue).where(Issue.category == policy.category, Issue.department_id == policy.department_id)
    ).scalars().first()
    if any_issue and changes:
        append_event(
            db,
            issue_id=any_issue.id,
            event_type="policy_updated",
            actor_id=admin.id,
            actor_role=admin.role,
            actor_name=admin.display_name,
            payload={"category": policy.category, "changes": changes},
        )
        db.commit()

    return PolicyOut(
        id=policy.id,
        category=policy.category,
        department_id=policy.department_id,
        department_name=dept.name if dept else "Department",
        warranty_days=policy.warranty_days,
        recurrence_radius_m=policy.recurrence_radius_m,
        assign_deadline_h=policy.assign_deadline_h,
        resolve_deadline_h=policy.resolve_deadline_h,
        confirmation_window_days=policy.confirmation_window_days,
        retention_days=policy.retention_days,
        configured_est_cost_inr=policy.configured_est_cost_inr,
        thresholds=policy.thresholds,
        updated_at=policy.updated_at,
    )


@router.get("/dashboard", response_model=DashboardStatsOut)
def get_dashboard_stats(
    category: str | None = Query(default=None),
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> DashboardStatsOut:
    stmt = select(Issue)
    if admin.department_id:
        stmt = stmt.where(Issue.department_id == admin.department_id)
    if category:
        stmt = stmt.where(Issue.category == category)
    issues = db.execute(stmt).scalars().all()

    total = len(issues)
    verified_count = sum(1 for i in issues if i.status in ("verified", "monitoring", "closed"))
    monitoring_count = sum(1 for i in issues if i.status == "monitoring")
    needs_review_count = sum(1 for i in issues if i.status == "needs_review")
    recurring_count = sum(1 for i in issues if i.reopen_count > 0)
    pending_count = sum(1 for i in issues if i.status in ("reported", "triaged", "assigned", "in_progress", "repair_claimed", "verification"))
    overdue_count = sum(1 for i in issues if _is_issue_overdue(db, i))

    suspicious_count = 0
    disputed_count = 0
    est_verified_cost = 0.0
    est_disputed_cost = 0.0
    assign_hours: list[float] = []
    resolve_hours: list[float] = []
    cat_stats: dict[str, dict[str, float | int | str]] = {
        c: {"category": c, "total": 0, "verified": 0, "disputed": 0, "recurring": 0, "est_cost_inr": 0.0}
        for c in CATEGORIES
    }

    for iss in issues:
        bucket = cat_stats.setdefault(
            iss.category,
            {"category": iss.category, "total": 0, "verified": 0, "disputed": 0, "recurring": 0, "est_cost_inr": 0.0},
        )
        bucket["total"] = int(bucket["total"]) + 1
        if iss.reopen_count > 0:
            bucket["recurring"] = int(bucket["recurring"]) + 1

        if iss.assigned_at and iss.first_reported_at:
            assign_hours.append(
                max(0.0, ((ensure_utc(iss.assigned_at) - ensure_utc(iss.first_reported_at)).total_seconds()) / 3600.0)  # type: ignore[operator]
            )
        if iss.verified_at and iss.first_reported_at:
            resolve_hours.append(
                max(0.0, ((ensure_utc(iss.verified_at) - ensure_utc(iss.first_reported_at)).total_seconds()) / 3600.0)  # type: ignore[operator]
            )

        latest_claim = db.execute(
            select(RepairClaim).where(RepairClaim.issue_id == iss.id).order_by(RepairClaim.claimed_at.desc())
        ).scalars().first()
        policy = get_policy_for_issue(db, iss.category, iss.department_id)
        cost = latest_claim.est_cost if latest_claim else (policy.configured_est_cost_inr if policy else 2500.0)
        bucket["est_cost_inr"] = float(bucket["est_cost_inr"]) + cost

        if iss.status in ("verified", "monitoring", "closed"):
            bucket["verified"] = int(bucket["verified"]) + 1
            est_verified_cost += cost

        if latest_claim:
            ver = db.execute(
                select(Verification).where(Verification.claim_id == latest_claim.id).order_by(Verification.decided_at.desc())
            ).scalars().first()
            if ver and ver.verdict == "suspicious":
                suspicious_count += 1
            has_dispute = bool(
                db.execute(
                    select(Confirmation.id).where(Confirmation.claim_id == latest_claim.id, Confirmation.kind == "dispute")
                ).first()
            )
            if has_dispute or iss.status == "needs_review":
                disputed_count += 1
                est_disputed_cost += cost
                bucket["disputed"] = int(bucket["disputed"]) + 1

    ever_repaired = max(1, verified_count + recurring_count)
    total_safe = max(1, total)
    return DashboardStatsOut(
        total_issues=total,
        verified_count=verified_count,
        disputed_count=disputed_count,
        needs_review_count=needs_review_count,
        suspicious_count=suspicious_count,
        pending_count=pending_count,
        monitoring_count=monitoring_count,
        recurring_count=recurring_count,
        overdue_count=overdue_count,
        avg_hours_to_assign=round(statistics.mean(assign_hours), 1) if assign_hours else None,
        avg_hours_to_resolve=round(statistics.mean(resolve_hours), 1) if resolve_hours else None,
        median_hours_to_resolve=round(statistics.median(resolve_hours), 1) if resolve_hours else None,
        recurrence_rate_pct=round((recurring_count / ever_repaired) * 100.0, 1),
        dispute_rate_pct=round((disputed_count / total_safe) * 100.0, 1),
        estimated_verified_cost_inr=round(est_verified_cost, 2),
        estimated_disputed_cost_inr=round(est_disputed_cost, 2),
        category_breakdown=list(cat_stats.values()),
    )
