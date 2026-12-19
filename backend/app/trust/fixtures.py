"""The 8 required Trust Engine test fixtures (PDF page 13).

Shared by pytest unit tests and the custom proofflow-dev MCP server.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from app.trust.engine import evaluate_claim
from app.trust.types import ClaimSignalsInput, TrustThresholds

BASE_TIME = datetime(2026, 12, 19, 10, 0, 0, tzinfo=UTC)
ISSUE_LAT = 12.971600
ISSUE_LON = 77.641200


def _base_kwargs() -> dict[str, Any]:
    return {
        "capture_token_status": "valid",
        "issue_lat": ISSUE_LAT,
        "issue_lon": ISSUE_LON,
        "claim_lat": ISSUE_LAT + 0.00005,  # ~5.5 m away
        "claim_lon": ISSUE_LON + 0.00005,
        "assigned_at": BASE_TIME - timedelta(hours=4),
        "server_received_at": BASE_TIME,
        "device_captured_at": BASE_TIME - timedelta(seconds=20),
        "claim_phash_hex": "a1b2c3d4e5f60718",
        "existing_phashes": (("RPT-001", "0011223344556677"),),
        "citizen_response": "confirmed",
    }


TRUST_FIXTURES: dict[str, dict[str, Any]] = {
    "genuine_claim_passes": {
        "description": "1. A genuine claim passes all checks and is citizen-confirmed.",
        "expected_verdict": "verified",
        "expected_subtype": "confirmed",
        "input": ClaimSignalsInput(**_base_kwargs()),
    },
    "photo_200m_away": {
        "description": "2. A photo taken ~200 m away exceeds 3x geofence and is Suspicious.",
        "expected_verdict": "suspicious",
        "expected_subtype": None,
        "input": ClaimSignalsInput(**{**_base_kwargs(), "claim_lat": ISSUE_LAT + 0.0018, "claim_lon": ISSUE_LON}),
    },
    "duplicate_photo_reused": {
        "description": "3. The same photo reused on two issues is Suspicious.",
        "expected_verdict": "suspicious",
        "expected_subtype": None,
        "input": ClaimSignalsInput(
            **{
                **_base_kwargs(),
                "claim_phash_hex": "0011223344556677",
                "existing_phashes": (("PF-1001-before", "0011223344556677"),),
            }
        ),
    },
    "expired_capture_token": {
        "description": "4a. An expired capture token is Suspicious.",
        "expected_verdict": "suspicious",
        "expected_subtype": None,
        "input": ClaimSignalsInput(**{**_base_kwargs(), "capture_token_status": "expired"}),
    },
    "reused_capture_token": {
        "description": "4b. A reused capture token is Suspicious.",
        "expected_verdict": "suspicious",
        "expected_subtype": None,
        "input": ClaimSignalsInput(**{**_base_kwargs(), "capture_token_status": "reused"}),
    },
    "device_clock_30m_off": {
        "description": "5. A device clock 30 minutes off is Needs review.",
        "expected_verdict": "needs_review",
        "expected_subtype": None,
        "input": ClaimSignalsInput(
            **{**_base_kwargs(), "device_captured_at": BASE_TIME - timedelta(minutes=30)}
        ),
    },
    "citizen_dispute": {
        "description": "6. A citizen dispute moves a claim to Needs review.",
        "expected_verdict": "needs_review",
        "expected_subtype": None,
        "input": ClaimSignalsInput(**{**_base_kwargs(), "citizen_response": "disputed"}),
    },
    "missing_gps_fix": {
        "description": "7. A missing GPS fix is Needs review, not a crash.",
        "expected_verdict": "needs_review",
        "expected_subtype": None,
        "input": ClaimSignalsInput(**{**_base_kwargs(), "claim_lat": None, "claim_lon": None}),
    },
    "no_response_7_days": {
        "description": "8. A claim with no response for 7 days becomes verified (unconfirmed).",
        "expected_verdict": "verified",
        "expected_subtype": "unconfirmed",
        "input": ClaimSignalsInput(
            **{**_base_kwargs(), "citizen_response": "window_expired_no_response"}
        ),
    },
}


def run_named_fixture(name: str, thresholds: TrustThresholds | None = None) -> dict[str, Any]:
    if name not in TRUST_FIXTURES:
        raise KeyError(f"Unknown fixture {name!r}. Available: {sorted(TRUST_FIXTURES.keys())}")
    fx = TRUST_FIXTURES[name]
    result = evaluate_claim(fx["input"], thresholds=thresholds)
    return {
        "fixture": name,
        "description": fx["description"],
        "expected_verdict": fx["expected_verdict"],
        "expected_subtype": fx["expected_subtype"],
        "actual": result.to_dict(),
        "passed": (
            result.verdict == fx["expected_verdict"]
            and result.verified_subtype == fx["expected_subtype"]
        ),
    }
