"""Default category/department policies (D20, NFR: policy is configuration)."""
from __future__ import annotations

from typing import Any

CATEGORIES = ("pothole", "drain_blockage", "streetlight")

DEFAULT_CATEGORY_POLICIES: dict[str, dict[str, Any]] = {
    "pothole": {
        "warranty_days": 90,
        "recurrence_radius_m": 25.0,
        "assign_deadline_h": 24,
        "resolve_deadline_h": 72,
        "confirmation_window_days": 7,
        "retention_days": 365,
        "configured_est_cost_inr": 4500.0,
        "thresholds": {
            "geofence_m": 30.0,
            "suspicious_distance_multiplier": 3.0,
            "max_device_clock_skew_minutes": 5.0,
            "duplicate_phash_max_hamming": 8,
            "max_claim_window_hours": 720.0,
            "confirmation_window_days": 7,
            "same_spot_min_similarity": 0.45,
        },
    },
    "drain_blockage": {
        "warranty_days": 45,
        "recurrence_radius_m": 25.0,
        "assign_deadline_h": 12,
        "resolve_deadline_h": 48,
        "confirmation_window_days": 7,
        "retention_days": 365,
        "configured_est_cost_inr": 3200.0,
        "thresholds": {
            "geofence_m": 30.0,
            "suspicious_distance_multiplier": 3.0,
            "max_device_clock_skew_minutes": 5.0,
            "duplicate_phash_max_hamming": 8,
            "max_claim_window_hours": 480.0,
            "confirmation_window_days": 7,
            "same_spot_min_similarity": 0.40,
        },
    },
    "streetlight": {
        "warranty_days": 120,
        "recurrence_radius_m": 25.0,
        "assign_deadline_h": 24,
        "resolve_deadline_h": 48,
        "confirmation_window_days": 7,
        "retention_days": 365,
        "configured_est_cost_inr": 2800.0,
        "thresholds": {
            "geofence_m": 30.0,
            "suspicious_distance_multiplier": 3.0,
            "max_device_clock_skew_minutes": 5.0,
            "duplicate_phash_max_hamming": 8,
            "max_claim_window_hours": 480.0,
            "confirmation_window_days": 7,
            "same_spot_min_similarity": 0.40,
        },
    },
}

CATEGORY_LABELS: dict[str, str] = {
    "pothole": "Pothole",
    "drain_blockage": "Drain blockage",
    "streetlight": "Streetlight",
}
