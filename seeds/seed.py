"""Deterministic seed script for ProofFlow (`minimal` and `demo` profiles).

Usage:
    python seeds/seed.py --profile demo
"""
from __future__ import annotations

import argparse
import io
import os
import sys
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Default local DB path inside backend/ so `uvicorn` and `seed.py` always share the same DB
os.environ.setdefault("DATABASE_URL", f"sqlite:///{(BACKEND_DIR / 'proofflow_dev.db').as_posix()}")
os.environ.setdefault("LOCAL_STORAGE_DIR", str(BACKEND_DIR / "data" / "uploads"))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402
from sqlalchemy import select  # noqa: E402

from app.core.clock import FixedClock, set_clock  # noqa: E402
from app.core.database import (  # noqa: E402
    Base,
    configure_database,
    get_session_factory,
    install_append_only_triggers,
)
from app.core.image_utils import (  # noqa: E402
    compute_color_histogram,
    compute_dhash,
    strip_exif_and_create_display_copy,
)
from app.core.security import hash_password  # noqa: E402
from app.core.settings import get_settings, reset_settings_cache  # noqa: E402
from app.core.storage import get_storage, reset_storage  # noqa: E402
from app.events.service import append_event  # noqa: E402
from app.issues.state_machine import transition_issue  # noqa: E402
from app.models.entities import (  # noqa: E402
    Appeal,
    Confirmation,
    Department,
    Escalation,
    Issue,
    PhotoAsset,
    Policy,
    RepairClaim,
    Report,
    User,
)
from app.policy.defaults import DEFAULT_CATEGORY_POLICIES  # noqa: E402
from app.workers.tasks import run_trust_check_for_claim  # noqa: E402


def _render_scene(kind: str, label: str, accent: tuple[int, int, int], variant: int = 0) -> bytes:
    """Generate a crisp, realistic-looking labeled civic field photo fixture with distinct pHash per variant."""
    w, h = 640, 420
    # Vary sky/road luminance and perspective slightly per variant so distinct scenes have distinct dHashes
    v = variant % 7
    horizon = 130 + v * 14
    img = Image.new("RGB", (w, h), (225, 232, 240))
    draw = ImageDraw.Draw(img)

    # Sky / background gradient bands
    for y in range(horizon):
        c = int(155 + (y / horizon) * 65 + (v % 3) * 12)
        draw.line([(0, y), (w, y)], fill=(max(0, c - 28 + v * 5), min(255, c), min(255, c + 24)))

    # Vary building silhouettes along horizon for unique perceptual fingerprint
    bx = (v * 37) % 90
    while bx < w:
        bw = 45 + ((bx + v * 23) % 70)
        bh = 35 + ((bx * 3 + v * 41) % 85)
        shade = 105 + ((bx + v * 17) % 55)
        draw.rectangle([bx, horizon - bh, bx + bw, horizon], fill=(shade, shade + 6, shade + 14))
        bx += bw + 14

    # Roadway surface
    road_shade = 64 + v * 6
    draw.rectangle([0, horizon, w, h], fill=(road_shade, road_shade + 7, road_shade + 14))
    # Subtle lane markings shifted per variant
    for x in range(10 + v * 19, w, 105):
        draw.rectangle([x, horizon + 85, x + 52, horizon + 96], fill=(228, 224, 196))
    # Curb
    draw.rectangle([0, horizon - 6, w, horizon + 8], fill=(168, 174, 180))

    ox = (v - 3) * 32
    oy = ((v % 3) - 1) * 18

    if kind == "pothole_before":
        draw.ellipse([170 + ox, 225 + oy, 455 + ox, 355 + oy], fill=(32, 34, 38), outline=(128, 114, 96), width=6)
        draw.ellipse([205 + ox, 245 + oy, 415 + ox, 335 + oy], fill=(22, 24, 28))
        draw.ellipse([250 + ox, 270 + oy, 370 + ox, 318 + oy], fill=(64, 82, 98))  # rain puddle reflection
    elif kind == "pothole_after":
        draw.rounded_rectangle([165 + ox, 220 + oy, 465 + ox, 360 + oy], radius=24, fill=(52, 58, 66), outline=(102, 112, 122), width=4)
        for dx in range(185 + ox, 445 + ox, 26):
            draw.line([(dx, 238 + oy), (dx + 10, 348 + oy)], fill=(70, 78, 86), width=2)
    elif kind == "drain_before":
        draw.rectangle([140 + ox, 205 + oy, 480 + ox, 340 + oy], fill=(38, 44, 48), outline=(136, 142, 148), width=5)
        for gx in range(165 + ox, 460 + ox, 36):
            draw.rectangle([gx, 210 + oy, gx + 14, 335 + oy], fill=(92, 96, 102))
        draw.ellipse([110 + ox, 265 + oy, 510 + ox, 385 + oy], fill=(64, 94, 114))  # standing water
    elif kind == "drain_after":
        draw.rectangle([140 + ox, 205 + oy, 480 + ox, 340 + oy], fill=(62, 70, 76), outline=(162, 174, 184), width=5)
        for gx in range(165 + ox, 460 + ox, 36):
            draw.rectangle([gx, 210 + oy, gx + 14, 335 + oy], fill=(138, 148, 156))
    elif kind == "light_before":
        draw.rectangle([0, 0, w, h], fill=(18 + v * 4, 26 + v * 3, 46 + v * 4))
        draw.rectangle([0, 285 - oy, w, h], fill=(30, 34, 42))
        px = 290 + ox
        draw.rectangle([px, 75, px + 22, 315], fill=(80, 88, 96))
        draw.rectangle([px, 73, px + 84, 88], fill=(80, 88, 96))
        draw.ellipse([px + 62, 88, px + 102, 108], fill=(54, 58, 66))  # unlit fixture
    elif kind == "light_after":
        draw.rectangle([0, 0, w, h], fill=(24 + v * 3, 34 + v * 3, 58 + v * 4))
        draw.rectangle([0, 285 - oy, w, h], fill=(42, 48, 58))
        px = 290 + ox
        draw.polygon([(px + 80, 98), (px - 115, 365), (px + 255, 365)], fill=(124, 120, 86))  # glow cone
        draw.rectangle([px, 75, px + 22, 315], fill=(98, 108, 118))
        draw.rectangle([px, 73, px + 84, 88], fill=(98, 108, 118))
        draw.ellipse([px + 58, 82, px + 106, 112], fill=(255, 246, 190))  # bright LED
    else:
        draw.rounded_rectangle([140 + ox, 210, 500 + ox, 350], radius=16, fill=(102, 74, 58))
        draw.ellipse([240 + ox, 240, 390 + ox, 325], fill=(64, 46, 36))

    # Top-left clean provenance pill
    draw.rounded_rectangle([18, 16, 420, 54], radius=8, fill=accent)
    try:
        font = ImageFont.load_default()
    except Exception:
        font = None
    draw.text((32, 29), f"ProofFlow Field Capture  |  {label}", fill=(255, 255, 255), font=font)

    # Bottom subtle ward tag
    draw.rounded_rectangle([18, h - 44, 295, h - 14], radius=6, fill=(15, 23, 42))
    draw.text((28, h - 34), "Indiranagar Ward 80 · Bengaluru", fill=(226, 232, 240), font=font)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _store_asset(db, *, user_id: str, purpose: str, raw_bytes: bytes, issue_id: str | None = None) -> PhotoAsset:
    storage = get_storage()
    asset_id = str(uuid.uuid4())
    orig_key = f"originals/{asset_id}.png"
    disp_key = f"display/{asset_id}.jpg"
    disp_bytes = strip_exif_and_create_display_copy(raw_bytes)
    storage.put_bytes(orig_key, raw_bytes, "image/png")
    storage.put_bytes(disp_key, disp_bytes, "image/jpeg")
    asset = PhotoAsset(
        id=asset_id,
        original_key=orig_key,
        display_key=disp_key,
        mime_type="image/png",
        size_bytes=len(raw_bytes),
        width=640,
        height=420,
        phash_hex=compute_dhash(raw_bytes),
        color_histogram=compute_color_histogram(raw_bytes),
        exif_present=False,
        privacy_processed=True,
        uploaded_by_user_id=user_id,
        issue_id=issue_id,
        purpose=purpose,
    )
    db.add(asset)
    db.flush()
    return asset


def seed(profile: str = "demo", *, force_recreate: bool = False) -> dict[str, int]:
    reset_settings_cache()
    reset_storage()
    settings = get_settings()

    if force_recreate and settings.is_sqlite:
        db_path = Path(settings.database_url.replace("sqlite:///", ""))
        if db_path.exists():
            db_path.unlink()

    engine = configure_database(settings.database_url)
    Base.metadata.create_all(bind=engine)
    install_append_only_triggers(engine)

    base_now = datetime(2026, 12, 19, 10, 0, 0, tzinfo=UTC)
    clock = FixedClock(base_now)
    set_clock(clock)

    with get_session_factory()() as db:
        if db.execute(select(Department)).first() is not None:
            print("Database already seeded; skipping (use --reset to rebuild).")
            return {"departments": len(db.execute(select(Department)).scalars().all()), "issues": len(db.execute(select(Issue)).scalars().all())}

        dept_main = Department(
            code="ROADS_W80",
            name="Indiranagar Civic Works (Ward 80)",
            ward_name="Indiranagar Ward 80",
            city="Bengaluru",
            contact_email="ward80@proofflow.local",
        )
        dept_other = Department(
            code="WATER_W81",
            name="Domlur Water Supply (Ward 81)",
            ward_name="Domlur Ward 81",
            city="Bengaluru",
            contact_email="ward81@proofflow.local",
        )
        db.add_all([dept_main, dept_other])
        db.flush()

        for cat, cfg in DEFAULT_CATEGORY_POLICIES.items():
            db.add(
                Policy(
                    category=cat,
                    department_id=dept_main.id,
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

        admin = User(
            role="admin",
            display_name="Priya Deshmukh (Ward Admin)",
            email="admin@proofflow.local",
            password_hash=hash_password("ProofFlowAdmin123!"),
            department_id=dept_main.id,
        )
        officer_1 = User(
            role="officer",
            display_name="Ravi Kumar",
            email="ravi.officer@proofflow.local",
            password_hash=hash_password("ProofFlowOfficer123!"),
            department_id=dept_main.id,
        )
        officer_2 = User(
            role="officer",
            display_name="Meera Krishnan",
            email="meera.officer@proofflow.local",
            password_hash=hash_password("ProofFlowOfficer123!"),
            department_id=dept_main.id,
        )
        officer_other = User(
            role="officer",
            display_name="Sanjay Rao (Ward 81)",
            email="other.dept@proofflow.local",
            password_hash=hash_password("ProofFlowOfficer123!"),
            department_id=dept_other.id,
        )
        citizen_1 = User(
            role="citizen",
            display_name="Asha Rao",
            phone="+919876543210",
            consent_accepted_at=base_now - timedelta(days=30),
        )
        citizen_2 = User(
            role="citizen",
            display_name="Vikram Nair",
            phone="+919876543211",
            consent_accepted_at=base_now - timedelta(days=20),
        )
        db.add_all([admin, officer_1, officer_2, officer_other, citizen_1, citizen_2])
        db.commit()

        if profile == "minimal":
            print("Loaded minimal seed profile.")
            return {"departments": 2, "issues": 0}

        # Helper to create an issue lifecycle deterministically
        def make_issue(
            *,
            ref: str,
            category: str,
            title: str,
            desc: str,
            lat: float,
            lon: float,
            citizen: User,
            created_days_ago: float,
            before_bytes: bytes,
            officer: User | None = None,
            assign_after_h: float = 4.0,
        ) -> Issue:
            t0 = base_now - timedelta(days=created_days_ago)
            clock.set(t0)
            iss = Issue(
                reference_code=ref,
                category=category,
                title=title,
                description=desc,
                latitude=lat,
                longitude=lon,
                ward_name=dept_main.ward_name,
                status="reported",
                department_id=dept_main.id,
                created_by_user_id=citizen.id,
                first_reported_at=t0,
            )
            db.add(iss)
            db.flush()
            before_asset = _store_asset(db, user_id=citizen.id, purpose="report", raw_bytes=before_bytes, issue_id=iss.id)
            db.add(
                Report(
                    issue_id=iss.id,
                    citizen_id=citizen.id,
                    photo_asset_id=before_asset.id,
                    photo_key=before_asset.display_key,
                    latitude=lat,
                    longitude=lon,
                    note=desc,
                    received_at=t0,
                    captured_at_device=t0 - timedelta(seconds=12),
                )
            )
            append_event(
                db,
                issue_id=iss.id,
                event_type="issue_reported",
                actor_id=citizen.id,
                actor_role="citizen",
                actor_name=citizen.display_name,
                to_status="reported",
                payload={"category": category, "latitude": lat, "longitude": lon, "photo_key": before_asset.display_key},
            )
            if officer:
                clock.set(t0 + timedelta(hours=assign_after_h))
                transition_issue(db, iss, "triaged", event_type="issue_triaged", actor_id=admin.id, actor_role="admin", actor_name=admin.display_name, payload={})
                iss.triaged_at = clock.now()
                transition_issue(db, iss, "assigned", event_type="issue_assigned", actor_id=admin.id, actor_role="admin", actor_name=admin.display_name, payload={"officer_name": officer.display_name})
                iss.assigned_officer_id = officer.id
                iss.assigned_at = clock.now()
                clock.set(clock.now() + timedelta(hours=2))
                transition_issue(db, iss, "in_progress", event_type="work_started", actor_id=officer.id, actor_role="officer", actor_name=officer.display_name, payload={"note": "Inspection crew dispatched"})
            db.commit()
            return iss

        # Shared fixture images
        dup_photo_bytes = _render_scene("pothole_after", "Reused After-Photo", (180, 83, 9), variant=6)

        # 1. VERIFIED & MONITORING (genuine pothole repair confirmed by citizen)
        iss1 = make_issue(
            ref="PF-1001",
            category="pothole",
            title="100ft Road metro junction pothole",
            desc="Deep crater causing brake swerves near signal.",
            lat=12.97160,
            lon=77.64120,
            citizen=citizen_1,
            created_days_ago=14,
            before_bytes=_render_scene("pothole_before", "PF-1001 Before", (15, 118, 110), variant=0),
            officer=officer_1,
        )
        clock.set(base_now - timedelta(days=12))
        a1 = _store_asset(db, user_id=officer_1.id, purpose="claim", raw_bytes=_render_scene("pothole_after", "PF-1001 After", (15, 118, 110), variant=1), issue_id=iss1.id)
        c1 = RepairClaim(
            issue_id=iss1.id,
            officer_id=officer_1.id,
            photo_asset_id=a1.id,
            photo_key=a1.display_key,
            latitude=12.97164,
            longitude=77.64124,
            note="Milled edges, laid hot-mix patch, compacted.",
            claimed_at=clock.now(),
            captured_at_device=clock.now() - timedelta(seconds=18),
            capture_token_status="valid",
            est_cost=4800.0,
            cost_source="authority_reported",
        )
        db.add(c1)
        transition_issue(db, iss1, "repair_claimed", event_type="repair_claim_submitted", actor_id=officer_1.id, actor_role="officer", actor_name=officer_1.display_name, payload={"est_cost": 4800.0, "cost_source": "authority_reported"})
        db.commit()
        run_trust_check_for_claim(db, c1.id)
        clock.set(base_now - timedelta(days=11))
        db.add(Confirmation(claim_id=c1.id, citizen_id=citizen_1.id, kind="confirm", note="Patch is level and smooth."))
        append_event(db, issue_id=iss1.id, event_type="citizen_confirmed_repair", actor_id=citizen_1.id, actor_role="citizen", actor_name=citizen_1.display_name, payload={"note": "Patch is level and smooth."})
        iss1.warranty_until = base_now + timedelta(days=78)
        transition_issue(db, iss1, "monitoring", event_type="warranty_monitoring_started", actor_role="system", actor_name="Warranty Tracker", payload={"warranty_days": 90})
        db.commit()

        # 2. RECURRENCE CASE (repaired pothole reopened inside 25m & warranty window!)
        iss2 = make_issue(
            ref="PF-1002",
            category="pothole",
            title="12th Main bus bay repeat pothole",
            desc="Reopened after heavy evening rain inside warranty period.",
            lat=12.97210,
            lon=77.64230,
            citizen=citizen_2,
            created_days_ago=22,
            before_bytes=_render_scene("pothole_before", "PF-1002 Initial", (185, 28, 28), variant=2),
            officer=officer_1,
        )
        clock.set(base_now - timedelta(days=19))
        a2 = _store_asset(db, user_id=officer_1.id, purpose="claim", raw_bytes=_render_scene("pothole_after", "PF-1002 Repair #1", (15, 118, 110), variant=3), issue_id=iss2.id)
        c2 = RepairClaim(
            issue_id=iss2.id,
            officer_id=officer_1.id,
            photo_asset_id=a2.id,
            photo_key=a2.display_key,
            latitude=12.97212,
            longitude=77.64231,
            note="Temporary cold-mix patch applied.",
            claimed_at=clock.now(),
            captured_at_device=clock.now() - timedelta(seconds=10),
            capture_token_status="valid",
            est_cost=4500.0,
            cost_source="configured",
        )
        db.add(c2)
        transition_issue(db, iss2, "repair_claimed", event_type="repair_claim_submitted", actor_id=officer_1.id, actor_role="officer", actor_name=officer_1.display_name, payload={})
        db.commit()
        run_trust_check_for_claim(db, c2.id)
        clock.set(base_now - timedelta(days=18))
        db.add(Confirmation(claim_id=c2.id, citizen_id=citizen_2.id, kind="confirm", note="Fixed for now."))
        iss2.warranty_until = base_now + timedelta(days=70)
        transition_issue(db, iss2, "monitoring", event_type="warranty_monitoring_started", actor_role="system", actor_name="Warranty Tracker", payload={"warranty_days": 90})
        db.commit()
        # Recurrence happens 2 days ago within 11m!
        clock.set(base_now - timedelta(days=2))
        iss2.reopen_count = 1
        iss2.warranty_until = None
        a2_re = _store_asset(db, user_id=citizen_1.id, purpose="report", raw_bytes=_render_scene("pothole_before", "PF-1002 Reopened", (185, 28, 28), variant=4), issue_id=iss2.id)
        db.add(Report(issue_id=iss2.id, citizen_id=citizen_1.id, photo_asset_id=a2_re.id, photo_key=a2_re.display_key, latitude=12.97218, longitude=77.64235, note="Same pothole broke open again — 10.6 m from original pin.", received_at=clock.now(), is_recurrence_report=True))
        transition_issue(db, iss2, "reported", event_type="warranty_recurrence_reopened", actor_id=citizen_1.id, actor_role="citizen", actor_name=citizen_1.display_name, payload={"distance_m": 10.6, "radius_m": 25.0, "reopen_count": 1})
        db.commit()

        # 3. SUSPICIOUS: Photo taken 200m away (plus officer appeal!)
        iss3 = make_issue(
            ref="PF-1003",
            category="drain_blockage",
            title="Blocked stormwater grate near 6th Main",
            desc="Waterlogging covers half the lane after light drizzle.",
            lat=12.97180,
            lon=77.64200,
            citizen=citizen_1,
            created_days_ago=6,
            before_bytes=_render_scene("drain_before", "PF-1003 Before", (180, 83, 9), variant=1),
            officer=officer_2,
        )
        clock.set(base_now - timedelta(days=4))
        a3 = _store_asset(db, user_id=officer_2.id, purpose="claim", raw_bytes=_render_scene("drain_after", "PF-1003 After (200m away)", (180, 83, 9), variant=5), issue_id=iss3.id)
        c3 = RepairClaim(
            issue_id=iss3.id,
            officer_id=officer_2.id,
            photo_asset_id=a3.id,
            photo_key=a3.display_key,
            latitude=12.97360,  # ~200m north!
            longitude=77.64200,
            note="Desilted grate and cleared debris.",
            claimed_at=clock.now(),
            captured_at_device=clock.now() - timedelta(seconds=25),
            capture_token_status="valid",
            est_cost=3200.0,
            cost_source="configured",
        )
        db.add(c3)
        transition_issue(db, iss3, "repair_claimed", event_type="repair_claim_submitted", actor_id=officer_2.id, actor_role="officer", actor_name=officer_2.display_name, payload={})
        db.commit()
        run_trust_check_for_claim(db, c3.id)
        db.add(Appeal(claim_id=c3.id, issue_id=iss3.id, officer_id=officer_2.id, reason="Phone GPS locked onto the next block under tree cover; grate was cleared."))
        append_event(db, issue_id=iss3.id, event_type="officer_appeal_submitted", actor_id=officer_2.id, actor_role="officer", actor_name=officer_2.display_name, payload={"claim_id": c3.id})
        db.commit()

        # 4. SUSPICIOUS: Duplicate photo reused from earlier claim
        iss4_src = make_issue(
            ref="PF-1004",
            category="pothole",
            title="CMH Road curb crater",
            desc="Cracked asphalt adjacent to footpath.",
            lat=12.97240,
            lon=77.64160,
            citizen=citizen_2,
            created_days_ago=9,
            before_bytes=_render_scene("pothole_before", "PF-1004 Before", (71, 85, 105), variant=5),
            officer=officer_1,
        )
        clock.set(base_now - timedelta(days=7))
        a4a = _store_asset(db, user_id=officer_1.id, purpose="claim", raw_bytes=dup_photo_bytes, issue_id=iss4_src.id)
        c4a = RepairClaim(issue_id=iss4_src.id, officer_id=officer_1.id, photo_asset_id=a4a.id, photo_key=a4a.display_key, latitude=12.97242, longitude=77.64162, note="Patched.", claimed_at=clock.now(), captured_at_device=clock.now() - timedelta(seconds=10), capture_token_status="valid", est_cost=4500.0, cost_source="configured")
        db.add(c4a)
        transition_issue(db, iss4_src, "repair_claimed", event_type="repair_claim_submitted", actor_id=officer_1.id, actor_role="officer", actor_name=officer_1.display_name, payload={})
        db.commit()
        run_trust_check_for_claim(db, c4a.id)

        iss4 = make_issue(
            ref="PF-1005",
            category="pothole",
            title="80ft Road service lane pothole",
            desc="Sharp edge pothole next to park gate.",
            lat=12.97255,
            lon=77.64265,
            citizen=citizen_1,
            created_days_ago=5,
            before_bytes=_render_scene("pothole_before", "PF-1005 Before", (185, 28, 28), variant=6),
            officer=officer_1,
        )
        clock.set(base_now - timedelta(days=3))
        # Exact same bytes reused -> pHash Hamming distance = 0 -> Suspicious!
        a4b = _store_asset(db, user_id=officer_1.id, purpose="claim", raw_bytes=dup_photo_bytes, issue_id=iss4.id)
        c4b = RepairClaim(issue_id=iss4.id, officer_id=officer_1.id, photo_asset_id=a4b.id, photo_key=a4b.display_key, latitude=12.97257, longitude=77.64267, note="Completed repair.", claimed_at=clock.now(), captured_at_device=clock.now() - timedelta(seconds=15), capture_token_status="valid", est_cost=4600.0, cost_source="authority_reported")
        db.add(c4b)
        transition_issue(db, iss4, "repair_claimed", event_type="repair_claim_submitted", actor_id=officer_1.id, actor_role="officer", actor_name=officer_1.display_name, payload={})
        db.commit()
        run_trust_check_for_claim(db, c4b.id)

        # 5. NEEDS REVIEW: Device clock 30 min off
        iss5 = make_issue(
            ref="PF-1006",
            category="streetlight",
            title="Dark stretch near 13th Cross park",
            desc="Two LED poles unlit since Monday.",
            lat=12.97080,
            lon=77.64080,
            citizen=citizen_2,
            created_days_ago=5,
            before_bytes=_render_scene("light_before", "PF-1006 Before", (30, 64, 175), variant=0),
            officer=officer_2,
        )
        clock.set(base_now - timedelta(days=2))
        a5 = _store_asset(db, user_id=officer_2.id, purpose="claim", raw_bytes=_render_scene("light_after", "PF-1006 After", (217, 119, 6), variant=2), issue_id=iss5.id)
        c5 = RepairClaim(
            issue_id=iss5.id,
            officer_id=officer_2.id,
            photo_asset_id=a5.id,
            photo_key=a5.display_key,
            latitude=12.97082,
            longitude=77.64082,
            note="Replaced driver unit; light working.",
            claimed_at=clock.now(),
            captured_at_device=clock.now() - timedelta(minutes=32),  # 32 min off!
            capture_token_status="valid",
            est_cost=2800.0,
            cost_source="configured",
        )
        db.add(c5)
        transition_issue(db, iss5, "repair_claimed", event_type="repair_claim_submitted", actor_id=officer_2.id, actor_role="officer", actor_name=officer_2.display_name, payload={})
        db.commit()
        run_trust_check_for_claim(db, c5.id)

        # 6. NEEDS REVIEW: Citizen disputed repair
        iss6 = make_issue(
            ref="PF-1007",
            category="streetlight",
            title="Flickering lamp outside school gate",
            desc="Blinks every few seconds after 7 PM.",
            lat=12.97040,
            lon=77.64310,
            citizen=citizen_1,
            created_days_ago=8,
            before_bytes=_render_scene("light_before", "PF-1007 Before", (30, 64, 175), variant=4),
            officer=officer_2,
        )
        clock.set(base_now - timedelta(days=5))
        a6 = _store_asset(db, user_id=officer_2.id, purpose="claim", raw_bytes=_render_scene("light_after", "PF-1007 After", (15, 118, 110), variant=5), issue_id=iss6.id)
        c6 = RepairClaim(issue_id=iss6.id, officer_id=officer_2.id, photo_asset_id=a6.id, photo_key=a6.display_key, latitude=12.97042, longitude=77.64312, note="Tightened junction box wiring.", claimed_at=clock.now(), captured_at_device=clock.now() - timedelta(seconds=12), capture_token_status="valid", est_cost=2800.0, cost_source="configured")
        db.add(c6)
        transition_issue(db, iss6, "repair_claimed", event_type="repair_claim_submitted", actor_id=officer_2.id, actor_role="officer", actor_name=officer_2.display_name, payload={})
        db.commit()
        run_trust_check_for_claim(db, c6.id)
        clock.set(base_now - timedelta(days=4))
        db.add(Confirmation(claim_id=c6.id, citizen_id=citizen_1.id, kind="dispute", note="Lamp went dark again the same night at 9 PM."))
        transition_issue(db, iss6, "needs_review", event_type="citizen_disputed_repair", actor_id=citizen_1.id, actor_role="citizen", actor_name=citizen_1.display_name, payload={"note": "Still flickering/off at night."})
        db.commit()
        run_trust_check_for_claim(db, c6.id)

        # 7. Hotspot cluster & unassigned overdue escalations
        iss7 = make_issue(
            ref="PF-1008",
            category="pothole",
            title="Cluster pothole — 12th Main Entry",
            desc="Severe rutting near drainage crossing.",
            lat=12.97195,
            lon=77.64215,
            citizen=citizen_2,
            created_days_ago=3,
            before_bytes=_render_scene("pothole_before", "PF-1008 Overdue", (185, 28, 28), variant=3),
        )
        iss7.reopen_count = 2
        db.add(Escalation(issue_id=iss7.id, kind="unassigned", level="supervisor_alert", due_at=base_now - timedelta(days=2), fired_at=base_now - timedelta(days=1), message="Issue PF-1008 has remained unassigned past 24h SLA."))
        append_event(db, issue_id=iss7.id, event_type="escalation_fired", actor_role="system", actor_name="Escalation Scheduler", payload={"kind": "unassigned", "level": "supervisor_alert"})

        iss8 = make_issue(
            ref="PF-1009",
            category="drain_blockage",
            title="Side drain silted — ESI road corner",
            desc="Stagnant water emitting foul odor.",
            lat=12.97205,
            lon=77.64222,
            citizen=citizen_1,
            created_days_ago=4,
            before_bytes=_render_scene("drain_before", "PF-1009 Overdue", (180, 83, 9), variant=4),
            officer=officer_1,
        )
        iss8.reopen_count = 1
        db.add(Escalation(issue_id=iss8.id, kind="overdue", level="reminder", due_at=base_now - timedelta(hours=18), fired_at=base_now - timedelta(hours=12), message="Issue PF-1009 exceeded the 48h repair deadline."))
        append_event(db, issue_id=iss8.id, event_type="escalation_fired", actor_role="system", actor_name="Escalation Scheduler", payload={"kind": "overdue", "level": "reminder"})

        # 8. Active assigned issue ready for Officer live demo capture
        make_issue(
            ref="PF-1010",
            category="pothole",
            title="Fresh pothole opposite coffee shop",
            desc="Ready for field repair claim upload demonstration.",
            lat=12.97150,
            lon=77.64145,
            citizen=citizen_1,
            created_days_ago=1,
            before_bytes=_render_scene("pothole_before", "PF-1010 Assigned", (15, 118, 110), variant=1),
            officer=officer_1,
        )

        # 9. Closed verified drain repair (shows completed warranty window)
        iss11 = make_issue(
            ref="PF-1011",
            category="drain_blockage",
            title="7th Cross culvert desilting",
            desc="Completed prior to monsoon.",
            lat=12.97310,
            lon=77.64030,
            citizen=citizen_2,
            created_days_ago=50,
            before_bytes=_render_scene("drain_before", "PF-1011 Before", (15, 118, 110), variant=6),
            officer=officer_2,
        )
        clock.set(base_now - timedelta(days=48))
        a11 = _store_asset(db, user_id=officer_2.id, purpose="claim", raw_bytes=_render_scene("drain_after", "PF-1011 After", (15, 118, 110), variant=0), issue_id=iss11.id)
        c11 = RepairClaim(issue_id=iss11.id, officer_id=officer_2.id, photo_asset_id=a11.id, photo_key=a11.display_key, latitude=12.97312, longitude=77.64031, note="Culvert fully cleared.", claimed_at=clock.now(), captured_at_device=clock.now() - timedelta(seconds=10), capture_token_status="valid", est_cost=3100.0, cost_source="authority_reported")
        db.add(c11)
        transition_issue(db, iss11, "repair_claimed", event_type="repair_claim_submitted", actor_id=officer_2.id, actor_role="officer", actor_name=officer_2.display_name, payload={})
        db.commit()
        run_trust_check_for_claim(db, c11.id)
        clock.set(base_now - timedelta(days=47))
        db.add(Confirmation(claim_id=c11.id, citizen_id=citizen_2.id, kind="confirm", note="Water draining freely."))
        iss11.warranty_until = base_now - timedelta(days=2)
        transition_issue(db, iss11, "monitoring", event_type="warranty_monitoring_started", actor_role="system", actor_name="Warranty Tracker", payload={"warranty_days": 45})
        clock.set(base_now - timedelta(days=1))
        transition_issue(db, iss11, "closed", event_type="warranty_window_completed", actor_role="system", actor_name="Warranty Tracker", payload={"warranty_days": 45})
        iss11.closed_at = clock.now()

        db.commit()
        issue_count = len(db.execute(select(Issue)).scalars().all())
        print(f"Seeded ProofFlow ({profile}) with {issue_count} issues across Indiranagar Ward 80.")
        return {"departments": 2, "issues": issue_count}


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed ProofFlow database")
    parser.add_argument("--profile", choices=["minimal", "demo"], default="demo")
    parser.add_argument("--reset", action="store_true", help="Delete and recreate local SQLite dev DB before seeding")
    args = parser.parse_args()
    seed(args.profile, force_recreate=args.reset)


if __name__ == "__main__":
    main()
