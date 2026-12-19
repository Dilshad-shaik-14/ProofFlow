# Operational Runbook

## 1. Worker stuck / queue backlog
- Check Celery worker health and queue depth: `docker compose ps` and `docker compose logs --tail=100 worker beat`.
- Inspect Redis queue length: `docker compose exec redis redis-cli LLEN celery`.
- Restart worker cleanly: `docker compose restart worker`.
- Re-run pending trust checks for claims missing a verification row.

## 2. Storage full (MinIO / S3)
- Check disk usage: `df -h` and MinIO bucket metrics.
- Verify retention policy job is running for expired originals beyond `retention_days`.
- Expand volume before pruning; never manually delete photos referenced by active `monitoring` or `needs_review` issues.

## 3. Database migration failed
- Do NOT start the API against a half-migrated schema.
- Inspect `alembic current` and `alembic history`.
- Roll back one step (`alembic downgrade -1`) or restore from the latest nightly dump (`pg_restore`).
- Test fix on a fresh database in CI (upgrade -> downgrade -1 -> upgrade) before retrying.

## 4. Backup & restore drill
- Nightly `pg_dump -Fc` to S3 backups prefix (India region).
- Before pilot launch, execute a full restore into a clean `proofflow_restore_test` database and verify row counts on `issues`, `repair_claims`, `verifications`, and `events`.
