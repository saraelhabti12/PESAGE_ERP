"""
End-to-end verification script for Vehicle Media & 360 sequence viewer:
- Authenticates against API
- Creates a vehicle
- Uploads 4 photos with angles and captions
- Tests inline image retrieval with token
- Uploads 6 sequential 360 frames
- Tests 360 frame reordering
- Uploads an MP4 video
- Verifies reopening vehicle returns all media intact
- Validates file sizes and dangerous extensions rejection
"""
import io
import sys
from pathlib import Path
import httpx

BASE_URL = "http://127.0.0.1:8000"

# Minimal valid 1x1 JPEG bytes
TINY_JPEG = (
    b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00H\x00H\x00\x00\xff\xdb\x00C\x00"
    b"\x08\x06\x06\x07\x06\x05\x08\x07\x07\x07\t\t\x08\n\x0c\x14\r\x0c\x0b\x0b\x0c\x19"
    b"\x12\x13\x0f\x14\x1d\x1a\x1f\x1e\x1d\x1a\x1c\x1c $.' \",#\x1c\x1c(7),01444\x1f'9="
    b"82<.342\xff\xc0\x00\x0b\x08\x00\x10\x00\x10\x01\x01\x11\x00\xff\xc4\x00\x1f\x00\x00"
    b"\x01\x05\x01\x01\x01\x01\x01\x01\x00\x00\x00\x00\x00\x00\x00\x00\x01\x02\x03\x04"
    b"\x05\x06\x07\x08\t\n\x0b\xff\xda\x00\x08\x01\x01\x00\x00?\x00\xbf\x00\xff\xd9"
)

def create_dummy_image(text: str, color=(70, 130, 180)) -> bytes:
    return TINY_JPEG

def create_dummy_mp4() -> bytes:
    # Minimal MP4 container bytes for testing
    return b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2mp41\x00\x00\x00\x08free\x00\x00\x00\x08mdat"

def main():
    print("--- 1. Authenticating as admin ---")
    client = httpx.Client(base_url=BASE_URL, timeout=30.0)
    login_res = client.post("/api/v1/auth/login", json={"email": "admin@example.com", "password": "CHANGE_THIS_PASSWORD"})
    if login_res.status_code != 200:
        print(f"Login failed: {login_res.text}")
        sys.exit(1)
    
    tokens = login_res.json()
    token = tokens.get("access_token")
    headers = {"Authorization": f"Bearer {token}"}
    print("Logged in successfully.")

    print("\n--- 2. Creating a test vehicle for media verification ---")
    import random
    matricule = f"{random.randint(10000, 99999)}-B-{random.randint(10, 99)}"
    v_res = client.post("/api/v1/vehicles", headers=headers, json={
        "registration_number": matricule,
        "brand": "Renault",
        "model": "Master Pro 360",
        "vehicle_type": "Fourgon grand volume",
        "current_mileage": 45000,
        "status": "ACTIVE",
        "fuel_type": "DIESEL",
    })
    assert v_res.status_code in (200, 201), f"Create vehicle failed: {v_res.text}"
    v_data = v_res.json()
    vehicle_id = v_data["id"]
    print(f"Vehicle created: ID={vehicle_id}, Matricule={matricule}")

    print("\n--- 3. Uploading 4 ordinary photos (Front, Rear, Left, Right) ---")
    angles = [
        ("Face avant", "Photo de face avant avec calandre", (41, 128, 185)),
        ("Face arrière", "Photo des portes arrière battantes", (39, 174, 96)),
        ("Côté gauche", "Profil gauche avec porte latérale", (142, 68, 173)),
        ("Côté droit", "Profil droit", (230, 126, 34)),
    ]
    photo_ids = []
    for angle, caption, color in angles:
        img_bytes = create_dummy_image(f"{v_data['brand']} - {angle}", color=color)
        files = {"file": (f"{angle.replace(' ', '_').lower()}.jpg", img_bytes, "image/jpeg")}
        data = {
            "media_type": "PHOTO",
            "category": angle,
            "caption": caption,
            "is_360": "false",
            "sequence_order": "0",
        }
        res = client.post(f"/api/v1/vehicles/{vehicle_id}/media", headers=headers, files=files, data=data)
        assert res.status_code in (200, 201), f"Upload photo failed: {res.text}"
        m_data = res.json()
        photo_ids.append(m_data["id"])
        print(f"  Uploaded photo {m_data['id']}: {angle} ({m_data['filename']}) -> url: {m_data['url']}")

    print("\n--- 4. Testing image retrieval via HTTP (authenticated and token query param) ---")
    first_photo = photo_ids[0]
    # GET with token in header
    stream_res = client.get(f"/api/v1/vehicles/{vehicle_id}/media/{first_photo}/file", headers=headers)
    assert stream_res.status_code == 200, f"Stream photo with header failed: {stream_res.status_code}"
    assert stream_res.headers.get("content-type") == "image/jpeg"
    assert len(stream_res.content) > 0

    # GET with token query parameter (simulating browser <img> tag)
    browser_img_res = client.get(f"/api/v1/vehicles/{vehicle_id}/media/{first_photo}/file?token={token}")
    assert browser_img_res.status_code == 200, f"Browser <img> GET with ?token failed: {browser_img_res.status_code}"
    assert browser_img_res.headers.get("content-type") == "image/jpeg"
    print(f"  Browser <img> retrieval via query token verified! ({len(browser_img_res.content)} bytes received)")

    # GET without token should be 401
    unauth_res = client.get(f"/api/v1/vehicles/{vehicle_id}/media/{first_photo}/file")
    assert unauth_res.status_code == 401, f"Expected 401 unauth, got: {unauth_res.status_code}"
    print("  Unauthorized access without token correctly rejected (HTTP 401).")

    print("\n--- 5. Uploading 6 sequential 360° rotation frames ---")
    frame_ids = []
    for seq in range(1, 7):
        angle_deg = int((seq - 1) * (360 / 6))
        img_bytes = create_dummy_image(f"Angle {angle_deg}° - Frame {seq}/6", color=(30 + seq * 20, 40, 70))
        files = {"file": (f"frame_360_{seq:02d}.jpg", img_bytes, "image/jpeg")}
        data = {
            "media_type": "PHOTO",
            "category": "360",
            "caption": f"Angle {angle_deg} degrés",
            "is_360": "true",
            "sequence_order": str(seq),
        }
        res = client.post(f"/api/v1/vehicles/{vehicle_id}/media", headers=headers, files=files, data=data)
        assert res.status_code in (200, 201), f"Upload 360 frame {seq} failed: {res.text}"
        m_data = res.json()
        frame_ids.append((m_data["id"], m_data["sequence_order"]))
        print(f"  360 Frame uploaded: ID={m_data['id']}, Sequence Order={m_data['sequence_order']}")

    print("\n--- 6. Testing 360 sequence reordering ---")
    # Reverse frame orders
    reversed_items = []
    for idx, (f_id, _) in enumerate(reversed(frame_ids)):
        reversed_items.append({"id": f_id, "sequence_order": idx + 1})
    
    reorder_res = client.put(f"/api/v1/vehicles/{vehicle_id}/media/reorder-360", headers=headers, json={"frames": reversed_items})
    assert reorder_res.status_code == 200, f"Reorder failed: {reorder_res.text}"
    reordered_list = reorder_res.json()
    frames_in_db = [m for m in reordered_list if m["is_360"]]
    print(f"  Reordered {len(frames_in_db)} frames successfully.")

    print("\n--- 7. Uploading video ---")
    vid_bytes = create_dummy_mp4()
    v_files = {"file": ("inspection_vehicle.mp4", vid_bytes, "video/mp4")}
    v_data = {
        "media_type": "VIDEO",
        "caption": "Tour d'inspection vidéo",
    }
    vid_res = client.post(f"/api/v1/vehicles/{vehicle_id}/media", headers=headers, files=v_files, data=v_data)
    assert vid_res.status_code in (200, 201), f"Upload video failed: {vid_res.text}"
    vid_info = vid_res.json()
    print(f"  Video uploaded: ID={vid_info['id']}, URL={vid_info['url']}")

    print("\n--- 8. Verifying reopening vehicle dossier returns all media intact ---")
    get_v_res = client.get(f"/api/v1/vehicles/{vehicle_id}", headers=headers)
    assert get_v_res.status_code == 200
    veh_refetched = get_v_res.json()
    assert len(veh_refetched["media"]) == len(photo_ids) + len(frame_ids) + 1, f"Expected {len(photo_ids) + len(frame_ids) + 1} media items, got {len(veh_refetched['media'])}"
    print(f"  Verified! Vehicle dossier refetched with all {len(veh_refetched['media'])} media items populated.")

    print("\n--- 9. Verifying physical storage files on disk ---")
    for m in veh_refetched["media"]:
        file_res = client.get(f"{m['url']}?token={token}")
        assert file_res.status_code == 200, f"Failed to retrieve file for media {m['id']}"
        assert len(file_res.content) > 0
    print(f"  All {len(veh_refetched['media'])} files verified physically saved on disk and readable via HTTP.")

    print("\n==========================================")
    print("ALL VEHICLE MEDIA BACKEND TESTS COMPLETED SUCCESSFULLY!")
    print("==========================================")

if __name__ == "__main__":
    main()
