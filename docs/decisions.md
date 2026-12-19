# Decision Log

| # | Area | Decision | Why | Rejected |
|---|---|---|---|---|
| D1 | Shape | Modular monolith, one deployable API plus one worker image | One team, one pilot; fewer moving parts | Microservices |
| D2 | Backend | Python 3.12+, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2 | Same language as image/ML work; strong typing; OpenAPI for free | Node/NestJS |
| D3 | Frontend | Next.js (App Router), TypeScript, Tailwind, installable PWA | One codebase for citizen, officer, admin; works on low-end phones | Native apps in v1 |
| D4 | Database | PostgreSQL 16 with PostGIS 3.4 (SQLite parity mode for zero-Docker dev) | Geo queries, hotspots, and joins in one store | Mongo + geo service |
| D5 | Jobs | Celery with Redis + Celery Beat (inline task runner parity for zero-Docker dev) | Widely documented; handles escalation timers | Postgres-backed queue, cron |
| D6 | Files | S3-compatible storage; MinIO locally, S3 India region in prod (signed local fallback for dev) | Same API everywhere; keeps citizen photos in-country | Unmanaged local disk |
| D7 | Auth | Phone OTP for citizens; email + password (Argon2id) with roles for staff; short-lived JWT in httpOnly cookies | Citizens need no password; staff need accountable identities | Third-party auth SaaS in v1 |
| D8 | Evidence capture | In-app camera with server-issued expiring single-use capture token; gallery uploads rejected | Provenance beats forensics | Accepting any upload + AI fake detection |
| D9 | Trust verdicts | `verified`, `needs_review`, `suspicious`, always with reasons; never auto-reject | Wrong accusation against a department is costly | Single fake-probability score |
| D10 | Issue identity | Separate `issues`, `reports`, and `repair_claims` tables | Warranty tracking & repeat-failure rates need one identity per physical defect | Single complaints table |
| D11 | Recurrence matching | Same category, within radius (default 25 m), inside warranty window | Simple, explainable, tunable per category | ML similarity in v1 |
| D12 | Hotspots | Hex grid normalized per km² area | Raw counts mostly show reporting volume | Heatmap of raw complaints |
| D13 | Event log | Append-only `events` table written in same transaction as each state change | Evidence timeline & audit trail with no extra system | Event-sourcing framework |
| D14 | API contract | OpenAPI is source of truth; TypeScript client generated in `web/src/api` | Frontend and backend cannot drift | Hand-written untyped calls |
| D15 | Maps | MapLibre GL with OpenStreetMap-based tiles | No per-map-load fees | Google Maps |
| D16 | Hosting (pilot) | One VM running Docker Compose behind Caddy for TLS | Cheapest reliable setup; same Compose as local | Kubernetes |
| D17 | Environments | Devcontainer + Docker Compose; pinned versions; one `make check` gate | Reproducible everywhere | "Works on my machine" |
| D18 | Antigravity | Rules in `.agents/`, small MCP set, one custom `proofflow-dev` MCP server | Reproducible and scoped agent behavior | Many general-purpose MCP servers |
| D19 | Privacy | Strip EXIF GPS from stored display copies, blur faces/plates asynchronously, configurable retention | Citizen photos can identify people | Store originals indefinitely |
| D20 | Public numbers | Costs labeled `estimated` or `authority_reported`; no officer-level rankings | Avoids unsupported claims | Public league tables |
