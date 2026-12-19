"""Pydantic v2 API schemas — source of truth for OpenAPI and generated TypeScript client (D14)."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

Role = Literal["citizen", "officer", "admin"]
Category = Literal["pothole", "drain_blockage", "streetlight"]
CapturePurpose = Literal["report", "claim", "confirm", "dispute"]


class UserOut(BaseModel):
    id: str
    role: str
    display_name: str
    phone: str | None = None
    email: str | None = None
    department_id: str | None = None
    department_name: str | None = None


class AuthSessionOut(BaseModel):
    user: UserOut
    csrf_token: str
    expires_in_minutes: int


class OtpRequestIn(BaseModel):
    phone: str = Field(min_length=8, max_length=20)
    consent_accepted: bool = Field(default=True)


class OtpRequestOut(BaseModel):
    sent: bool
    expires_in_seconds: int
    dev_otp_hint: str | None = None


class OtpVerifyIn(BaseModel):
    phone: str = Field(min_length=8, max_length=20)
    code: str = Field(min_length=6, max_length=6)
    display_name: str | None = Field(default=None, max_length=120)
    consent_accepted: bool = True


class StaffLoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=200)
    password: str = Field(min_length=6, max_length=200)


class CaptureTokenIn(BaseModel):
    purpose: CapturePurpose
    issue_id: str | None = None


class CaptureTokenOut(BaseModel):
    token_id: str
    token: str
    purpose: str
    issue_id: str | None = None
    issued_at: datetime
    expires_at: datetime
    ttl_seconds: int


class PhotoAssetOut(BaseModel):
    id: str
    display_url: str
    mime_type: str
    width: int
    height: int
    size_bytes: int
    phash_hex: str
    exif_present: bool
    privacy_processed: bool


class CreateIssueIn(BaseModel):
    category: Category
    title: str = Field(min_length=4, max_length=160)
    description: str = Field(default="", max_length=2000)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    photo_asset_id: str | None = None
    capture_token: str | None = None
    captured_at_device: datetime | None = None
    submitted_offline: bool = False
    consent_accepted: bool = True


class AssignIssueIn(BaseModel):
    officer_id: str
    note: str = Field(default="", max_length=500)


class StartWorkIn(BaseModel):
    note: str = Field(default="", max_length=500)


class RepairClaimIn(BaseModel):
    photo_asset_id: str
    capture_token: str | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    captured_at_device: datetime | None = None
    note: str = Field(default="", max_length=1000)
    est_cost: float | None = Field(default=None, ge=0, le=10_000_000)
    cost_source: Literal["configured", "authority_reported"] = "configured"


class CitizenConfirmIn(BaseModel):
    kind: Literal["confirm", "dispute", "community_confirm"]
    note: str = Field(default="", max_length=1000)
    photo_asset_id: str | None = None
    capture_token: str | None = None


class ReviewDecisionIn(BaseModel):
    decision: Literal["accept", "reject_reinspect"]
    note: str = Field(min_length=4, max_length=1000)


class AppealIn(BaseModel):
    claim_id: str
    reason: str = Field(min_length=8, max_length=1000)


class EventOut(BaseModel):
    id: str
    type: str
    actor_role: str
    actor_name: str
    from_status: str | None = None
    to_status: str | None = None
    payload: dict[str, Any]
    created_at: datetime


class SignalDetailOut(BaseModel):
    name: str
    status: str
    summary: str
    measured: Any = None
    threshold: Any = None


class VerificationOut(BaseModel):
    id: str
    claim_id: str
    verdict: str
    verified_subtype: str | None = None
    reasons: list[str]
    signals: dict[str, Any]
    thresholds: dict[str, Any]
    code_version: str
    decided_by: str
    decision_note: str | None = None
    decided_at: datetime


class ConfirmationOut(BaseModel):
    id: str
    kind: str
    citizen_name: str
    note: str
    photo_url: str | None = None
    created_at: datetime


class ReportOut(BaseModel):
    id: str
    citizen_name: str
    photo_url: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    note: str
    received_at: datetime
    captured_at_device: datetime | None = None
    is_recurrence_report: bool
    submitted_offline: bool


class ClaimOut(BaseModel):
    id: str
    issue_id: str
    officer_id: str
    officer_name: str
    photo_url: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    note: str
    claimed_at: datetime
    captured_at_device: datetime | None = None
    capture_token_status: str
    est_cost: float
    cost_source: str
    latest_verification: VerificationOut | None = None
    confirmations: list[ConfirmationOut] = Field(default_factory=list)


class EscalationOut(BaseModel):
    id: str
    issue_id: str
    reference_code: str | None = None
    kind: str
    level: str
    due_at: datetime
    fired_at: datetime
    message: str


class AppealOut(BaseModel):
    id: str
    claim_id: str
    issue_id: str
    officer_name: str
    reason: str
    status: str
    created_at: datetime


class IssueSummaryOut(BaseModel):
    id: str
    reference_code: str
    category: str
    title: str
    latitude: float
    longitude: float
    ward_name: str
    status: str
    department_id: str
    department_name: str
    assigned_officer_id: str | None = None
    assigned_officer_name: str | None = None
    first_reported_at: datetime
    verified_at: datetime | None = None
    warranty_until: datetime | None = None
    reopen_count: int
    latest_verdict: str | None = None
    latest_verified_subtype: str | None = None
    before_photo_url: str | None = None
    after_photo_url: str | None = None
    est_cost: float
    cost_source: str
    is_overdue: bool = False


class IssueDetailOut(IssueSummaryOut):
    description: str
    triaged_at: datetime | None = None
    assigned_at: datetime | None = None
    closed_at: datetime | None = None
    reports: list[ReportOut]
    claims: list[ClaimOut]
    events: list[EventOut]
    escalations: list[EscalationOut]
    appeals: list[AppealOut]
    disclaimer: str = (
        "Verdicts state whether submitted evidence is consistent with capture provenance and site checks. "
        "A web app cannot prove camera origin, and GPS can be spoofed."
    )


class CreateIssueResultOut(BaseModel):
    issue: IssueDetailOut
    recurrence_reopened: bool
    linked_existing: bool
    matched_distance_m: float | None = None


class PolicyOut(BaseModel):
    id: str
    category: str
    department_id: str
    department_name: str
    warranty_days: int
    recurrence_radius_m: float
    assign_deadline_h: int
    resolve_deadline_h: int
    confirmation_window_days: int
    retention_days: int
    configured_est_cost_inr: float
    thresholds: dict[str, Any]
    updated_at: datetime


class PolicyUpdateIn(BaseModel):
    warranty_days: int | None = Field(default=None, ge=1, le=1825)
    recurrence_radius_m: float | None = Field(default=None, ge=5, le=500)
    assign_deadline_h: int | None = Field(default=None, ge=1, le=720)
    resolve_deadline_h: int | None = Field(default=None, ge=1, le=2160)
    confirmation_window_days: int | None = Field(default=None, ge=1, le=60)
    retention_days: int | None = Field(default=None, ge=30, le=3650)
    configured_est_cost_inr: float | None = Field(default=None, ge=0, le=10_000_000)
    thresholds: dict[str, Any] | None = None


class DashboardStatsOut(BaseModel):
    total_issues: int
    verified_count: int
    disputed_count: int
    needs_review_count: int
    suspicious_count: int
    pending_count: int
    monitoring_count: int
    recurring_count: int
    overdue_count: int
    avg_hours_to_assign: float | None = None
    avg_hours_to_resolve: float | None = None
    median_hours_to_resolve: float | None = None
    recurrence_rate_pct: float
    dispute_rate_pct: float
    estimated_verified_cost_inr: float
    estimated_disputed_cost_inr: float
    category_breakdown: list[dict[str, Any]]
    cost_label: str = "Estimated (configured or authority-reported, not audited spending)"


class PublicTransparencyOut(BaseModel):
    ward_name: str
    total_issues: int
    verified_count: int
    disputed_count: int
    recurring_count: int
    monitoring_count: int
    estimated_verified_cost_inr: float
    estimated_disputed_cost_inr: float
    category_summary: list[dict[str, Any]]
    disclaimer: str = (
        "All costs shown are estimated or authority-reported, never audited spending. "
        "Verdicts indicate consistency with provenance checks, not absolute proof. "
        "Individual officer rankings are intentionally excluded."
    )


class OfficerSummaryOut(BaseModel):
    id: str
    display_name: str
    email: str | None = None
    department_id: str | None = None
    department_name: str | None = None


class ReviewQueueItemOut(BaseModel):
    claim_id: str
    issue_id: str
    reference_code: str
    title: str
    category: str
    ward_name: str
    department_name: str
    officer_name: str
    verdict: str
    reasons: list[str]
    signals: dict[str, Any]
    thresholds: dict[str, Any]
    code_version: str
    claimed_at: datetime
    before_photo_url: str | None = None
    after_photo_url: str | None = None
    has_dispute: bool
    has_open_appeal: bool
