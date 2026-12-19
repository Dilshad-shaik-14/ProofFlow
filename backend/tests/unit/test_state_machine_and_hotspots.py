"""Unit tests for the 10-state machine and normalized hex-grid hotspot builder."""
from __future__ import annotations

from types import SimpleNamespace

from app.issues.hotspots import build_hotspot_geojson
from app.issues.state_machine import LEGAL_TRANSITIONS, STATES, can_transition


def test_all_ten_states_present() -> None:
    assert len(STATES) == 10
    assert set(LEGAL_TRANSITIONS.keys()) == set(STATES)


def test_legal_and_illegal_transitions() -> None:
    assert can_transition("reported", "triaged") is True
    assert can_transition("triaged", "assigned") is True
    assert can_transition("monitoring", "reported") is True  # recurrence reopen
    assert can_transition("needs_review", "verified") is True  # admin accept
    assert can_transition("needs_review", "in_progress") is True  # admin reject/reinspect

    # Illegal jumps must be blocked
    assert can_transition("reported", "closed") is False
    assert can_transition("reported", "verified") is False
    assert can_transition("assigned", "closed") is False


def test_normalized_hex_grid_hotspots() -> None:
    issues = [
        SimpleNamespace(
            latitude=12.9716,
            longitude=77.6412,
            status="reported",
            reopen_count=2,
            category="pothole",
            reference_code="PF-1",
        ),
        SimpleNamespace(
            latitude=12.97162,
            longitude=77.64122,
            status="monitoring",
            reopen_count=1,
            category="pothole",
            reference_code="PF-2",
        ),
        SimpleNamespace(
            latitude=12.9750,
            longitude=77.6450,
            status="monitoring",
            reopen_count=0,
            category="streetlight",
            reference_code="PF-3",
        ),
    ]
    recurring = build_hotspot_geojson(issues, mode="recurring", hex_radius_m=200.0)
    assert recurring["type"] == "FeatureCollection"
    assert recurring["total_issues"] == 2
    assert len(recurring["features"]) == 1
    props = recurring["features"][0]["properties"]
    assert props["count"] == 2
    assert props["area_km2"] > 0
    assert props["density_per_km2"] > 0
    assert props["reopen_total"] == 3

    resolved = build_hotspot_geojson(issues, mode="verified_resolved", hex_radius_m=200.0)
    assert resolved["total_issues"] == 2
