# ProofFlow Architecture

Three layers: one Next.js PWA (`web/`), one FastAPI modular monolith (`backend/`), and Celery workers sharing PostgreSQL 16 + PostGIS, Redis 7, and S3-compatible object storage (MinIO locally, S3 India region in production).

For zero-Docker local development, the backend supports SQLite with enforce-append-only triggers, exact Haversine distance/hex-grid calculations, HMAC-signed local object storage, and inline execution of the exact same shared task functions.

## Backend modules (`backend/app/`)
- `core/` — settings (`pydantic-settings`), injected clock, database engine/session, storage abstraction (S3/MinIO or signed local), rate limiter, security headers, JSON logging
- `models/` — SQLAlchemy 2 ORM models (`departments`, `users`, `otp_codes`, `issues`, `reports`, `capture_tokens`, `photo_assets`, `repair_claims`, `verifications`, `confirmations`, `events`, `policies`, `escalations`, `appeals`)
- `auth/` — Citizen Phone OTP, Staff email/password (Argon2id), short-lived JWT in `httpOnly` cookie, CSRF protection, RBAC + department isolation
- `issues/` — Issue identity, legal 10-state machine, recurrence matching (`same category`, default `25 m`, inside `warranty_days`), normalized hex-grid hotspot aggregation
- `claims/` — Single-use expiring capture tokens, photo upload validation, repair claims, citizen confirm/dispute, admin review queue, officer appeal
- `trust/` — **Pure functions only** (no DB, no network): signals v1 (`capture_provenance`, `location`, `server_time`, `device_clock`, `duplicate_photo`, `metadata_consistency`, `citizen_response`, `same_spot`), `ImageSimilarity` interface, 8 required test fixtures
- `events/` — Append-only event writer (always called inside the same transaction as state transitions)
- `policy/` — Per-category, per-department settings (`warranty_days`, `recurrence_radius_m`, `assign_deadline_h`, `resolve_deadline_h`, Trust Engine thresholds, estimated costs, retention)
- `notify/` — Outbound notifications adapter (console/Mailpit in dev, SMS/email/push in staging/prod)
- `workers/` — Shared task functions + Celery app & Beat schedule (trust checks, photo privacy EXIF strip & blur, escalation timers, recurrence checks, confirmation window expiry)
- `api/` — FastAPI routers mounted under `/api/v1`, OpenAPI schema source of truth

## Issue lifecycle (10 states, 2 loops back)
```
reported -> triaged -> assigned -> in_progress -> repair_claimed -> verification -> verified -> monitoring -> closed
                                                                         |
                                                                         v
                                                                   needs_review
                                                                  /            \
                                                      accept -> verified   reject -> in_progress
monitoring / verified / closed --(same defect returns within radius & window)--> reported (reopen_count++)
```

## Boundaries
- Browsers never touch the database; photo uploads use short-lived signed upload URLs.
- Workers call shared library code, never the HTTP API.
- All timestamps come from the server clock (injected `Clock` interface for determinism). Device time is stored as a claim to check, not a fact.
- Trust checks are pure functions testable with fixtures and no database.
- Maps use MapLibre GL with OpenStreetMap-based tiles loaded directly by the browser.
