import sys
from pathlib import Path

# Add backend directory to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db.database import SessionLocal
from app.models import Vehicle, VehicleMedia
from app.security.jwt import create_access_token
import httpx

def test_vehicle_media_endpoints():
    db = SessionLocal()
    token = create_access_token({"sub": "admin@example.com"})

    # Query vehicles with media
    media_items = db.query(VehicleMedia).all()
    print(f"Total media items in DB: {len(media_items)}")

    client = httpx.Client(base_url="http://127.0.0.1:8000")

    success_count = 0
    for m in media_items:
        # 1. Test unauthenticated request returns 401
        res_no_auth = client.get(f"/api/v1/vehicles/{m.vehicle_id}/media/{m.id}/file")
        assert res_no_auth.status_code == 401, f"Expected 401 without auth, got {res_no_auth.status_code}"

        # 2. Test authenticated request with token query param
        res_token = client.get(f"/api/v1/vehicles/{m.vehicle_id}/media/{m.id}/file?token={token}")
        assert res_token.status_code == 200, f"Expected 200 with token, got {res_token.status_code}"
        assert len(res_token.content) == m.file_size, f"Size mismatch for media {m.id}"

        # 3. Test HTTP Range request (crucial for video seeking and smooth frame loading)
        res_range = client.get(
            f"/api/v1/vehicles/{m.vehicle_id}/media/{m.id}/file?token={token}",
            headers={"Range": "bytes=0-10"}
        )
        assert res_range.status_code == 206, f"Expected 206 Partial Content, got {res_range.status_code}"
        assert res_range.headers.get("accept-ranges") == "bytes"
        assert len(res_range.content) == 11

        success_count += 1
        print(f"Media {m.id} (Vehicle {m.vehicle_id}, {m.media_type.value}, {m.file_type}): OK, Range: 206 OK")

    print(f"\nAll {success_count} media files verified successfully over HTTP and Range streaming.")
    db.close()

if __name__ == "__main__":
    test_vehicle_media_endpoints()
