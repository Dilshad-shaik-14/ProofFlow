"""ProofFlow pure Trust Engine package.

No database, filesystem, or network calls are permitted inside this package.
"""
from app.trust.engine import CODE_VERSION, evaluate_claim
from app.trust.fixtures import TRUST_FIXTURES, run_named_fixture
from app.trust.geo import haversine_distance_m
from app.trust.signals import (
    HistogramImageSimilarity,
    ImageSimilarity,
    StubImageSimilarity,
    hamming_distance_hex,
)
from app.trust.types import (
    ClaimSignalsInput,
    SignalResult,
    TrustThresholds,
    TrustVerdict,
)

__all__ = [
    "CODE_VERSION",
    "TRUST_FIXTURES",
    "ClaimSignalsInput",
    "HistogramImageSimilarity",
    "ImageSimilarity",
    "SignalResult",
    "StubImageSimilarity",
    "TrustThresholds",
    "TrustVerdict",
    "evaluate_claim",
    "hamming_distance_hex",
    "haversine_distance_m",
    "run_named_fixture",
]
