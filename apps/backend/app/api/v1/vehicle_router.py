from datetime import datetime
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile, status
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.user_model import User
from app.models.vehicle_model import FuelType, MaintenanceType, VehicleStatus, OperationStatus, VehicleMediaType
from app.schemas.vehicle_schemas import (
    FuelLogCreate,
    FuelLogRead,
    VehicleCreate,
    VehicleMaintenanceCreate,
    VehicleMaintenanceRead,
    VehicleRead,
    VehicleStatistics,
    VehicleUpdate,
    OdometerReadingCreate,
    OdometerReadingRead,
    MaintenanceCatalogCreate,
    MaintenanceCatalogUpdate,
    MaintenanceCatalogRead,
    MaintenancePlanCreate,
    MaintenancePlanRead,
    MaintenanceOperationCreate,
    MaintenanceOperationUpdate,
    MaintenanceOperationRead,
    FleetDashboardStats,
    VehicleMediaRead,
    VehicleMediaUpdate,
    VehicleMediaReorderRequest,
)
from app.security.deps import get_current_user, require_any_permission, require_permission, security
from app.security.jwt import decode_token
from app.services.vehicle_services import VehicleService

router = APIRouter(prefix="/vehicles", tags=["Vehicles & Fleet"])


# ============================================================
# STATIC / COLLECTION ENDPOINTS (declared before {vehicle_id})
# ============================================================

@router.get(
    "/next-code",
    response_model=dict,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_any_permission("vehicles.view", "vehicles.create", "stock.view"))],
)
def get_next_vehicle_code(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_any_permission("vehicles.view", "vehicles.create", "stock.view")),
):
    """Returns preview of the next automatically generated vehicle code."""
    return {"code": VehicleService.generate_vehicle_code(db)}


@router.get(
    "/stats",
    response_model=VehicleStatistics,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_any_permission("vehicles.view", "stock.view"))],
)
@router.get(
    "/statistics",
    response_model=VehicleStatistics,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_any_permission("vehicles.view", "stock.view"))],
)
def get_vehicle_statistics(
    vehicle_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_any_permission("vehicles.view", "stock.view")),
):
    """Retrieves real fleet statistics: fuel costs, maintenance costs, mileage, cost per km."""
    return VehicleService.get_vehicle_statistics(db=db, vehicle_id=vehicle_id)


@router.get(
    "/fleet/dashboard",
    response_model=FleetDashboardStats,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_any_permission("vehicles.view", "stock.view"))],
)
def get_fleet_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_any_permission("vehicles.view", "stock.view")),
):
    """Returns real-time fleet dashboard metrics."""
    return VehicleService.get_fleet_dashboard(db=db)


@router.post(
    "/check-expirations",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_permission("stock.view"))],
)
def check_vehicle_expirations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Triggers verification of expiring vehicle documents and dispatches notifications."""
    return VehicleService.check_and_notify_expiring_documents(db=db)


# ============================================================
# MAINTENANCE CATALOG ENDPOINTS
# ============================================================

@router.get(
    "/maintenance-catalog",
    response_model=List[MaintenanceCatalogRead],
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_permission("stock.view"))],
)
def list_maintenance_catalog(
    include_inactive: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("stock.view")),
):
    """Returns all maintenance operation types from the catalogue."""
    return VehicleService.list_catalog(db=db, include_inactive=include_inactive)


@router.post(
    "/maintenance-catalog",
    response_model=MaintenanceCatalogRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("stock.manage"))],
)
def create_catalog_entry(
    data: MaintenanceCatalogCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("stock.manage")),
):
    """Creates a new maintenance operation type in the catalogue."""
    return VehicleService.create_catalog_entry(db=db, data=data)


@router.put(
    "/maintenance-catalog/{catalog_id}",
    response_model=MaintenanceCatalogRead,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_permission("stock.manage"))],
)
def update_catalog_entry(
    catalog_id: int,
    data: MaintenanceCatalogUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("stock.manage")),
):
    """Updates a maintenance catalogue entry."""
    return VehicleService.update_catalog_entry(db=db, catalog_id=catalog_id, data=data)


# ============================================================
# FLEET-WIDE MAINTENANCE & FUEL LIST ENDPOINTS
# ============================================================

@router.get(
    "/maintenances",
    response_model=List[VehicleMaintenanceRead],
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_permission("stock.view"))],
)
@router.get(
    "/maintenances/all",
    response_model=List[VehicleMaintenanceRead],
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_permission("stock.view"))],
)
def list_maintenances(
    vehicle_id: Optional[int] = Query(None),
    maintenance_type: Optional[MaintenanceType] = Query(None),
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("stock.view")),
):
    """Lists legacy maintenance records across the fleet."""
    skip = (page - 1) * size
    items, _ = VehicleService.list_maintenances(
        db=db,
        vehicle_id=vehicle_id,
        maintenance_type=maintenance_type,
        date_from=date_from,
        date_to=date_to,
        skip=skip,
        limit=size,
    )
    return items


@router.post(
    "/maintenances",
    response_model=VehicleMaintenanceRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("stock.manage"))],
)
def add_maintenance(
    data: VehicleMaintenanceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Records a legacy maintenance/repair intervention."""
    return VehicleService.add_maintenance(db=db, data=data, user_id=current_user.id)


@router.get(
    "/fuel-logs",
    response_model=List[FuelLogRead],
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_permission("stock.view"))],
)
@router.get(
    "/fuel/all",
    response_model=List[FuelLogRead],
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_permission("stock.view"))],
)
@router.get(
    "/fuel",
    response_model=List[FuelLogRead],
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_permission("stock.view"))],
)
def list_fuel_logs(
    vehicle_id: Optional[int] = Query(None),
    driver_id: Optional[int] = Query(None),
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("stock.view")),
):
    """Lists fuel logs across the fleet."""
    skip = (page - 1) * size
    items, _ = VehicleService.list_fuel_logs(
        db=db,
        vehicle_id=vehicle_id,
        driver_id=driver_id,
        date_from=date_from,
        date_to=date_to,
        skip=skip,
        limit=size,
    )
    return items


@router.post(
    "/fuel-logs",
    response_model=FuelLogRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("stock.manage"))],
)
@router.post(
    "/fuel",
    response_model=FuelLogRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("stock.manage"))],
)
def add_fuel_log(
    data: FuelLogCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Logs a fuel refueling ticket."""
    return VehicleService.add_fuel_log(db=db, data=data, user_id=current_user.id)


# ============================================================
# VEHICLE COLLECTION ENDPOINTS
# ============================================================

@router.get(
    "",
    response_model=List[VehicleRead],
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(get_current_user)],
)
def list_vehicles(
    search: Optional[str] = Query(None),
    brand: Optional[str] = Query(None),
    vehicle_type: Optional[str] = Query(None),
    status_filter: Optional[VehicleStatus] = Query(None, alias="status"),
    fuel_type: Optional[FuelType] = Query(None),
    page: int = Query(1, ge=1),
    size: int = Query(200, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Lists vehicles with search by matricule, brand, model, VIN and type filters."""
    skip = (page - 1) * size
    items, _ = VehicleService.list_vehicles(
        db=db,
        search=search,
        brand=brand,
        vehicle_type=vehicle_type,
        status_filter=status_filter,
        fuel_type=fuel_type,
        skip=skip,
        limit=size,
    )
    return items


@router.post(
    "",
    response_model=VehicleRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("stock.manage"))],
)
def create_vehicle(
    data: VehicleCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Registers a new vehicle."""
    return VehicleService.create_vehicle(db=db, data=data)


# ============================================================
# PER-VEHICLE ENDPOINTS (declared AFTER static routes)
# ============================================================

@router.get(
    "/{vehicle_id}",
    response_model=VehicleRead,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_permission("stock.view"))],
)
def get_vehicle(
    vehicle_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("stock.view")),
):
    """Retrieves a single vehicle with complete maintenance history and fuel logs."""
    return VehicleService.get_vehicle(db=db, vehicle_id=vehicle_id)


@router.put(
    "/{vehicle_id}",
    response_model=VehicleRead,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_permission("stock.manage"))],
)
def update_vehicle(
    vehicle_id: int,
    data: VehicleUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("stock.manage")),
):
    """Updates vehicle specifications, driver assignment, or document expiry dates."""
    return VehicleService.update_vehicle(db=db, vehicle_id=vehicle_id, data=data)


# --- Odometer ---

@router.get(
    "/{vehicle_id}/odometer",
    response_model=List[OdometerReadingRead],
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_permission("stock.view"))],
)
def list_odometer_readings(
    vehicle_id: int,
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("stock.view")),
):
    """Returns chronological odometer reading history for a vehicle."""
    skip = (page - 1) * size
    items, _ = VehicleService.list_odometer_readings(db=db, vehicle_id=vehicle_id, skip=skip, limit=size)
    return items


@router.post(
    "/{vehicle_id}/odometer",
    response_model=OdometerReadingRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("stock.manage"))],
)
def add_odometer_reading(
    vehicle_id: int,
    data: OdometerReadingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Records a new odometer reading. Rejects readings lower than current unless marked as correction."""
    # Force vehicle_id from path
    data_dict = data.model_dump()
    data_dict["vehicle_id"] = vehicle_id
    normalized = OdometerReadingCreate(**data_dict)
    return VehicleService.add_odometer_reading(db=db, data=normalized, user_id=current_user.id)


# --- Maintenance Plans ---

@router.get(
    "/{vehicle_id}/plans",
    response_model=List[MaintenancePlanRead],
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_permission("stock.view"))],
)
def list_plans(
    vehicle_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("stock.view")),
):
    """Lists configured maintenance plans for a vehicle."""
    from datetime import timezone
    now = datetime.now(timezone.utc)

    # Reload vehicle to get current mileage
    from app.models.vehicle_model import Vehicle
    vehicle = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
    if not vehicle:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Véhicule introuvable.")

    plans = VehicleService.list_plans(db=db, vehicle_id=vehicle_id)
    from app.services.vehicle_services import _compute_plan_status
    from app.models.vehicle_model import MaintenanceAlertStatus

    result = []
    for plan in plans:
        computed = _compute_plan_status(plan, float(vehicle.current_mileage), now)
        plan_dict = {
            "id": plan.id,
            "vehicle_id": plan.vehicle_id,
            "catalog_id": plan.catalog_id,
            "interval_km": float(plan.interval_km) if plan.interval_km else None,
            "interval_months": plan.interval_months,
            "alert_km": float(plan.alert_km) if plan.alert_km else None,
            "alert_days": plan.alert_days,
            "last_service_date": plan.last_service_date,
            "last_service_odometer": float(plan.last_service_odometer) if plan.last_service_odometer else None,
            "next_due_date_override": plan.next_due_date_override,
            "next_due_odometer_override": float(plan.next_due_odometer_override) if plan.next_due_odometer_override else None,
            "is_active": plan.is_active,
            "notes": plan.notes,
            "created_at": plan.created_at,
            "updated_at": plan.updated_at,
            "catalog_entry": {
                "id": plan.catalog_entry.id,
                "code": plan.catalog_entry.code,
                "label": plan.catalog_entry.label,
                "description": plan.catalog_entry.description,
                "category": plan.catalog_entry.category,
                "default_interval_km": float(plan.catalog_entry.default_interval_km) if plan.catalog_entry.default_interval_km else None,
                "default_interval_months": plan.catalog_entry.default_interval_months,
                "default_alert_km": float(plan.catalog_entry.default_alert_km) if plan.catalog_entry.default_alert_km else None,
                "default_alert_days": plan.catalog_entry.default_alert_days,
                "applicable_vehicle_types": plan.catalog_entry.applicable_vehicle_types,
                "checklist": plan.catalog_entry.checklist,
                "is_active": plan.catalog_entry.is_active,
                "created_at": plan.catalog_entry.created_at,
                "updated_at": plan.catalog_entry.updated_at,
            } if plan.catalog_entry else None,
            **computed,
        }
        result.append(MaintenancePlanRead(**plan_dict))
    return result


@router.post(
    "/{vehicle_id}/plans",
    response_model=MaintenancePlanRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("stock.manage"))],
)
def create_or_update_plan(
    vehicle_id: int,
    data: MaintenancePlanCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("stock.manage")),
):
    """Creates or updates a maintenance plan for a vehicle/catalog combination."""
    data_dict = data.model_dump()
    data_dict["vehicle_id"] = vehicle_id
    normalized = MaintenancePlanCreate(**data_dict)
    plan = VehicleService.create_or_update_plan(db=db, vehicle_id=vehicle_id, data=normalized)

    from datetime import timezone
    now = datetime.now(timezone.utc)
    from app.models.vehicle_model import Vehicle
    vehicle = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
    from app.services.vehicle_services import _compute_plan_status
    computed = _compute_plan_status(plan, float(vehicle.current_mileage) if vehicle else 0, now)

    return MaintenancePlanRead(
        id=plan.id,
        vehicle_id=plan.vehicle_id,
        catalog_id=plan.catalog_id,
        interval_km=float(plan.interval_km) if plan.interval_km else None,
        interval_months=plan.interval_months,
        alert_km=float(plan.alert_km) if plan.alert_km else None,
        alert_days=plan.alert_days,
        last_service_date=plan.last_service_date,
        last_service_odometer=float(plan.last_service_odometer) if plan.last_service_odometer else None,
        next_due_date_override=plan.next_due_date_override,
        next_due_odometer_override=float(plan.next_due_odometer_override) if plan.next_due_odometer_override else None,
        is_active=plan.is_active,
        notes=plan.notes,
        created_at=plan.created_at,
        updated_at=plan.updated_at,
        catalog_entry={
            "id": plan.catalog_entry.id,
            "code": plan.catalog_entry.code,
            "label": plan.catalog_entry.label,
            "description": plan.catalog_entry.description,
            "category": plan.catalog_entry.category,
            "default_interval_km": float(plan.catalog_entry.default_interval_km) if plan.catalog_entry.default_interval_km else None,
            "default_interval_months": plan.catalog_entry.default_interval_months,
            "default_alert_km": float(plan.catalog_entry.default_alert_km) if plan.catalog_entry.default_alert_km else None,
            "default_alert_days": plan.catalog_entry.default_alert_days,
            "applicable_vehicle_types": plan.catalog_entry.applicable_vehicle_types,
            "checklist": plan.catalog_entry.checklist,
            "is_active": plan.catalog_entry.is_active,
            "created_at": plan.catalog_entry.created_at,
            "updated_at": plan.catalog_entry.updated_at,
        } if plan.catalog_entry else None,
        **computed,
    )


@router.delete(
    "/{vehicle_id}/plans/{plan_id}",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_permission("stock.manage"))],
)
def delete_plan(
    vehicle_id: int,
    plan_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("stock.manage")),
):
    """Removes a maintenance plan for a vehicle."""
    return VehicleService.delete_plan(db=db, vehicle_id=vehicle_id, plan_id=plan_id)


# --- Upcoming Maintenance ---

@router.get(
    "/{vehicle_id}/upcoming",
    response_model=List[dict],
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_permission("stock.view"))],
)
def get_upcoming_maintenance(
    vehicle_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("stock.view")),
):
    """Calculates upcoming maintenance status for all configured plans."""
    return VehicleService.get_upcoming_maintenance(db=db, vehicle_id=vehicle_id)


# --- Maintenance Operations ---

@router.get(
    "/{vehicle_id}/operations",
    response_model=List[MaintenanceOperationRead],
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_permission("stock.view"))],
)
def list_operations(
    vehicle_id: int,
    catalog_id: Optional[int] = Query(None),
    op_status: Optional[OperationStatus] = Query(None, alias="status"),
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    year: Optional[int] = Query(None),
    month: Optional[int] = Query(None),
    garage_name: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    size: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("stock.view")),
):
    """Returns maintenance operation history for a vehicle. Filterable by type, date, garage."""
    skip = (page - 1) * size
    items, _ = VehicleService.list_operations(
        db=db,
        vehicle_id=vehicle_id,
        catalog_id=catalog_id,
        status_filter=op_status,
        date_from=date_from,
        date_to=date_to,
        year=year,
        month=month,
        garage_name=garage_name,
        skip=skip,
        limit=size,
    )
    return items


@router.post(
    "/{vehicle_id}/operations",
    response_model=MaintenanceOperationRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("stock.manage"))],
)
def add_operation(
    vehicle_id: int,
    data: MaintenanceOperationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Records a new maintenance operation (repair, service, inspection)."""
    # Enforce vehicle_id from path
    data_dict = data.model_dump()
    data_dict["vehicle_id"] = vehicle_id
    normalized = MaintenanceOperationCreate(**data_dict)
    return VehicleService.add_operation(db=db, vehicle_id=vehicle_id, data=normalized, user_id=current_user.id)


@router.get(
    "/{vehicle_id}/operations/{operation_id}",
    response_model=MaintenanceOperationRead,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_permission("stock.view"))],
)
def get_operation(
    vehicle_id: int,
    operation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("stock.view")),
):
    """Returns detail of a single maintenance operation."""
    return VehicleService.get_operation(db=db, vehicle_id=vehicle_id, operation_id=operation_id)


@router.put(
    "/{vehicle_id}/operations/{operation_id}",
    response_model=MaintenanceOperationRead,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_permission("stock.manage"))],
)
def update_operation(
    vehicle_id: int,
    operation_id: int,
    data: MaintenanceOperationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("stock.manage")),
):
    """Updates a maintenance operation (status, costs, notes)."""
    return VehicleService.update_operation(
        db=db, vehicle_id=vehicle_id, operation_id=operation_id, data=data, user_id=current_user.id
    )


# --- Per-vehicle statistics ---

@router.get(
    "/{vehicle_id}/stats",
    response_model=VehicleStatistics,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_permission("stock.view"))],
)
def get_vehicle_stats(
    vehicle_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("stock.view")),
):
    """Returns cost statistics for a specific vehicle."""
    return VehicleService.get_vehicle_statistics(db=db, vehicle_id=vehicle_id)


# ============================================================
# VEHICLE MEDIA (PHOTOS, VIDEOS, 360° SEQUENCES)
# ============================================================

@router.get(
    "/{vehicle_id}/media",
    response_model=List[VehicleMediaRead],
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_permission("stock.view"))],
)
def list_vehicle_media(
    vehicle_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("stock.view")),
):
    """List all media (photos, videos, 360° sequences) for a vehicle."""
    items = VehicleService.list_media(db=db, vehicle_id=vehicle_id)
    return [VehicleService.media_to_read(m) for m in items]


@router.post(
    "/{vehicle_id}/media",
    response_model=VehicleMediaRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("stock.manage"))],
)
def upload_vehicle_media(
    vehicle_id: int,
    file: UploadFile = File(...),
    media_type: Optional[VehicleMediaType] = Form(None),
    category: Optional[str] = Form(None),
    caption: Optional[str] = Form(None),
    is_360: bool = Form(False),
    sequence_order: int = Form(0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Upload a single media item (photo or video) for a vehicle."""
    media = VehicleService.upload_media(
        db=db,
        vehicle_id=vehicle_id,
        file=file,
        media_type=media_type,
        category=category,
        caption=caption,
        is_360=is_360,
        sequence_order=sequence_order,
        user_id=current_user.id,
    )
    return VehicleService.media_to_read(media)


@router.post(
    "/{vehicle_id}/media/batch",
    response_model=List[VehicleMediaRead],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("stock.manage"))],
)
def upload_vehicle_media_batch(
    vehicle_id: int,
    files: List[UploadFile] = File(...),
    category: Optional[str] = Form(None),
    is_360: bool = Form(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Upload multiple photos at once (e.g. for photo gallery or 360° sequence)."""
    results = []
    for idx, f in enumerate(files):
        seq = idx + 1 if is_360 else 0
        media = VehicleService.upload_media(
            db=db,
            vehicle_id=vehicle_id,
            file=f,
            category=category,
            is_360=is_360,
            sequence_order=seq,
            user_id=current_user.id,
        )
        results.append(VehicleService.media_to_read(media))
    return results


@router.put(
    "/{vehicle_id}/media/reorder-360",
    response_model=List[VehicleMediaRead],
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_permission("stock.manage"))],
)
def reorder_vehicle_360_frames(
    vehicle_id: int,
    data: VehicleMediaReorderRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("stock.manage")),
):
    """Reorder and designate 360° image sequence frames."""
    items = VehicleService.reorder_360_frames(db=db, vehicle_id=vehicle_id, frames=data.frames)
    return [VehicleService.media_to_read(m) for m in items]


@router.put(
    "/{vehicle_id}/media/{media_id}",
    response_model=VehicleMediaRead,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_permission("stock.manage"))],
)
def update_vehicle_media(
    vehicle_id: int,
    media_id: int,
    data: VehicleMediaUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("stock.manage")),
):
    """Update caption, angle/category or 360° ordering for a media item."""
    media = VehicleService.update_media(db=db, vehicle_id=vehicle_id, media_id=media_id, data=data)
    return VehicleService.media_to_read(media)


@router.delete(
    "/{vehicle_id}/media/{media_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission("stock.manage"))],
)
def delete_vehicle_media(
    vehicle_id: int,
    media_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("stock.manage")),
):
    """Delete a media item from disk and database."""
    VehicleService.delete_media(db=db, vehicle_id=vehicle_id, media_id=media_id)
    return None


@router.get("/{vehicle_id}/media/{media_id}/file")
def stream_vehicle_media(
    vehicle_id: int,
    media_id: int,
    request: Request,
    token: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
):
    """Serve vehicle media file inline (image or streaming video). Supports token query param and HTTP Range (206)."""
    raw_token = credentials.credentials if credentials and credentials.credentials else token
    if not raw_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Non authentifié")
    try:
        decode_token(raw_token)
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token invalide")

    media = VehicleService.get_media(db=db, vehicle_id=vehicle_id, media_id=media_id)
    file_path = Path(media.file_path)
    if not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fichier physique introuvable sur le serveur.")

    file_size = file_path.stat().st_size
    range_header = request.headers.get("range") or request.headers.get("Range")

    if range_header and range_header.startswith("bytes="):
        parts = range_header.replace("bytes=", "").split("-")
        try:
            start = int(parts[0]) if parts[0] else 0
            end = int(parts[1]) if len(parts) > 1 and parts[1] else file_size - 1
        except ValueError:
            start = 0
            end = file_size - 1
        start = max(0, min(start, file_size - 1))
        end = max(start, min(end, file_size - 1))
        length = end - start + 1

        with open(file_path, "rb") as f:
            f.seek(start)
            data = f.read(length)

        headers = {
            "Content-Range": f"bytes {start}-{end}/{file_size}",
            "Accept-Ranges": "bytes",
            "Content-Length": str(length),
            "Content-Disposition": f'inline; filename="{media.filename}"',
        }
        return Response(content=data, status_code=206, headers=headers, media_type=media.file_type)

    return FileResponse(
        path=str(file_path),
        media_type=media.file_type,
        headers={
            "Accept-Ranges": "bytes",
            "Content-Disposition": f'inline; filename="{media.filename}"',
        },
    )


@router.get("/{vehicle_id}/media/{media_id}/download")
def download_vehicle_media(
    vehicle_id: int,
    media_id: int,
    token: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
):
    """Download vehicle media file as attachment."""
    raw_token = credentials.credentials if credentials and credentials.credentials else token
    if not raw_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Non authentifié")
    try:
        decode_token(raw_token)
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token invalide")

    media = VehicleService.get_media(db=db, vehicle_id=vehicle_id, media_id=media_id)
    file_path = Path(media.file_path)
    if not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fichier physique introuvable sur le serveur.")

    return FileResponse(
        path=str(file_path),
        media_type=media.file_type,
        headers={"Content-Disposition": f'attachment; filename="{media.filename}"'},
    )

