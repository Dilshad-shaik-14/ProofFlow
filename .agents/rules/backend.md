---
trigger: glob
glob: "backend/**"
---
# Backend Rules
- Follow the modular monolith layout under `backend/app/<module>/`. Do not add microservices.
- All state changes go through `app/issues/state_machine.py` and write an `events` row in the same transaction.
- Use `pydantic-settings` for startup config validation; put tunable thresholds in the `policies` table.
- Use the injected `Clock` (`app/core/clock.py`) rather than direct `datetime.now()` calls.
- Every staff endpoint must enforce RBAC and department scoping.
- Keep FastAPI schemas clean; regenerate `web/openapi.json` and `web/src/api` after API changes.
