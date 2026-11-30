from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, computed_field, model_validator

from app.models.vehicle_model import (
    FuelType, MaintenanceType, VehicleStatus,
    OdometerSource, OperationStatus, MaintenanceAlertStatus,
    VehicleMediaType,
)
from app.schemas.employee_schemas import EmployeeRead
from app.schemas.sale_schemas import UserSummary


# --------------------------------------------------
# Vehicle Maintenance Schemas (legacy)
# --------------------------------------------------
class VehicleMaintenanceBase(BaseModel):
    vehicle_id: int
    maintenance_date: Optional[datetime] = None
    mileage: float = Field(default=0.0, ge=0)
    maintenance_type: MaintenanceType = Field(default=MaintenanceType.OIL_CHANGE)
    description: str = Field(..., max_length=255)
    supplier: Optional[str] = Field(None, max_length=255)
    labor_cost: float = Field(default=0.0, ge=0)
    parts_cost: float = Field(default=0.0, ge=0)
    next_maintenance_date: Optional[datetime] = None
    next_maintenance_mileage: Optional[float] = Field(None, ge=0)
    notes: Optional[str] = None

    @model_validator(mode="before")
    @classmethod
    def normalize_maintenance_input(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if data.get("maintenance_date") == "":
                data["maintenance_date"] = None
            if data.get("next_maintenance_date") == "":
                data["next_maintenance_date"] = None
            if "mileage_at_maintenance" in data and ("mileage" not in data or data["mileage"] is None):
                data["mileage"] = data["mileage_at_maintenance"]
            if "service_provider" in data and ("supplier" not in data or data["supplier"] is None):
                data["supplier"] = data["service_provider"]
            if "maintenance_type" in data and isinstance(data["maintenance_type"], str):
                mt_raw = data["maintenance_type"].upper()
                if "VIDANGE" in mt_raw or "OIL" in mt_raw:
                    data["maintenance_type"] = MaintenanceType.OIL_CHANGE
                elif "REVISION" in mt_raw or "RÉVISION" in mt_raw or "INSPECT" in mt_raw:
                    data["maintenance_type"] = MaintenanceType.INSPECTION
                elif "FREIN" in mt_raw or "BRAKE" in mt_raw:
                    data["maintenance_type"] = MaintenanceType.BRAKES
                elif "PNEU" in mt_raw or "TIRE" in mt_raw:
                    data["maintenance_type"] = MaintenanceType.TIRES
                elif "BATTERI" in mt_raw:
                    data["maintenance_type"] = MaintenanceType.BATTERY
                elif "MOTEUR" in mt_raw or "ENGINE" in mt_raw:
                    data["maintenance_type"] = MaintenanceType.ENGINE
                elif "CLIM" in mt_raw or "AC" in mt_raw:
                    data["maintenance_type"] = MaintenanceType.AC
                elif "TECHNIQUE" in mt_raw or "CHECK" in mt_raw or "VISITE" in mt_raw:
                    data["maintenance_type"] = MaintenanceType.CHECK
                elif "REPAIR" in mt_raw or "RÉPARATION" in mt_raw:
                    data["maintenance_type"] = MaintenanceType.REPAIR
                else:
                    data["maintenance_type"] = MaintenanceType.OTHER
        return data


class VehicleMaintenanceCreate(VehicleMaintenanceBase):
    pass


class VehicleMaintenanceRead(VehicleMaintenanceBase):
    id: int
    total_cost: float
    created_by: int
    created_at: datetime
    creator: Optional[UserSummary] = None

    model_config = ConfigDict(from_attributes=True)


# --------------------------------------------------
# Fuel Log Schemas
# --------------------------------------------------
class FuelLogBase(BaseModel):
    vehicle_id: int
    date: Optional[datetime] = None
    mileage: float = Field(default=0.0, ge=0)
    liters: float = Field(default=0.0, ge=0)
    price_per_liter: float = Field(default=0.0, ge=0)
    station: Optional[str] = Field(None, max_length=255)
    driver_id: Optional[int] = None
    notes: Optional[str] = None

    @model_validator(mode="before")
    @classmethod
    def normalize_fuel_input(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if data.get("date") == "":
                data["date"] = None
            if "quantity_liters" in data and ("liters" not in data or data["liters"] is None):
                data["liters"] = data["quantity_liters"]
            if "station_name" in data and ("station" not in data or data["station"] is None):
                data["station"] = data["station_name"]
        return data


class FuelLogCreate(FuelLogBase):
    pass


class FuelLogRead(FuelLogBase):
    id: int
    total_cost: float
    created_by: int
    created_at: datetime
    driver: Optional[EmployeeRead] = None
    creator: Optional[UserSummary] = None

    model_config = ConfigDict(from_attributes=True)


# --------------------------------------------------
# Odometer Reading Schemas
# --------------------------------------------------
class OdometerReadingCreate(BaseModel):
    vehicle_id: int
    odometer_km: float = Field(..., ge=0)
    reading_date: Optional[datetime] = None
    source: OdometerSource = OdometerSource.MANUAL
    is_correction: bool = False
    correction_reason: Optional[str] = None
    notes: Optional[str] = None

    @model_validator(mode="before")
    @classmethod
    def normalize_odometer_input(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if data.get("reading_date") == "":
                data["reading_date"] = None
        return data


class OdometerReadingRead(BaseModel):
    id: int
    vehicle_id: int
    reading_date: datetime
    odometer_km: float
    source: OdometerSource
    is_correction: bool
    correction_reason: Optional[str] = None
    reference_id: Optional[int] = None
    notes: Optional[str] = None
    recorded_by: Optional[int] = None
    created_at: datetime
    recorder: Optional[UserSummary] = None

    model_config = ConfigDict(from_attributes=True)


# --------------------------------------------------
# Maintenance Catalog Schemas
# --------------------------------------------------
class MaintenanceCatalogCreate(BaseModel):
    code: str = Field(..., max_length=50)
    label: str = Field(..., max_length=200)
    description: Optional[str] = None
    category: Optional[str] = Field(None, max_length=100)
    default_interval_km: Optional[float] = Field(None, ge=0)
    default_interval_months: Optional[int] = Field(None, ge=0)
    default_alert_km: Optional[float] = Field(None, ge=0)
    default_alert_days: Optional[int] = Field(None, ge=0)
    applicable_vehicle_types: Optional[str] = None
    checklist: Optional[str] = None
    is_active: bool = True

    @model_validator(mode="before")
    @classmethod
    def normalize_catalog_input(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if "code" in data and isinstance(data["code"], str):
                data["code"] = data["code"].strip().upper().replace(" ", "_")
        return data


class MaintenanceCatalogUpdate(BaseModel):
    label: Optional[str] = Field(None, max_length=200)
    description: Optional[str] = None
    category: Optional[str] = None
    default_interval_km: Optional[float] = None
    default_interval_months: Optional[int] = None
    default_alert_km: Optional[float] = None
    default_alert_days: Optional[int] = None
    applicable_vehicle_types: Optional[str] = None
    checklist: Optional[str] = None
    is_active: Optional[bool] = None


class MaintenanceCatalogRead(BaseModel):
    id: int
    code: str
    label: str
    description: Optional[str] = None
    category: Optional[str] = None
    default_interval_km: Optional[float] = None
    default_interval_months: Optional[int] = None
    default_alert_km: Optional[float] = None
    default_alert_days: Optional[int] = None
    applicable_vehicle_types: Optional[str] = None
    checklist: Optional[str] = None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# --------------------------------------------------
# Maintenance Plan Schemas
# --------------------------------------------------
class MaintenancePlanCreate(BaseModel):
    vehicle_id: int
    catalog_id: int
    interval_km: Optional[float] = Field(None, ge=0)
    interval_months: Optional[int] = Field(None, ge=0)
    alert_km: Optional[float] = Field(None, ge=0)
    alert_days: Optional[int] = Field(None, ge=0)
    next_due_date_override: Optional[datetime] = None
    next_due_odometer_override: Optional[float] = Field(None, ge=0)
    is_active: bool = True
    notes: Optional[str] = None

    @model_validator(mode="before")
    @classmethod
    def normalize_plan_input(cls, data: Any) -> Any:
        if isinstance(data, dict):
            for f in ["next_due_date_override"]:
                if data.get(f) == "":
                    data[f] = None
        return data


class MaintenancePlanUpdate(BaseModel):
    interval_km: Optional[float] = None
    interval_months: Optional[int] = None
    alert_km: Optional[float] = None
    alert_days: Optional[int] = None
    next_due_date_override: Optional[datetime] = None
    next_due_odometer_override: Optional[float] = None
    is_active: Optional[bool] = None
    notes: Optional[str] = None


class MaintenancePlanStatusRead(BaseModel):
    """Computed status for a single plan/catalog entry."""
    catalog_id: int
    catalog_code: str
    catalog_label: str
    interval_km: Optional[float] = None
    interval_months: Optional[int] = None
    alert_km: Optional[float] = None
    alert_days: Optional[int] = None
    last_service_date: Optional[datetime] = None
    last_service_odometer: Optional[float] = None
    next_due_odometer: Optional[float] = None
    next_due_date: Optional[datetime] = None
    remaining_km: Optional[float] = None
    remaining_days: Optional[int] = None
    alert_status: MaintenanceAlertStatus = MaintenanceAlertStatus.UNKNOWN
    alert_status_label: str = "Intervalle non configuré"

    model_config = ConfigDict(from_attributes=True)


class MaintenancePlanRead(BaseModel):
    id: int
    vehicle_id: int
    catalog_id: int
    interval_km: Optional[float] = None
    interval_months: Optional[int] = None
    alert_km: Optional[float] = None
    alert_days: Optional[int] = None
    last_service_date: Optional[datetime] = None
    last_service_odometer: Optional[float] = None
    next_due_date_override: Optional[datetime] = None
    next_due_odometer_override: Optional[float] = None
    is_active: bool
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    catalog_entry: Optional[MaintenanceCatalogRead] = None

    # Computed status fields
    next_due_odometer: Optional[float] = None
    next_due_date: Optional[datetime] = None
    remaining_km: Optional[float] = None
    remaining_days: Optional[int] = None
    alert_status: MaintenanceAlertStatus = MaintenanceAlertStatus.UNKNOWN
    alert_status_label: str = "Intervalle non configuré"

    model_config = ConfigDict(from_attributes=True)


# --------------------------------------------------
# Maintenance Part Schemas
# --------------------------------------------------
class MaintenancePartCreate(BaseModel):
    product_id: Optional[int] = None
    designation: str = Field(..., max_length=255)
    reference: Optional[str] = Field(None, max_length=100)
    unit: Optional[str] = Field(None, max_length=50)
    notes: Optional[str] = None
    quantity: float = Field(default=1.0, gt=0)
    unit_price: float = Field(default=0.0, ge=0)


class MaintenancePartRead(BaseModel):
    id: int
    operation_id: int
    product_id: Optional[int] = None
    designation: str
    reference: Optional[str] = None
    unit: Optional[str] = None
    notes: Optional[str] = None
    quantity: float
    unit_price: float
    total_price: float
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# --------------------------------------------------
# Maintenance Operation Schemas
# --------------------------------------------------
class MaintenanceOperationCreate(BaseModel):
    vehicle_id: int
    catalog_id: Optional[int] = None
    plan_id: Optional[int] = None
    operation_date: Optional[datetime] = None
    odometer_km: float = Field(..., ge=0)
    status: OperationStatus = OperationStatus.COMPLETED
    operation_label: str = Field(..., max_length=255)
    work_order_ref: Optional[str] = Field(None, max_length=100)
    problem_description: Optional[str] = None
    diagnosis: Optional[str] = None
    work_performed: Optional[str] = None
    garage_name: Optional[str] = Field(None, max_length=255)
    technician_name: Optional[str] = Field(None, max_length=255)
    invoice_reference: Optional[str] = Field(None, max_length=100)
    labor_cost: float = Field(default=0.0, ge=0)
    parts_cost: float = Field(default=0.0, ge=0)
    other_cost: float = Field(default=0.0, ge=0)
    next_due_odometer: Optional[float] = Field(None, ge=0)
    next_due_date: Optional[datetime] = None
    notes: Optional[str] = None
    parts: List[MaintenancePartCreate] = []

    @model_validator(mode="before")
    @classmethod
    def normalize_operation_input(cls, data: Any) -> Any:
        if isinstance(data, dict):
            for f in ["operation_date", "next_due_date"]:
                if data.get(f) == "":
                    data[f] = None
            if not data.get("parts"):
                data["parts"] = []
        return data


class MaintenanceOperationUpdate(BaseModel):
    catalog_id: Optional[int] = None
    plan_id: Optional[int] = None
    status: Optional[OperationStatus] = None
    operation_date: Optional[datetime] = None
    odometer_km: Optional[float] = Field(None, ge=0)
    operation_label: Optional[str] = Field(None, max_length=255)
    work_order_ref: Optional[str] = None
    problem_description: Optional[str] = None
    diagnosis: Optional[str] = None
    work_performed: Optional[str] = None
    garage_name: Optional[str] = None
    technician_name: Optional[str] = None
    invoice_reference: Optional[str] = None
    labor_cost: Optional[float] = Field(None, ge=0)
    parts_cost: Optional[float] = Field(None, ge=0)
    other_cost: Optional[float] = Field(None, ge=0)
    next_due_odometer: Optional[float] = None
    next_due_date: Optional[datetime] = None
    notes: Optional[str] = None
    parts: Optional[List[MaintenancePartCreate]] = None


class MaintenanceOperationRead(BaseModel):
    id: int
    vehicle_id: int
    catalog_id: Optional[int] = None
    plan_id: Optional[int] = None
    operation_date: datetime
    odometer_km: float
    status: OperationStatus
    operation_label: str
    work_order_ref: Optional[str] = None
    problem_description: Optional[str] = None
    diagnosis: Optional[str] = None
    work_performed: Optional[str] = None
    garage_name: Optional[str] = None
    technician_name: Optional[str] = None
    invoice_reference: Optional[str] = None
    labor_cost: float
    parts_cost: float
    other_cost: float
    total_cost: float
    next_due_odometer: Optional[float] = None
    next_due_date: Optional[datetime] = None
    notes: Optional[str] = None
    created_by: int
    created_at: datetime
    updated_at: datetime
    parts: List[MaintenancePartRead] = []
    catalog_entry: Optional[MaintenanceCatalogRead] = None
    creator: Optional[UserSummary] = None

    model_config = ConfigDict(from_attributes=True)


# --------------------------------------------------
# Vehicle Schemas
# --------------------------------------------------
class VehicleBase(BaseModel):
    registration_number: str = Field(..., max_length=50)
    brand: str = Field(..., max_length=100)
    model: str = Field(..., max_length=100)
    vehicle_type: Optional[str] = Field(None, max_length=100)
    year: Optional[int] = None
    vin: Optional[str] = Field(None, max_length=100)
    first_registration_date: Optional[datetime] = None
    date_in_service: Optional[datetime] = None
    engine_capacity: Optional[str] = Field(None, max_length=50)
    current_mileage: float = Field(default=0.0, ge=0)
    fuel_type: FuelType = Field(default=FuelType.DIESEL)
    fuel_capacity: Optional[float] = None
    status: VehicleStatus = Field(default=VehicleStatus.ACTIVE)
    default_driver_id: Optional[int] = None

    insurance_expiry: Optional[datetime] = None
    insurance_reference: Optional[str] = Field(None, max_length=100)
    technical_inspection_expiry: Optional[datetime] = None
    registration_expiry: Optional[datetime] = None
    tax_expiry: Optional[datetime] = None
    notes: Optional[str] = None

    @model_validator(mode="before")
    @classmethod
    def clean_and_normalize_inputs(cls, data: Any) -> Any:
        if isinstance(data, dict):
            date_fields = [
                "insurance_expiry",
                "technical_inspection_expiry",
                "first_registration_date",
                "registration_expiry",
                "tax_expiry",
                "date_in_service",
            ]
            for key in date_fields:
                if key in data and (data[key] == "" or data[key] is None):
                    data[key] = None

            # Driver mapping
            if "driver_id" in data and ("default_driver_id" not in data or data.get("default_driver_id") is None):
                data["default_driver_id"] = data["driver_id"] or None
            if data.get("default_driver_id") == "" or data.get("default_driver_id") == 0:
                data["default_driver_id"] = None

            # Mileage mapping
            if "mileage" in data and ("current_mileage" not in data or data.get("current_mileage") is None):
                data["current_mileage"] = data["mileage"] or 0.0

            # Fuel type normalization
            if "fuel_type" in data and isinstance(data["fuel_type"], str):
                ft = data["fuel_type"].strip().upper()
                if "DIESEL" in ft or "GAZOLE" in ft:
                    data["fuel_type"] = FuelType.DIESEL
                elif "ESSENCE" in ft or "GASOLINE" in ft:
                    data["fuel_type"] = FuelType.GASOLINE
                elif "HYBRID" in ft or "HYBRIDE" in ft:
                    data["fuel_type"] = FuelType.HYBRID
                elif "ELECT" in ft or "ÉLECT" in ft:
                    data["fuel_type"] = FuelType.ELECTRIC
                else:
                    data["fuel_type"] = FuelType.DIESEL

            # Status normalization
            if "status" in data and isinstance(data["status"], str):
                st = data["status"].strip().upper()
                if st in ["AVAILABLE", "ACTIVE", "DISPONIBLE", "EN SERVICE"]:
                    data["status"] = VehicleStatus.ACTIVE
                elif st in ["IN_USE", "IN_SERVICE", "EN MISSION"]:
                    data["status"] = VehicleStatus.IN_SERVICE
                elif st in ["MAINTENANCE", "EN MAINTENANCE", "RÉPARATION"]:
                    data["status"] = VehicleStatus.MAINTENANCE
                elif st in ["OUT_OF_SERVICE", "DECOMMISSIONED", "HORS SERVICE", "RÉFORMÉ"]:
                    data["status"] = VehicleStatus.DECOMMISSIONED
                else:
                    data["status"] = VehicleStatus.ACTIVE
        return data


class VehicleCreate(VehicleBase):
    vehicle_code: Optional[str] = Field(None, max_length=50)


class VehicleUpdate(BaseModel):
    registration_number: Optional[str] = Field(None, max_length=50)
    brand: Optional[str] = Field(None, max_length=100)
    model: Optional[str] = Field(None, max_length=100)
    vehicle_type: Optional[str] = None
    year: Optional[int] = None
    vin: Optional[str] = None
    first_registration_date: Optional[datetime] = None
    date_in_service: Optional[datetime] = None
    engine_capacity: Optional[str] = None
    current_mileage: Optional[float] = None
    fuel_type: Optional[FuelType] = None
    fuel_capacity: Optional[float] = None
    status: Optional[VehicleStatus] = None
    default_driver_id: Optional[int] = None
    insurance_expiry: Optional[datetime] = None
    insurance_reference: Optional[str] = None
    technical_inspection_expiry: Optional[datetime] = None
    registration_expiry: Optional[datetime] = None
    tax_expiry: Optional[datetime] = None
    notes: Optional[str] = None

    @model_validator(mode="before")
    @classmethod
    def clean_update_inputs(cls, data: Any) -> Any:
        return VehicleBase.clean_and_normalize_inputs(data)


class VehicleRead(VehicleBase):
    id: int
    vehicle_code: str
    last_odometer_date: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    default_driver: Optional[EmployeeRead] = None
    maintenances: List[VehicleMaintenanceRead] = []
    fuel_logs: List[FuelLogRead] = []
    media: List["VehicleMediaRead"] = []

    @computed_field
    @property
    def code(self) -> str:
        return self.vehicle_code

    @computed_field
    @property
    def driver(self) -> Optional[EmployeeRead]:
        return self.default_driver

    @computed_field
    @property
    def driver_id(self) -> Optional[int]:
        return self.default_driver_id

    @computed_field
    @property
    def mileage(self) -> float:
        return self.current_mileage

    model_config = ConfigDict(from_attributes=True)


# --------------------------------------------------
# Vehicle Media Schemas (Photos, Videos, 360° View)
# --------------------------------------------------
class VehicleMediaBase(BaseModel):
    media_type: VehicleMediaType = VehicleMediaType.PHOTO
    category: Optional[str] = None
    caption: Optional[str] = None
    is_360: bool = False
    sequence_order: int = 0


class VehicleMediaCreate(VehicleMediaBase):
    pass


class VehicleMediaUpdate(BaseModel):
    category: Optional[str] = None
    caption: Optional[str] = None
    is_360: Optional[bool] = None
    sequence_order: Optional[int] = None


class VehicleMediaReorderItem(BaseModel):
    id: int
    sequence_order: int


class VehicleMediaReorderRequest(BaseModel):
    frames: List[VehicleMediaReorderItem]


class VehicleMediaRead(VehicleMediaBase):
    id: int
    vehicle_id: int
    filename: str
    stored_filename: str
    file_type: str
    file_size: int
    uploaded_by: Optional[int] = None
    uploader_name: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    url: str = ""
    download_url: str = ""
    thumbnail_url: str = ""

    model_config = ConfigDict(from_attributes=True)


# --------------------------------------------------
# Fleet Statistics
# --------------------------------------------------
class VehicleStatistics(BaseModel):
    fuel_cost_month: float
    maintenance_cost_month: float
    fuel_cost_year: float
    maintenance_cost_year: float
    total_vehicle_expenses: float
    total_kilometers: float
    cost_per_km: Optional[float] = None

    model_config = ConfigDict(from_attributes=True)


class FleetDashboardStats(BaseModel):
    total_vehicles: int = 0
    active_vehicles: int = 0
    in_maintenance: int = 0
    decommissioned: int = 0
    maintenance_due_soon: int = 0
    maintenance_overdue: int = 0
    services_this_month: int = 0
    maintenance_spend_this_month: float = 0.0
    maintenance_spend_this_year: float = 0.0
    fuel_spend_this_month: float = 0.0
    total_fleet_spend_this_month: float = 0.0

    model_config = ConfigDict(from_attributes=True)
