# ProofFlow

Civic repair verification platform. Read `docs/concept.md`, `docs/architecture.md`, and `docs/decisions.md` first.

ProofFlow treats **"closed"** as a claim to verify, not an outcome: it checks that a civic repair was actually done, that the evidence is trustworthy, whether the repair lasted, and whether the same defect is repeating nearby.

## Commands
- `make doctor` — check tool versions, Docker, ports, `.env` keys, DB extension, storage bucket, and MCP config syntax
- `make up` — start the stack (Docker Compose)
- `make down` / `make reset` — stop or wipe & recreate the stack
- `make seed` — load `minimal` or `demo` seed profile
- `make check` — format check, lint, type check, unit tests, migration drift check, API spec drift check, web type check, lint, and build
- `make e2e` — Playwright end-to-end tests against the running stack with seed data

For local zero-Docker development on Windows, see `README.md` (`backend\.venv` + `npm run dev`).

## Rules
- Modular monolith: `backend/app/<module>`; do not add microservices.
- State changes go through the state machine (`app/issues/state_machine.py`) and write an `events` row in the same database transaction.
- Trust checks are pure functions in `backend/app/trust/` with no database or network calls; every new signal ships with fixtures.
- Never edit or delete rows in `events`. Never touch production credentials.
- Change the API only via FastAPI/OpenAPI schema, then regenerate `web/src/api`.
- Wording discipline: use **"consistent with"** (not "proves"), **"disputed"** (not "fraud"), **"estimated"** (not "audited spending"). No public officer rankings.

## Definition of done
`make check` passes, new behavior has tests, and docs are updated if a decision in `docs/decisions.md` changed.
