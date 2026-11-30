from datetime import datetime
from typing import Any, List, Optional
from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.user_model import User
from app.schemas.maintenance_schemas import (
    ConvertToWorkOrderRequest,
    EquipmentCreate,

    EquipmentResponse,
    EquipmentUpdate,
    InterventionClosureUpdate,
    InterventionCreate,
    InterventionPartCreate,
    InterventionPartResponse,
    InterventionPartUpdate,
    InterventionPlanCreate,
    InterventionRequestCreate,
    InterventionRequestResponse,
    InterventionRequestUpdate,
    InterventionResponse,
    InterventionStatusUpdate,
    InterventionTaskCreate,
    InterventionTaskResponse,
    InterventionTaskUpdate,
    InterventionUpdate,
    InterventionValidationUpdate,
    MaintenanceContractCreate,
    MaintenanceContractResponse,
    MaintenanceContractUpdate,
    MaintenanceStatsResponse,
)
from app.security.deps import get_current_user, require_permission
from app.services.maintenance_services import (
    EquipmentService,
    InterventionRequestService,
    InterventionService,
    MaintenanceContractService,
)

router = APIRouter(prefix="/maintenance", tags=["Maintenance & Interventions"])


def _parse_optional_id(val: Optional[Any], param_name: str = "id") -> Optional[int]:
    """
    Parses optional integer IDs from query parameters, safely treating empty strings,
    'ALL', 'null', 'undefined', and 'none' as None while raising HTTP 422 for genuinely malformed non-integer values.
    """
    if val is None:
        return None
    if isinstance(val, int):
        return val
    s = str(val).strip()
    if not s or s.upper() in ("ALL", "NULL", "UNDEFINED", "NONE", "NAN"):
        return None
    try:
        return int(s)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Paramètre invalide: '{val}' pour '{param_name}' doit être un entier valide ou omis.",
        )


# ----------------------------------------------------
# 1. STATS & PREVIEWS (Static routes declared first)
# ----------------------------------------------------
@router.get(
    "/stats",
    response_model=MaintenanceStatsResponse,
    status_code=status.HTTP_200_OK,
)
@router.get(
    "/statistics",
    response_model=MaintenanceStatsResponse,
    status_code=status.HTTP_200_OK,
)
def get_maintenance_stats(
    year: Optional[str] = Query(None),
    month: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Returns real business KPI statistics for maintenance operations."""
    return InterventionService.get_maintenance_stats(
        db=db,
        year=_parse_optional_id(year, "year"),
        month=_parse_optional_id(month, "month"),
    )


@router.get(
    "/next-code",
    response_model=dict,
    status_code=status.HTTP_200_OK,
)
def get_next_intervention_code(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Returns preview of next intervention / work order code."""
    return {"code": InterventionService.generate_intervention_code(db)}


@router.get(
    "/equipments/next-code",
    response_model=dict,
    status_code=status.HTTP_200_OK,
)
def get_next_equipment_code(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Returns preview of next equipment code."""
    return {"code": EquipmentService.generate_equipment_code(db)}


@router.get(
    "/requests/next-code",
    response_model=dict,
    status_code=status.HTTP_200_OK,
)
def get_next_request_code(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Returns preview of next service request code."""
    return {"code": InterventionRequestService.generate_request_number(db)}


@router.get(
    "/contracts/next-code",
    response_model=dict,
    status_code=status.HTTP_200_OK,
)
def get_next_contract_code(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Returns preview of next maintenance contract number."""
    return {"code": MaintenanceContractService.generate_contract_number(db)}


# ----------------------------------------------------
# 2. EQUIPMENT ENDPOINTS (Customer Weighing Instruments)
# ----------------------------------------------------
@router.get(
    "/equipments",
    response_model=List[EquipmentResponse],
    status_code=status.HTTP_200_OK,
)
def get_equipments(
    customer_id: Optional[str] = Query(None),
    equipment_type: Optional[str] = Query(None),
    instrument_category: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List installed customer equipments with optional filters."""
    equipments = EquipmentService.get_equipments(
        db=db,
        customer_id=_parse_optional_id(customer_id, "customer_id"),
        equipment_type=equipment_type,
        instrument_category=instrument_category,
        equipment_status=status,
        search=search,
        skip=skip,
        limit=limit,
    )
    result = []
    for eq in equipments:
        resp = EquipmentResponse.model_validate(eq)
        resp.interventions_count = len(eq.interventions)
        result.append(resp)
    return result


@router.post(
    "/equipments",
    response_model=EquipmentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_equipment(
    data: EquipmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Register a new customer equipment installation."""
    equipment = EquipmentService.create_equipment(db=db, data=data)
    resp = EquipmentResponse.model_validate(equipment)
    resp.interventions_count = 0
    return resp


@router.get(
    "/equipments/{equipment_id}",
    response_model=EquipmentResponse,
    status_code=status.HTTP_200_OK,
)
def get_equipment_by_id(
    equipment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get single equipment details."""
    equipment = EquipmentService.get_equipment_by_id(db=db, equipment_id=equipment_id)
    resp = EquipmentResponse.model_validate(equipment)
    resp.interventions_count = len(equipment.interventions)
    return resp


@router.put(
    "/equipments/{equipment_id}",
    response_model=EquipmentResponse,
    status_code=status.HTTP_200_OK,
)
@router.patch(
    "/equipments/{equipment_id}",
    response_model=EquipmentResponse,
    status_code=status.HTTP_200_OK,
)
def update_equipment(
    equipment_id: int,
    data: EquipmentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update equipment details."""
    equipment = EquipmentService.update_equipment(db=db, equipment_id=equipment_id, data=data)
    resp = EquipmentResponse.model_validate(equipment)
    resp.interventions_count = len(equipment.interventions)
    return resp


@router.delete(
    "/equipments/{equipment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_equipment(
    equipment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete an equipment."""
    EquipmentService.delete_equipment(db=db, equipment_id=equipment_id)
    return None


@router.get(
    "/equipments/{equipment_id}/history",
    response_model=List[InterventionResponse],
    status_code=status.HTTP_200_OK,
)
def get_equipment_history(
    equipment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Returns the full chronological intervention history for this equipment."""
    return EquipmentService.get_equipment_history(db=db, equipment_id=equipment_id)


# ----------------------------------------------------
# 3. MAINTENANCE CONTRACTS
# ----------------------------------------------------
@router.get(
    "/contracts",
    response_model=List[MaintenanceContractResponse],
    status_code=status.HTTP_200_OK,
)
def get_contracts(
    customer_id: Optional[str] = Query(None),
    contract_type: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List maintenance contracts with optional filters."""
    return MaintenanceContractService.get_contracts(
        db=db,
        customer_id=_parse_optional_id(customer_id, "customer_id"),
        contract_type=contract_type,
        status_filter=status,
        search=search,
        skip=skip,
        limit=limit,
    )


@router.post(
    "/contracts",
    response_model=MaintenanceContractResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_contract(
    data: MaintenanceContractCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new maintenance contract."""
    return MaintenanceContractService.create_contract(
        db=db,
        user_id=current_user.id,
        data=data,
    )


@router.get(
    "/contracts/{contract_id}",
    response_model=MaintenanceContractResponse,
    status_code=status.HTTP_200_OK,
)
def get_contract_by_id(
    contract_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get single maintenance contract details."""
    return MaintenanceContractService.get_contract_by_id(db=db, contract_id=contract_id)


@router.put(
    "/contracts/{contract_id}",
    response_model=MaintenanceContractResponse,
    status_code=status.HTTP_200_OK,
)
@router.patch(
    "/contracts/{contract_id}",
    response_model=MaintenanceContractResponse,
    status_code=status.HTTP_200_OK,
)
def update_contract(
    contract_id: int,
    data: MaintenanceContractUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update maintenance contract."""
    return MaintenanceContractService.update_contract(db=db, contract_id=contract_id, data=data)


@router.delete(
    "/contracts/{contract_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_contract(
    contract_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a maintenance contract."""
    MaintenanceContractService.delete_contract(db=db, contract_id=contract_id)
    return None


# ----------------------------------------------------
# 4. SERVICE REQUESTS (Demandes d'intervention)
# ----------------------------------------------------
@router.get(
    "/requests",
    response_model=List[InterventionRequestResponse],
    status_code=status.HTTP_200_OK,
)
def get_requests(
    customer_id: Optional[str] = Query(None),
    equipment_id: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List service requests with optional filters."""
    return InterventionRequestService.get_requests(
        db=db,
        customer_id=_parse_optional_id(customer_id, "customer_id"),
        equipment_id=_parse_optional_id(equipment_id, "equipment_id"),
        status_filter=status,
        search=search,
        skip=skip,
        limit=limit,
    )


@router.post(
    "/requests",
    response_model=InterventionRequestResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_request(
    data: InterventionRequestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new service request from customer."""
    return InterventionRequestService.create_request(
        db=db,
        user_id=current_user.id,
        data=data,
    )


@router.get(
    "/requests/{request_id}",
    response_model=InterventionRequestResponse,
    status_code=status.HTTP_200_OK,
)
def get_request_by_id(
    request_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get single service request details."""
    return InterventionRequestService.get_request_by_id(db=db, request_id=request_id)


@router.put(
    "/requests/{request_id}",
    response_model=InterventionRequestResponse,
    status_code=status.HTTP_200_OK,
)
@router.patch(
    "/requests/{request_id}",
    response_model=InterventionRequestResponse,
    status_code=status.HTTP_200_OK,
)
def update_request(
    request_id: int,
    data: InterventionRequestUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update service request and qualification."""
    return InterventionRequestService.update_request(db=db, request_id=request_id, data=data)


@router.delete(
    "/requests/{request_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_request(
    request_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a service request."""
    InterventionRequestService.delete_request(db=db, request_id=request_id)
    return None


@router.post(
    "/requests/{request_id}/convert-to-work-order",
    response_model=InterventionResponse,
    status_code=status.HTTP_201_CREATED,
)
def convert_request_to_work_order(
    request_id: int,
    data: Optional[ConvertToWorkOrderRequest] = Body(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Convert an authorized request to an active work order / intervention."""
    return InterventionRequestService.convert_to_work_order(
        db=db,
        user_id=current_user.id,
        request_id=request_id,
        data=data,
    )


# ----------------------------------------------------
# 5. TASK & PART DIRECT OPERATIONS
# ----------------------------------------------------
@router.put(
    "/tasks/{task_id}",
    response_model=InterventionTaskResponse,
    status_code=status.HTTP_200_OK,
)
@router.patch(
    "/tasks/{task_id}",
    response_model=InterventionTaskResponse,
    status_code=status.HTTP_200_OK,
)
def update_task(
    task_id: int,
    data: InterventionTaskUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update task status, notes, or description."""
    return InterventionService.update_task(db=db, task_id=task_id, data=data)


@router.delete(
    "/tasks/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a task."""
    InterventionService.delete_task(db=db, task_id=task_id)
    return None


@router.put(
    "/parts/{part_id}",
    response_model=InterventionPartResponse,
    status_code=status.HTTP_200_OK,
)
@router.patch(
    "/parts/{part_id}",
    response_model=InterventionPartResponse,
    status_code=status.HTTP_200_OK,
)
def update_part(
    part_id: int,
    data: InterventionPartUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update used part quantity or price."""
    return InterventionService.update_part(db=db, part_id=part_id, data=data)


@router.delete(
    "/parts/{part_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_part(
    part_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a used part."""
    InterventionService.delete_part(db=db, part_id=part_id)
    return None


# ----------------------------------------------------
# 6. INTERVENTIONS / WORK ORDERS
# ----------------------------------------------------
@router.get(
    "",
    response_model=List[InterventionResponse],
    status_code=status.HTTP_200_OK,
)
@router.get(
    "/interventions",
    response_model=List[InterventionResponse],
    status_code=status.HTTP_200_OK,
)
def get_interventions(
    customer_id: Optional[str] = Query(None),
    equipment_id: Optional[str] = Query(None),
    technician_id: Optional[str] = Query(None),
    vehicle_id: Optional[str] = Query(None),
    intervention_type: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    administrative_status: Optional[str] = Query(None),
    execution_status: Optional[str] = Query(None),
    technical_result: Optional[str] = Query(None),
    report_status: Optional[str] = Query(None),
    financial_status: Optional[str] = Query(None),
    priority: Optional[str] = Query(None),
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    year: Optional[str] = Query(None),
    month: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List interventions with extensive filtering options across all 5 status dimensions."""
    return InterventionService.get_interventions(
        db=db,
        customer_id=_parse_optional_id(customer_id, "customer_id"),
        equipment_id=_parse_optional_id(equipment_id, "equipment_id"),
        technician_id=_parse_optional_id(technician_id, "technician_id"),
        vehicle_id=_parse_optional_id(vehicle_id, "vehicle_id"),
        intervention_type=intervention_type,
        intervention_status=status,
        administrative_status=administrative_status,
        execution_status=execution_status,
        technical_result=technical_result,
        report_status=report_status,
        financial_status=financial_status,
        priority=priority,
        date_from=date_from,
        date_to=date_to,
        year=_parse_optional_id(year, "year"),
        month=_parse_optional_id(month, "month"),
        search=search,
        skip=skip,
        limit=limit,
    )


@router.post(
    "",
    response_model=InterventionResponse,
    status_code=status.HTTP_201_CREATED,
)
@router.post(
    "/interventions",
    response_model=InterventionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_intervention(
    data: InterventionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new technical intervention."""
    return InterventionService.create_intervention(
        db=db,
        user_id=current_user.id,
        data=data,
    )


@router.get(
    "/{intervention_id}",
    response_model=InterventionResponse,
    status_code=status.HTTP_200_OK,
)
@router.get(
    "/interventions/{intervention_id}",
    response_model=InterventionResponse,
    status_code=status.HTTP_200_OK,
)
def get_intervention_by_id(
    intervention_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get single intervention with tasks, parts, vehicle and metrological test details."""
    return InterventionService.get_intervention_by_id(db=db, intervention_id=intervention_id)


@router.put(
    "/{intervention_id}",
    response_model=InterventionResponse,
    status_code=status.HTTP_200_OK,
)
@router.patch(
    "/{intervention_id}",
    response_model=InterventionResponse,
    status_code=status.HTTP_200_OK,
)
@router.put(
    "/interventions/{intervention_id}",
    response_model=InterventionResponse,
    status_code=status.HTTP_200_OK,
)
@router.patch(
    "/interventions/{intervention_id}",
    response_model=InterventionResponse,
    status_code=status.HTTP_200_OK,
)
def update_intervention(
    intervention_id: int,
    data: InterventionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update intervention details, phased execution records, or costs."""
    return InterventionService.update_intervention(db=db, intervention_id=intervention_id, data=data)


@router.patch(
    "/{intervention_id}/status",
    response_model=InterventionResponse,
    status_code=status.HTTP_200_OK,
)
@router.patch(
    "/interventions/{intervention_id}/status",
    response_model=InterventionResponse,
    status_code=status.HTTP_200_OK,
)
def update_intervention_status(
    intervention_id: int,
    data: InterventionStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Quick update intervention status."""
    return InterventionService.update_intervention_status(
        db=db,
        intervention_id=intervention_id,
        data=data,
    )


@router.post(
    "/{intervention_id}/plan",
    response_model=InterventionResponse,
    status_code=status.HTTP_200_OK,
)
@router.post(
    "/interventions/{intervention_id}/plan",
    response_model=InterventionResponse,
    status_code=status.HTTP_200_OK,
)
def plan_intervention(
    intervention_id: int,
    data: InterventionPlanCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Plan work order: assign technician, fleet vehicle, scheduled timeframe."""
    return InterventionService.plan_intervention(
        db=db,
        intervention_id=intervention_id,
        data=data,
    )


@router.post(
    "/{intervention_id}/validate",
    response_model=InterventionResponse,
    status_code=status.HTTP_200_OK,
)
@router.post(
    "/interventions/{intervention_id}/validate",
    response_model=InterventionResponse,
    status_code=status.HTTP_200_OK,
)
@router.post(
    "/{intervention_id}/validate-report",
    response_model=InterventionResponse,
    status_code=status.HTTP_200_OK,
)
@router.post(
    "/interventions/{intervention_id}/validate-report",
    response_model=InterventionResponse,
    status_code=status.HTTP_200_OK,
)
def validate_technical_report(
    intervention_id: int,
    data: InterventionValidationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("interventions.validate")),
):
    """SAV / Technical manager validation of the completed technical report. Locks report."""
    return InterventionService.validate_report(
        db=db,
        user_id=current_user.id,
        intervention_id=intervention_id,
        data=data,
    )


@router.post(
    "/{intervention_id}/close",
    response_model=InterventionResponse,
    status_code=status.HTTP_200_OK,
)
@router.post(
    "/interventions/{intervention_id}/close",
    response_model=InterventionResponse,
    status_code=status.HTTP_200_OK,
)
def close_intervention(
    intervention_id: int,
    data: InterventionClosureUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("interventions.close")),
):
    """Administrative and financial closure with complete compliance validation."""
    return InterventionService.close_intervention(
        db=db,
        user_id=current_user.id,
        intervention_id=intervention_id,
        data=data,
    )


@router.delete(
    "/{intervention_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
@router.delete(
    "/interventions/{intervention_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_intervention(
    intervention_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete an intervention."""
    InterventionService.delete_intervention(db=db, intervention_id=intervention_id)
    return None


@router.post(
    "/{intervention_id}/tasks",
    response_model=InterventionTaskResponse,
    status_code=status.HTTP_201_CREATED,
)
@router.post(
    "/interventions/{intervention_id}/tasks",
    response_model=InterventionTaskResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_task_to_intervention(
    intervention_id: int,
    data: InterventionTaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Add a structured task step to an existing intervention."""
    return InterventionService.add_task(db=db, intervention_id=intervention_id, data=data)


@router.post(
    "/{intervention_id}/parts",
    response_model=InterventionPartResponse,
    status_code=status.HTTP_201_CREATED,
)
@router.post(
    "/interventions/{intervention_id}/parts",
    response_model=InterventionPartResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_part_to_intervention(
    intervention_id: int,
    data: InterventionPartCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Add a used spare part / consumable to an existing intervention."""
    return InterventionService.add_part(db=db, intervention_id=intervention_id, data=data)


@router.post(
    "/{intervention_id}/create-invoice",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("invoices.create"))],
)
@router.post(
    "/interventions/{intervention_id}/create-invoice",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("invoices.create"))],
)
def create_invoice_for_intervention(
    intervention_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("invoices.create")),
):
    """Generates customer invoice for this completed intervention with labor and parts breakdown."""
    from app.services.invoice_services import InvoiceService
    from app.schemas.invoice_schemas import InvoiceFromInterventionCreate
    payload = InvoiceFromInterventionCreate(intervention_id=intervention_id)
    return InvoiceService.create_invoice_from_intervention(db=db, data=payload, user_id=current_user.id)
