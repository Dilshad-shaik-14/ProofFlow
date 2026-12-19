"""Core pure evaluation function for ProofFlow Trust Engine v1."""
from __future__ import annotations

from app.trust.signals import (
    HistogramImageSimilarity,
    ImageSimilarity,
    check_capture_provenance,
    check_citizen_response,
    check_device_clock,
    check_duplicate_photo,
    check_location,
    check_metadata_consistency,
    check_same_spot,
    check_server_time,
)
from app.trust.types import ClaimSignalsInput, TrustThresholds, TrustVerdict

CODE_VERSION = "trust-v1.0.0"


def evaluate_claim(
    inp: ClaimSignalsInput,
    thresholds: TrustThresholds | None = None,
    matcher: ImageSimilarity | None = None,
) -> TrustVerdict:
    """Evaluate a repair claim purely from its input signals and policy thresholds.

    Verdict rules (D9):
      - suspicious: invalid capture token, duplicate photo, or location > 3x geofence limit.
      - needs_review: any other failed signal (including missing GPS or clock skew) or citizen dispute.
      - verified: all required signals pass. If confirmation window elapsed with no dispute,
        verified_subtype is 'unconfirmed'; if citizen confirmed, 'confirmed'.

    IMPORTANT: Never auto-rejects a repair claim; always returns explicit reasons.
    """
    th = thresholds or TrustThresholds()
    similarity_matcher = matcher or HistogramImageSimilarity()

    signals = {
        "capture_provenance": check_capture_provenance(inp),
        "location": check_location(inp, th),
        "server_time": check_server_time(inp, th),
        "device_clock": check_device_clock(inp, th),
        "duplicate_photo": check_duplicate_photo(inp, th),
        "metadata_consistency": check_metadata_consistency(inp, th),
        "citizen_response": check_citizen_response(inp, th),
        "same_spot": check_same_spot(inp, th, similarity_matcher),
    }

    suspicious_reasons = [s.summary for s in signals.values() if s.status == "suspicious"]
    fail_reasons = [s.summary for s in signals.values() if s.status == "fail"]

    if suspicious_reasons:
        return TrustVerdict(
            verdict="suspicious",
            verified_subtype=None,
            reasons=tuple(suspicious_reasons + fail_reasons),
            signals=signals,
            thresholds=th,
            code_version=CODE_VERSION,
        )

    if fail_reasons:
        return TrustVerdict(
            verdict="needs_review",
            verified_subtype=None,
            reasons=tuple(fail_reasons),
            signals=signals,
            thresholds=th,
            code_version=CODE_VERSION,
        )

    if inp.citizen_response == "confirmed":
        subtype = "confirmed"
        reasons = ("All technical signals are consistent with the claim and the citizen confirmed.",)
    elif inp.citizen_response == "window_expired_no_response":
        subtype = "unconfirmed"
        reasons = (
            "All technical signals are consistent with the claim; confirmation window expired with no dispute (verified, unconfirmed).",
        )
    else:
        subtype = "pending_confirmation"
        reasons = ("All technical signals are consistent with the claim; awaiting citizen confirmation.",)

    return TrustVerdict(
        verdict="verified",
        verified_subtype=subtype,
        reasons=reasons,
        signals=signals,
        thresholds=th,
        code_version=CODE_VERSION,
    )
