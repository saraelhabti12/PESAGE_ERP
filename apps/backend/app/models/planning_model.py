import enum
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class PlanningCategory(str, enum.Enum):
    COMMERCIAL = "COMMERCIAL"          # Devis, Ventes, Factures clients
    ACHAT = "ACHAT"                    # Commandes fournisseurs, Réceptions, Factures achats
    MAINTENANCE = "MAINTENANCE"        # Interventions SAV, Ordres de Travail, Rapports
    FLOTTE = "FLOTTE"                  # Véhicules, Vidanges, Contrôles techniques, Assurances
    STOCK = "STOCK"                    # Alertes stock minimum, Ruptures
    ADMINISTRATIF = "ADMINISTRATIF"    # Tâches admin, Réunions, Rendez-vous, Rappels
    AUTRE = "AUTRE"


class PlanningPriority(str, enum.Enum):
    LOW = "LOW"          # Basse
    NORMAL = "NORMAL"    # Normale
    HIGH = "HIGH"        # Haute
    URGENT = "URGENT"    # Urgente


class PlanningStatus(str, enum.Enum):
    TODO = "TODO"                  # À faire / Planifié
    IN_PROGRESS = "IN_PROGRESS"    # En cours
    COMPLETED = "COMPLETED"        # Terminé
    POSTPONED = "POSTPONED"        # Reporté
    CANCELLED = "CANCELLED"        # Annulé


class PlanningEvent(Base):
    __tablename__ = "planning_events"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    category: Mapped[PlanningCategory] = mapped_column(
        Enum(PlanningCategory, name="planning_category_enum", native_enum=False),
        default=PlanningCategory.ADMINISTRATIF,
        nullable=False,
        index=True,
    )
    priority: Mapped[PlanningPriority] = mapped_column(
        Enum(PlanningPriority, name="planning_priority_enum", native_enum=False),
        default=PlanningPriority.NORMAL,
        nullable=False,
        index=True,
    )
    status: Mapped[PlanningStatus] = mapped_column(
        Enum(PlanningStatus, name="planning_status_enum", native_enum=False),
        default=PlanningStatus.TODO,
        nullable=False,
        index=True,
    )

    start_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    end_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_all_day: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Origin: False = Manual (Administrator created), True = Automatically synced from ERP
    is_automatic: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    source_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, index=True)
    source_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    source_ref: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    event_rule_code: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)

    # Reminder & Notifications
    reminder_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # 0, 15, 30, 60, 1440, etc.
    reminder_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    is_reminder_sent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notification_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("notifications.id", ondelete="SET NULL"), nullable=True
    )

    # Assignments & Ownership
    assigned_to_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    assigned_employee_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("employees.id", ondelete="SET NULL"), nullable=True
    )
    created_by_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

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
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    assigned_user = relationship("User", foreign_keys=[assigned_to_id])
    assigned_employee = relationship("Employee", foreign_keys=[assigned_employee_id])
    created_by_user = relationship("User", foreign_keys=[created_by_id])
    notification = relationship("Notification", foreign_keys=[notification_id])

    __table_args__ = (
        Index("idx_planning_source_lookup", "source_type", "source_id", "event_rule_code"),
        Index("idx_planning_dates_status", "start_date", "status"),
    )


class PlanningRule(Base):
    __tablename__ = "planning_rules"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    rule_code: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    category: Mapped[PlanningCategory] = mapped_column(
        Enum(PlanningCategory, name="planning_rule_category_enum", native_enum=False),
        nullable=False,
        index=True,
    )
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    lead_days: Mapped[int] = mapped_column(Integer, default=0, nullable=False)  # e.g. 7 days for quote follow up, 3 days before invoice due
    default_reminder_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    default_priority: Mapped[PlanningPriority] = mapped_column(
        Enum(PlanningPriority, name="planning_rule_priority_enum", native_enum=False),
        default=PlanningPriority.NORMAL,
        nullable=False,
    )
    auto_complete_on_source_closure: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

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

