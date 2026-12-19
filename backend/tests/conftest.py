"""Pytest fixtures for isolated, zero-network integration tests."""
from __future__ import annotations

import io
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from sqlalchemy import text

from app.core.clock import FixedClock, set_clock
from app.core.database import (
    Base,
    configure_database,
    get_session_factory,
    install_append_only_triggers,
)
from app.core.rate_limit import rate_limiter
from app.core.security import hash_password
from app.core.settings import reset_settings_cache
from app.core.storage import LocalSignedStorage, reset_storage
from app.main import create_app
from app.models.entities import Department, Policy, User
from app.policy.defaults import DEFAULT_CATEGORY_POLICIES


def make_test_png(color: tuple[int, int, int] = (70, 90, 120), pattern: int = 0) -> bytes:
    """Create a distinct valid PNG image for testing uploads and perceptual hashing."""
    img = Image.new("RGB", (320, 240), color)
    draw = ImageDraw.Draw(img)
    if pattern == 0:
        draw.rectangle([40, 60, 200, 180], fill=(30, 30, 35))
        draw.ellipse([100, 80, 260, 200], fill=(180, 140, 60))
    elif pattern == 1:
        draw.rectangle([0, 0, 320, 100], fill=(135, 190, 235))
        draw.rectangle([20, 130, 300, 220], fill=(95, 155, 110))
    else:
        draw.line([(0, 0), (320, 240)], fill=(255, 220, 40), width=12)
        draw.ellipse([120, 40, 240, 160], fill=(220, 60, 60))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture()
def test_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_proofflow.db"
    storage_dir = tmp_path / "uploads"
    db_url = f"sqlite:///{db_file.as_posix()}"

    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("STORAGE_BACKEND", "local")
    monkeypatch.setenv("TASK_RUNNER", "inline")
    monkeypatch.setenv("OTP_PROVIDER", "console")
    monkeypatch.setenv("JWT_SECRET", "test-secret-key-at-least-32-characters-long!!")
    reset_settings_cache()
    reset_storage()
    rate_limiter.reset()

    clock = FixedClock(datetime(2026, 12, 19, 10, 0, 0, tzinfo=UTC))
    set_clock(clock)

    engine = configure_database(db_url)
    Base.metadata.create_all(bind=engine)
    install_append_only_triggers(engine)
    _ = LocalSignedStorage(storage_dir)

    with get_session_factory()() as db:
        dept_a = Department(code="ROADS_W80", name="Roads & Infrastructure", ward_name="Indiranagar Ward 80")
        dept_b = Department(code="WATER_W81", name="Water Supply", ward_name="Domlur Ward 81")
        db.add_all([dept_a, dept_b])
        db.flush()

        for cat, cfg in DEFAULT_CATEGORY_POLICIES.items():
            db.add(
                Policy(
                    category=cat,
                    department_id=dept_a.id,
                    warranty_days=cfg["warranty_days"],
                    recurrence_radius_m=cfg["recurrence_radius_m"],
                    assign_deadline_h=cfg["assign_deadline_h"],
                    resolve_deadline_h=cfg["resolve_deadline_h"],
                    confirmation_window_days=cfg["confirmation_window_days"],
                    retention_days=cfg["retention_days"],
                    configured_est_cost_inr=cfg["configured_est_cost_inr"],
                    thresholds=cfg["thresholds"],
                )
            )

        admin_a = User(
            role="admin",
            display_name="Ward Admin",
            email="admin@proofflow.local",
            password_hash=hash_password("AdminPass123!"),
            department_id=dept_a.id,
        )
        officer_a = User(
            role="officer",
            display_name="Field Officer A",
            email="officer@proofflow.local",
            password_hash=hash_password("OfficerPass123!"),
            department_id=dept_a.id,
        )
        officer_b = User(
            role="officer",
            display_name="Other Dept Officer",
            email="officer.b@proofflow.local",
            password_hash=hash_password("OfficerPass123!"),
            department_id=dept_b.id,
        )
        db.add_all([admin_a, officer_a, officer_b])
        db.commit()

        ids = {
            "dept_a": dept_a.id,
            "dept_b": dept_b.id,
            "admin_a": admin_a.id,
            "officer_a": officer_a.id,
            "officer_b": officer_b.id,
        }

    app = create_app()
    with TestClient(app) as client:
        yield {"client": client, "clock": clock, "ids": ids, "engine": engine}

    engine.execute if hasattr(engine, "execute") else None
    engine.dispose()


def test_events_table_is_append_only_via_trigger(test_env) -> None:
    engine = test_env["engine"]
    client: TestClient = test_env["client"]

    # Create a quick citizen issue so an event exists
    r = client.post("/api/v1/auth/otp/request", json={"phone": "9876543210", "consent_accepted": True})
    assert r.status_code == 200
    code = r.json()["dev_otp_hint"]
    v = client.post("/api/v1/auth/otp/verify", json={"phone": "9876543210", "code": code})
    assert v.status_code == 200
    csrf = v.json()["csrf_token"]
    headers = {"X-CSRF-Token": csrf}

    created = client.post(
        "/api/v1/issues",
        json={
            "category": "pothole",
            "title": "Deep pothole near metro exit",
            "description": "Hazardous during rain",
            "latitude": 12.9716,
            "longitude": 77.6412,
            "consent_accepted": True,
        },
        headers=headers,
    )
    assert created.status_code == 201

    with pytest.raises(Exception, match="append-only"):
        with engine.begin() as conn:
            conn.execute(text("UPDATE events SET actor_name = 'Tampered'"))

    with pytest.raises(Exception, match="append-only"):
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM events"))
