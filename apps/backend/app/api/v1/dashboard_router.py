from typing import Dict, Tuple

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.user_model import User
from app.schemas.dashboard_schemas import DashboardStatsResponse
from app.security.deps import get_current_user, is_admin_user, user_has_any_permission
from app.services.dashboard_services import DashboardService

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


# Dashboard section -> permission codes (any-of) required to receive it.
# Mirrors the guards of the module endpoints each section summarises.
# MUST stay identical to DASHBOARD_SECTION_PERMISSIONS in
# apps/frontend/src/lib/permissions.ts.
DASHBOARD_SECTION_PERMISSIONS: Dict[str, Tuple[str, ...]] = {
    "catalog": ("products.view",),
    "partners": ("partners.view", "customers.view", "suppliers.view"),
    "purchases": ("purchases.view",),
    "sales": ("sales.view",),
    "quotes": ("quotes.view",),
    "invoices": ("invoices.view",),
    "payments": ("payments.view",),
    "stock": ("stock.view",),
    "expenses": ("invoices.view",),  # expense endpoints are guarded by invoices.view
    "vehicles": ("vehicles.view", "stock.view"),
    "maintenance": ("interventions.view",),
}

# Recent activity item type -> permission codes (any-of)
RECENT_ACTIVITY_PERMISSIONS: Dict[str, Tuple[str, ...]] = {
    "payment": ("payments.view",),
    "invoice": ("invoices.view",),
    "credit_note": ("invoices.view",),
    "delivery_note": ("delivery_notes.view",),
    "sale": ("sales.view",),
    "purchase_order": ("purchases.view",),
}


def _scope_stats_to_user(stats: DashboardStatsResponse, user: User) -> DashboardStatsResponse:
    """Removes every section the user is not allowed to see. ADMIN receives the response unchanged."""
    if is_admin_user(user):
        return stats

    updates = {
        section: None
        for section, codes in DASHBOARD_SECTION_PERMISSIONS.items()
        if not user_has_any_permission(user, *codes)
    }
    updates["recent_activity"] = [
        item
        for item in stats.recent_activity
        if item.type in RECENT_ACTIVITY_PERMISSIONS
        and user_has_any_permission(user, *RECENT_ACTIVITY_PERMISSIONS[item.type])
    ]
    return stats.model_copy(update=updates)


@router.get(
    "/stats",
    response_model=DashboardStatsResponse,
    status_code=status.HTTP_200_OK,
)
@router.get(
    "/statistics",
    response_model=DashboardStatsResponse,
    status_code=status.HTTP_200_OK,
)
def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieves real database-backed metrics and chronological recent activity across all ERP modules.

    Sections the authenticated account is not authorized to see are returned as `null`
    (and unauthorized recent-activity items are removed). Calculations are unchanged.
    """
    stats = DashboardService.get_stats(db=db)
    return _scope_stats_to_user(stats, current_user)
