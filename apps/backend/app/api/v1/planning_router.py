from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.planning_model import (
    PlanningCategory,
    PlanningEvent,
    PlanningPriority,
    PlanningStatus,
)
from app.models.user_model import User
from app.schemas.planning_schemas import (
    PlanningEventCreate,
    PlanningEventRead,
    PlanningEventReschedule,
    PlanningEventUpdate,
    PlanningRuleRead,
    PlanningRuleUpdate,
    PlanningStats,
    PlanningSyncResponse,
)
from app.security.deps import get_current_user, require_permission, user_has_any_permission
from app.services.planning_services import PlanningService

router = APIRouter(prefix="/planning", tags=["Planning Administrateur"])


# Planning category -> module permissions (any-of) required to see events of that category.
# ADMINISTRATIF / AUTRE are personal tasks: visible when assigned to / created by the account.
PLANNING_CATEGORY_PERMISSIONS = {
    PlanningCategory.COMMERCIAL: ("quotes.view", "sales.view", "invoices.view", "customers.view"),
    PlanningCategory.ACHAT: ("purchases.view", "purchase_receipts.view", "invoices.view"),
    PlanningCategory.MAINTENANCE: ("interventions.view",),
    PlanningCategory.FLOTTE: ("vehicles.view",),
    PlanningCategory.STOCK: ("stock.view",),
    PlanningCategory.ADMINISTRATIF: (),
    PlanningCategory.AUTRE: (),
}


def _planning_scope(user: User) -> Optional[list]:
    """Visibility filters for planning events.

    - ADMIN or `planning.manage`: global planning (unchanged behaviour) -> None.
    - Otherwise (`planning.view` only): only events assigned to or created by the account,
      restricted to the categories of the modules the account is allowed to access.
    """
    if user_has_any_permission(user, "planning.manage"):
        return None
    allowed = [
        category
        for category, codes in PLANNING_CATEGORY_PERMISSIONS.items()
        if not codes or user_has_any_permission(user, *codes)
    ]
    return [
        or_(PlanningEvent.assigned_to_id == user.id, PlanningEvent.created_by_id == user.id),
        PlanningEvent.category.in_(allowed),
    ]


def _format_event_read(event: PlanningEvent) -> PlanningEventRead:
    now = datetime.now(timezone.utc)
    is_overdue = (
        event.start_date < now and event.status not in [PlanningStatus.COMPLETED, PlanningStatus.CANCELLED]
    )

    user_name = None
    if event.assigned_user:
        user_name = f"{event.assigned_user.first_name} {event.assigned_user.last_name}"

    emp_name = None
    if event.assigned_employee:
        emp_name = f"{event.assigned_employee.first_name} {event.assigned_employee.last_name}"

    return PlanningEventRead(
        id=event.id,
        title=event.title,
        description=event.description,
        category=event.category,
        priority=event.priority,
        status=event.status,
        start_date=event.start_date,
        end_date=event.end_date,
        is_all_day=event.is_all_day,
        is_automatic=event.is_automatic,
        source_type=event.source_type,
        source_id=event.source_id,
        source_ref=event.source_ref,
        event_rule_code=event.event_rule_code,
        reminder_minutes=event.reminder_minutes,
        reminder_at=event.reminder_at,
        is_reminder_sent=event.is_reminder_sent,
        notification_id=event.notification_id,
        assigned_to_id=event.assigned_to_id,
        assigned_employee_id=event.assigned_employee_id,
        created_by_id=event.created_by_id,
        notes=event.notes,
        created_at=event.created_at,
        updated_at=event.updated_at,
        completed_at=event.completed_at,
        assigned_user_name=user_name,
        assigned_employee_name=emp_name,
        is_overdue=is_overdue,
    )


@router.get("/events", response_model=List[PlanningEventRead])
def list_planning_events(
    start_date: Optional[datetime] = Query(None, description="Début de la période de filtre"),
    end_date: Optional[datetime] = Query(None, description="Fin de la période de filtre"),
    category: Optional[PlanningCategory] = Query(None, description="Catégorie d'événement"),
    priority: Optional[PlanningPriority] = Query(None, description="Niveau de priorité"),
    status: Optional[PlanningStatus] = Query(None, description="Statut de l'événement"),
    is_automatic: Optional[bool] = Query(None, description="Origine (automatique ERP ou manuel)"),
    search: Optional[str] = Query(None, description="Recherche textuelle"),
    is_overdue: Optional[bool] = Query(None, description="Uniquement en retard"),
    limit: int = Query(300, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("planning.view")),
):
    """List planning events according to calendar range, filters and search."""
    events, _ = PlanningService.get_events(
        db=db,
        start_date=start_date,
        end_date=end_date,
        category=category,
        priority=priority,
        status=status,
        is_automatic=is_automatic,
        search=search,
        is_overdue=is_overdue,
        limit=limit,
        offset=offset,
        scope_filters=_planning_scope(current_user),
    )
    return [_format_event_read(e) for e in events]


@router.get("/events/{event_id}", response_model=PlanningEventRead)
def get_planning_event(
    event_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("planning.view")),
):
    """Retrieve details of a single planning event."""
    event = PlanningService.get_event(db=db, event_id=event_id)
    scope = _planning_scope(current_user)
    if event and scope is not None:
        visible = db.query(PlanningEvent.id).filter(PlanningEvent.id == event_id, *scope).first()
        if not visible:
            event = None  # not visible to this account: same answer as a missing event
    if not event:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Événement de planning {event_id} introuvable.",
        )
    return _format_event_read(event)


@router.post("/events", response_model=PlanningEventRead, status_code=status.HTTP_201_CREATED)
def create_planning_event(
    data: PlanningEventCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("planning.manage")),
):
    """Create a new manual planning event."""
    event = PlanningService.create_event(db=db, data=data, user_id=current_user.id)
    return _format_event_read(event)


@router.put("/events/{event_id}", response_model=PlanningEventRead)
def update_planning_event(
    event_id: int,
    data: PlanningEventUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("planning.manage")),
):
    """Update an existing planning event."""
    event = PlanningService.update_event(db=db, event_id=event_id, data=data)
    if not event:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Événement de planning {event_id} introuvable.",
        )
    return _format_event_read(event)


@router.post("/events/{event_id}/reschedule", response_model=PlanningEventRead)
def reschedule_planning_event(
    event_id: int,
    data: PlanningEventReschedule,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("planning.manage")),
):
    """Quick reschedule / move event to new dates."""
    event = PlanningService.reschedule_event(db=db, event_id=event_id, data=data)
    if not event:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Événement de planning {event_id} introuvable.",
        )
    return _format_event_read(event)


@router.post("/events/{event_id}/complete", response_model=PlanningEventRead)
def complete_planning_event(
    event_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("planning.manage")),
):
    """Mark a planning event as completed."""
    event = PlanningService.complete_event(db=db, event_id=event_id)
    if not event:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Événement de planning {event_id} introuvable.",
        )
    return _format_event_read(event)


@router.delete("/events/{event_id}", status_code=status.HTTP_200_OK)
def delete_planning_event(
    event_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("planning.manage")),
):
    """Delete a planning event."""
    deleted = PlanningService.delete_event(db=db, event_id=event_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Événement de planning {event_id} introuvable.",
        )
    return {"message": "Événement de planning supprimé avec succès."}


@router.get("/stats", response_model=PlanningStats)
def get_planning_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("planning.view")),
):
    """Get key metrics and stats for the planning dashboard (scoped to the events visible to the account)."""
    return PlanningService.get_stats(db=db, scope_filters=_planning_scope(current_user))


@router.post("/sync", response_model=PlanningSyncResponse)
def sync_erp_planning(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("planning.manage")),
):
    """Trigger intelligent live synchronization from all ERP modules into the Planning."""
    return PlanningService.sync_all_modules(db=db)


@router.get("/rules", response_model=List[PlanningRuleRead])
def list_planning_rules(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("planning.view")),
):
    """Get all automatic planning rules."""
    rules = PlanningService.get_rules(db=db)
    return [PlanningRuleRead.model_validate(r) for r in rules]


@router.put("/rules/{rule_id}", response_model=PlanningRuleRead)
def update_planning_rule(
    rule_id: int,
    data: PlanningRuleUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("planning.manage")),
):
    """Update configuration of an automatic planning rule."""
    rule = PlanningService.update_rule(db=db, rule_id=rule_id, data=data)
    if not rule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Règle de planning {rule_id} introuvable.",
        )
    return PlanningRuleRead.model_validate(rule)


@router.post("/check-reminders")
def check_planning_reminders(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("planning.manage")),
):
    """Check due reminders and dispatch in-app notifications."""
    dispatched = PlanningService.check_and_dispatch_reminders(db=db)
    return {"message": f"{dispatched} notifications de rappel envoyées.", "dispatched_count": dispatched}

