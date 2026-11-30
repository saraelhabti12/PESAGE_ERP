from datetime import datetime, timezone
from typing import Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.planning_model import (
    PlanningCategory,
    PlanningPriority,
    PlanningStatus,
)


class PlanningEventBase(BaseModel):
    title: str = Field(..., min_length=2, max_length=255, description="Titre de l'événement")
    description: Optional[str] = Field(None, description="Description détaillée")
    category: PlanningCategory = Field(default=PlanningCategory.ADMINISTRATIF, description="Catégorie métier")
    priority: PlanningPriority = Field(default=PlanningPriority.NORMAL, description="Niveau de priorité")
    status: PlanningStatus = Field(default=PlanningStatus.TODO, description="Statut de l'événement")
    start_date: datetime = Field(..., description="Date et heure de début (ISO 8601)")
    end_date: Optional[datetime] = Field(None, description="Date et heure de fin (optionnel)")
    is_all_day: bool = Field(default=False, description="Événement sur toute la journée")
    reminder_minutes: Optional[int] = Field(default=None, description="Rappel en minutes avant l'échéance")
    assigned_to_id: Optional[int] = Field(None, description="ID utilisateur responsable")
    assigned_employee_id: Optional[int] = Field(None, description="ID employé responsable")
    notes: Optional[str] = Field(None, description="Notes complémentaires")

    @model_validator(mode="after")
    def validate_dates(self) -> "PlanningEventBase":
        if self.end_date and self.end_date < self.start_date:
            raise ValueError("La date de fin ne peut pas être antérieure à la date de début.")
        return self


class PlanningEventCreate(PlanningEventBase):
    pass


class PlanningEventUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=2, max_length=255)
    description: Optional[str] = None
    category: Optional[PlanningCategory] = None
    priority: Optional[PlanningPriority] = None
    status: Optional[PlanningStatus] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    is_all_day: Optional[bool] = None
    reminder_minutes: Optional[int] = None
    assigned_to_id: Optional[int] = None
    assigned_employee_id: Optional[int] = None
    notes: Optional[str] = None

    @model_validator(mode="after")
    def validate_dates(self) -> "PlanningEventUpdate":
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("La date de fin ne peut pas être antérieure à la date de début.")
        return self


class PlanningEventReschedule(BaseModel):
    start_date: Optional[datetime] = Field(None, description="Nouvelle date et heure de début")
    new_start_date: Optional[datetime] = Field(None, description="Alias date de début")
    end_date: Optional[datetime] = Field(None, description="Nouvelle date et heure de fin")
    reason: Optional[str] = Field(None, description="Motif éventuel du report")

    @model_validator(mode="after")
    def validate_dates(self) -> "PlanningEventReschedule":
        target = self.start_date or self.new_start_date
        if not target:
            raise ValueError("start_date ou new_start_date est requis pour le report.")
        self.start_date = target
        if self.end_date and self.end_date < self.start_date:
            raise ValueError("La date de fin ne peut pas être antérieure à la date de début.")
        return self


class PlanningEventRead(BaseModel):
    id: int
    title: str
    description: Optional[str] = None
    category: PlanningCategory
    priority: PlanningPriority
    status: PlanningStatus
    start_date: datetime
    end_date: Optional[datetime] = None
    is_all_day: bool = False
    is_automatic: bool = False
    source_type: Optional[str] = None
    source_id: Optional[int] = None
    source_ref: Optional[str] = None
    event_rule_code: Optional[str] = None
    reminder_minutes: Optional[int] = None
    reminder_at: Optional[datetime] = None
    is_reminder_sent: bool = False
    notification_id: Optional[int] = None
    assigned_to_id: Optional[int] = None
    assigned_employee_id: Optional[int] = None
    created_by_id: Optional[int] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = None

    assigned_user_name: Optional[str] = None
    assigned_employee_name: Optional[str] = None
    is_overdue: bool = False

    model_config = ConfigDict(from_attributes=True)


class PlanningStats(BaseModel):
    total_events: int = 0
    pending_events: int = 0
    completed_events: int = 0
    overdue_events: int = 0
    today_events: int = 0
    week_events: int = 0
    upcoming_7_days: int = 0
    by_category: Dict[str, int] = Field(default_factory=dict)
    by_priority: Dict[str, int] = Field(default_factory=dict)
    by_status: Dict[str, int] = Field(default_factory=dict)


class PlanningRuleRead(BaseModel):
    id: int
    rule_code: str
    category: PlanningCategory
    label: str
    description: Optional[str] = None
    is_enabled: bool
    lead_days: int
    default_reminder_minutes: int
    default_priority: PlanningPriority
    auto_complete_on_source_closure: bool
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PlanningRuleUpdate(BaseModel):
    is_enabled: Optional[bool] = None
    lead_days: Optional[int] = None
    default_reminder_minutes: Optional[int] = None
    default_priority: Optional[PlanningPriority] = None
    auto_complete_on_source_closure: Optional[bool] = None


class PlanningSyncResponse(BaseModel):
    success: bool
    created_count: int
    updated_count: int
    completed_count: int
    total_active_events: int
    message: str
