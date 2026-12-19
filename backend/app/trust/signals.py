"""Pure signal evaluation functions for the ProofFlow Trust Engine."""
from __future__ import annotations

import math
from datetime import UTC, datetime
from typing import Protocol

from app.trust.geo import haversine_distance_m
from app.trust.types import ClaimSignalsInput, SignalResult, TrustThresholds


class ImageSimilarity(Protocol):
    """Interface for Phase 3 before/after same-spot matching."""

    def score(
        self,
        before_descriptor: tuple[float, ...] | None,
        after_descriptor: tuple[float, ...] | None,
    ) -> float | None: ...


class StubImageSimilarity:
    """Default stub returning None when no matcher is configured."""

    def score(
        self,
        before_descriptor: tuple[float, ...] | None,
        after_descriptor: tuple[float, ...] | None,
    ) -> float | None:
        return None


class HistogramImageSimilarity:
    """Deterministic cosine similarity on RGB histograms (pluggable baseline for Phase 3)."""

    def score(
        self,
        before_descriptor: tuple[float, ...] | None,
        after_descriptor: tuple[float, ...] | None,
    ) -> float | None:
        if not before_descriptor or not after_descriptor:
            return None
        if len(before_descriptor) != len(after_descriptor):
            return None
        dot = sum(a * b for a, b in zip(before_descriptor, after_descriptor, strict=True))
        norm_a = math.sqrt(sum(a * a for a in before_descriptor))
        norm_b = math.sqrt(sum(b * b for b in after_descriptor))
        if norm_a == 0.0 or norm_b == 0.0:
            return None
        return round(max(0.0, min(1.0, dot / (norm_a * norm_b))), 4)


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def hamming_distance_hex(hex_a: str, hex_b: str) -> int:
    """Compute bit-level Hamming distance between two 64-bit hex perceptual hashes."""
    if not hex_a or not hex_b:
        return 64
    try:
        return (int(hex_a, 16) ^ int(hex_b, 16)).bit_count()
    except ValueError:
        return 64


def check_capture_provenance(inp: ClaimSignalsInput) -> SignalResult:
    status = inp.capture_token_status
    if status == "valid":
        return SignalResult(
            name="capture_provenance",
            status="pass",
            summary="Capture token is valid, unexpired, and single-use.",
            measured=status,
            threshold="valid",
        )
    reasons = {
        "missing": "Photo arrived without a server-issued capture token.",
        "expired": "Capture token expired before the photo was submitted.",
        "reused": "Capture token was already used on an earlier submission.",
        "mismatch": "Capture token does not match this user, issue, or capture purpose.",
    }
    return SignalResult(
        name="capture_provenance",
        status="suspicious",
        summary=reasons.get(status, f"Invalid capture token status: {status}."),
        measured=status,
        threshold="valid",
    )


def check_location(inp: ClaimSignalsInput, thresholds: TrustThresholds) -> SignalResult:
    if inp.claim_lat is None or inp.claim_lon is None:
        return SignalResult(
            name="location",
            status="fail",
            summary="Claim photo is missing a GPS fix; routed for human review.",
            measured=None,
            threshold=f"<= {thresholds.geofence_m:.0f} m",
        )
    dist_m = haversine_distance_m(inp.issue_lat, inp.issue_lon, inp.claim_lat, inp.claim_lon)
    suspicious_limit = thresholds.geofence_m * thresholds.suspicious_distance_multiplier
    if dist_m > suspicious_limit:
        return SignalResult(
            name="location",
            status="suspicious",
            summary=(
                f"Photo location is {dist_m:.1f} m from the issue, beyond 3x the "
                f"{thresholds.geofence_m:.0f} m geofence ({suspicious_limit:.0f} m)."
            ),
            measured=dist_m,
            threshold=f"<= {thresholds.geofence_m:.0f} m (suspicious > {suspicious_limit:.0f} m)",
        )
    if dist_m > thresholds.geofence_m:
        return SignalResult(
            name="location",
            status="fail",
            summary=f"Photo location is {dist_m:.1f} m from the issue (limit {thresholds.geofence_m:.0f} m).",
            measured=dist_m,
            threshold=f"<= {thresholds.geofence_m:.0f} m",
        )
    return SignalResult(
        name="location",
        status="pass",
        summary=f"Photo GPS is {dist_m:.1f} m from the issue, consistent with the site.",
        measured=dist_m,
        threshold=f"<= {thresholds.geofence_m:.0f} m",
    )


def check_server_time(inp: ClaimSignalsInput, thresholds: TrustThresholds) -> SignalResult:
    received = _to_utc(inp.server_received_at)
    if inp.assigned_at is None:
        return SignalResult(
            name="server_time",
            status="fail",
            summary="Issue has no recorded assignment timestamp; needs review.",
            measured=received.isoformat(),
            threshold="after assignment",
        )
    assigned = _to_utc(inp.assigned_at)
    elapsed_hours = (received - assigned).total_seconds() / 3600.0
    if elapsed_hours < 0:
        return SignalResult(
            name="server_time",
            status="fail",
            summary="Claim server time predates the assignment timestamp.",
            measured=round(elapsed_hours, 2),
            threshold=f"0 to {thresholds.max_claim_window_hours:.0f} h",
        )
    if elapsed_hours > thresholds.max_claim_window_hours:
        return SignalResult(
            name="server_time",
            status="fail",
            summary=f"Claim arrived {elapsed_hours:.1f} h after assignment, outside the allowed window.",
            measured=round(elapsed_hours, 2),
            threshold=f"<= {thresholds.max_claim_window_hours:.0f} h",
        )
    return SignalResult(
        name="server_time",
        status="pass",
        summary=f"Server receive time is {elapsed_hours:.1f} h after assignment, within window.",
        measured=round(elapsed_hours, 2),
        threshold=f"<= {thresholds.max_claim_window_hours:.0f} h",
    )


def check_device_clock(inp: ClaimSignalsInput, thresholds: TrustThresholds) -> SignalResult:
    if inp.device_captured_at is None:
        return SignalResult(
            name="device_clock",
            status="fail",
            summary="Device capture timestamp was not provided; needs review.",
            measured=None,
            threshold=f"<= {thresholds.max_device_clock_skew_minutes:.0f} min",
        )
    gap_minutes = abs(
        (_to_utc(inp.server_received_at) - _to_utc(inp.device_captured_at)).total_seconds()
    ) / 60.0
    gap_minutes = round(gap_minutes, 2)
    if gap_minutes > thresholds.max_device_clock_skew_minutes:
        return SignalResult(
            name="device_clock",
            status="fail",
            summary=(
                f"Device clock differs from server receive time by {gap_minutes:.1f} min "
                f"(limit {thresholds.max_device_clock_skew_minutes:.0f} min)."
            ),
            measured=gap_minutes,
            threshold=f"<= {thresholds.max_device_clock_skew_minutes:.0f} min",
        )
    return SignalResult(
        name="device_clock",
        status="pass",
        summary=f"Device clock skew is {gap_minutes:.1f} min, consistent with server time.",
        measured=gap_minutes,
        threshold=f"<= {thresholds.max_device_clock_skew_minutes:.0f} min",
    )


def check_duplicate_photo(inp: ClaimSignalsInput, thresholds: TrustThresholds) -> SignalResult:
    if not inp.claim_phash_hex:
        return SignalResult(
            name="duplicate_photo",
            status="fail",
            summary="Perceptual hash could not be computed for the claim photo.",
            measured=None,
            threshold=f"> {thresholds.duplicate_phash_max_hamming} bits",
        )
    best_dist: int | None = None
    matched_label: str | None = None
    for label, other_hex in inp.existing_phashes:
        dist = hamming_distance_hex(inp.claim_phash_hex, other_hex)
        if best_dist is None or dist < best_dist:
            best_dist = dist
            matched_label = label
    if best_dist is not None and best_dist <= thresholds.duplicate_phash_max_hamming:
        return SignalResult(
            name="duplicate_photo",
            status="suspicious",
            summary=(
                f"Photo matches earlier image ({matched_label}) with Hamming distance {best_dist} "
                f"(<= {thresholds.duplicate_phash_max_hamming} bits)."
            ),
            measured={"hamming_distance": best_dist, "matched_ref": matched_label},
            threshold=f"> {thresholds.duplicate_phash_max_hamming} bits",
        )
    return SignalResult(
        name="duplicate_photo",
        status="pass",
        summary=(
            "No near-identical photo found in earlier reports or claims."
            if best_dist is None
            else f"Closest earlier photo is {best_dist} bits away (distinct image)."
        ),
        measured={"hamming_distance": best_dist, "matched_ref": matched_label},
        threshold=f"> {thresholds.duplicate_phash_max_hamming} bits",
    )


def check_metadata_consistency(inp: ClaimSignalsInput, thresholds: TrustThresholds) -> SignalResult:
    if not inp.exif_present:
        return SignalResult(
            name="metadata_consistency",
            status="info",
            summary="No EXIF metadata present (expected for browser canvas captures); informational only.",
            measured=None,
            threshold="informational",
        )
    notes: list[str] = []
    contradicted = False
    if inp.exif_lat is not None and inp.exif_lon is not None and inp.claim_lat is not None and inp.claim_lon is not None:
        exif_dist = haversine_distance_m(inp.exif_lat, inp.exif_lon, inp.claim_lat, inp.claim_lon)
        if exif_dist > thresholds.geofence_m * 3:
            contradicted = True
            notes.append(f"EXIF GPS differs from claim GPS by {exif_dist:.0f} m")
    if inp.exif_captured_at is not None:
        exif_gap = abs(
            (_to_utc(inp.server_received_at) - _to_utc(inp.exif_captured_at)).total_seconds()
        ) / 60.0
        if exif_gap > thresholds.max_device_clock_skew_minutes * 4:
            contradicted = True
            notes.append(f"EXIF time differs from server time by {exif_gap:.0f} min")
    return SignalResult(
        name="metadata_consistency",
        status="warn" if contradicted else "info",
        summary="; ".join(notes) if notes else "EXIF metadata is consistent with the claim.",
        measured={"exif_present": True, "contradicted": contradicted},
        threshold="informational",
    )


def check_citizen_response(inp: ClaimSignalsInput, thresholds: TrustThresholds) -> SignalResult:
    resp = inp.citizen_response
    if resp == "disputed":
        return SignalResult(
            name="citizen_response",
            status="fail",
            summary="Original reporter disputed this repair claim; routed to admin review queue.",
            measured=resp,
            threshold=f"confirm or no dispute in {thresholds.confirmation_window_days} days",
        )
    if resp == "confirmed":
        return SignalResult(
            name="citizen_response",
            status="pass",
            summary="Original reporter confirmed the repair.",
            measured=resp,
            threshold=f"confirm within {thresholds.confirmation_window_days} days",
        )
    if resp == "window_expired_no_response":
        return SignalResult(
            name="citizen_response",
            status="pass",
            summary=(
                f"No dispute received during the {thresholds.confirmation_window_days}-day "
                "confirmation window (verified, unconfirmed)."
            ),
            measured=resp,
            threshold=f"{thresholds.confirmation_window_days} days",
        )
    return SignalResult(
        name="citizen_response",
        status="pending",
        summary=f"Awaiting citizen confirmation (window: {thresholds.confirmation_window_days} days).",
        measured=resp,
        threshold=f"{thresholds.confirmation_window_days} days",
    )


def check_same_spot(
    inp: ClaimSignalsInput,
    thresholds: TrustThresholds,
    matcher: ImageSimilarity,
) -> SignalResult:
    if not inp.same_spot_enabled:
        return SignalResult(
            name="same_spot",
            status="info",
            summary="Same-spot visual comparison is disabled by policy.",
            measured=None,
            threshold=f">= {thresholds.same_spot_min_similarity:.2f}",
        )
    sim = matcher.score(inp.before_histogram, inp.after_histogram)
    if sim is None:
        return SignalResult(
            name="same_spot",
            status="info",
            summary="Before/after descriptors unavailable; informational only.",
            measured=None,
            threshold=f">= {thresholds.same_spot_min_similarity:.2f}",
        )
    if sim < thresholds.same_spot_min_similarity:
        return SignalResult(
            name="same_spot",
            status="warn",
            summary=(
                f"Before/after color composition similarity is {sim:.2f}, below advisory "
                f"baseline {thresholds.same_spot_min_similarity:.2f}."
            ),
            measured=sim,
            threshold=f">= {thresholds.same_spot_min_similarity:.2f}",
        )
    return SignalResult(
        name="same_spot",
        status="info",
        summary=f"Before/after visual similarity score is {sim:.2f}, consistent with same location context.",
        measured=sim,
        threshold=f">= {thresholds.same_spot_min_similarity:.2f}",
    )
