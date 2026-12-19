# /new-migration
1. Create a reversible Alembic migration in `backend/migrations/versions/`.
2. Verify `alembic upgrade head`, `alembic downgrade -1`, and `alembic upgrade head` on a clean database.
3. Regenerate `web/openapi.json` and `web/src/api/`.
