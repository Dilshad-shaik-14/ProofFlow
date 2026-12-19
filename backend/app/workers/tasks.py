"""Shared worker task functions (called inline in dev or by Celery workers in Docker/prod)."""
from __future__ import annotations

import logging
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import ensure_utc, utcnow
from app.core.database import get_session_factory
from app.events.service import append_event
from app.issues.state_machine import can_transition, transition_issue
from app.models.entities import (
    Confirmation,
    Escalation,
    Issue,
    PhotoAsset,
    RepairClaim,
    Report,
    Verification,
)
from app.notify.service import notify_citizen, notify_department
from app.policy.service import get_effective_thresholds, get_policy_for_issue
from app.trust.engine import evaluate_claim
from app.trust.types import CitizenResponseStatus, ClaimSignalsInput

logger = logging.getLogger("proofflow.workers")


def run_trust_check_for_claim(db: Session, claim_id: str) -> Verification:
    """Load claim signals from DB, call the pure Trust Engine, save verdict + event in one transaction."""
    claim = db.execute(select(RepairClaim).where(RepairClaim.id == claim_id)).scalar_one()
    issue = db.execute(select(Issue).where(Issue.id == claim.issue_id)).scalar_one()
    policy = get_policy_for_issue(db, issue.category, issue.department_id)
    thresholds = get_effective_thresholds(policy, issue.category)

    claim_photo = (
        db.execute(select(PhotoAsset).where(PhotoAsset.id == claim.photo_asset_id)).scalar_one_or_none()
        if claim.photo_asset_id
        else None
    )

    # First report photo for before/after similarity
    first_report = db.execute(
        select(Report).where(Report.issue_id == issue.id).order_by(Report.received_at.asc())
    ).scalars().first()
    before_photo = (
        db.execute(select(PhotoAsset).where(PhotoAsset.id == first_report.photo_asset_id)).scalar_one_or_none()
        if first_report and first_report.photo_asset_id
        else None
    )

    # All earlier photo hashes excluding this claim's own asset
    existing_assets = db.execute(
        select(PhotoAsset).where(PhotoAsset.id != (claim.photo_asset_id or ""))
    ).scalars().all()
    existing_phashes = tuple(
        (f"{a.purpose}:{a.issue_id or a.id[:8]}", a.phash_hex)
        for a in existing_assets
        if a.phash_hex
    )

    # Citizen confirmation/dispute status for this claim
    confs = db.execute(
        select(Confirmation)
        .where(Confirmation.claim_id == claim.id)
        .order_by(Confirmation.created_at.desc())
    ).scalars().all()
    citizen_response: CitizenResponseStatus = "pending"
    for c in confs:
        if c.kind == "dispute":
            citizen_response = "disputed"
            break
        if c.kind == "confirm":
            citizen_response = "confirmed"
            break

    now = utcnow()
    claimed_at = ensure_utc(claim.claimed_at) or now
    if citizen_response == "pending" and (now - claimed_at) >= timedelta(days=thresholds.confirmation_window_days):
        citizen_response = "window_expired_no_response"

    signals_input = ClaimSignalsInput(
        capture_token_status=claim.capture_token_status,  # type: ignore[arg-type]
        issue_lat=issue.latitude,
        issue_lon=issue.longitude,
        claim_lat=claim.latitude,
        claim_lon=claim.longitude,
        assigned_at=ensure_utc(issue.assigned_at),
        server_received_at=claimed_at,
        device_captured_at=ensure_utc(claim.captured_at_device),
        claim_phash_hex=claim_photo.phash_hex if claim_photo else None,
        existing_phashes=existing_phashes,
        exif_present=claim_photo.exif_present if claim_photo else False,
        exif_captured_at=ensure_utc(claim_photo.exif_captured_at) if claim_photo else None,
        exif_lat=claim_photo.exif_latitude if claim_photo else None,
        exif_lon=claim_photo.exif_longitude if claim_photo else None,
        citizen_response=citizen_response,
        before_histogram=tuple(before_photo.color_histogram) if before_photo and before_photo.color_histogram else None,
        after_histogram=tuple(claim_photo.color_histogram) if claim_photo and claim_photo.color_histogram else None,
    )

    result = evaluate_claim(signals_input, thresholds=thresholds)
    verification = Verification(
        claim_id=claim.id,
        signals={k: v.to_dict() for k, v in result.signals.items()},
        thresholds=result.thresholds.to_dict(),
        code_version=result.code_version,
        verdict=result.verdict,
        verified_subtype=result.verified_subtype,
        reasons=list(result.reasons),
        decided_by="trust-engine",
        decided_at=now,
    )
    db.add(verification)

    # Ensure issue passes through verification state
    if issue.status == "repair_claimed" and can_transition(issue.status, "verification"):
        transition_issue(
            db,
            issue,
            "verification",
            event_type="verification_started",
            actor_role="system",
            actor_name="Trust Engine",
            payload={"claim_id": claim.id, "code_version": result.code_version},
        )

    if result.verdict == "verified":
        if can_transition(issue.status, "verified"):
            transition_issue(
                db,
                issue,
                "verified",
                event_type="claim_verified",
                actor_role="system",
                actor_name="Trust Engine",
                payload={
                    "claim_id": claim.id,
                    "verdict": result.verdict,
                    "verified_subtype": result.verified_subtype,
                    "reasons": list(result.reasons),
                },
            )
            issue.verified_at = now
            warranty_days = policy.warranty_days if policy else 90
            issue.warranty_until = now + timedelta(days=warranty_days)
            if citizen_response in ("confirmed", "window_expired_no_response") and can_transition(issue.status, "monitoring"):
                transition_issue(
                    db,
                    issue,
                    "monitoring",
                    event_type="warranty_monitoring_started",
                    actor_role="system",
                    actor_name="Warranty Tracker",
                    payload={
                        "warranty_days": warranty_days,
                        "warranty_until": issue.warranty_until.isoformat(),
                    },
                )
        if issue.created_by_user_id and citizen_response == "pending":
            notify_citizen(
                issue.created_by_user_id,
                f"Repair claim consistent with checks ({issue.reference_code})",
                "Please confirm or dispute the completed repair inside the confirmation window.",
                {"issue_id": issue.id},
            )
    else:
        if can_transition(issue.status, "needs_review"):
            transition_issue(
                db,
                issue,
                "needs_review",
                event_type="claim_flagged_for_review",
                actor_role="system",
                actor_name="Trust Engine",
                payload={
                    "claim_id": claim.id,
                    "verdict": result.verdict,
                    "reasons": list(result.reasons),
                },
            )
        else:
            append_event(
                db,
                issue_id=issue.id,
                event_type="trust_recheck_recorded",
                actor_role="system",
                actor_name="Trust Engine",
                payload={"claim_id": claim.id, "verdict": result.verdict, "reasons": list(result.reasons)},
            )
        notify_department(
            issue.department_id,
            f"Claim needs review ({issue.reference_code})",
            f"Verdict: {result.verdict}. Reasons: {'; '.join(result.reasons)}",
            {"issue_id": issue.id},
        )

    db.commit()
    db.refresh(verification)
    return verification


def scan_escalations_and_timers(db: Session) -> dict[str, int]:
    """Check unassigned/overdue SLA deadlines, confirmation window expiry, and warranty closures."""
    now = utcnow()
    stats = {"escalations_created": 0, "auto_monitoring": 0, "warranty_closed": 0}

    issues = db.execute(select(Issue)).scalars().all()
    for iss in issues:
        policy = get_policy_for_issue(db, iss.category, iss.department_id)
        assign_h = policy.assign_deadline_h if policy else 24
        resolve_h = policy.resolve_deadline_h if policy else 72
        confirm_days = policy.confirmation_window_days if policy else 7

        # 1. Unassigned SLA check
        if iss.status in ("reported", "triaged"):
            due_at = (ensure_utc(iss.first_reported_at) or now) + timedelta(hours=assign_h)
            if now >= due_at:
                existing_levels = {
                    e.level
                    for e in db.execute(
                        select(Escalation).where(Escalation.issue_id == iss.id, Escalation.kind == "unassigned")
                    ).scalars().all()
                }
                level = "supervisor_alert" if (now - due_at) >= timedelta(hours=assign_h) else "reminder"
                if level not in existing_levels:
                    msg = f"Issue {iss.reference_code} has remained unassigned past {assign_h}h SLA."
                    db.add(Escalation(issue_id=iss.id, kind="unassigned", level=level, due_at=due_at, fired_at=now, message=msg))
                    append_event(
                        db,
                        issue_id=iss.id,
                        event_type="escalation_fired",
                        actor_role="system",
                        actor_name="Escalation Scheduler",
                        payload={"kind": "unassigned", "level": level, "message": msg},
                    )
                    notify_department(iss.department_id, f"SLA {level}: {iss.reference_code}", msg, {"issue_id": iss.id})
                    stats["escalations_created"] += 1

        # 2. Overdue resolution SLA check
        if iss.status in ("assigned", "in_progress") and iss.assigned_at:
            due_at = (ensure_utc(iss.assigned_at) or now) + timedelta(hours=resolve_h)
            if now >= due_at:
                existing_levels = {
                    e.level
                    for e in db.execute(
                        select(Escalation).where(Escalation.issue_id == iss.id, Escalation.kind == "overdue")
                    ).scalars().all()
                }
                level = "supervisor_alert" if (now - due_at) >= timedelta(hours=resolve_h) else "reminder"
                if level not in existing_levels:
                    msg = f"Issue {iss.reference_code} exceeded the {resolve_h}h repair deadline."
                    db.add(Escalation(issue_id=iss.id, kind="overdue", level=level, due_at=due_at, fired_at=now, message=msg))
                    append_event(
                        db,
                        issue_id=iss.id,
                        event_type="escalation_fired",
                        actor_role="system",
                        actor_name="Escalation Scheduler",
                        payload={"kind": "overdue", "level": level, "message": msg},
                    )
                    notify_department(iss.department_id, f"SLA {level}: {iss.reference_code}", msg, {"issue_id": iss.id})
                    stats["escalations_created"] += 1

        # 3. Confirmation window expiry -> verified (unconfirmed) -> monitoring
        if iss.status == "verified" and iss.verified_at:
            if (now - (ensure_utc(iss.verified_at) or now)) >= timedelta(days=confirm_days):
                last_claim = db.execute(
                    select(RepairClaim).where(RepairClaim.issue_id == iss.id).order_by(RepairClaim.claimed_at.desc())
                ).scalars().first()
                if last_claim:
                    run_trust_check_for_claim(db, last_claim.id)
                    stats["auto_monitoring"] += 1

        # 4. Warranty window ended with no recurrence -> closed
        if iss.status == "monitoring" and iss.warranty_until and now >= (ensure_utc(iss.warranty_until) or now):
            if can_transition(iss.status, "closed"):
                transition_issue(
                    db,
                    iss,
                    "closed",
                    event_type="warranty_window_completed",
                    actor_role="system",
                    actor_name="Warranty Tracker",
                    payload={"warranty_until": iss.warranty_until.isoformat()},
                )
                iss.closed_at = now
                stats["warranty_closed"] += 1

    db.commit()
    return stats


def run_trust_check_job(claim_id: str) -> None:
    """Entrypoint usable from both inline dev runner and Celery."""
    with get_session_factory()() as db:
        run_trust_check_for_claim(db, claim_id)


def run_escalation_scan_job() -> dict[str, int]:
    with get_session_factory()() as db:
        return scan_escalations_and_timers(db)
