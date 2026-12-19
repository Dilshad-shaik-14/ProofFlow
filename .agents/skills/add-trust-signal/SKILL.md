---
name: add-trust-signal
description: Add a new pure trust check signal with policy threshold, fixtures, and documentation.
---
# Add a Trust Engine Signal
1. Add the threshold field with safe default to `TrustThresholds` in `backend/app/trust/types.py` and `policies.thresholds` defaults in `backend/app/policy/defaults.py`.
2. Implement the pure signal function in `backend/app/trust/signals.py` (no DB, no network, never crash on missing optional data).
3. Wire it into `evaluate_claim()` in `backend/app/trust/engine.py` with clear human-readable reason text using "consistent with" wording.
4. Add unit test fixtures in `backend/tests/unit/test_trust_engine.py` covering pass, fail, and missing-input cases.
5. Update `docs/architecture.md` and run `make check`.
