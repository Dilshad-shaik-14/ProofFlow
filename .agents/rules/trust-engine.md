---
trigger: glob
glob: "backend/app/trust/**"
---
# Trust Engine Rules
- Pure functions ONLY: signals in, verdict and reasons out. No database, filesystem, or network calls inside `backend/app/trust/`.
- Never auto-reject a repair claim. Return `verified`, `needs_review`, or `suspicious` with explicit reasons and stored input signals.
- Every new signal must ship with policy threshold defaults, deterministic unit test fixtures, and a row in `docs/architecture.md`.
- Always preserve `code_version` and `thresholds` in the returned verdict payload.
