# ProofFlow

**Civic repair verification platform** — treats **“closed”** as a claim to verify, not an outcome.

Implemented from the ProofFlow concept, architecture, features, and setup specification:
- **FastAPI Modular Monolith** (`backend/`) — SQLAlchemy 2, Pydantic v2, Alembic migrations, pure Trust Engine (`backend/app/trust/`), atomic 10-state machine + append-only `events` table, RBAC + department isolation, Argon2id staff auth + Citizen Phone OTP, CSRF protection, EXIF stripping, dHash duplicate detection, normalized hex-grid hotspots, warranty recurrence tracking, SLA escalations, and custom `proofflow-dev` MCP server (`tools/mcp/server.py`).
- **Next.js App Router PWA** (`web/`) — Role-gated Citizen, Field Officer, Admin, and Public Transparency screens, in-app live camera capture with expiring single-use capture tokens (gallery uploads rejected), IndexedDB offline report queue, MapLibre GL + OpenStreetMap normalized hex-grid hotspot map, and generated OpenAPI contract (`web/openapi.json` + `web/src/api/schema.d.ts`).
- **Production / Team Infrastructure** — `docker-compose.yml` (PostgreSQL 16 + PostGIS 3.4, Redis 7, MinIO + bucket init, Mailpit, API, Celery worker, Celery Beat, Web), `Caddyfile`, `Makefile`, `mise.toml`, `.devcontainer/`, `.github/workflows/ci.yml`, `.agents/` rules/skills/workflows/MCP config, and `docs/`.

---

## Quick Start (Local Zero-Docker Mode)

```powershell
# 1. Seed the demo database (Indiranagar Ward 80 — 11 issues covering every lifecycle case)
backend\.venv\Scripts\python.exe seeds\seed.py --profile demo --reset

# 2. Start FastAPI backend (port 8000)
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000

# 3. In a second terminal, start Next.js PWA (port 3000)
cd web
npm run dev
```

Open **http://localhost:3000**

### Seeded Dev Accounts
- **Ward Admin**: `admin@proofflow.local` / `ProofFlowAdmin123!`
- **Field Officer (Ravi)**: `ravi.officer@proofflow.local` / `ProofFlowOfficer123!`
- **Field Officer (Meera)**: `meera.officer@proofflow.local` / `ProofFlowOfficer123!`
- **Other Dept Officer (RBAC test)**: `other.dept@proofflow.local` / `ProofFlowOfficer123!`
- **Citizen Phone OTP**: any 10-digit phone (e.g. `9876543210`) — dev OTP hint is displayed in the UI when `OTP_PROVIDER=console`.

---

## Full Docker Compose Stack (PostgreSQL 16 + PostGIS + Redis + MinIO + Celery)

```bash
cp .env.example .env
make doctor
make up
make seed PROFILE=demo
make check
```

---

## Verification & Quality Gates

- `backend\.venv\Scripts\pytest.exe -v` — Pure Trust Engine fixtures (all 8 required fixtures), state machine, hotspots, full verified/recurrence lifecycle, RBAC isolation, upload validation, and append-only DB trigger enforcement.
- `backend\.venv\Scripts\ruff.exe check .` — Backend linting.
- `backend\.venv\Scripts\python.exe scripts\check_openapi_drift.py` — Fails if `web/openapi.json` drifts from FastAPI.
- `cd web && npm run typecheck && npm run lint && npm run build` — Frontend typecheck, lint, and production build.
