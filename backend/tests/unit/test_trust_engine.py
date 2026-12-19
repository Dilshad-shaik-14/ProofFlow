"""Unit tests for the pure ProofFlow Trust Engine (all 8 required fixtures from PDF page 13)."""
from __future__ import annotations

import pytest

from app.trust import (
    TRUST_FIXTURES,
    HistogramImageSimilarity,
    StubImageSimilarity,
    evaluate_claim,
    hamming_distance_hex,
    haversine_distance_m,
    run_named_fixture,
)


@pytest.mark.parametrize("fixture_name", sorted(TRUST_FIXTURES.keys()))
def test_all_required_trust_fixtures(fixture_name: str) -> None:
    outcome = run_named_fixture(fixture_name)
    assert outcome["passed"] is True, (
        f"Fixture {fixture_name} failed: expected "
        f"{outcome['expected_verdict']}/{outcome['expected_subtype']}, got "
        f"{outcome['actual']['verdict']}/{outcome['actual']['verified_subtype']} "
        f"reasons={outcome['actual']['reasons']}"
    )
    assert outcome["actual"]["code_version"] == "trust-v1.0.0"
    assert outcome["actual"]["thresholds"]["geofence_m"] == 30.0
    assert len(outcome["actual"]["reasons"]) >= 1


def test_haversine_distance_accuracy() -> None:
    # Same point
    assert haversine_distance_m(12.9716, 77.6412, 12.9716, 77.6412) == 0.0
    # ~200m north
    dist = haversine_distance_m(12.9716, 77.6412, 12.9734, 77.6412)
    assert 195.0 <= dist <= 205.0


def test_hamming_distance_hex() -> None:
    assert hamming_distance_hex("0000000000000000", "0000000000000000") == 0
    assert hamming_distance_hex("0000000000000000", "00000000000000ff") == 8
    assert hamming_distance_hex("invalid", "0000") == 64


def test_same_spot_similarity_interface() -> None:
    inp = TRUST_FIXTURES["genuine_claim_passes"]["input"]
    stub_verdict = evaluate_claim(inp, matcher=StubImageSimilarity())
    assert stub_verdict.signals["same_spot"].measured is None

    hist = HistogramImageSimilarity()
    assert hist.score((0.5, 0.5, 0.0), (0.5, 0.5, 0.0)) == 1.0
    assert hist.score((1.0, 0.0, 0.0), (0.0, 1.0, 0.0)) == 0.0
    assert hist.score(None, (1.0, 0.0)) is None


def test_verdict_never_auto_rejects() -> None:
    for fx_name in TRUST_FIXTURES:
        res = evaluate_claim(TRUST_FIXTURES[fx_name]["input"])
        assert res.verdict in ("verified", "needs_review", "suspicious")
