"""
Vehicle Media Gallery, Video Playback & 360° Sequence Tests
ERP Pesage 2000 — Véhicules & Flotte
"""
import io
import pytest
from pathlib import Path
from fastapi.testclient import TestClient
from app.core.config import settings


def get_admin_headers(client: TestClient) -> dict:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD},
    )
    assert response.status_code == 200, f"Login failed: {response.text}"
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def test_vehicle(client: TestClient) -> dict:
    """Creates a dedicated vehicle for media testing."""
    headers = get_admin_headers(client)
    res = client.post(
        "/api/v1/vehicles",
        headers=headers,
        json={
            "registration_number": "MEDIA-TEST-01",
            "brand": "Peugeot",
            "model": "Partner",
            "vehicle_type": "Utilitaire léger",
            "year": 2023,
            "current_mileage": 30000,
            "fuel_type": "DIESEL",
            "status": "ACTIVE",
        },
    )
    assert res.status_code == 201
    return res.json()


# --------------------------------------------------------------------------
# 1. VEHICLE CREATION WITHOUT MEDIA
# --------------------------------------------------------------------------
def test_vehicle_creation_without_media(client: TestClient):
    headers = get_admin_headers(client)
    res = client.post(
        "/api/v1/vehicles",
        headers=headers,
        json={
            "registration_number": "NOMEDIA-001",
            "brand": "Dacia",
            "model": "Dokker",
            "current_mileage": 15000,
        },
    )
    assert res.status_code == 201
    v_id = res.json()["id"]

    # Verify empty media list
    media_res = client.get(f"/api/v1/vehicles/{v_id}/media", headers=headers)
    assert media_res.status_code == 200
    assert media_res.json() == []


# --------------------------------------------------------------------------
# 2. UPLOAD PHOTOS WITH DIFFERENT ANGLES AND CAPTIONS
# --------------------------------------------------------------------------
def test_upload_photos_with_angles_and_captions(client: TestClient, test_vehicle: dict):
    headers = get_admin_headers(client)
    v_id = test_vehicle["id"]

    angles = [
        ("Face avant", "face_avant.jpg", "Vue de face avec calandre Pesage"),
        ("Face arrière", "face_arriere.jpg", "Vue arrière hayon fermé"),
        ("Côté gauche", "cote_gauche.jpg", "Profil gauche avec porte latérale"),
        ("Côté droit", "cote_droit.jpg", "Profil droit complet"),
    ]

    for category, filename, caption in angles:
        file_content = b"\xFF\xD8\xFF\xE0FakeJpegBytesForTestingAngle" + category.encode()
        files = {
            "file": (filename, io.BytesIO(file_content), "image/jpeg"),
        }
        data = {
            "category": category,
            "caption": caption,
            "is_360": "false",
        }
        res = client.post(f"/api/v1/vehicles/{v_id}/media", headers=headers, files=files, data=data)
        assert res.status_code == 201, f"Failed for {category}: {res.text}"
        item = res.json()
        assert item["category"] == category
        assert item["caption"] == caption
        assert item["media_type"] == "PHOTO"
        assert item["is_360"] is False
        assert item["vehicle_id"] == v_id
        assert "/file" in item["url"]

    # Retrieve all media for vehicle
    media_list = client.get(f"/api/v1/vehicles/{v_id}/media", headers=headers).json()
    assert len(media_list) >= 4
    categories = [m["category"] for m in media_list]
    assert "Face avant" in categories
    assert "Face arrière" in categories
    assert "Côté gauche" in categories
    assert "Côté droit" in categories


# --------------------------------------------------------------------------
# 3. UPLOAD SHORT VIDEO AND VERIFY PLAYBACK ENDPOINT
# --------------------------------------------------------------------------
def test_upload_short_video_and_playback(client: TestClient, test_vehicle: dict):
    headers = get_admin_headers(client)
    v_id = test_vehicle["id"]

    fake_mp4_bytes = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00isommp42FakeVideoData"
    files = {
        "file": ("presentation_tour.mp4", io.BytesIO(fake_mp4_bytes), "video/mp4"),
    }
    data = {
        "caption": "Tour vidéo extérieur et démarrage moteur",
    }

    res = client.post(f"/api/v1/vehicles/{v_id}/media", headers=headers, files=files, data=data)
    assert res.status_code == 201, f"Upload video failed: {res.text}"
    video_item = res.json()
    assert video_item["media_type"] == "VIDEO"
    assert video_item["filename"] == "presentation_tour.mp4"
    assert "video/mp4" in video_item["file_type"]
    assert video_item["caption"] == "Tour vidéo extérieur et démarrage moteur"

    # Test file streaming endpoint
    media_id = video_item["id"]
    file_res = client.get(f"/api/v1/vehicles/{v_id}/media/{media_id}/file", headers=headers)
    assert file_res.status_code == 200
    assert file_res.headers["content-type"] == "video/mp4"
    assert file_res.content == fake_mp4_bytes


# --------------------------------------------------------------------------
# 4. REJECT DANGEROUS / DISALLOWED FILE TYPES
# --------------------------------------------------------------------------
def test_reject_dangerous_executable_upload(client: TestClient, test_vehicle: dict):
    headers = get_admin_headers(client)
    v_id = test_vehicle["id"]

    dangerous_payload = b"MZ\x90\x00\x03\x00\x00\x00DangerousBinary"
    files = {
        "file": ("malicious_script.exe", io.BytesIO(dangerous_payload), "application/x-msdownload"),
    }
    res = client.post(f"/api/v1/vehicles/{v_id}/media", headers=headers, files=files)
    assert res.status_code == 400
    err_body = res.json()
    err_msg = (err_body.get("detail") or err_body.get("error", {}).get("message", "")).lower()
    assert "sécurité" in err_msg or "autorisé" in err_msg


# --------------------------------------------------------------------------
# 5. REJECT OVERSIZED FILES
# --------------------------------------------------------------------------
def test_reject_oversized_photo(client: TestClient, test_vehicle: dict):
    headers = get_admin_headers(client)
    v_id = test_vehicle["id"]

    # 16 MB photo (exceeds 15 MB limit)
    oversized_bytes = b"X" * (16 * 1024 * 1024)
    files = {
        "file": ("huge_photo.jpg", io.BytesIO(oversized_bytes), "image/jpeg"),
    }
    res = client.post(f"/api/v1/vehicles/{v_id}/media", headers=headers, files=files)
    assert res.status_code == 400
    err_body = res.json()
    err_msg = (err_body.get("detail") or err_body.get("error", {}).get("message", "")).lower()
    assert "dépasse la limite" in err_msg


# --------------------------------------------------------------------------
# 6. 360° SEQUENCE ORDERING AND REORDERING
# --------------------------------------------------------------------------
def test_360_sequence_order_and_reorder(client: TestClient, test_vehicle: dict):
    headers = get_admin_headers(client)
    v_id = test_vehicle["id"]

    frame_ids = []
    # Upload 8 sequential frames
    for i in range(1, 9):
        frame_bytes = f"Frame360_{i}".encode()
        files = {
            "file": (f"frame_{i:02d}.jpg", io.BytesIO(frame_bytes), "image/jpeg"),
        }
        data = {
            "is_360": "true",
            "sequence_order": str(i),
            "caption": f"Angle {i * 45}°",
        }
        res = client.post(f"/api/v1/vehicles/{v_id}/media", headers=headers, files=files, data=data)
        assert res.status_code == 201
        frame_ids.append(res.json()["id"])

    # Verify all 8 are marked as 360° and ordered
    media_list = client.get(f"/api/v1/vehicles/{v_id}/media", headers=headers).json()
    frames_360 = [m for m in media_list if m["is_360"]]
    assert len(frames_360) >= 8

    # Test reordering frames
    reordered_payload = {
        "frames": [
            {"id": frame_ids[0], "sequence_order": 2},
            {"id": frame_ids[1], "sequence_order": 1},
        ]
    }
    reorder_res = client.put(f"/api/v1/vehicles/{v_id}/media/reorder-360", headers=headers, json=reordered_payload)
    assert reorder_res.status_code == 200

    updated_list = client.get(f"/api/v1/vehicles/{v_id}/media", headers=headers).json()
    frame_map = {m["id"]: m["sequence_order"] for m in updated_list}
    assert frame_map[frame_ids[0]] == 2
    assert frame_map[frame_ids[1]] == 1


# --------------------------------------------------------------------------
# 7. UPDATE MEDIA METADATA
# --------------------------------------------------------------------------
def test_update_media_metadata(client: TestClient, test_vehicle: dict):
    headers = get_admin_headers(client)
    v_id = test_vehicle["id"]

    # Upload single photo
    files = {"file": ("interior.jpg", io.BytesIO(b"InteriorBytes"), "image/jpeg")}
    data = {"category": "Intérieur", "caption": "Siège conducteur"}
    res = client.post(f"/api/v1/vehicles/{v_id}/media", headers=headers, files=files, data=data)
    media_id = res.json()["id"]

    # Update caption and category
    update_res = client.put(
        f"/api/v1/vehicles/{v_id}/media/{media_id}",
        headers=headers,
        json={"category": "Tableau de bord", "caption": "Compteurs et console centrale"},
    )
    assert update_res.status_code == 200
    updated = update_res.json()
    assert updated["category"] == "Tableau de bord"
    assert updated["caption"] == "Compteurs et console centrale"


# --------------------------------------------------------------------------
# 8. SCOPE MEDIA TO CORRECT VEHICLE
# --------------------------------------------------------------------------
def test_media_scoped_to_correct_vehicle(client: TestClient, test_vehicle: dict):
    headers = get_admin_headers(client)

    # Create another vehicle
    other_v = client.post(
        "/api/v1/vehicles",
        headers=headers,
        json={"registration_number": "OTHER-VEH-99", "brand": "Toyota", "model": "Hilux"},
    ).json()

    v1_id = test_vehicle["id"]
    v2_id = other_v["id"]

    # Upload photo for vehicle 2
    files = {"file": ("hilux_front.jpg", io.BytesIO(b"ToyotaHiluxFront"), "image/jpeg")}
    client.post(f"/api/v1/vehicles/{v2_id}/media", headers=headers, files=files)

    # List media for vehicle 1 vs vehicle 2
    v1_media = client.get(f"/api/v1/vehicles/{v1_id}/media", headers=headers).json()
    v2_media = client.get(f"/api/v1/vehicles/{v2_id}/media", headers=headers).json()

    v1_filenames = [m["filename"] for m in v1_media]
    v2_filenames = [m["filename"] for m in v2_media]

    assert "hilux_front.jpg" in v2_filenames
    assert "hilux_front.jpg" not in v1_filenames


# --------------------------------------------------------------------------
# 9. SAFE DELETION & PHYSICAL FILE REMOVAL
# --------------------------------------------------------------------------
def test_media_deletion_and_cleanup(client: TestClient, test_vehicle: dict):
    headers = get_admin_headers(client)
    v_id = test_vehicle["id"]

    files = {"file": ("to_delete.jpg", io.BytesIO(b"DeleteMeNow"), "image/jpeg")}
    res = client.post(f"/api/v1/vehicles/{v_id}/media", headers=headers, files=files)
    media_id = res.json()["id"]

    # Verify exists
    assert client.get(f"/api/v1/vehicles/{v_id}/media/{media_id}/file", headers=headers).status_code == 200

    # Delete
    del_res = client.delete(f"/api/v1/vehicles/{v_id}/media/{media_id}", headers=headers)
    assert del_res.status_code == 204

    # Verify 404
    assert client.get(f"/api/v1/vehicles/{v_id}/media/{media_id}/file", headers=headers).status_code == 404


# --------------------------------------------------------------------------
# 10. EDITING VEHICLE PRESERVES EXISTING MEDIA
# --------------------------------------------------------------------------
def test_vehicle_update_preserves_media(client: TestClient, test_vehicle: dict):
    headers = get_admin_headers(client)
    v_id = test_vehicle["id"]

    # Upload photo
    files = {"file": ("permanent_logo.jpg", io.BytesIO(b"LogoCompanyPesage"), "image/jpeg")}
    res = client.post(f"/api/v1/vehicles/{v_id}/media", headers=headers, files=files)
    assert res.status_code == 201

    # Update vehicle properties (e.g. mileage, brand, notes)
    update_res = client.put(
        f"/api/v1/vehicles/{v_id}",
        headers=headers,
        json={"current_mileage": 35000, "notes": "Véhicule mis à jour"},
    )
    assert update_res.status_code == 200
    assert update_res.json()["current_mileage"] == 35000.0

    # Verify media still present
    media_list = client.get(f"/api/v1/vehicles/{v_id}/media", headers=headers).json()
    assert any(m["filename"] == "permanent_logo.jpg" for m in media_list)
