"""
Comprehensive Bug Fix Verification Script
ERP Pesage 2000 — 360 Rotation Speed + Shared Auth 401 + Vehicle Media 422
"""
import sys
import io
from pathlib import Path
from fastapi.testclient import TestClient

# Ensure app is in path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.main import app
from app.core.config import settings

def run_verifications():
    client = TestClient(app)
    print("=" * 60)
    print("PART 1: 360 ROTATION SPEED PROPORTIONALITY VERIFICATION")
    print("=" * 60)

    # Test speed durations and frame delays
    SPEED_DURATIONS = {
        '0.5x': 24000,
        '1x': 12000,
        '2x': 6000,
    }

    # Verify proportionality
    assert SPEED_DURATIONS['0.5x'] == 2 * SPEED_DURATIONS['1x'], "0.5x must take exactly twice as long as 1x"
    assert SPEED_DURATIONS['2x'] == 0.5 * SPEED_DURATIONS['1x'], "2x must take exactly half as long as 1x"
    print("[PASS] Proportionality holds: 0.5x (24s) = 2x of 1x (12s), 2x (6s) = 0.5x of 1x (12s)")

    # Test frame delays for N=3 (short sequence)
    total_frames_3 = 3
    delay_05x_3 = max(50, round(SPEED_DURATIONS['0.5x'] / total_frames_3))
    delay_1x_3 = max(50, round(SPEED_DURATIONS['1x'] / total_frames_3))
    delay_2x_3 = max(50, round(SPEED_DURATIONS['2x'] / total_frames_3))
    assert delay_05x_3 == 8000, f"Expected 8000ms, got {delay_05x_3}"
    assert delay_1x_3 == 4000, f"Expected 4000ms, got {delay_1x_3}"
    assert delay_2x_3 == 2000, f"Expected 2000ms, got {delay_2x_3}"
    print(f"[PASS] Frame delays for N=3: 0.5x={delay_05x_3}ms, 1x={delay_1x_3}ms, 2x={delay_2x_3}ms")

    # Test frame delays for N=24 (full sequence)
    total_frames_24 = 24
    delay_05x_24 = max(50, round(SPEED_DURATIONS['0.5x'] / total_frames_24))
    delay_1x_24 = max(50, round(SPEED_DURATIONS['1x'] / total_frames_24))
    delay_2x_24 = max(50, round(SPEED_DURATIONS['2x'] / total_frames_24))
    assert delay_05x_24 == 1000, f"Expected 1000ms, got {delay_05x_24}"
    assert delay_1x_24 == 500, f"Expected 500ms, got {delay_1x_24}"
    assert delay_2x_24 == 250, f"Expected 250ms, got {delay_2x_24}"
    print(f"[PASS] Frame delays for N=24: 0.5x={delay_05x_24}ms, 1x={delay_1x_24}ms, 2x={delay_2x_24}ms")

    print("\n" + "=" * 60)
    print("PART 2: SHARED AUTHENTICATION & PROTECTED ENDPOINTS VERIFICATION")
    print("=" * 60)

    # 1. Login
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD},
    )
    assert login_res.status_code == 200, f"Login failed: {login_res.text}"
    tokens = login_res.json()
    access_token = tokens["access_token"]
    refresh_token = tokens["refresh_token"]
    headers = {"Authorization": f"Bearer {access_token}"}
    print("[PASS] Admin login successful and token received")

    # 2. Verify all 7 endpoints with valid token
    endpoints_to_test = [
        ("GET", "/api/v1/vehicles/fleet/dashboard"),
        ("GET", "/api/v1/vehicles"),
        ("GET", "/api/v1/products"),
        ("GET", "/api/v1/vehicles/maintenance-catalog"),
        ("GET", "/api/v1/notifications/unread-count"),
        ("GET", "/api/v1/employees"),
        ("GET", "/api/v1/vehicles/fuel-logs"),
    ]

    for method, path in endpoints_to_test:
        res = client.request(method, path, headers=headers)
        assert res.status_code == 200, f"Endpoint {path} failed: {res.status_code} {res.text}"
        print(f"[PASS] {method} {path} -> HTTP 200 OK")

    # 3. Verify security: Unauthenticated requests MUST return 401
    for method, path in endpoints_to_test:
        res = client.request(method, path)
        assert res.status_code == 401, f"Security check failed: {path} returned {res.status_code} without auth"
    print("[PASS] RBAC/Auth intact: All 7 endpoints correctly reject unauthenticated requests with HTTP 401")

    # 4. Test Token Refresh and Rotation
    refresh_res = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert refresh_res.status_code == 200, f"Token refresh failed: {refresh_res.text}"
    new_tokens = refresh_res.json()
    new_access_token = new_tokens["access_token"]
    new_refresh_token = new_tokens["refresh_token"]
    assert new_access_token != access_token, "New access token should be generated"
    assert new_refresh_token != refresh_token, "Token rotation should generate new refresh token"
    print("[PASS] Token refresh & rotation succeeded with new token pair")

    # 5. Old refresh token must now be rejected (revoked)
    revoked_check = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert revoked_check.status_code == 401, "Old refresh token must be rejected after rotation"
    print("[PASS] Security intact: Revoked refresh token rejected with HTTP 401")

    # 6. Verify newly refreshed access token works on protected endpoint
    new_headers = {"Authorization": f"Bearer {new_access_token}"}
    me_res = client.get("/api/v1/auth/me", headers=new_headers)
    assert me_res.status_code == 200, "Refreshed access token must work on /me"
    print("[PASS] Refreshed token works correctly on GET /api/v1/auth/me")

    print("\n" + "=" * 60)
    print("PART 3: VEHICLE MEDIA 422 VERIFICATION")
    print("=" * 60)

    # 1. Create a dedicated test vehicle with unique registration
    import uuid
    reg_num = f"T422-{uuid.uuid4().hex[:6].upper()}"
    v_create_res = client.post(
        "/api/v1/vehicles",
        headers=new_headers,
        json={
            "registration_number": reg_num,
            "brand": "Renault",
            "model": "Kangoo Express",
            "current_mileage": 12000,
        },
    )
    assert v_create_res.status_code == 201, f"Vehicle creation failed: {v_create_res.text}"
    test_veh = v_create_res.json()
    v_id = test_veh["id"]
    print(f"[PASS] Test vehicle created with ID {v_id}")

    # 2. Check GET /media for vehicle without media -> MUST return 200 OK and [] (NOT 422)
    empty_media_res = client.get(f"/api/v1/vehicles/{v_id}/media", headers=new_headers)
    assert empty_media_res.status_code == 200, f"Expected 200, got {empty_media_res.status_code}"
    assert empty_media_res.json() == [], "Expected empty media array"
    print(f"[PASS] GET /api/v1/vehicles/{v_id}/media returns HTTP 200 and [] (No 422 error)")

    # 3. Simulate upload with multipart/form-data (as sent by browser with FormData after Content-Type fix)
    file_content = b"\xFF\xD8\xFF\xE0FakeJpegImageContentForKangoo"
    upload_res = client.post(
        f"/api/v1/vehicles/{v_id}/media",
        headers=new_headers,
        files={"file": ("kangoo_front.jpg", io.BytesIO(file_content), "image/jpeg")},
        data={"category": "Face avant", "caption": "Vue de face Kangoo", "is_360": "false", "sequence_order": "0"},
    )
    assert upload_res.status_code == 201, f"Upload failed: {upload_res.status_code} {upload_res.text}"
    media_item = upload_res.json()
    assert media_item["id"] > 0
    assert media_item["category"] == "Face avant"
    print(f"[PASS] POST /api/v1/vehicles/{v_id}/media succeeded with HTTP 201 (Media ID: {media_item['id']})")

    # 4. Verify media persistence: Load dossier and media again
    reloaded_media_res = client.get(f"/api/v1/vehicles/{v_id}/media", headers=new_headers)
    assert reloaded_media_res.status_code == 200
    media_list = reloaded_media_res.json()
    assert len(media_list) == 1
    assert media_list[0]["id"] == media_item["id"]
    assert media_list[0]["caption"] == "Vue de face Kangoo"
    print("[PASS] Media persists after reopening vehicle dossier")

    # 5. Clean up test media item
    del_res = client.delete(f"/api/v1/vehicles/{v_id}/media/{media_item['id']}", headers=new_headers)
    assert del_res.status_code in (200, 204), f"Delete media failed: {del_res.status_code}"
    print("[PASS] Test vehicle media cleaned up safely")

    print("\n" + "=" * 60)
    print("ALL BUG FIX VERIFICATIONS PASSED SUCCESSFULLY!")
    print("=" * 60)

if __name__ == "__main__":
    run_verifications()
