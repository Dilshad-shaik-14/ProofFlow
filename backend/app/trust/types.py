"""Pure immutable types for the ProofFlow Trust Engine."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any, Literal

SignalStatus = Literal["pass", "warn", "fail", "suspicious", "info", "pending"]
VerdictValue = Literal["verified", "needs_review", "suspicious"]
CaptureTokenStatus = Literal["valid", "missing", "expired", "reused", "mismatch"]
CitizenResponseStatus = Literal["confirmed", "disputed", "pending", "window_expired_no_response"]


@dataclass(frozen=True)
class TrustThresholds:
    geofence_m: float = 30.0
    suspicious_distance_multiplier: float = 3.0
    max_device_clock_skew_minutes: float = 5.0
    duplicate_phash_max_hamming: int = 8
    max_claim_window_hours: float = 24.0 * 30.0
    confirmation_window_days: int = 7
    same_spot_min_similarity: float = 0.45

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> TrustThresholds:
        if not data:
            return cls()
        return cls(
            geofence_m=float(data.get("geofence_m", 30.0)),
            suspicious_distance_multiplier=float(data.get("suspicious_distance_multiplier", 3.0)),
            max_device_clock_skew_minutes=float(data.get("max_device_clock_skew_minutes", 5.0)),
            duplicate_phash_max_hamming=int(data.get("duplicate_phash_max_hamming", 8)),
            max_claim_window_hours=float(data.get("max_claim_window_hours", 24.0 * 30.0)),
            confirmation_window_days=int(data.get("confirmation_window_days", 7)),
            same_spot_min_similarity=float(data.get("same_spot_min_similarity", 0.45)),
        )


@dataclass(frozen=True)
class ClaimSignalsInput:
    capture_token_status: CaptureTokenStatus
    issue_lat: float
    issue_lon: float
    claim_lat: float | None
    claim_lon: float | None
    assigned_at: datetime | None
    server_received_at: datetime
    device_captured_at: datetime | None
    claim_phash_hex: str | None
    existing_phashes: tuple[tuple[str, str], ...] = ()  # (source_label, phash_hex)
    exif_present: bool = False
    exif_captured_at: datetime | None = None
    exif_lat: float | None = None
    exif_lon: float | None = None
    citizen_response: CitizenResponseStatus = "pending"
    before_histogram: tuple[float, ...] | None = None
    after_histogram: tuple[float, ...] | None = None
    same_spot_enabled: bool = True


@dataclass(frozen=True)
class SignalResult:
    name: str
    status: SignalStatus
    summary: str
    measured: Any = None
    threshold: Any = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "status": self.status,
            "summary": self.summary,
            "measured": self.measured,
            "threshold": self.threshold,
        }


@dataclass(frozen=True)
class TrustVerdict:
    verdict: VerdictValue
    verified_subtype: str | None  # confirmed | unconfirmed | None
    reasons: tuple[str, ...]
    signals: dict[str, SignalResult] = field(default_factory=dict)
    thresholds: TrustThresholds = field(default_factory=TrustThresholds)
    code_version: str = "trust-v1.0.0"

    def to_dict(self) -> dict[str, Any]:
        return {
            "verdict": self.verdict,
            "verified_subtype": self.verified_subtype,
            "reasons": list(self.reasons),
            "signals": {k: v.to_dict() for k, v in self.signals.items()},
            "thresholds": self.thresholds.to_dict(),
            "code_version": self.code_version,
        }
