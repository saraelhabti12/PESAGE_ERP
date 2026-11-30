"""
Vehicle Fleet Maintenance Service
Handles: vehicles, odometer history, maintenance catalog, maintenance plans,
maintenance operations, maintenance parts, fleet dashboard statistics.
"""
import re
import uuid
import shutil
from pathlib import Path
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Tuple
from fastapi import HTTPException, UploadFile, status
from sqlalchemy import func, or_, extract
from sqlalchemy.orm import Session, selectinload

from app.models.employee_model import Employee
from app.models.notification_model import Notification, NotificationType
from app.models.vehicle_model import (
    FuelLog, FuelType, MaintenanceType, Vehicle, VehicleMaintenance, VehicleStatus,
    OdometerReading, OdometerSource,
    VehicleMaintenanceCatalog, VehicleMaintenancePlan,
    VehicleMaintenanceOperation, VehicleMaintenancePart,
    OperationStatus, MaintenanceAlertStatus,
    VehicleMedia, VehicleMediaType,
)
from app.schemas.vehicle_schemas import (
    FuelLogCreate,
    VehicleCreate,
    VehicleMaintenanceCreate,
    VehicleStatistics,
    VehicleUpdate,
    OdometerReadingCreate,
    MaintenanceCatalogCreate,
    MaintenanceCatalogUpdate,
    MaintenancePlanCreate,
    MaintenancePlanUpdate,
    MaintenancePlanRead,
    MaintenanceOperationCreate,
    MaintenanceOperationUpdate,
    FleetDashboardStats,
    VehicleMediaRead,
    VehicleMediaUpdate,
    VehicleMediaReorderItem,
)
from app.services.notification_services import NotificationService

# -------------------------------------------------------
# DEFAULT CATALOG ENTRIES (seeded on first use)
# -------------------------------------------------------
DEFAULT_CATALOG = [
    {"code": "VIDANGE_MOTEUR", "label": "Vidange moteur", "category": "Préventif",
     "default_interval_km": 10000, "default_interval_months": 12,
     "default_alert_km": 1000, "default_alert_days": 30},
    {"code": "FILTRE_HUILE", "label": "Remplacement filtre à huile", "category": "Préventif",
     "default_interval_km": 10000, "default_interval_months": 12,
     "default_alert_km": 1000, "default_alert_days": 30},
    {"code": "FILTRE_AIR", "label": "Filtre à air", "category": "Préventif",
     "default_interval_km": 20000, "default_interval_months": 24},
    {"code": "FILTRE_CARBURANT", "label": "Filtre à carburant", "category": "Préventif",
     "default_interval_km": 30000, "default_interval_months": 24},
    {"code": "FREINS_CONTROLE", "label": "Contrôle des freins", "category": "Sécurité",
     "default_interval_km": 20000, "default_interval_months": 12,
     "default_alert_km": 2000, "default_alert_days": 30},
    {"code": "PLAQUETTES_DISQUES", "label": "Remplacement plaquettes/disques", "category": "Sécurité"},
    {"code": "PNEUMATIQUES", "label": "Pneumatiques", "category": "Sécurité",
     "default_interval_km": 40000, "default_interval_months": 48},
    {"code": "BATTERIE", "label": "Batterie", "category": "Électrique",
     "default_interval_months": 48},
    {"code": "LIQUIDE_REFROIDISSEMENT", "label": "Liquide de refroidissement", "category": "Préventif",
     "default_interval_km": 60000, "default_interval_months": 36},
    {"code": "COURROIE", "label": "Courroie de distribution/accessoires", "category": "Préventif",
     "default_interval_km": 90000, "default_interval_months": 60},
    {"code": "EMBRAYAGE", "label": "Embrayage / Transmission", "category": "Mécanique"},
    {"code": "CONTROLE_TECHNIQUE", "label": "Contrôle technique", "category": "Réglementaire",
     "default_interval_months": 12, "default_alert_days": 30},
    {"code": "REPARATION_MECANIQUE", "label": "Réparation mécanique", "category": "Correctif"},
    {"code": "REPARATION_ELECTRIQUE", "label": "Réparation électrique", "category": "Correctif"},
    {"code": "DIAGNOSTIC", "label": "Diagnostic", "category": "Diagnostic"},
    {"code": "AUTRE", "label": "Autre intervention", "category": "Autre"},
]


def _normalize_registration(reg: str) -> str:
    """Normalize matricule: uppercase, collapse spaces/hyphens for comparison."""
    return re.sub(r"[\s\-]+", "-", reg.strip().upper())


def _compute_plan_status(
    plan: VehicleMaintenancePlan,
    current_odometer: float,
    now: datetime,
) -> dict:
    """
    Compute alert status, next_due_odometer, next_due_date, remaining_km, remaining_days
    for a given plan and current vehicle odometer.
    """
    result = {
        "next_due_odometer": None,
        "next_due_date": None,
        "remaining_km": None,
        "remaining_days": None,
        "alert_status": MaintenanceAlertStatus.UNKNOWN,
        "alert_status_label": "Intervalle non configuré",
    }

    has_km_interval = plan.interval_km is not None and float(plan.interval_km) > 0
    has_time_interval = plan.interval_months is not None and int(plan.interval_months) > 0

    if not has_km_interval and not has_time_interval:
        # Check for manual overrides
        if plan.next_due_odometer_override or plan.next_due_date_override:
            if plan.next_due_odometer_override:
                result["next_due_odometer"] = float(plan.next_due_odometer_override)
                result["remaining_km"] = float(plan.next_due_odometer_override) - current_odometer
            if plan.next_due_date_override:
                result["next_due_date"] = plan.next_due_date_override
                result["remaining_days"] = (plan.next_due_date_override.date() - now.date()).days
        return result

    # --- KM-based calculation ---
    if has_km_interval:
        # No prior service recorded → base at 0 (maintenance is overdue/due)
        last_km = float(plan.last_service_odometer) if plan.last_service_odometer is not None else 0.0
        interval = float(plan.interval_km)
        next_due = last_km + interval
        remaining = next_due - current_odometer
        result["next_due_odometer"] = next_due
        result["remaining_km"] = remaining

    # --- Time-based calculation ---
    if has_time_interval:
        last_date = plan.last_service_date or plan.created_at
        months = int(plan.interval_months)
        # Approximate months with 30 days
        next_date = last_date + timedelta(days=months * 30)
        alert_days = int(plan.alert_days) if plan.alert_days else 30
        remaining_days = (next_date.date() - now.date()).days
        result["next_due_date"] = next_date
        result["remaining_days"] = remaining_days

    # --- Alert Status (worst case wins) ---
    statuses = []

    if has_km_interval:
        remaining_km = result["remaining_km"]
        if remaining_km is not None:
            effective_alert_km = float(plan.alert_km) if plan.alert_km else float(plan.interval_km) * 0.1
            if remaining_km <= 0:
                statuses.append(MaintenanceAlertStatus.DUE)
            elif remaining_km <= effective_alert_km:
                statuses.append(MaintenanceAlertStatus.SOON)
            else:
                statuses.append(MaintenanceAlertStatus.OK)

    if has_time_interval:
        remaining_days = result["remaining_days"]
        if remaining_days is not None:
            alert_days = int(plan.alert_days) if plan.alert_days else 30
            if remaining_days < 0:
                statuses.append(MaintenanceAlertStatus.OVERDUE)
            elif remaining_days <= alert_days:
                statuses.append(MaintenanceAlertStatus.SOON)
            else:
                statuses.append(MaintenanceAlertStatus.OK)

    # Priority: OVERDUE > DUE > SOON > OK
    if MaintenanceAlertStatus.OVERDUE in statuses:
        final_status = MaintenanceAlertStatus.OVERDUE
    elif MaintenanceAlertStatus.DUE in statuses:
        final_status = MaintenanceAlertStatus.DUE
    elif MaintenanceAlertStatus.SOON in statuses:
        final_status = MaintenanceAlertStatus.SOON
    elif statuses:
        final_status = MaintenanceAlertStatus.OK
    else:
        final_status = MaintenanceAlertStatus.UNKNOWN

    labels = {
        MaintenanceAlertStatus.OK: "À jour",
        MaintenanceAlertStatus.SOON: "Bientôt",
        MaintenanceAlertStatus.DUE: "À effectuer",
        MaintenanceAlertStatus.OVERDUE: "En retard",
        MaintenanceAlertStatus.UNKNOWN: "Intervalle non configuré",
    }
    result["alert_status"] = final_status
    result["alert_status_label"] = labels[final_status]
    return result


class VehicleService:
    # ===================================================
    # VEHICLE CRUD
    # ===================================================
    @staticmethod
    def generate_vehicle_code(db: Session) -> str:
        """Generates sequential vehicle code: VH-YYYY-XXXX."""
        now = datetime.now(timezone.utc)
        prefix = f"VH-{now.strftime('%Y')}-"
        count = db.query(func.count(Vehicle.id)).filter(Vehicle.vehicle_code.like(f"{prefix}%")).scalar() or 0
        return f"{prefix}{count + 1:04d}"

    @classmethod
    def create_vehicle(cls, db: Session, data: VehicleCreate) -> Vehicle:
        reg = _normalize_registration(data.registration_number)
        existing_reg = db.query(Vehicle).filter(func.upper(Vehicle.registration_number) == reg).first()
        if existing_reg:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Un véhicule avec l'immatriculation '{reg}' existe déjà.",
            )

        code = data.vehicle_code.strip() if data.vehicle_code and data.vehicle_code.strip() and data.vehicle_code.strip().upper() != "AUTO" else cls.generate_vehicle_code(db)
        existing_code = db.query(Vehicle).filter(Vehicle.vehicle_code == code).first()
        if existing_code:
            count = db.query(func.count(Vehicle.id)).scalar() or 0
            code = f"{code}-{count + 1}"

        if data.default_driver_id:
            driver = db.query(Employee).filter(Employee.id == data.default_driver_id).first()
            if not driver:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Conducteur par défaut introuvable.")
            if not driver.is_active:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Le conducteur sélectionné est inactif.")

        now_utc = datetime.now(timezone.utc)
        vehicle = Vehicle(
            vehicle_code=code,
            registration_number=reg,
            brand=data.brand.strip(),
            model=data.model.strip(),
            vehicle_type=data.vehicle_type.strip() if data.vehicle_type else None,
            year=data.year,
            vin=data.vin.strip().upper() if data.vin else None,
            first_registration_date=data.first_registration_date,
            date_in_service=data.date_in_service,
            engine_capacity=data.engine_capacity.strip() if data.engine_capacity else None,
            current_mileage=float(data.current_mileage),
            last_odometer_date=now_utc if data.current_mileage else None,
            fuel_type=data.fuel_type,
            fuel_capacity=data.fuel_capacity,
            status=data.status,
            default_driver_id=data.default_driver_id,
            insurance_expiry=data.insurance_expiry,
            insurance_reference=data.insurance_reference,
            technical_inspection_expiry=data.technical_inspection_expiry,
            registration_expiry=data.registration_expiry,
            tax_expiry=data.tax_expiry,
            notes=data.notes,
            created_at=now_utc,
            updated_at=now_utc,
        )
        db.add(vehicle)
        db.flush()

        # If initial mileage provided, record it in odometer history
        if float(data.current_mileage) > 0:
            reading = OdometerReading(
                vehicle_id=vehicle.id,
                reading_date=now_utc,
                odometer_km=float(data.current_mileage),
                source=OdometerSource.MANUAL,
                is_correction=False,
                notes="Kilométrage initial à la création du véhicule",
            )
            db.add(reading)

        db.commit()
        db.refresh(vehicle)
        return vehicle

    @classmethod
    def get_vehicle(cls, db: Session, vehicle_id: int) -> Vehicle:
        v = (
            db.query(Vehicle)
            .options(
                selectinload(Vehicle.default_driver),
                selectinload(Vehicle.maintenances).selectinload(VehicleMaintenance.creator),
                selectinload(Vehicle.fuel_logs).selectinload(FuelLog.driver),
                selectinload(Vehicle.fuel_logs).selectinload(FuelLog.creator),
                selectinload(Vehicle.media),
            )
            .filter(Vehicle.id == vehicle_id)
            .first()
        )
        if not v:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Véhicule introuvable.")
        return v

    @classmethod
    def update_vehicle(cls, db: Session, vehicle_id: int, data: VehicleUpdate) -> Vehicle:
        vehicle = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
        if not vehicle:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Véhicule introuvable.")

        update_dict = data.model_dump(exclude_unset=True)

        if "registration_number" in update_dict and update_dict["registration_number"]:
            reg = _normalize_registration(update_dict["registration_number"])
            if reg != vehicle.registration_number:
                existing = db.query(Vehicle).filter(func.upper(Vehicle.registration_number) == reg, Vehicle.id != vehicle_id).first()
                if existing:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=f"Un véhicule avec l'immatriculation '{reg}' existe déjà.",
                    )
                vehicle.registration_number = reg

        if "default_driver_id" in update_dict and update_dict["default_driver_id"]:
            driver = db.query(Employee).filter(Employee.id == update_dict["default_driver_id"]).first()
            if not driver:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Conducteur spécifié introuvable.")
            if not driver.is_active:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Le conducteur sélectionné est inactif.")

        for field, val in update_dict.items():
            if field != "registration_number":
                if isinstance(val, str):
                    val = val.strip()
                setattr(vehicle, field, val)

        vehicle.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(vehicle)
        return vehicle

    @classmethod
    def list_vehicles(
        cls,
        db: Session,
        search: Optional[str] = None,
        brand: Optional[str] = None,
        vehicle_type: Optional[str] = None,
        status_filter: Optional[VehicleStatus] = None,
        fuel_type: Optional[FuelType] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> Tuple[List[Vehicle], int]:
        query = (
            db.query(Vehicle)
            .options(
                selectinload(Vehicle.default_driver),
                selectinload(Vehicle.maintenances),
                selectinload(Vehicle.fuel_logs),
                selectinload(Vehicle.media),
            )
        )

        if search:
            # Normalize search for registration number matching
            s_norm = re.sub(r"[\s\-]+", "", search.strip().upper())
            s = f"%{search.strip()}%"
            query = query.filter(
                or_(
                    Vehicle.vehicle_code.ilike(s),
                    Vehicle.registration_number.ilike(s),
                    func.replace(func.replace(func.upper(Vehicle.registration_number), "-", ""), " ", "").ilike(f"%{s_norm}%"),
                    Vehicle.brand.ilike(s),
                    Vehicle.model.ilike(s),
                    Vehicle.vin.ilike(s),
                    Vehicle.vehicle_type.ilike(s),
                )
            )

        if brand:
            query = query.filter(Vehicle.brand.ilike(f"%{brand.strip()}%"))

        if vehicle_type:
            query = query.filter(Vehicle.vehicle_type.ilike(f"%{vehicle_type.strip()}%"))

        if status_filter:
            query = query.filter(Vehicle.status == status_filter)

        if fuel_type:
            query = query.filter(Vehicle.fuel_type == fuel_type)

        total = query.count()
        items = query.order_by(Vehicle.brand.asc(), Vehicle.model.asc()).offset(skip).limit(limit).all()
        return items, total

    # ===================================================
    # ODOMETER HISTORY
    # ===================================================
    @classmethod
    def add_odometer_reading(
        cls,
        db: Session,
        data: OdometerReadingCreate,
        user_id: Optional[int] = None,
    ) -> OdometerReading:
        vehicle = db.query(Vehicle).filter(Vehicle.id == data.vehicle_id).first()
        if not vehicle:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Véhicule introuvable.")

        new_km = float(data.odometer_km)
        current_km = float(vehicle.current_mileage)

        # Enforce non-decreasing rule unless it's a correction
        if not data.is_correction and new_km < current_km:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Le nouveau kilométrage ({new_km:.0f} km) ne peut pas être inférieur au kilométrage actuel ({current_km:.0f} km). Utilisez une correction si nécessaire.",
            )
        if data.is_correction and not data.correction_reason:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Une raison est obligatoire pour une correction de kilométrage.",
            )

        reading_date = data.reading_date or datetime.now(timezone.utc)

        reading = OdometerReading(
            vehicle_id=vehicle.id,
            reading_date=reading_date,
            odometer_km=new_km,
            source=data.source,
            is_correction=data.is_correction,
            correction_reason=data.correction_reason,
            notes=data.notes,
            recorded_by=user_id,
            created_at=datetime.now(timezone.utc),
        )
        db.add(reading)

        # Update vehicle current mileage if new reading is higher, or if correction
        if new_km > current_km or data.is_correction:
            vehicle.current_mileage = new_km
            vehicle.last_odometer_date = reading_date
            vehicle.updated_at = datetime.now(timezone.utc)

        db.commit()
        db.refresh(reading)
        return reading

    @classmethod
    def list_odometer_readings(
        cls,
        db: Session,
        vehicle_id: int,
        skip: int = 0,
        limit: int = 100,
    ) -> Tuple[List[OdometerReading], int]:
        vehicle = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
        if not vehicle:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Véhicule introuvable.")

        query = (
            db.query(OdometerReading)
            .options(selectinload(OdometerReading.recorder))
            .filter(OdometerReading.vehicle_id == vehicle_id)
        )
        total = query.count()
        items = query.order_by(OdometerReading.reading_date.desc()).offset(skip).limit(limit).all()
        return items, total

    # ===================================================
    # MAINTENANCE CATALOG
    # ===================================================
    @classmethod
    def seed_catalog(cls, db: Session) -> None:
        """Seed default catalog entries if they don't exist."""
        for entry in DEFAULT_CATALOG:
            exists = db.query(VehicleMaintenanceCatalog).filter(
                VehicleMaintenanceCatalog.code == entry["code"]
            ).first()
            if not exists:
                now = datetime.now(timezone.utc)
                cat = VehicleMaintenanceCatalog(
                    code=entry["code"],
                    label=entry["label"],
                    category=entry.get("category"),
                    default_interval_km=entry.get("default_interval_km"),
                    default_interval_months=entry.get("default_interval_months"),
                    default_alert_km=entry.get("default_alert_km"),
                    default_alert_days=entry.get("default_alert_days"),
                    is_active=True,
                    created_at=now,
                    updated_at=now,
                )
                db.add(cat)
        db.commit()

    @classmethod
    def list_catalog(
        cls,
        db: Session,
        include_inactive: bool = False,
    ) -> List[VehicleMaintenanceCatalog]:
        # Auto-seed if empty
        count = db.query(func.count(VehicleMaintenanceCatalog.id)).scalar() or 0
        if count == 0:
            cls.seed_catalog(db)

        query = db.query(VehicleMaintenanceCatalog)
        if not include_inactive:
            query = query.filter(VehicleMaintenanceCatalog.is_active == True)
        return query.order_by(VehicleMaintenanceCatalog.label.asc()).all()

    @classmethod
    def create_catalog_entry(cls, db: Session, data: MaintenanceCatalogCreate) -> VehicleMaintenanceCatalog:
        code = data.code.strip().upper().replace(" ", "_")
        existing = db.query(VehicleMaintenanceCatalog).filter(VehicleMaintenanceCatalog.code == code).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Un type de maintenance avec le code '{code}' existe déjà.",
            )
        now = datetime.now(timezone.utc)
        entry = VehicleMaintenanceCatalog(
            code=code,
            label=data.label.strip(),
            description=data.description,
            category=data.category,
            default_interval_km=data.default_interval_km,
            default_interval_months=data.default_interval_months,
            default_alert_km=data.default_alert_km,
            default_alert_days=data.default_alert_days,
            applicable_vehicle_types=data.applicable_vehicle_types,
            checklist=data.checklist,
            is_active=data.is_active,
            created_at=now,
            updated_at=now,
        )
        db.add(entry)
        db.commit()
        db.refresh(entry)
        return entry

    @classmethod
    def update_catalog_entry(
        cls, db: Session, catalog_id: int, data: MaintenanceCatalogUpdate
    ) -> VehicleMaintenanceCatalog:
        entry = db.query(VehicleMaintenanceCatalog).filter(VehicleMaintenanceCatalog.id == catalog_id).first()
        if not entry:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Type de maintenance introuvable.")
        update_dict = data.model_dump(exclude_unset=True)
        for field, val in update_dict.items():
            setattr(entry, field, val)
        entry.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(entry)
        return entry

    # ===================================================
    # MAINTENANCE PLANS
    # ===================================================
    @classmethod
    def list_plans(cls, db: Session, vehicle_id: int) -> List[VehicleMaintenancePlan]:
        vehicle = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
        if not vehicle:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Véhicule introuvable.")
        plans = (
            db.query(VehicleMaintenancePlan)
            .options(selectinload(VehicleMaintenancePlan.catalog_entry))
            .filter(VehicleMaintenancePlan.vehicle_id == vehicle_id)
            .all()
        )
        return plans

    @classmethod
    def create_or_update_plan(
        cls, db: Session, vehicle_id: int, data: MaintenancePlanCreate
    ) -> VehicleMaintenancePlan:
        vehicle = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
        if not vehicle:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Véhicule introuvable.")

        catalog = db.query(VehicleMaintenanceCatalog).filter(
            VehicleMaintenanceCatalog.id == data.catalog_id
        ).first()
        if not catalog:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Type de maintenance introuvable dans le catalogue.")

        # Upsert
        existing = db.query(VehicleMaintenancePlan).filter(
            VehicleMaintenancePlan.vehicle_id == vehicle_id,
            VehicleMaintenancePlan.catalog_id == data.catalog_id,
        ).first()

        now = datetime.now(timezone.utc)
        if existing:
            existing.interval_km = data.interval_km
            existing.interval_months = data.interval_months
            existing.alert_km = data.alert_km
            existing.alert_days = data.alert_days
            existing.next_due_date_override = data.next_due_date_override
            existing.next_due_odometer_override = data.next_due_odometer_override
            existing.is_active = data.is_active
            existing.notes = data.notes
            existing.updated_at = now
            db.commit()
            db.refresh(existing)
            return existing

        plan = VehicleMaintenancePlan(
            vehicle_id=vehicle_id,
            catalog_id=data.catalog_id,
            interval_km=data.interval_km,
            interval_months=data.interval_months,
            alert_km=data.alert_km,
            alert_days=data.alert_days,
            next_due_date_override=data.next_due_date_override,
            next_due_odometer_override=data.next_due_odometer_override,
            is_active=data.is_active,
            notes=data.notes,
            created_at=now,
            updated_at=now,
        )
        db.add(plan)
        db.commit()
        db.refresh(plan)
        return plan

    @classmethod
    def delete_plan(cls, db: Session, vehicle_id: int, plan_id: int) -> dict:
        plan = db.query(VehicleMaintenancePlan).filter(
            VehicleMaintenancePlan.id == plan_id,
            VehicleMaintenancePlan.vehicle_id == vehicle_id,
        ).first()
        if not plan:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan de maintenance introuvable.")
        db.delete(plan)
        db.commit()
        return {"ok": True}

    @classmethod
    def get_upcoming_maintenance(
        cls, db: Session, vehicle_id: int
    ) -> List[dict]:
        """Returns computed status for every active plan of a vehicle."""
        vehicle = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
        if not vehicle:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Véhicule introuvable.")

        plans = (
            db.query(VehicleMaintenancePlan)
            .options(selectinload(VehicleMaintenancePlan.catalog_entry))
            .filter(
                VehicleMaintenancePlan.vehicle_id == vehicle_id,
                VehicleMaintenancePlan.is_active == True,
            )
            .all()
        )

        now = datetime.now(timezone.utc)
        current_km = float(vehicle.current_mileage)
        result = []

        for plan in plans:
            computed = _compute_plan_status(plan, current_km, now)
            entry = plan.catalog_entry
            result.append({
                "plan_id": plan.id,
                "catalog_id": plan.catalog_id,
                "catalog_code": entry.code if entry else "",
                "catalog_label": entry.label if entry else "",
                "interval_km": float(plan.interval_km) if plan.interval_km else None,
                "interval_months": plan.interval_months,
                "alert_km": float(plan.alert_km) if plan.alert_km else None,
                "alert_days": plan.alert_days,
                "last_service_date": plan.last_service_date,
                "last_service_odometer": float(plan.last_service_odometer) if plan.last_service_odometer else None,
                **computed,
            })

        return result

    # ===================================================
    # MAINTENANCE OPERATIONS
    # ===================================================
    @classmethod
    def add_operation(
        cls,
        db: Session,
        vehicle_id: int,
        data: MaintenanceOperationCreate,
        user_id: int,
    ) -> VehicleMaintenanceOperation:
        vehicle = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
        if not vehicle:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Véhicule introuvable.")

        if data.vehicle_id != vehicle_id:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="vehicle_id mismatch.")

        catalog_entry = None
        if data.catalog_id:
            catalog_entry = db.query(VehicleMaintenanceCatalog).filter(
                VehicleMaintenanceCatalog.id == data.catalog_id
            ).first()
            if not catalog_entry:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Type de maintenance introuvable.")

        # Compute totals
        parts_cost = sum(float(p.quantity) * float(p.unit_price) for p in data.parts) if data.parts else float(data.parts_cost)
        labor_cost = float(data.labor_cost)
        other_cost = float(data.other_cost)
        total_cost = round(labor_cost + parts_cost + other_cost, 2)

        now = datetime.now(timezone.utc)
        op_date = data.operation_date or now
        odometer_km = float(data.odometer_km)

        operation = VehicleMaintenanceOperation(
            vehicle_id=vehicle_id,
            catalog_id=data.catalog_id,
            plan_id=data.plan_id,
            operation_date=op_date,
            odometer_km=odometer_km,
            status=data.status,
            operation_label=data.operation_label.strip(),
            work_order_ref=data.work_order_ref,
            problem_description=data.problem_description,
            diagnosis=data.diagnosis,
            work_performed=data.work_performed,
            garage_name=data.garage_name,
            technician_name=data.technician_name,
            invoice_reference=data.invoice_reference,
            labor_cost=labor_cost,
            parts_cost=parts_cost,
            other_cost=other_cost,
            total_cost=total_cost,
            next_due_odometer=data.next_due_odometer,
            next_due_date=data.next_due_date,
            notes=data.notes,
            created_by=user_id,
            created_at=now,
            updated_at=now,
        )
        db.add(operation)
        db.flush()

        # Add parts
        for p in data.parts:
            qty = float(p.quantity)
            unit_price = float(p.unit_price)
            total_price = round(qty * unit_price, 2)
            part = VehicleMaintenancePart(
                operation_id=operation.id,
                product_id=p.product_id,
                designation=p.designation.strip(),
                reference=p.reference,
                unit=p.unit.strip() if p.unit else None,
                notes=p.notes.strip() if p.notes else None,
                quantity=qty,
                unit_price=unit_price,
                total_price=total_price,
                created_at=now,
            )
            db.add(part)

        # If completed: update odometer + plan
        if data.status == OperationStatus.COMPLETED:
            # Record odometer
            if odometer_km > float(vehicle.current_mileage):
                vehicle.current_mileage = odometer_km
                vehicle.last_odometer_date = op_date
                vehicle.updated_at = now

                odo = OdometerReading(
                    vehicle_id=vehicle_id,
                    reading_date=op_date,
                    odometer_km=odometer_km,
                    source=OdometerSource.MAINTENANCE,
                    is_correction=False,
                    reference_id=operation.id,
                    notes=f"Relevé lors de l'opération: {data.operation_label}",
                    recorded_by=user_id,
                    created_at=now,
                )
                db.add(odo)

            # Update plan last service if linked to a specific plan or catalog entry
            plan = None
            if data.plan_id:
                plan = db.query(VehicleMaintenancePlan).filter(
                    VehicleMaintenancePlan.id == data.plan_id,
                    VehicleMaintenancePlan.vehicle_id == vehicle_id,
                ).first()
            elif data.catalog_id:
                plan = db.query(VehicleMaintenancePlan).filter(
                    VehicleMaintenancePlan.vehicle_id == vehicle_id,
                    VehicleMaintenancePlan.catalog_id == data.catalog_id,
                ).first()

            if plan:
                plan.last_service_date = op_date
                plan.last_service_odometer = odometer_km
                plan.updated_at = now

        db.commit()
        db.refresh(operation)
        return operation

    @classmethod
    def list_operations(
        cls,
        db: Session,
        vehicle_id: int,
        catalog_id: Optional[int] = None,
        status_filter: Optional[OperationStatus] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        year: Optional[int] = None,
        month: Optional[int] = None,
        garage_name: Optional[str] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> Tuple[List[VehicleMaintenanceOperation], int]:
        vehicle = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
        if not vehicle:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Véhicule introuvable.")

        query = (
            db.query(VehicleMaintenanceOperation)
            .options(
                selectinload(VehicleMaintenanceOperation.parts),
                selectinload(VehicleMaintenanceOperation.catalog_entry),
                selectinload(VehicleMaintenanceOperation.creator),
            )
            .filter(VehicleMaintenanceOperation.vehicle_id == vehicle_id)
        )

        if catalog_id:
            query = query.filter(VehicleMaintenanceOperation.catalog_id == catalog_id)
        if status_filter:
            query = query.filter(VehicleMaintenanceOperation.status == status_filter)
        if date_from:
            query = query.filter(VehicleMaintenanceOperation.operation_date >= date_from)
        if date_to:
            query = query.filter(VehicleMaintenanceOperation.operation_date <= date_to)
        if year:
            query = query.filter(extract("year", VehicleMaintenanceOperation.operation_date) == year)
        if month:
            query = query.filter(extract("month", VehicleMaintenanceOperation.operation_date) == month)
        if garage_name:
            query = query.filter(VehicleMaintenanceOperation.garage_name.ilike(f"%{garage_name.strip()}%"))

        total = query.count()
        items = query.order_by(
            VehicleMaintenanceOperation.operation_date.desc(),
            VehicleMaintenanceOperation.id.desc()
        ).offset(skip).limit(limit).all()
        return items, total

    @classmethod
    def get_operation(cls, db: Session, vehicle_id: int, operation_id: int) -> VehicleMaintenanceOperation:
        op = (
            db.query(VehicleMaintenanceOperation)
            .options(
                selectinload(VehicleMaintenanceOperation.parts),
                selectinload(VehicleMaintenanceOperation.catalog_entry),
                selectinload(VehicleMaintenanceOperation.creator),
            )
            .filter(
                VehicleMaintenanceOperation.id == operation_id,
                VehicleMaintenanceOperation.vehicle_id == vehicle_id,
            )
            .first()
        )
        if not op:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Opération de maintenance introuvable.")
        return op

    @classmethod
    def update_operation(
        cls,
        db: Session,
        vehicle_id: int,
        operation_id: int,
        data: MaintenanceOperationUpdate,
        user_id: int,
    ) -> VehicleMaintenanceOperation:
        op = (
            db.query(VehicleMaintenanceOperation)
            .options(
                selectinload(VehicleMaintenanceOperation.parts),
                selectinload(VehicleMaintenanceOperation.catalog_entry),
                selectinload(VehicleMaintenanceOperation.creator),
            )
            .filter(
                VehicleMaintenanceOperation.id == operation_id,
                VehicleMaintenanceOperation.vehicle_id == vehicle_id,
            )
            .first()
        )
        if not op:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Opération de maintenance introuvable.")

        vehicle = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
        now = datetime.now(timezone.utc)

        update_dict = data.model_dump(exclude_unset=True)
        parts_data = update_dict.pop("parts", None)

        for field, val in update_dict.items():
            setattr(op, field, val)

        if parts_data is not None:
            # Delete existing parts
            db.query(VehicleMaintenancePart).filter(
                VehicleMaintenancePart.operation_id == op.id
            ).delete()
            db.flush()

            # Add updated parts
            new_parts_cost = 0.0
            for p in parts_data:
                qty = float(p.get("quantity") or 1.0)
                u_price = float(p.get("unit_price") or 0.0)
                t_price = round(qty * u_price, 2)
                new_parts_cost += t_price
                part = VehicleMaintenancePart(
                    operation_id=op.id,
                    product_id=p.get("product_id"),
                    designation=p["designation"].strip(),
                    reference=p.get("reference"),
                    unit=p.get("unit").strip() if p.get("unit") else None,
                    notes=p.get("notes").strip() if p.get("notes") else None,
                    quantity=qty,
                    unit_price=u_price,
                    total_price=t_price,
                    created_at=now,
                )
                db.add(part)
            op.parts_cost = round(new_parts_cost, 2)

        # Recalculate total if costs changed
        op.total_cost = round(float(op.labor_cost) + float(op.parts_cost) + float(op.other_cost), 2)
        op.updated_at = now

        # If completed: update odometer + plan
        if op.status == OperationStatus.COMPLETED and vehicle:
            op_date = op.operation_date or now
            op_odo = float(op.odometer_km)
            if op_odo > float(vehicle.current_mileage):
                vehicle.current_mileage = op_odo
                vehicle.last_odometer_date = op_date
                vehicle.updated_at = now

                odo = OdometerReading(
                    vehicle_id=vehicle_id,
                    reading_date=op_date,
                    odometer_km=op_odo,
                    source=OdometerSource.MAINTENANCE,
                    is_correction=False,
                    reference_id=op.id,
                    notes=f"Relevé lors de la mise à jour de l'opération: {op.operation_label}",
                    recorded_by=user_id,
                    created_at=now,
                )
                db.add(odo)

            # Update plan last service if linked to a specific plan or catalog entry
            plan = None
            if op.plan_id:
                plan = db.query(VehicleMaintenancePlan).filter(
                    VehicleMaintenancePlan.id == op.plan_id,
                    VehicleMaintenancePlan.vehicle_id == vehicle_id,
                ).first()
            elif op.catalog_id:
                plan = db.query(VehicleMaintenancePlan).filter(
                    VehicleMaintenancePlan.vehicle_id == vehicle_id,
                    VehicleMaintenancePlan.catalog_id == op.catalog_id,
                ).first()

            if plan:
                plan.last_service_date = op_date
                plan.last_service_odometer = op_odo
                plan.updated_at = now

        db.commit()
        db.refresh(op)
        return op

    # ===================================================
    # LEGACY MAINTENANCE RECORDS
    # ===================================================
    @classmethod
    def add_maintenance(cls, db: Session, data: VehicleMaintenanceCreate, user_id: int) -> VehicleMaintenance:
        vehicle = db.query(Vehicle).filter(Vehicle.id == data.vehicle_id).first()
        if not vehicle:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Véhicule introuvable.")

        total_cost = round(float(data.labor_cost) + float(data.parts_cost), 2)
        maint_date = data.maintenance_date or datetime.now(timezone.utc)

        maint = VehicleMaintenance(
            vehicle_id=vehicle.id,
            maintenance_date=maint_date,
            mileage=float(data.mileage),
            maintenance_type=data.maintenance_type,
            description=data.description.strip(),
            supplier=data.supplier.strip() if data.supplier else None,
            labor_cost=float(data.labor_cost),
            parts_cost=float(data.parts_cost),
            total_cost=total_cost,
            next_maintenance_date=data.next_maintenance_date,
            next_maintenance_mileage=data.next_maintenance_mileage,
            notes=data.notes,
            created_by=user_id,
            created_at=datetime.now(timezone.utc),
        )
        db.add(maint)

        if float(data.mileage) > float(vehicle.current_mileage):
            vehicle.current_mileage = float(data.mileage)
            vehicle.updated_at = datetime.now(timezone.utc)

        db.commit()
        db.refresh(maint)
        return maint

    @classmethod
    def list_maintenances(
        cls,
        db: Session,
        vehicle_id: Optional[int] = None,
        maintenance_type: Optional[MaintenanceType] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> Tuple[List[VehicleMaintenance], int]:
        query = (
            db.query(VehicleMaintenance)
            .options(
                selectinload(VehicleMaintenance.vehicle),
                selectinload(VehicleMaintenance.creator),
            )
        )
        if vehicle_id:
            query = query.filter(VehicleMaintenance.vehicle_id == vehicle_id)
        if maintenance_type:
            query = query.filter(VehicleMaintenance.maintenance_type == maintenance_type)
        if date_from:
            query = query.filter(VehicleMaintenance.maintenance_date >= date_from)
        if date_to:
            query = query.filter(VehicleMaintenance.maintenance_date <= date_to)

        total = query.count()
        items = query.order_by(VehicleMaintenance.maintenance_date.desc(), VehicleMaintenance.id.desc()).offset(skip).limit(limit).all()
        return items, total

    # ===================================================
    # FUEL LOGS
    # ===================================================
    @classmethod
    def add_fuel_log(cls, db: Session, data: FuelLogCreate, user_id: int) -> FuelLog:
        vehicle = db.query(Vehicle).filter(Vehicle.id == data.vehicle_id).first()
        if not vehicle:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Véhicule introuvable.")

        liters = float(data.liters)
        price = float(data.price_per_liter)
        total_cost = round(liters * price, 2)
        log_date = data.date or datetime.now(timezone.utc)

        fuel = FuelLog(
            vehicle_id=vehicle.id,
            date=log_date,
            mileage=float(data.mileage),
            liters=liters,
            price_per_liter=price,
            total_cost=total_cost,
            station=data.station.strip() if data.station else None,
            driver_id=data.driver_id or vehicle.default_driver_id,
            notes=data.notes,
            created_by=user_id,
            created_at=datetime.now(timezone.utc),
        )
        db.add(fuel)

        if float(data.mileage) > float(vehicle.current_mileage):
            vehicle.current_mileage = float(data.mileage)
            vehicle.updated_at = datetime.now(timezone.utc)

        db.commit()
        db.refresh(fuel)
        return fuel

    @classmethod
    def list_fuel_logs(
        cls,
        db: Session,
        vehicle_id: Optional[int] = None,
        driver_id: Optional[int] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> Tuple[List[FuelLog], int]:
        query = (
            db.query(FuelLog)
            .options(
                selectinload(FuelLog.vehicle),
                selectinload(FuelLog.driver),
                selectinload(FuelLog.creator),
            )
        )
        if vehicle_id:
            query = query.filter(FuelLog.vehicle_id == vehicle_id)
        if driver_id:
            query = query.filter(FuelLog.driver_id == driver_id)
        if date_from:
            query = query.filter(FuelLog.date >= date_from)
        if date_to:
            query = query.filter(FuelLog.date <= date_to)

        total = query.count()
        items = query.order_by(FuelLog.date.desc(), FuelLog.id.desc()).offset(skip).limit(limit).all()
        return items, total

    # ===================================================
    # FLEET STATISTICS
    # ===================================================
    @classmethod
    def get_vehicle_statistics(cls, db: Session, vehicle_id: Optional[int] = None) -> VehicleStatistics:
        now = datetime.now(timezone.utc)
        start_of_month = datetime(now.year, now.month, 1, tzinfo=timezone.utc)
        start_of_year = datetime(now.year, 1, 1, tzinfo=timezone.utc)

        def _maint_cost(start=None, vid=None):
            q = db.query(func.coalesce(func.sum(VehicleMaintenance.total_cost), 0.0))
            filters = []
            if start:
                filters.append(VehicleMaintenance.maintenance_date >= start)
            if vid:
                filters.append(VehicleMaintenance.vehicle_id == vid)
            return float(q.filter(*filters).scalar() or 0.0)

        def _ops_cost(start=None, vid=None):
            q = db.query(func.coalesce(func.sum(VehicleMaintenanceOperation.total_cost), 0.0)).filter(
                VehicleMaintenanceOperation.status == OperationStatus.COMPLETED
            )
            filters = []
            if start:
                filters.append(VehicleMaintenanceOperation.operation_date >= start)
            if vid:
                filters.append(VehicleMaintenanceOperation.vehicle_id == vid)
            return float(q.filter(*filters).scalar() or 0.0)

        def _fuel_cost(start=None, vid=None):
            q = db.query(func.coalesce(func.sum(FuelLog.total_cost), 0.0))
            filters = []
            if start:
                filters.append(FuelLog.date >= start)
            if vid:
                filters.append(FuelLog.vehicle_id == vid)
            return float(q.filter(*filters).scalar() or 0.0)

        vid = vehicle_id
        m_month = _maint_cost(start_of_month, vid) + _ops_cost(start_of_month, vid)
        m_year = _maint_cost(start_of_year, vid) + _ops_cost(start_of_year, vid)
        m_total = _maint_cost(vid=vid) + _ops_cost(vid=vid)
        f_month = _fuel_cost(start_of_month, vid)
        f_year = _fuel_cost(start_of_year, vid)
        f_total = _fuel_cost(vid=vid)

        total_km = 0.0
        if vid:
            v = db.query(Vehicle).filter(Vehicle.id == vid).first()
            if v:
                total_km = float(v.current_mileage)
        else:
            total_km = float(db.query(func.coalesce(func.sum(Vehicle.current_mileage), 0.0)).scalar() or 0.0)

        total_expenses = round(m_total + f_total, 2)
        cost_per_km = round(total_expenses / total_km, 3) if total_km > 0 and total_expenses > 0 else None

        return VehicleStatistics(
            fuel_cost_month=round(f_month, 2),
            maintenance_cost_month=round(m_month, 2),
            fuel_cost_year=round(f_year, 2),
            maintenance_cost_year=round(m_year, 2),
            total_vehicle_expenses=total_expenses,
            total_kilometers=round(total_km, 2),
            cost_per_km=cost_per_km,
        )

    @classmethod
    def get_fleet_dashboard(cls, db: Session) -> FleetDashboardStats:
        now = datetime.now(timezone.utc)
        start_of_month = datetime(now.year, now.month, 1, tzinfo=timezone.utc)
        start_of_year = datetime(now.year, 1, 1, tzinfo=timezone.utc)

        total_vehicles = db.query(func.count(Vehicle.id)).scalar() or 0
        active_vehicles = db.query(func.count(Vehicle.id)).filter(Vehicle.status == VehicleStatus.ACTIVE).scalar() or 0
        in_maintenance = db.query(func.count(Vehicle.id)).filter(Vehicle.status == VehicleStatus.MAINTENANCE).scalar() or 0
        decommissioned = db.query(func.count(Vehicle.id)).filter(Vehicle.status == VehicleStatus.DECOMMISSIONED).scalar() or 0

        # Upcoming maintenance alerts
        all_plans = (
            db.query(VehicleMaintenancePlan)
            .options(selectinload(VehicleMaintenancePlan.vehicle), selectinload(VehicleMaintenancePlan.catalog_entry))
            .filter(VehicleMaintenancePlan.is_active == True)
            .all()
        )

        due_soon = 0
        overdue = 0
        seen_vehicle_plan = set()

        for plan in all_plans:
            key = (plan.vehicle_id, plan.catalog_id)
            if key in seen_vehicle_plan:
                continue
            seen_vehicle_plan.add(key)

            vehicle = plan.vehicle
            if not vehicle or vehicle.status == VehicleStatus.DECOMMISSIONED:
                continue

            current_km = float(vehicle.current_mileage)
            computed = _compute_plan_status(plan, current_km, now)
            if computed["alert_status"] == MaintenanceAlertStatus.OVERDUE:
                overdue += 1
            elif computed["alert_status"] in (MaintenanceAlertStatus.DUE, MaintenanceAlertStatus.SOON):
                due_soon += 1

        services_this_month = (
            db.query(func.count(VehicleMaintenanceOperation.id))
            .filter(
                VehicleMaintenanceOperation.status == OperationStatus.COMPLETED,
                VehicleMaintenanceOperation.operation_date >= start_of_month,
            )
            .scalar() or 0
        )

        maint_spend_month = float(
            db.query(func.coalesce(func.sum(VehicleMaintenanceOperation.total_cost), 0.0))
            .filter(
                VehicleMaintenanceOperation.status == OperationStatus.COMPLETED,
                VehicleMaintenanceOperation.operation_date >= start_of_month,
            )
            .scalar() or 0.0
        )
        # Also include legacy
        maint_spend_month += float(
            db.query(func.coalesce(func.sum(VehicleMaintenance.total_cost), 0.0))
            .filter(VehicleMaintenance.maintenance_date >= start_of_month)
            .scalar() or 0.0
        )

        maint_spend_year = float(
            db.query(func.coalesce(func.sum(VehicleMaintenanceOperation.total_cost), 0.0))
            .filter(
                VehicleMaintenanceOperation.status == OperationStatus.COMPLETED,
                VehicleMaintenanceOperation.operation_date >= start_of_year,
            )
            .scalar() or 0.0
        )
        maint_spend_year += float(
            db.query(func.coalesce(func.sum(VehicleMaintenance.total_cost), 0.0))
            .filter(VehicleMaintenance.maintenance_date >= start_of_year)
            .scalar() or 0.0
        )

        fuel_spend_month = float(
            db.query(func.coalesce(func.sum(FuelLog.total_cost), 0.0))
            .filter(FuelLog.date >= start_of_month)
            .scalar() or 0.0
        )

        return FleetDashboardStats(
            total_vehicles=total_vehicles,
            active_vehicles=active_vehicles,
            in_maintenance=in_maintenance,
            decommissioned=decommissioned,
            maintenance_due_soon=due_soon,
            maintenance_overdue=overdue,
            services_this_month=services_this_month,
            maintenance_spend_this_month=round(maint_spend_month, 2),
            maintenance_spend_this_year=round(maint_spend_year, 2),
            fuel_spend_this_month=round(fuel_spend_month, 2),
            total_fleet_spend_this_month=round(maint_spend_month + fuel_spend_month, 2),
        )

    @classmethod
    def check_and_notify_expiring_documents(cls, db: Session) -> dict:
        """Idempotent scheduled alerts for vehicle document expirations within 15 days."""
        now = datetime.now(timezone.utc)
        today = now.date()

        vehicles = db.query(Vehicle).filter(Vehicle.status != VehicleStatus.DECOMMISSIONED).all()
        alerts_created = 0

        for v in vehicles:
            docs = [
                ("Assurance", v.insurance_expiry),
                ("Visite technique", v.technical_inspection_expiry),
                ("Taxe / Vignette", v.tax_expiry),
            ]
            for label, exp_date in docs:
                if exp_date:
                    days_diff = (exp_date.date() - today).days
                    if 0 <= days_diff <= 15:
                        msg = f"{label} du véhicule {v.brand} {v.model} ({v.registration_number}) expire dans {days_diff} jour(s) ({exp_date.date().strftime('%d/%m/%Y')})."
                        exists = db.query(Notification).filter(
                            Notification.message == msg,
                            func.date(Notification.created_at) == today,
                        ).first()
                        if not exists:
                            NotificationService.create_notification(
                                db=db,
                                title=f"Expiration {label} véhicule",
                                message=msg,
                                type=NotificationType.WARNING,
                                user_id=None,
                                link="/vehicules",
                            )
                            alerts_created += 1

        return {"status": "ok", "alerts_created": alerts_created, "vehicles_checked": len(vehicles)}

    # ============================================================
    # VEHICLE MEDIA (PHOTOS, VIDEOS, 360° SEQUENCES)
    # ============================================================
    @staticmethod
    def media_to_read(media: VehicleMedia) -> VehicleMediaRead:
        uploader_name = None
        if media.uploader:
            uploader_name = f"{media.uploader.first_name} {media.uploader.last_name}".strip()
        return VehicleMediaRead(
            id=media.id,
            vehicle_id=media.vehicle_id,
            media_type=media.media_type,
            filename=media.filename,
            stored_filename=media.stored_filename,
            file_type=media.file_type,
            file_size=media.file_size,
            category=media.category,
            caption=media.caption,
            is_360=media.is_360,
            sequence_order=media.sequence_order,
            uploaded_by=media.uploaded_by,
            uploader_name=uploader_name,
            created_at=media.created_at,
            updated_at=media.updated_at,
            url=f"/api/v1/vehicles/{media.vehicle_id}/media/{media.id}/file",
            download_url=f"/api/v1/vehicles/{media.vehicle_id}/media/{media.id}/download",
            thumbnail_url=f"/api/v1/vehicles/{media.vehicle_id}/media/{media.id}/file",
        )

    @classmethod
    def upload_media(
        cls,
        db: Session,
        vehicle_id: int,
        file: UploadFile,
        media_type: Optional[VehicleMediaType] = None,
        category: Optional[str] = None,
        caption: Optional[str] = None,
        is_360: bool = False,
        sequence_order: int = 0,
        user_id: Optional[int] = None,
    ) -> VehicleMedia:
        # 1. Verify vehicle exists
        vehicle = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
        if not vehicle:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Véhicule introuvable.")

        if not file.filename:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Nom de fichier invalide.")

        original_name = Path(file.filename).name
        ext = Path(original_name).suffix.lower()

        # Security check: Disallow dangerous executable extensions
        dangerous_extensions = {".exe", ".bat", ".cmd", ".sh", ".php", ".py", ".pl", ".js", ".vbs", ".msi", ".dll", ".so"}
        if ext in dangerous_extensions:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Type de fichier dangereux ou non autorisé pour des raisons de sécurité.",
            )

        content_type = (file.content_type or "").lower()

        # Auto-detect media type if not explicitly supplied
        if not media_type:
            if ext in {".mp4", ".webm", ".mov"} or "video/" in content_type:
                media_type = VehicleMediaType.VIDEO
            elif ext in {".jpg", ".jpeg", ".png", ".webp", ".avif"} or "image/" in content_type:
                media_type = VehicleMediaType.PHOTO
            else:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Format de fichier non pris en charge ({ext}). Veuillez téléverser des photos (JPG, PNG, WebP) ou des vidéos (MP4, WebM).",
                )

        # Validate MIME and extension according to type
        if media_type == VehicleMediaType.PHOTO:
            allowed_photo_exts = {".jpg", ".jpeg", ".png", ".webp", ".avif"}
            if ext not in allowed_photo_exts:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Extension photo non autorisée ({ext}). Formats acceptés : JPG, JPEG, PNG, WEBP, AVIF.",
                )
            max_size = 15 * 1024 * 1024  # 15 MB
            limit_mb = 15
        else:
            allowed_video_exts = {".mp4", ".webm", ".mov"}
            if ext not in allowed_video_exts:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Extension vidéo non autorisée ({ext}). Formats acceptés : MP4, WEBM.",
                )
            max_size = 100 * 1024 * 1024  # 100 MB
            limit_mb = 100

        # Create target storage folder
        media_upload_dir = Path("uploads/vehicle_media")
        media_upload_dir.mkdir(parents=True, exist_ok=True)

        safe_filename = f"{uuid.uuid4().hex}{ext}"
        target_path = media_upload_dir / safe_filename

        try:
            with open(target_path, "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)
            file_size = target_path.stat().st_size
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Erreur d'écriture sur le serveur: {str(e)}",
            )

        if file_size > max_size:
            target_path.unlink(missing_ok=True)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"La taille du fichier ({round(file_size / (1024 * 1024), 1)} Mo) dépasse la limite autorisée de {limit_mb} Mo.",
            )

        # Auto-sequence 360 frames if needed
        if is_360 and sequence_order == 0:
            max_seq = (
                db.query(func.coalesce(func.max(VehicleMedia.sequence_order), 0))
                .filter(VehicleMedia.vehicle_id == vehicle_id, VehicleMedia.is_360 == True)
                .scalar() or 0
            )
            sequence_order = max_seq + 1

        media = VehicleMedia(
            vehicle_id=vehicle_id,
            media_type=media_type,
            filename=original_name,
            stored_filename=safe_filename,
            file_path=str(target_path),
            file_type=content_type or ("video/mp4" if media_type == VehicleMediaType.VIDEO else "image/jpeg"),
            file_size=file_size,
            category=category.strip() if category else None,
            caption=caption.strip() if caption else None,
            is_360=is_360,
            sequence_order=sequence_order,
            uploaded_by=user_id,
        )
        db.add(media)
        db.commit()
        db.refresh(media)
        return media

    @classmethod
    def list_media(cls, db: Session, vehicle_id: int) -> List[VehicleMedia]:
        return (
            db.query(VehicleMedia)
            .options(selectinload(VehicleMedia.uploader))
            .filter(VehicleMedia.vehicle_id == vehicle_id)
            .order_by(
                VehicleMedia.is_360.desc(),
                VehicleMedia.sequence_order.asc(),
                VehicleMedia.created_at.asc(),
                VehicleMedia.id.asc(),
            )
            .all()
        )

    @classmethod
    def get_media(cls, db: Session, vehicle_id: int, media_id: int) -> VehicleMedia:
        media = (
            db.query(VehicleMedia)
            .options(selectinload(VehicleMedia.uploader))
            .filter(VehicleMedia.vehicle_id == vehicle_id, VehicleMedia.id == media_id)
            .first()
        )
        if not media:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Média introuvable pour ce véhicule.",
            )
        return media

    @classmethod
    def update_media(
        cls,
        db: Session,
        vehicle_id: int,
        media_id: int,
        data: VehicleMediaUpdate,
    ) -> VehicleMedia:
        media = cls.get_media(db=db, vehicle_id=vehicle_id, media_id=media_id)
        if data.category is not None:
            media.category = data.category.strip() if data.category else None
        if data.caption is not None:
            media.caption = data.caption.strip() if data.caption else None
        if data.is_360 is not None:
            media.is_360 = data.is_360
        if data.sequence_order is not None:
            media.sequence_order = data.sequence_order

        db.commit()
        db.refresh(media)
        return media

    @classmethod
    def reorder_360_frames(
        cls,
        db: Session,
        vehicle_id: int,
        frames: List[VehicleMediaReorderItem],
    ) -> List[VehicleMedia]:
        for item in frames:
            media = db.query(VehicleMedia).filter(
                VehicleMedia.vehicle_id == vehicle_id,
                VehicleMedia.id == item.id,
            ).first()
            if media:
                media.sequence_order = item.sequence_order
                media.is_360 = True
        db.commit()
        return cls.list_media(db=db, vehicle_id=vehicle_id)

    @classmethod
    def delete_media(cls, db: Session, vehicle_id: int, media_id: int) -> None:
        media = cls.get_media(db=db, vehicle_id=vehicle_id, media_id=media_id)
        try:
            p = Path(media.file_path)
            if p.exists():
                p.unlink()
        except Exception:
            pass

        db.delete(media)
        db.commit()

