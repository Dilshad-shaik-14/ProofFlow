"""Initial ProofFlow schema with append-only events trigger and optional PostGIS support.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-19
"""
from __future__ import annotations

from alembic import op
from sqlalchemy import text

import app.models  # noqa: F401
from app.core.database import Base

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
    Base.metadata.create_all(bind=bind)
    if bind.dialect.name == "sqlite":
        op.execute(
            text(
                """
                CREATE TRIGGER IF NOT EXISTS events_no_update
                BEFORE UPDATE ON events
                BEGIN
                    SELECT RAISE(ABORT, 'events table is append-only: UPDATE forbidden');
                END;
                """
            )
        )
        op.execute(
            text(
                """
                CREATE TRIGGER IF NOT EXISTS events_no_delete
                BEFORE DELETE ON events
                BEGIN
                    SELECT RAISE(ABORT, 'events table is append-only: DELETE forbidden');
                END;
                """
            )
        )
    elif bind.dialect.name == "postgresql":
        op.execute(
            text(
                """
                CREATE OR REPLACE FUNCTION proofflow_events_append_only()
                RETURNS trigger AS $$
                BEGIN
                    RAISE EXCEPTION 'events table is append-only: % forbidden', TG_OP;
                END;
                $$ LANGUAGE plpgsql;
                """
            )
        )
        op.execute(text("DROP TRIGGER IF EXISTS events_no_update_delete ON events;"))
        op.execute(
            text(
                """
                CREATE TRIGGER events_no_update_delete
                BEFORE UPDATE OR DELETE ON events
                FOR EACH ROW EXECUTE FUNCTION proofflow_events_append_only();
                """
            )
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        op.execute(text("DROP TRIGGER IF EXISTS events_no_update"))
        op.execute(text("DROP TRIGGER IF EXISTS events_no_delete"))
    elif bind.dialect.name == "postgresql":
        op.execute(text("DROP TRIGGER IF EXISTS events_no_update_delete ON events"))
        op.execute(text("DROP FUNCTION IF EXISTS proofflow_events_append_only()"))
    Base.metadata.drop_all(bind=bind)
