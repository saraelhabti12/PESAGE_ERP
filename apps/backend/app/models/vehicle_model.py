from datetime import datetime, timezone
from enum import Enum as PyEnum
from typing import List, Optional
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class FuelType(str, PyEnum):
    DIESEL = "DIESEL"  # Diesel
    GASOLINE = "GASOLINE"  # Essence
    HYBRID = "HYBRID"  # Hybride
    ELECTRIC = "ELECTRIC"  # Électrique


class VehicleStatus(str, PyEnum):
    ACTIVE = "ACTIVE"  # En service
    IN_SERVICE = "IN_SERVICE"  # En mission
    MAINTENANCE = "MAINTENANCE"  # En maintenance / Réparation
    DECOMMISSIONED = "DECOMMISSIONED"  # Réformé / Hors service


class MaintenanceType(str, PyEnum):
    OIL_CHANGE = "OIL_CHANGE"  # Vidange
    INSPECTION = "INSPECTION"  # Révision
    BRAKES = "BRAKES"  # Freins
    TIRES = "TIRES"  # Pneus
    BATTERY = "BATTERY"  # Batterie
    ENGINE = "ENGINE"  # Moteur
    AC = "AC"  # Climatisation
    REPAIR = "REPAIR"  # Réparation
    CHECK = "CHECK"  # Contrôle technique
    OTHER = "OTHER"  # Autre


class OperationStatus(str, PyEnum):
    PLANNED = "PLANNED"  # Planifiée
    IN_PROGRESS = "IN_PROGRESS"  # En cours
    COMPLETED = "COMPLETED"  # Terminée
    CANCELLED = "CANCELLED"  # Annulée


class MaintenanceAlertStatus(str, PyEnum):
    OK = "OK"  # À jour
    SOON = "SOON"  # Bientôt
    DUE = "DUE"  # À effectuer
    OVERDUE = "OVERDUE"  # En retard
    UNKNOWN = "UNKNOWN"  # Intervalle non configuré


class OdometerSource(str, PyEnum):
    MANUAL = "MANUAL"  # Saisie manuelle
    MAINTENANCE = "MAINTENANCE"  # Opération de maintenance
    FUEL = "FUEL"  # Plein de carburant
    CORRECTION = "CORRECTION"  # Correction avec justification


class VehicleMediaType(str, PyEnum):
    PHOTO = "PHOTO"
    VIDEO = "VIDEO"


class Vehicle(Base):
    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    vehicle_code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    registration_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    brand: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    model: Mapped[str] = mapped_column(String(100), nullable=False)
    vehicle_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)  # Utilitaire, Berline, etc.
    year: Mapped[Optional[int]] = mapped_column(nullable=True)
    vin: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    first_registration_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    date_in_service: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    engine_capacity: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # e.g. "2.0L", "1998cc"

    current_mileage: Mapped[float] = mapped_column(Numeric(12, 2), default=0.00, nullable=False)
    last_odometer_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    fuel_type: Mapped[FuelType] = mapped_column(
        Enum(FuelType, name="fuel_type_enum", native_enum=False),
        default=FuelType.DIESEL,
        nullable=False,
    )
    fuel_capacity: Mapped[Optional[float]] = mapped_column(Numeric(8, 2), nullable=True)

    status: Mapped[VehicleStatus] = mapped_column(
        Enum(VehicleStatus, name="vehicle_status_enum", native_enum=False),
        default=VehicleStatus.ACTIVE,
        nullable=False,
        index=True,
    )

    default_driver_id: Mapped[Optional[int]] = mapped_column(ForeignKey("employees.id"), nullable=True, index=True)

    # Document & compliance dates
    insurance_expiry: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    insurance_reference: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    technical_inspection_expiry: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    registration_expiry: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    tax_expiry: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)  # Vignette

    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    default_driver = relationship("Employee", lazy="joined")
    maintenances: Mapped[List["VehicleMaintenance"]] = relationship(
        "VehicleMaintenance",
        back_populates="vehicle",
        cascade="all, delete-orphan",
        order_by="VehicleMaintenance.maintenance_date.desc()",
    )
    fuel_logs: Mapped[List["FuelLog"]] = relationship(
        "FuelLog",
        back_populates="vehicle",
        cascade="all, delete-orphan",
        order_by="FuelLog.date.desc()",
    )
    odometer_readings: Mapped[List["OdometerReading"]] = relationship(
        "OdometerReading",
        back_populates="vehicle",
        cascade="all, delete-orphan",
        order_by="OdometerReading.reading_date.desc()",
    )
    maintenance_plans: Mapped[List["VehicleMaintenancePlan"]] = relationship(
        "VehicleMaintenancePlan",
        back_populates="vehicle",
        cascade="all, delete-orphan",
    )
    operations: Mapped[List["VehicleMaintenanceOperation"]] = relationship(
        "VehicleMaintenanceOperation",
        back_populates="vehicle",
        cascade="all, delete-orphan",
        order_by="VehicleMaintenanceOperation.operation_date.desc()",
    )
    media: Mapped[List["VehicleMedia"]] = relationship(
        "VehicleMedia",
        back_populates="vehicle",
        cascade="all, delete-orphan",
        order_by="VehicleMedia.sequence_order.asc(), VehicleMedia.created_at.asc(), VehicleMedia.id.asc()",
    )


class VehicleMaintenance(Base):
    """Legacy maintenance records — kept for backward compatibility."""
    __tablename__ = "vehicle_maintenances"
    __table_args__ = (
        CheckConstraint("labor_cost >= 0", name="chk_maint_labor_cost_positive"),
        CheckConstraint("parts_cost >= 0", name="chk_maint_parts_cost_positive"),
        CheckConstraint("total_cost >= 0", name="chk_maint_total_cost_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False, index=True)
    maintenance_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    mileage: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)

    maintenance_type: Mapped[MaintenanceType] = mapped_column(
        Enum(MaintenanceType, name="maintenance_type_enum", native_enum=False),
        default=MaintenanceType.OIL_CHANGE,
        nullable=False,
        index=True,
    )

    description: Mapped[str] = mapped_column(String(255), nullable=False)
    supplier: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)  # Garage / Fournisseur

    labor_cost: Mapped[float] = mapped_column(Numeric(12, 2), default=0.00, nullable=False)
    parts_cost: Mapped[float] = mapped_column(Numeric(12, 2), default=0.00, nullable=False)
    total_cost: Mapped[float] = mapped_column(Numeric(12, 2), default=0.00, nullable=False)

    next_maintenance_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    next_maintenance_mileage: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)

    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    vehicle: Mapped["Vehicle"] = relationship("Vehicle", back_populates="maintenances")
    creator = relationship("User", lazy="joined")


class FuelLog(Base):
    __tablename__ = "fuel_logs"
    __table_args__ = (
        CheckConstraint("liters > 0", name="chk_fuel_liters_positive"),
        CheckConstraint("price_per_liter >= 0", name="chk_fuel_price_positive"),
        CheckConstraint("total_cost >= 0", name="chk_fuel_total_cost_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False, index=True)
    date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    mileage: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)

    liters: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    price_per_liter: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    total_cost: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)

    station: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)  # Station service
    driver_id: Mapped[Optional[int]] = mapped_column(ForeignKey("employees.id"), nullable=True, index=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    vehicle: Mapped["Vehicle"] = relationship("Vehicle", back_populates="fuel_logs")
    driver = relationship("Employee", lazy="joined")
    creator = relationship("User", lazy="joined")


# ============================================================
# NEW: ODOMETER READINGS (Audit trail for mileage)
# ============================================================
class OdometerReading(Base):
    __tablename__ = "odometer_readings"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False, index=True)
    reading_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    odometer_km: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    source: Mapped[OdometerSource] = mapped_column(
        Enum(OdometerSource, name="odometer_source_enum", native_enum=False),
        default=OdometerSource.MANUAL,
        nullable=False,
    )
    is_correction: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    correction_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reference_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # FK to operation/fuel log
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    recorded_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    vehicle: Mapped["Vehicle"] = relationship("Vehicle", back_populates="odometer_readings")
    recorder = relationship("User", lazy="joined")


# ============================================================
# NEW: MAINTENANCE CATALOGUE (Reusable operation types)
# ============================================================
class VehicleMaintenanceCatalog(Base):
    __tablename__ = "vehicle_maintenance_catalog"
    __table_args__ = (
        UniqueConstraint("code", name="uq_vm_catalog_code"),
        Index("ix_vehicle_maintenance_catalog_code", "code", unique=True),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(50), nullable=False)
    label: Mapped[str] = mapped_column(String(200), nullable=False)  # e.g. "Vidange moteur"
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    category: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)  # Preventive / Corrective / Control

    # Default interval suggestions (overridable per vehicle plan)
    default_interval_km: Mapped[Optional[float]] = mapped_column(Numeric(10, 2), nullable=True)
    default_interval_months: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    default_alert_km: Mapped[Optional[float]] = mapped_column(Numeric(10, 2), nullable=True)
    default_alert_days: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    applicable_vehicle_types: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON list or comma-separated
    checklist: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # Recommended tasks (JSON or text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    plans: Mapped[List["VehicleMaintenancePlan"]] = relationship(
        "VehicleMaintenancePlan",
        back_populates="catalog_entry",
    )


# ============================================================
# NEW: MAINTENANCE PLAN (Per-vehicle configured rules)
# ============================================================
class VehicleMaintenancePlan(Base):
    __tablename__ = "vehicle_maintenance_plans"
    __table_args__ = (
        UniqueConstraint("vehicle_id", "catalog_id", name="uq_vehicle_catalog_plan"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False, index=True)
    catalog_id: Mapped[int] = mapped_column(ForeignKey("vehicle_maintenance_catalog.id", ondelete="CASCADE"), nullable=False, index=True)

    # Configured intervals (vehicle-specific, overrides catalog defaults)
    interval_km: Mapped[Optional[float]] = mapped_column(Numeric(10, 2), nullable=True)
    interval_months: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    alert_km: Mapped[Optional[float]] = mapped_column(Numeric(10, 2), nullable=True)
    alert_days: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Last service snapshot (updated when a COMPLETED operation is recorded)
    last_service_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_service_odometer: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)

    # Manual override for next due (if not auto-calculated)
    next_due_date_override: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    next_due_odometer_override: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    vehicle: Mapped["Vehicle"] = relationship("Vehicle", back_populates="maintenance_plans")
    catalog_entry: Mapped["VehicleMaintenanceCatalog"] = relationship(
        "VehicleMaintenanceCatalog", back_populates="plans", lazy="joined"
    )


# ============================================================
# NEW: MAINTENANCE OPERATION (Full service record)
# ============================================================
class VehicleMaintenanceOperation(Base):
    __tablename__ = "vehicle_maintenance_operations"
    __table_args__ = (
        CheckConstraint("labor_cost >= 0", name="chk_vmop_labor_cost_positive"),
        CheckConstraint("parts_cost >= 0", name="chk_vmop_parts_cost_positive"),
        CheckConstraint("other_cost >= 0", name="chk_vmop_other_cost_positive"),
        CheckConstraint("total_cost >= 0", name="chk_vmop_total_cost_positive"),
        CheckConstraint("odometer_km >= 0", name="chk_vmop_odometer_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False, index=True)
    catalog_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("vehicle_maintenance_catalog.id", ondelete="SET NULL"), nullable=True, index=True
    )
    plan_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("vehicle_maintenance_plans.id", ondelete="SET NULL"), nullable=True
    )

    operation_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    odometer_km: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)

    status: Mapped[OperationStatus] = mapped_column(
        Enum(OperationStatus, name="operation_status_enum", native_enum=False),
        default=OperationStatus.COMPLETED,
        nullable=False,
        index=True,
    )

    # Operation details
    operation_label: Mapped[str] = mapped_column(String(255), nullable=False)  # Denormalized label for history
    work_order_ref: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    problem_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    diagnosis: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    work_performed: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Service provider
    garage_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    technician_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    invoice_reference: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Costs
    labor_cost: Mapped[float] = mapped_column(Numeric(12, 2), default=0.00, nullable=False)
    parts_cost: Mapped[float] = mapped_column(Numeric(12, 2), default=0.00, nullable=False)
    other_cost: Mapped[float] = mapped_column(Numeric(12, 2), default=0.00, nullable=False)
    total_cost: Mapped[float] = mapped_column(Numeric(12, 2), default=0.00, nullable=False)

    # Next service hints (manually set or auto-calculated)
    next_due_odometer: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    next_due_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    vehicle: Mapped["Vehicle"] = relationship("Vehicle", back_populates="operations")
    catalog_entry = relationship("VehicleMaintenanceCatalog", lazy="joined")
    creator = relationship("User", lazy="joined")
    parts: Mapped[List["VehicleMaintenancePart"]] = relationship(
        "VehicleMaintenancePart",
        back_populates="operation",
        cascade="all, delete-orphan",
    )


# ============================================================
# NEW: MAINTENANCE PARTS (Parts used per operation)
# ============================================================
class VehicleMaintenancePart(Base):
    __tablename__ = "vehicle_maintenance_parts"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="chk_vmpart_qty_positive"),
        CheckConstraint("unit_price >= 0", name="chk_vmpart_price_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    operation_id: Mapped[int] = mapped_column(
        ForeignKey("vehicle_maintenance_operations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"), nullable=True, index=True
    )
    designation: Mapped[str] = mapped_column(String(255), nullable=False)
    reference: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    unit: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    quantity: Mapped[float] = mapped_column(Numeric(10, 2), default=1.00, nullable=False)
    unit_price: Mapped[float] = mapped_column(Numeric(12, 2), default=0.00, nullable=False)
    total_price: Mapped[float] = mapped_column(Numeric(12, 2), default=0.00, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    operation: Mapped["VehicleMaintenanceOperation"] = relationship(
        "VehicleMaintenanceOperation", back_populates="parts"
    )
    product = relationship("Product", lazy="joined")


# ============================================================
# NEW: VEHICLE MEDIA (Photos, Videos, 360° Sequences)
# ============================================================
class VehicleMedia(Base):
    __tablename__ = "vehicle_media"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    vehicle_id: Mapped[int] = mapped_column(
        ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    media_type: Mapped[VehicleMediaType] = mapped_column(
        Enum(VehicleMediaType, name="vehicle_media_type_enum", native_enum=False),
        default=VehicleMediaType.PHOTO,
        nullable=False,
        index=True,
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)

    category: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    caption: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    is_360: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    sequence_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    uploaded_by: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    vehicle: Mapped["Vehicle"] = relationship("Vehicle", back_populates="media")
    uploader = relationship("User", lazy="joined")

    @property
    def url(self) -> str:
        return f"/api/v1/vehicles/{self.vehicle_id}/media/{self.id}/file"

    @property
    def download_url(self) -> str:
        return f"/api/v1/vehicles/{self.vehicle_id}/media/{self.id}/download"

    @property
    def thumbnail_url(self) -> str:
        return f"/api/v1/vehicles/{self.vehicle_id}/media/{self.id}/file"

    @property
    def uploader_name(self) -> Optional[str]:
        if self.uploader:
            return f"{self.uploader.first_name} {self.uploader.last_name}".strip()
        return None

