"""Issue lifecycle, reports, repair claims, citizen confirm/dispute, officer appeal (F1-F8)."""
from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.schemas import (
    AppealIn,
    AppealOut,
    AssignIssueIn,
    CitizenConfirmIn,
    ClaimOut,
    ConfirmationOut,
    CreateIssueIn,
    CreateIssueResultOut,
    EscalationOut,
    EventOut,
    IssueDetailOut,
    IssueSummaryOut,
    RepairClaimIn,
    ReportOut,
    StartWorkIn,
    VerificationOut,
)
from app.auth.dependencies import ensure_department_access, get_current_user, require_roles
from app.core.clock import ensure_utc, utcnow
from app.core.database import get_db
from app.core.rate_limit import rate_limiter
from app.core.security import hmac_digest
from app.core.settings import get_settings
from app.core.storage import get_storage
from app.events.service import append_event
from app.issues.recurrence import find_matching_issue
from app.issues.state_machine import InvalidTransitionError, can_transition, transition_issue
from app.models.entities import (
    Appeal,
    CaptureToken,
    Confirmation,
    Department,
    Escalation,
    Event,
    Issue,
    PhotoAsset,
    RepairClaim,
    Report,
    User,
    Verification,
)
from app.notify.service import notify_department
from app.policy.service import get_policy_for_issue
from app.workers.tasks import run_trust_check_for_claim

router = APIRouter(prefix="/issues", tags=["issues"])


def _media_url(key: str | None) -> str | None:
    if not key:
        return None
    return get_storage().signed_download_url(key, ttl_seconds=3600)


def _consume_capture_token(
    db: Session,
    raw_token: str | None,
    *,
    user_id: str,
    purpose: str,
    issue_id: str | None = None,
) -> tuple[str | None, str]:
    """Validate and atomically consume a single-use expiring capture token."""
    if not raw_token:
        return None, "missing"
    token_hash = hmac_digest(raw_token.strip())
    record = db.execute(select(CaptureToken).where(CaptureToken.token_hash == token_hash)).scalar_one_or_none()
    if not record:
        return None, "missing"
    now = utcnow()
    if record.used_at is not None:
        return record.id, "reused"
    if (ensure_utc(record.expires_at) or now) < now:
        return record.id, "expired"
    if record.user_id != user_id or record.purpose != purpose:
        return record.id, "mismatch"
    if purpose in ("claim", "confirm", "dispute") and record.issue_id and issue_id and record.issue_id != issue_id:
        return record.id, "mismatch"
    record.used_at = now
    return record.id, "valid"


def _is_issue_overdue(db: Session, issue: Issue) -> bool:
    now = utcnow()
    policy = get_policy_for_issue(db, issue.category, issue.department_id)
    assign_h = policy.assign_deadline_h if policy else 24
    resolve_h = policy.resolve_deadline_h if policy else 72
    if issue.status in ("reported", "triaged"):
        return (now - (ensure_utc(issue.first_reported_at) or now)) > timedelta(hours=assign_h)
    if issue.status in ("assigned", "in_progress") and issue.assigned_at:
        return (now - (ensure_utc(issue.assigned_at) or now)) > timedelta(hours=resolve_h)
    return False


def build_issue_summary(db: Session, issue: Issue) -> IssueSummaryOut:
    dept = db.execute(select(Department).where(Department.id == issue.department_id)).scalar_one_or_none()
    officer = (
        db.execute(select(User).where(User.id == issue.assigned_officer_id)).scalar_one_or_none()
        if issue.assigned_officer_id
        else None
    )
    first_report = db.execute(
        select(Report).where(Report.issue_id == issue.id).order_by(Report.received_at.asc())
    ).scalars().first()
    latest_claim = db.execute(
        select(RepairClaim).where(RepairClaim.issue_id == issue.id).order_by(RepairClaim.claimed_at.desc())
    ).scalars().first()
    latest_ver = None
    if latest_claim:
        latest_ver = db.execute(
            select(Verification)
            .where(Verification.claim_id == latest_claim.id)
            .order_by(Verification.decided_at.desc())
        ).scalars().first()

    policy = get_policy_for_issue(db, issue.category, issue.department_id)
    est_cost = latest_claim.est_cost if latest_claim else (policy.configured_est_cost_inr if policy else 2500.0)
    cost_source = latest_claim.cost_source if latest_claim else "configured"

    return IssueSummaryOut(
        id=issue.id,
        reference_code=issue.reference_code,
        category=issue.category,
        title=issue.title,
        latitude=issue.latitude,
        longitude=issue.longitude,
        ward_name=issue.ward_name,
        status=issue.status,
        department_id=issue.department_id,
        department_name=dept.name if dept else "Unknown Department",
        assigned_officer_id=issue.assigned_officer_id,
        assigned_officer_name=officer.display_name if officer else None,
        first_reported_at=issue.first_reported_at,
        verified_at=issue.verified_at,
        warranty_until=issue.warranty_until,
        reopen_count=issue.reopen_count,
        latest_verdict=latest_ver.verdict if latest_ver else None,
        latest_verified_subtype=latest_ver.verified_subtype if latest_ver else None,
        before_photo_url=_media_url(first_report.photo_key if first_report else None),
        after_photo_url=_media_url(latest_claim.photo_key if latest_claim else None),
        est_cost=est_cost,
        cost_source=cost_source,
        is_overdue=_is_issue_overdue(db, issue),
    )


def build_issue_detail(db: Session, issue: Issue) -> IssueDetailOut:
    summary = build_issue_summary(db, issue)
    reports = db.execute(
        select(Report).where(Report.issue_id == issue.id).order_by(Report.received_at.asc())
    ).scalars().all()
    claims = db.execute(
        select(RepairClaim).where(RepairClaim.issue_id == issue.id).order_by(RepairClaim.claimed_at.desc())
    ).scalars().all()
    events = db.execute(
        select(Event).where(Event.issue_id == issue.id).order_by(Event.created_at.asc())
    ).scalars().all()
    escalations = db.execute(
        select(Escalation).where(Escalation.issue_id == issue.id).order_by(Escalation.fired_at.desc())
    ).scalars().all()
    appeals = db.execute(
        select(Appeal).where(Appeal.issue_id == issue.id).order_by(Appeal.created_at.desc())
    ).scalars().all()

    report_outs: list[ReportOut] = []
    for r in reports:
        citizen = db.execute(select(User).where(User.id == r.citizen_id)).scalar_one_or_none()
        report_outs.append(
            ReportOut(
                id=r.id,
                citizen_name=citizen.display_name if citizen else "Citizen",
                photo_url=_media_url(r.photo_key),
                latitude=r.latitude,
                longitude=r.longitude,
                note=r.note,
                received_at=r.received_at,
                captured_at_device=r.captured_at_device,
                is_recurrence_report=r.is_recurrence_report,
                submitted_offline=r.submitted_offline,
            )
        )

    claim_outs: list[ClaimOut] = []
    for c in claims:
        officer = db.execute(select(User).where(User.id == c.officer_id)).scalar_one_or_none()
        ver = db.execute(
            select(Verification).where(Verification.claim_id == c.id).order_by(Verification.decided_at.desc())
        ).scalars().first()
        confs = db.execute(
            select(Confirmation).where(Confirmation.claim_id == c.id).order_by(Confirmation.created_at.asc())
        ).scalars().all()
        conf_outs = []
        for cf in confs:
            cit = db.execute(select(User).where(User.id == cf.citizen_id)).scalar_one_or_none()
            conf_outs.append(
                ConfirmationOut(
                    id=cf.id,
                    kind=cf.kind,
                    citizen_name=cit.display_name if cit else "Citizen",
                    note=cf.note,
                    photo_url=_media_url(cf.photo_key),
                    created_at=cf.created_at,
                )
            )
        claim_outs.append(
            ClaimOut(
                id=c.id,
                issue_id=c.issue_id,
                officer_id=c.officer_id,
                officer_name=officer.display_name if officer else "Field Officer",
                photo_url=_media_url(c.photo_key),
                latitude=c.latitude,
                longitude=c.longitude,
                note=c.note,
                claimed_at=c.claimed_at,
                captured_at_device=c.captured_at_device,
                capture_token_status=c.capture_token_status,
                est_cost=c.est_cost,
                cost_source=c.cost_source,
                latest_verification=(
                    VerificationOut(
                        id=ver.id,
                        claim_id=ver.claim_id,
                        verdict=ver.verdict,
                        verified_subtype=ver.verified_subtype,
                        reasons=ver.reasons,
                        signals=ver.signals,
                        thresholds=ver.thresholds,
                        code_version=ver.code_version,
                        decided_by=ver.decided_by,
                        decision_note=ver.decision_note,
                        decided_at=ver.decided_at,
                    )
                    if ver
                    else None
                ),
                confirmations=conf_outs,
            )
        )

    appeal_outs = []
    for ap in appeals:
        off = db.execute(select(User).where(User.id == ap.officer_id)).scalar_one_or_none()
        appeal_outs.append(
            AppealOut(
                id=ap.id,
                claim_id=ap.claim_id,
                issue_id=ap.issue_id,
                officer_name=off.display_name if off else "Officer",
                reason=ap.reason,
                status=ap.status,
                created_at=ap.created_at,
            )
        )

    return IssueDetailOut(
        **summary.model_dump(),
        description=issue.description,
        triaged_at=issue.triaged_at,
        assigned_at=issue.assigned_at,
        closed_at=issue.closed_at,
        reports=report_outs,
        claims=claim_outs,
        events=[
            EventOut(
                id=e.id,
                type=e.type,
                actor_role=e.actor_role,
                actor_name=e.actor_name,
                from_status=e.from_status,
                to_status=e.to_status,
                payload=e.payload,
                created_at=e.created_at,
            )
            for e in events
        ],
        escalations=[
            EscalationOut(
                id=es.id,
                issue_id=es.issue_id,
                reference_code=issue.reference_code,
                kind=es.kind,
                level=es.level,
                due_at=es.due_at,
                fired_at=es.fired_at,
                message=es.message,
            )
            for es in escalations
        ],
        appeals=appeal_outs,
    )


def _next_reference_code(db: Session) -> str:
    existing_count = len(db.execute(select(Issue.id)).scalars().all())
    return f"PF-{1001 + existing_count}"


@router.get("", response_model=list[IssueSummaryOut])
def list_issues(
    status_filter: str | None = Query(default=None, alias="status"),
    category: str | None = Query(default=None),
    mine: bool = Query(default=False),
    assigned_to_me: bool = Query(default=False),
    recurring_only: bool = Query(default=False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[IssueSummaryOut]:
    stmt = select(Issue).order_by(Issue.first_reported_at.desc())
    if status_filter:
        stmt = stmt.where(Issue.status == status_filter)
    if category:
        stmt = stmt.where(Issue.category == category)
    if recurring_only:
        stmt = stmt.where(Issue.reopen_count > 0)

    # RBAC & department scoping
    if user.role == "citizen" or mine:
        stmt = stmt.where(Issue.created_by_user_id == user.id)
    elif user.role in ("officer", "admin"):
        if user.department_id:
            stmt = stmt.where(Issue.department_id == user.department_id)
        if user.role == "officer" and assigned_to_me:
            stmt = stmt.where(Issue.assigned_officer_id == user.id)

    issues = db.execute(stmt).scalars().all()
    return [build_issue_summary(db, iss) for iss in issues]


@router.post("", response_model=CreateIssueResultOut, status_code=status.HTTP_201_CREATED)
def create_issue_report(
    body: CreateIssueIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CreateIssueResultOut:
    if not body.consent_accepted:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Consent notice must be accepted.")

    settings = get_settings()
    client_ip = request.client.host if request.client else "unknown"
    allowed, retry = rate_limiter.allow(
        f"report:{user.id}:{client_ip}",
        max_requests=settings.rate_limit_report_per_minute,
        window_seconds=60,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Report rate limit reached. Retry in {retry}s.",
        )

    now = utcnow()
    token_id, token_status = _consume_capture_token(
        db,
        body.capture_token,
        user_id=user.id,
        purpose="report",
    )

    photo_asset = None
    if body.photo_asset_id:
        photo_asset = db.execute(select(PhotoAsset).where(PhotoAsset.id == body.photo_asset_id)).scalar_one_or_none()
        if not photo_asset:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded photo asset not found.")

    # Check recurrence / nearby defect matching (D11)
    match = find_matching_issue(
        db,
        category=body.category,
        latitude=body.latitude,
        longitude=body.longitude,
        now=now,
    )

    if match:
        issue = db.execute(select(Issue).where(Issue.id == match.issue_id)).scalar_one()
        is_reopen = match.within_warranty and can_transition(issue.status, "reported")
        if is_reopen:
            issue.reopen_count += 1
            issue.warranty_until = None
            transition_issue(
                db,
                issue,
                "reported",
                event_type="warranty_recurrence_reopened",
                actor_id=user.id,
                actor_role=user.role,
                actor_name=user.display_name,
                payload={
                    "distance_m": match.distance_m,
                    "radius_m": match.radius_m,
                    "reopen_count": issue.reopen_count,
                    "note": body.description or body.title,
                    "capture_token_status": token_status,
                    "submitted_offline": body.submitted_offline,
                },
            )
            notify_department(
                issue.department_id,
                f"Warranty recurrence reopened ({issue.reference_code})",
                f"Same {issue.category} reported {match.distance_m:.1f} m away inside warranty window (reopen #{issue.reopen_count}).",
                {"issue_id": issue.id},
            )
        else:
            append_event(
                db,
                issue_id=issue.id,
                event_type="linked_citizen_report_added",
                actor_id=user.id,
                actor_role=user.role,
                actor_name=user.display_name,
                payload={
                    "distance_m": match.distance_m,
                    "note": body.description or body.title,
                    "capture_token_status": token_status,
                    "submitted_offline": body.submitted_offline,
                },
            )

        report = Report(
            issue_id=issue.id,
            citizen_id=user.id,
            photo_asset_id=photo_asset.id if photo_asset else None,
            photo_key=photo_asset.display_key if photo_asset else None,
            latitude=body.latitude,
            longitude=body.longitude,
            note=body.description or body.title,
            received_at=now,
            captured_at_device=body.captured_at_device,
            capture_token_id=token_id,
            is_recurrence_report=is_reopen,
            submitted_offline=body.submitted_offline,
        )
        db.add(report)
        if photo_asset and not photo_asset.issue_id:
            photo_asset.issue_id = issue.id
        db.commit()
        db.refresh(issue)
        return CreateIssueResultOut(
            issue=build_issue_detail(db, issue),
            recurrence_reopened=is_reopen,
            linked_existing=True,
            matched_distance_m=match.distance_m,
        )

    # New physical defect -> default to primary launch department
    dept = db.execute(select(Department).order_by(Department.created_at.asc())).scalars().first()
    if not dept:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="No department configured.")

    issue = Issue(
        reference_code=_next_reference_code(db),
        category=body.category,
        title=body.title.strip(),
        description=body.description.strip(),
        latitude=body.latitude,
        longitude=body.longitude,
        ward_name=dept.ward_name,
        status="reported",
        department_id=dept.id,
        created_by_user_id=user.id,
        first_reported_at=now,
    )
    db.add(issue)
    db.flush()

    if photo_asset:
        photo_asset.issue_id = issue.id

    report = Report(
        issue_id=issue.id,
        citizen_id=user.id,
        photo_asset_id=photo_asset.id if photo_asset else None,
        photo_key=photo_asset.display_key if photo_asset else None,
        latitude=body.latitude,
        longitude=body.longitude,
        note=body.description.strip() or body.title.strip(),
        received_at=now,
        captured_at_device=body.captured_at_device,
        capture_token_id=token_id,
        is_recurrence_report=False,
        submitted_offline=body.submitted_offline,
    )
    db.add(report)
    append_event(
        db,
        issue_id=issue.id,
        event_type="issue_reported",
        actor_id=user.id,
        actor_role=user.role,
        actor_name=user.display_name,
        to_status="reported",
        payload={
            "category": issue.category,
            "latitude": issue.latitude,
            "longitude": issue.longitude,
            "photo_key": report.photo_key,
            "capture_token_status": token_status,
            "submitted_offline": body.submitted_offline,
        },
    )
    db.commit()
    db.refresh(issue)
    return CreateIssueResultOut(
        issue=build_issue_detail(db, issue),
        recurrence_reopened=False,
        linked_existing=False,
        matched_distance_m=None,
    )


@router.get("/{issue_id}", response_model=IssueDetailOut)
def get_issue_detail(
    issue_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> IssueDetailOut:
    issue = db.execute(select(Issue).where(Issue.id == issue_id)).scalar_one_or_none()
    if not issue:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Issue not found.")
    if user.role in ("officer", "admin"):
        ensure_department_access(user, issue.department_id)
    return build_issue_detail(db, issue)


@router.post("/{issue_id}/assign", response_model=IssueDetailOut)
def assign_issue(
    issue_id: str,
    body: AssignIssueIn,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> IssueDetailOut:
    issue = db.execute(select(Issue).where(Issue.id == issue_id)).scalar_one_or_none()
    if not issue:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Issue not found.")
    ensure_department_access(admin, issue.department_id)

    officer = db.execute(select(User).where(User.id == body.officer_id, User.role == "officer")).scalar_one_or_none()
    if not officer or officer.department_id != issue.department_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Officer must belong to the same department.")

    now = utcnow()
    try:
        if issue.status == "reported":
            transition_issue(
                db,
                issue,
                "triaged",
                event_type="issue_triaged",
                actor_id=admin.id,
                actor_role=admin.role,
                actor_name=admin.display_name,
                payload={"note": body.note or "Triaged by department admin"},
            )
            issue.triaged_at = now
        transition_issue(
            db,
            issue,
            "assigned",
            event_type="issue_assigned",
            actor_id=admin.id,
            actor_role=admin.role,
            actor_name=admin.display_name,
            payload={"officer_id": officer.id, "officer_name": officer.display_name, "note": body.note},
        )
    except InvalidTransitionError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    issue.assigned_officer_id = officer.id
    issue.assigned_at = now
    db.commit()
    db.refresh(issue)
    return build_issue_detail(db, issue)


@router.post("/{issue_id}/start-work", response_model=IssueDetailOut)
def start_work(
    issue_id: str,
    body: StartWorkIn,
    officer: User = Depends(require_roles("officer", "admin")),
    db: Session = Depends(get_db),
) -> IssueDetailOut:
    issue = db.execute(select(Issue).where(Issue.id == issue_id)).scalar_one_or_none()
    if not issue:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Issue not found.")
    ensure_department_access(officer, issue.department_id)
    try:
        transition_issue(
            db,
            issue,
            "in_progress",
            event_type="work_started",
            actor_id=officer.id,
            actor_role=officer.role,
            actor_name=officer.display_name,
            payload={"note": body.note},
        )
    except InvalidTransitionError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    db.commit()
    db.refresh(issue)
    return build_issue_detail(db, issue)


@router.post("/{issue_id}/claims", response_model=IssueDetailOut)
def submit_repair_claim(
    issue_id: str,
    body: RepairClaimIn,
    officer: User = Depends(require_roles("officer", "admin")),
    db: Session = Depends(get_db),
) -> IssueDetailOut:
    issue = db.execute(select(Issue).where(Issue.id == issue_id)).scalar_one_or_none()
    if not issue:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Issue not found.")
    ensure_department_access(officer, issue.department_id)

    photo = db.execute(select(PhotoAsset).where(PhotoAsset.id == body.photo_asset_id)).scalar_one_or_none()
    if not photo:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="After-photo asset not found.")

    token_id, token_status = _consume_capture_token(
        db,
        body.capture_token,
        user_id=officer.id,
        purpose="claim",
        issue_id=issue.id,
    )

    policy = get_policy_for_issue(db, issue.category, issue.department_id)
    est_cost = body.est_cost if body.est_cost is not None else (policy.configured_est_cost_inr if policy else 2500.0)
    cost_source = body.cost_source if body.est_cost is not None else "configured"

    now = utcnow()
    claim = RepairClaim(
        issue_id=issue.id,
        officer_id=officer.id,
        photo_asset_id=photo.id,
        photo_key=photo.display_key,
        latitude=body.latitude,
        longitude=body.longitude,
        note=body.note.strip(),
        claimed_at=now,
        captured_at_device=body.captured_at_device,
        capture_token_id=token_id,
        capture_token_status=token_status,
        est_cost=est_cost,
        cost_source=cost_source,
    )
    photo.issue_id = issue.id
    db.add(claim)
    db.flush()

    try:
        transition_issue(
            db,
            issue,
            "repair_claimed",
            event_type="repair_claim_submitted",
            actor_id=officer.id,
            actor_role=officer.role,
            actor_name=officer.display_name,
            payload={
                "claim_id": claim.id,
                "photo_key": claim.photo_key,
                "capture_token_status": token_status,
                "est_cost": est_cost,
                "cost_source": cost_source,
                "note": claim.note,
            },
        )
    except InvalidTransitionError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    db.commit()
    db.refresh(claim)

    # Run Trust Engine evaluation immediately (inline in local dev; Celery task in Docker/prod)
    run_trust_check_for_claim(db, claim.id)
    db.refresh(issue)
    return build_issue_detail(db, issue)


@router.post("/{issue_id}/confirm", response_model=IssueDetailOut)
def citizen_confirm_or_dispute(
    issue_id: str,
    body: CitizenConfirmIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> IssueDetailOut:
    issue = db.execute(select(Issue).where(Issue.id == issue_id)).scalar_one_or_none()
    if not issue:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Issue not found.")
    latest_claim = db.execute(
        select(RepairClaim).where(RepairClaim.issue_id == issue.id).order_by(RepairClaim.claimed_at.desc())
    ).scalars().first()
    if not latest_claim:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No repair claim exists for this issue yet.")

    if body.kind in ("confirm", "dispute") and user.role == "citizen" and issue.created_by_user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the original reporter can formally confirm or dispute. Use 'community_confirm' for supporting evidence.",
        )

    photo_asset = None
    if body.photo_asset_id:
        photo_asset = db.execute(select(PhotoAsset).where(PhotoAsset.id == body.photo_asset_id)).scalar_one_or_none()
        if photo_asset:
            photo_asset.issue_id = issue.id

    if body.capture_token:
        _consume_capture_token(db, body.capture_token, user_id=user.id, purpose=body.kind if body.kind != "community_confirm" else "confirm", issue_id=issue.id)

    conf = Confirmation(
        claim_id=latest_claim.id,
        citizen_id=user.id,
        kind=body.kind,
        photo_asset_id=photo_asset.id if photo_asset else None,
        photo_key=photo_asset.display_key if photo_asset else None,
        note=body.note.strip(),
        created_at=utcnow(),
    )
    db.add(conf)

    if body.kind == "community_confirm":
        append_event(
            db,
            issue_id=issue.id,
            event_type="community_confirmation_added",
            actor_id=user.id,
            actor_role=user.role,
            actor_name=user.display_name,
            payload={"claim_id": latest_claim.id, "note": conf.note, "supporting_only": True},
        )
        db.commit()
        db.refresh(issue)
        return build_issue_detail(db, issue)

    if body.kind == "dispute":
        if can_transition(issue.status, "needs_review"):
            transition_issue(
                db,
                issue,
                "needs_review",
                event_type="citizen_disputed_repair",
                actor_id=user.id,
                actor_role=user.role,
                actor_name=user.display_name,
                payload={"claim_id": latest_claim.id, "note": conf.note, "photo_key": conf.photo_key},
            )
        else:
            append_event(
                db,
                issue_id=issue.id,
                event_type="citizen_disputed_repair",
                actor_id=user.id,
                actor_role=user.role,
                actor_name=user.display_name,
                payload={"claim_id": latest_claim.id, "note": conf.note, "photo_key": conf.photo_key},
            )
        db.commit()
        run_trust_check_for_claim(db, latest_claim.id)
    else:
        append_event(
            db,
            issue_id=issue.id,
            event_type="citizen_confirmed_repair",
            actor_id=user.id,
            actor_role=user.role,
            actor_name=user.display_name,
            payload={"claim_id": latest_claim.id, "note": conf.note, "photo_key": conf.photo_key},
        )
        if issue.status == "verified" and can_transition(issue.status, "monitoring"):
            policy = get_policy_for_issue(db, issue.category, issue.department_id)
            warranty_days = policy.warranty_days if policy else 90
            issue.warranty_until = utcnow() + timedelta(days=warranty_days)
            transition_issue(
                db,
                issue,
                "monitoring",
                event_type="warranty_monitoring_started",
                actor_role="system",
                actor_name="Warranty Tracker",
                payload={"warranty_days": warranty_days, "warranty_until": issue.warranty_until.isoformat()},
            )
        db.commit()

    db.refresh(issue)
    return build_issue_detail(db, issue)


@router.post("/{issue_id}/appeals", response_model=IssueDetailOut)
def submit_officer_appeal(
    issue_id: str,
    body: AppealIn,
    officer: User = Depends(require_roles("officer", "admin")),
    db: Session = Depends(get_db),
) -> IssueDetailOut:
    issue = db.execute(select(Issue).where(Issue.id == issue_id)).scalar_one_or_none()
    if not issue:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Issue not found.")
    ensure_department_access(officer, issue.department_id)

    claim = db.execute(select(RepairClaim).where(RepairClaim.id == body.claim_id, RepairClaim.issue_id == issue.id)).scalar_one_or_none()
    if not claim:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repair claim not found.")

    appeal = Appeal(
        claim_id=claim.id,
        issue_id=issue.id,
        officer_id=officer.id,
        reason=body.reason.strip(),
        status="open",
        created_at=utcnow(),
    )
    db.add(appeal)
    append_event(
        db,
        issue_id=issue.id,
        event_type="officer_appeal_submitted",
        actor_id=officer.id,
        actor_role=officer.role,
        actor_name=officer.display_name,
        payload={"claim_id": claim.id, "reason": appeal.reason},
    )
    db.commit()
    db.refresh(issue)
    return build_issue_detail(db, issue)
