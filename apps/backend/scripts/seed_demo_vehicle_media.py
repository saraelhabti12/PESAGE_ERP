import sys
import shutil
import uuid
from pathlib import Path

# Add backend directory to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db.database import SessionLocal
from app.models import Vehicle, VehicleMedia, VehicleMediaType

def seed_vehicle_media():
    db = SessionLocal()
    vehicle = db.query(Vehicle).filter(Vehicle.registration_number == "45892-A-40").first()
    if not vehicle:
        print("Vehicle 45892-A-40 not found!")
        db.close()
        return

    print(f"Seeding media for vehicle {vehicle.id} ({vehicle.registration_number})...")

    # Clean existing media for this vehicle
    db.query(VehicleMedia).filter(VehicleMedia.vehicle_id == vehicle.id).delete()
    db.commit()

    upload_dir = Path("apps/backend/uploads/vehicle_media")
    upload_dir.mkdir(parents=True, exist_ok=True)

    # Find existing JPEG images in upload directory
    existing_files = list(upload_dir.glob("*.jpg")) + list(upload_dir.glob("*.jpeg"))
    if not existing_files:
        print("No existing images found in", upload_dir)
        db.close()
        return

    available_jpegs = [
        (existing_files[0].name, "Face avant - Angle 0°"),
        (existing_files[min(1, len(existing_files)-1)].name, "Profil droit - Angle 90°"),
        (existing_files[min(2, len(existing_files)-1)].name, "Arrière - Angle 180°"),
        (existing_files[min(3, len(existing_files)-1)].name, "Profil gauche - Angle 270°"),
    ]

    for idx, (source_file, caption) in enumerate(available_jpegs, start=1):
        src_path = upload_dir / source_file
        if not src_path.exists():
            print(f"Source file {src_path} not found, skipping")
            continue

        new_filename = f"{uuid.uuid4().hex}{src_path.suffix}"
        dest_path = upload_dir / new_filename
        shutil.copyfile(src_path, dest_path)
        file_size = dest_path.stat().st_size

        media = VehicleMedia(
            vehicle_id=vehicle.id,
            media_type=VehicleMediaType.PHOTO,
            filename=f"master_360_cliche_{idx}{src_path.suffix}",
            stored_filename=new_filename,
            file_path=str(dest_path),
            file_type="image/jpeg",
            file_size=file_size,
            category="360",
            caption=caption,
            is_360=True,
            sequence_order=idx,
            uploaded_by=1,
        )
        db.add(media)
        print(f"Added 360 frame {idx}: {caption} ({file_size} bytes)")

    # Also add 1 standard photo (non-360) for gallery view
    src_std = upload_dir / "642e2b22039d46ecaf2b2d1dfc1bde70.jpg"
    if src_std.exists():
        std_filename = f"{uuid.uuid4().hex}.jpg"
        std_dest = upload_dir / std_filename
        shutil.copyfile(src_std, std_dest)
        std_media = VehicleMedia(
            vehicle_id=vehicle.id,
            media_type=VehicleMediaType.PHOTO,
            filename="master_inspection_face.jpg",
            stored_filename=std_filename,
            file_path=str(std_dest),
            file_type="image/jpeg",
            file_size=std_dest.stat().st_size,
            category="Face avant",
            caption="Vue principale avant lors de l'inspection",
            is_360=False,
            sequence_order=0,
            uploaded_by=1,
        )
        db.add(std_media)
        print("Added standard photo for gallery")

    db.commit()
    count = db.query(VehicleMedia).filter(VehicleMedia.vehicle_id == vehicle.id).count()
    print(f"Total media for vehicle {vehicle.registration_number}: {count}")
    db.close()

if __name__ == "__main__":
    seed_vehicle_media()
