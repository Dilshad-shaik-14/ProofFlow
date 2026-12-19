"""End-to-end API integration tests: full loop, Trust Engine, RBAC, recurrence, upload safety."""
from __future__ import annotations

from datetime import timedelta

from fastapi.testclient import TestClient

from tests.conftest import make_test_png


def _login_citizen(client: TestClient, phone: str = "9876543210") -> dict[str, str]:
    req = client.post("/api/v1/auth/otp/request", json={"phone": phone, "consent_accepted": True})
    assert req.status_code == 200
    code = req.json()["dev_otp_hint"]
    ver = client.post("/api/v1/auth/otp/verify", json={"phone": phone, "code": code, "display_name": "Asha Citizen"})
    assert ver.status_code == 200
    return {"X-CSRF-Token": ver.json()["csrf_token"]}


def _login_staff(client: TestClient, email: str, password: str) -> dict[str, str]:
    resp = client.post("/api/v1/auth/staff/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return {"X-CSRF-Token": resp.json()["csrf_token"]}


def test_full_verified_loop_and_warranty_recurrence(test_env) -> None:
    client: TestClient = test_env["client"]
    clock = test_env["clock"]
    officer_a_id = test_env["ids"]["officer_a"]

    # 1. Citizen reports pothole with in-app capture token & photo
    c_headers = _login_citizen(client)
    tok = client.post("/api/v1/capture-tokens", json={"purpose": "report"}, headers=c_headers).json()
    up = client.post(
        "/api/v1/media/upload",
        files={"file": ("before.png", make_test_png(pattern=0), "image/png")},
        data={"purpose": "report"},
        headers=c_headers,
    )
    assert up.status_code == 200
    before_asset = up.json()

    created = client.post(
        "/api/v1/issues",
        json={
            "category": "pothole",
            "title": "Large pothole on 12th Main",
            "description": "Two-wheeler skid hazard",
            "latitude": 12.9716,
            "longitude": 77.6412,
            "photo_asset_id": before_asset["id"],
            "capture_token": tok["token"],
            "captured_at_device": clock.now().isoformat(),
            "consent_accepted": True,
        },
        headers=c_headers,
    )
    assert created.status_code == 201
    issue_id = created.json()["issue"]["id"]
    assert created.json()["issue"]["status"] == "reported"

    # 2. Admin assigns issue to Field Officer A
    a_headers = _login_staff(client, "admin@proofflow.local", "AdminPass123!")
    assigned = client.post(
        f"/api/v1/issues/{issue_id}/assign",
        json={"officer_id": officer_a_id, "note": "Assign cold-mix team"},
        headers=a_headers,
    )
    assert assigned.status_code == 200
    assert assigned.json()["status"] == "assigned"

    # 3. Officer starts work and submits genuine after-photo with valid token
    clock.advance(hours=2)
    o_headers = _login_staff(client, "officer@proofflow.local", "OfficerPass123!")
    started = client.post(f"/api/v1/issues/{issue_id}/start-work", json={"note": "Team on site"}, headers=o_headers)
    assert started.status_code == 200
    assert started.json()["status"] == "in_progress"

    claim_tok = client.post(
        "/api/v1/capture-tokens",
        json={"purpose": "claim", "issue_id": issue_id},
        headers=o_headers,
    ).json()
    up_after = client.post(
        "/api/v1/media/upload",
        files={"file": ("after.png", make_test_png(pattern=1), "image/png")},
        data={"purpose": "claim", "issue_id": issue_id},
        headers=o_headers,
    )
    assert up_after.status_code == 200

    claimed = client.post(
        f"/api/v1/issues/{issue_id}/claims",
        json={
            "photo_asset_id": up_after.json()["id"],
            "capture_token": claim_tok["token"],
            "latitude": 12.97164,
            "longitude": 77.64123,
            "captured_at_device": (clock.now() - timedelta(seconds=15)).isoformat(),
            "note": "Patched and compacted",
            "est_cost": 4200,
            "cost_source": "authority_reported",
        },
        headers=o_headers,
    )
    assert claimed.status_code == 200
    body = claimed.json()
    assert body["status"] == "verified"
    assert body["claims"][0]["latest_verification"]["verdict"] == "verified"

    # 4. Citizen confirms repair -> moves to monitoring (warranty window starts)
    c_headers = _login_citizen(client)
    confirmed = client.post(
        f"/api/v1/issues/{issue_id}/confirm",
        json={"kind": "confirm", "note": "Looks smoothly patched"},
        headers=c_headers,
    )
    assert confirmed.status_code == 200
    assert confirmed.json()["status"] == "monitoring"
    assert confirmed.json()["warranty_until"] is not None

    # 5. Same defect returns 10 days later within 25m -> reopens original issue!
    clock.advance(days=10)
    re_tok = client.post("/api/v1/capture-tokens", json={"purpose": "report"}, headers=c_headers).json()
    reopen = client.post(
        "/api/v1/issues",
        json={
            "category": "pothole",
            "title": "Patch broke open again",
            "description": "Same spot after rain",
            "latitude": 12.97168,  # ~9m from original
            "longitude": 77.64125,
            "capture_token": re_tok["token"],
            "consent_accepted": True,
        },
        headers=c_headers,
    )
    assert reopen.status_code == 201
    assert reopen.json()["recurrence_reopened"] is True
    assert reopen.json()["issue"]["id"] == issue_id
    assert reopen.json()["issue"]["status"] == "reported"
    assert reopen.json()["issue"]["reopen_count"] == 1
    assert len(reopen.json()["issue"]["claims"]) == 1  # original repair record preserved!


def test_rbac_isolation_and_bad_upload_rejected(test_env) -> None:
    client: TestClient = test_env["client"]
    officer_a_id = test_env["ids"]["officer_a"]

    c_headers = _login_citizen(client)
    # Citizen cannot access admin routes
    assert client.get("/api/v1/admin/review-queue", headers=c_headers).status_code == 403
    assert client.get("/api/v1/admin/dashboard", headers=c_headers).status_code == 403

    # Fake executable upload rejected by magic bytes check
    bad_up = client.post(
        "/api/v1/media/upload",
        files={"file": ("malware.png", b"MZ\x90\x00FAKEEXECUTABLEBYTES", "image/png")},
        data={"purpose": "report"},
        headers=c_headers,
    )
    assert bad_up.status_code == 400

    # Create issue in Dept A
    issue = client.post(
        "/api/v1/issues",
        json={
            "category": "drain_blockage",
            "title": "Overflowing drain near bus stop",
            "latitude": 12.972,
            "longitude": 77.642,
            "consent_accepted": True,
        },
        headers=c_headers,
    ).json()["issue"]

    # Admin Dept A assigns to Officer A
    a_headers = _login_staff(client, "admin@proofflow.local", "AdminPass123!")
    client.post(f"/api/v1/issues/{issue['id']}/assign", json={"officer_id": officer_a_id}, headers=a_headers)

    # Officer from Dept B CANNOT view or act on Dept A's issue
    ob_headers = _login_staff(client, "officer.b@proofflow.local", "OfficerPass123!")
    assert client.get(f"/api/v1/issues/{issue['id']}", headers=ob_headers).status_code == 403
    assert client.post(f"/api/v1/issues/{issue['id']}/start-work", json={}, headers=ob_headers).status_code == 403


def test_flagged_claim_goes_to_review_queue_and_admin_decides(test_env) -> None:
    client: TestClient = test_env["client"]
    clock = test_env["clock"]
    officer_a_id = test_env["ids"]["officer_a"]

    c_headers = _login_citizen(client)
    up_before = client.post(
        "/api/v1/media/upload",
        files={"file": ("before.png", make_test_png(pattern=2), "image/png")},
        data={"purpose": "report"},
        headers=c_headers,
    ).json()
    issue = client.post(
        "/api/v1/issues",
        json={
            "category": "streetlight",
            "title": "Streetlight out on 4th Cross",
            "latitude": 12.9710,
            "longitude": 77.6410,
            "photo_asset_id": up_before["id"],
            "consent_accepted": True,
        },
        headers=c_headers,
    ).json()["issue"]

    a_headers = _login_staff(client, "admin@proofflow.local", "AdminPass123!")
    client.post(f"/api/v1/issues/{issue['id']}/assign", json={"officer_id": officer_a_id}, headers=a_headers)

    # Officer submits duplicate photo (same bytes as before photo) from 200m away -> Suspicious!
    o_headers = _login_staff(client, "officer@proofflow.local", "OfficerPass123!")
    tok = client.post("/api/v1/capture-tokens", json={"purpose": "claim", "issue_id": issue["id"]}, headers=o_headers).json()
    up_dup = client.post(
        "/api/v1/media/upload",
        files={"file": ("after.png", make_test_png(pattern=2), "image/png")},
        data={"purpose": "claim", "issue_id": issue["id"]},
        headers=o_headers,
    ).json()
    claimed = client.post(
        f"/api/v1/issues/{issue['id']}/claims",
        json={
            "photo_asset_id": up_dup["id"],
            "capture_token": tok["token"],
            "latitude": 12.9730,  # >200m away
            "longitude": 77.6410,
            "captured_at_device": clock.now().isoformat(),
            "note": "Replaced LED driver",
        },
        headers=o_headers,
    ).json()
    assert claimed["status"] == "needs_review"  # Never auto-rejected!
    assert claimed["claims"][0]["latest_verification"]["verdict"] == "suspicious"
    claim_id = claimed["claims"][0]["id"]

    # Officer appeals the suspicious verdict
    appeal = client.post(
        f"/api/v1/issues/{issue['id']}/appeals",
        json={"claim_id": claim_id, "reason": "GPS drifted inside alley; photo was taken at pole."},
        headers=o_headers,
    )
    assert appeal.status_code == 200
    assert len(appeal.json()["appeals"]) == 1

    # Admin sees it in review queue and rejects for reinspection
    a_headers = _login_staff(client, "admin@proofflow.local", "AdminPass123!")
    queue = client.get("/api/v1/admin/review-queue", headers=a_headers).json()
    assert any(q["issue_id"] == issue["id"] and q["has_open_appeal"] is True for q in queue)

    decided = client.post(
        f"/api/v1/admin/claims/{claim_id}/decision",
        json={"decision": "reject_reinspect", "note": "Duplicate image and GPS >200m off. Please re-verify on site."},
        headers=a_headers,
    )
    assert decided.status_code == 200
    assert decided.json()["status"] == "in_progress"
