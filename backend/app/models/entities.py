"""Core database schema entities for ProofFlow.

Separate Issue, Report, and RepairClaim tables (D10) so warranty tracking and
repeat-failure counts preserve one identity per physical defect.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.clock import utcnow
from app.core.database import Base


def _new_id() -> str:
    return str(uuid.uuid4())


class Department(Base):
    __tablename__ = "departments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    ward_name: Mapped[str] = mapped_column(String(160), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False, default="Bengaluru")
    contact_email: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    role: Mapped[str] = mapped_column(String(24), nullable=False, index=True)  # citizen | officer | admin
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(24), unique=True, nullable=True, index=True)
    email: Mapped[str | None] = mapped_column(String(200), unique=True, nullable=True, index=True)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    department_id: Mapped[str | None] = mapped_column(ForeignKey("departments.id"), nullable=True, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    consent_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    department: Mapped[Department | None] = relationship("Department")


class OtpCode(Base):
    __tablename__ = "otp_codes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    phone: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Policy(Base):
    __tablename__ = "policies"
    __table_args__ = (UniqueConstraint("category", "department_id", name="uq_policy_category_dept"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    category: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    department_id: Mapped[str] = mapped_column(ForeignKey("departments.id"), nullable=False, index=True)
    warranty_days: Mapped[int] = mapped_column(Integer, nullable=False, default=90)
    recurrence_radius_m: Mapped[float] = mapped_column(Float, nullable=False, default=25.0)
    assign_deadline_h: Mapped[int] = mapped_column(Integer, nullable=False, default=24)
    resolve_deadline_h: Mapped[int] = mapped_column(Integer, nullable=False, default=72)
    confirmation_window_days: Mapped[int] = mapped_column(Integer, nullable=False, default=7)
    retention_days: Mapped[int] = mapped_column(Integer, nullable=False, default=365)
    configured_est_cost_inr: Mapped[float] = mapped_column(Float, nullable=False, default=2500.0)
    thresholds: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    department: Mapped[Department] = relationship("Department")


class Issue(Base):
    __tablename__ = "issues"
    __table_args__ = (
        Index("ix_issues_category_status", "category", "status"),
        Index("ix_issues_lat_lon", "latitude", "longitude"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    reference_code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    # WGS 84 (SRID 4326) coordinates
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    ward_name: Mapped[str] = mapped_column(String(160), nullable=False, default="Indiranagar Ward 80")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="reported", index=True)
    department_id: Mapped[str] = mapped_column(ForeignKey("departments.id"), nullable=False, index=True)
    assigned_officer_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    created_by_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)

    first_reported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    triaged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    assigned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    warranty_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    reopen_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    parent_issue_id: Mapped[str | None] = mapped_column(ForeignKey("issues.id"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    department: Mapped[Department] = relationship("Department")
    assigned_officer: Mapped[User | None] = relationship("User", foreign_keys=[assigned_officer_id])
    created_by: Mapped[User | None] = relationship("User", foreign_keys=[created_by_user_id])
    reports: Mapped[list[Report]] = relationship("Report", back_populates="issue", order_by="Report.received_at")
    claims: Mapped[list[RepairClaim]] = relationship("RepairClaim", back_populates="issue", order_by="RepairClaim.claimed_at")
    events: Mapped[list[Event]] = relationship("Event", back_populates="issue", order_by="Event.created_at")


class PhotoAsset(Base):
    __tablename__ = "photo_assets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    original_key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    display_key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    phash_hex: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    color_histogram: Mapped[list[float]] = mapped_column(JSON, nullable=False, default=list)
    exif_present: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    exif_captured_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    exif_latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    exif_longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    privacy_processed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    uploaded_by_user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    issue_id: Mapped[str | None] = mapped_column(ForeignKey("issues.id"), nullable=True, index=True)
    purpose: Mapped[str] = mapped_column(String(32), nullable=False, default="report")  # report | claim | confirm | dispute
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class CaptureToken(Base):
    __tablename__ = "capture_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    issue_id: Mapped[str | None] = mapped_column(ForeignKey("issues.id"), nullable=True, index=True)
    purpose: Mapped[str] = mapped_column(String(32), nullable=False)  # report | claim | confirm | dispute
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    issue_id: Mapped[str] = mapped_column(ForeignKey("issues.id"), nullable=False, index=True)
    citizen_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    photo_asset_id: Mapped[str | None] = mapped_column(ForeignKey("photo_assets.id"), nullable=True)
    photo_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    # Device timestamp is stored as a claim to check, NEVER trusted as fact.
    captured_at_device: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    capture_token_id: Mapped[str | None] = mapped_column(ForeignKey("capture_tokens.id"), nullable=True)
    is_recurrence_report: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    submitted_offline: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    issue: Mapped[Issue] = relationship("Issue", back_populates="reports")
    citizen: Mapped[User] = relationship("User")
    photo_asset: Mapped[PhotoAsset | None] = relationship("PhotoAsset")


class RepairClaim(Base):
    __tablename__ = "repair_claims"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    issue_id: Mapped[str] = mapped_column(ForeignKey("issues.id"), nullable=False, index=True)
    officer_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    photo_asset_id: Mapped[str | None] = mapped_column(ForeignKey("photo_assets.id"), nullable=True)
    photo_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    claimed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    captured_at_device: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    capture_token_id: Mapped[str | None] = mapped_column(ForeignKey("capture_tokens.id"), nullable=True)
    capture_token_status: Mapped[str] = mapped_column(String(32), nullable=False, default="valid")  # valid|missing|expired|reused|mismatch
    est_cost: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    cost_source: Mapped[str] = mapped_column(String(32), nullable=False, default="configured")  # configured | authority_reported

    issue: Mapped[Issue] = relationship("Issue", back_populates="claims")
    officer: Mapped[User] = relationship("User")
    photo_asset: Mapped[PhotoAsset | None] = relationship("PhotoAsset")
    verifications: Mapped[list[Verification]] = relationship("Verification", back_populates="claim", order_by="Verification.decided_at")
    confirmations: Mapped[list[Confirmation]] = relationship("Confirmation", back_populates="claim", order_by="Confirmation.created_at")


class Verification(Base):
    __tablename__ = "verifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    claim_id: Mapped[str] = mapped_column(ForeignKey("repair_claims.id"), nullable=False, index=True)
    signals: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    thresholds: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    code_version: Mapped[str] = mapped_column(String(32), nullable=False, default="trust-v1.0.0")
    verdict: Mapped[str] = mapped_column(String(24), nullable=False, index=True)  # verified | needs_review | suspicious
    verified_subtype: Mapped[str | None] = mapped_column(String(32), nullable=True)  # confirmed | unconfirmed | admin_accepted
    reasons: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    decided_by: Mapped[str] = mapped_column(String(64), nullable=False, default="trust-engine")  # trust-engine | user id
    decision_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    claim: Mapped[RepairClaim] = relationship("RepairClaim", back_populates="verifications")


class Confirmation(Base):
    __tablename__ = "confirmations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    claim_id: Mapped[str] = mapped_column(ForeignKey("repair_claims.id"), nullable=False, index=True)
    citizen_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)  # confirm | dispute | community_confirm
    photo_asset_id: Mapped[str | None] = mapped_column(ForeignKey("photo_assets.id"), nullable=True)
    photo_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    claim: Mapped[RepairClaim] = relationship("RepairClaim", back_populates="confirmations")
    citizen: Mapped[User] = relationship("User")


class Appeal(Base):
    """Officer appeal path for disputing a Suspicious verdict (from Gaps checklist)."""
    __tablename__ = "appeals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    claim_id: Mapped[str] = mapped_column(ForeignKey("repair_claims.id"), nullable=False, index=True)
    issue_id: Mapped[str] = mapped_column(ForeignKey("issues.id"), nullable=False, index=True)
    officer_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="open")  # open | resolved
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Event(Base):
    """Append-only evidence timeline log (D13). UPDATE and DELETE are blocked by DB triggers."""
    __tablename__ = "events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    issue_id: Mapped[str] = mapped_column(ForeignKey("issues.id"), nullable=False, index=True)
    type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    actor_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False, default="system")
    actor_name: Mapped[str] = mapped_column(String(120), nullable=False, default="System")
    from_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    to_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    issue: Mapped[Issue] = relationship("Issue", back_populates="events")


class Escalation(Base):
    __tablename__ = "escalations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    issue_id: Mapped[str] = mapped_column(ForeignKey("issues.id"), nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)  # unassigned | overdue
    level: Mapped[str] = mapped_column(String(32), nullable=False)  # reminder | supervisor_alert
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    fired_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
