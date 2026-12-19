---
trigger: glob
glob: "backend/migrations/**"
---
# Database Rules
- The `events` table is strictly append-only (insert and select only; triggers block UPDATE and DELETE).
- PostGIS coordinates use SRID 4326 (WGS 84 lon/lat).
- Every migration must be reversible (`upgrade()` and `downgrade()` tested on a clean database).
- Never run migrations automatically on API startup in production; run as an explicit deploy step.
