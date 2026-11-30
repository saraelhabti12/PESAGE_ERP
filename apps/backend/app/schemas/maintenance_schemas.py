from datetime import datetime
from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.maintenance_model import (
    AccuracyClass,
    AdministrativeStatus,
    CommercialCoverage,
    CommissioningDecision,
    ContractStatus,
    ContractType,
    EquipmentStatus,
    EquipmentType,
    ExecutionStatus,
    FinancialStatus,
    InstrumentCategory,
    InterventionPriority,
    InterventionStatus,
    InterventionType,
    MetrologicalConformity,
    ReportStatus,
    RequestOrigin,
    RequestStatus,
    TaskStatus,
    TechnicalResult,
)


def _sanitize_empty_strings(data: Any) -> Any:
    if isinstance(data, dict):
        # Normalize field aliases between frontend form and backend schema
        if "symptom_observed" in data and "initial_visual_condition" not in data:
            data["initial_visual_condition"] = data["symptom_observed"]
        if "initial_condition" in data and "initial_visual_condition" not in data:
            data["initial_visual_condition"] = data["initial_condition"]
        if "seals_condition" in data and "initial_sealings_condition" not in data:
            data["initial_sealings_condition"] = data["seals_condition"]
        if "root_cause" in data and "root_cause_identified" not in data:
            data["root_cause_identified"] = data["root_cause"]
        if "standard_weights_used" in data and "standard_weights_details" not in data:
            data["standard_weights_details"] = data["standard_weights_used"]
        if "standard_weights_used" in data and "tools_and_standards_used" not in data:
            data["tools_and_standards_used"] = data["standard_weights_used"]
        if "test_procedure" in data and "metrological_test_conditions" not in data:
            data["metrological_test_conditions"] = data["test_procedure"]
        if "reserves_and_restrictions" in data and "commissioning_notes" not in data:
            data["commissioning_notes"] = data["reserves_and_restrictions"]
        if "next_actions" in data and "next_steps" not in data:
            data["next_steps"] = data["next_actions"]
        if "departure_time" in data and "actual_departure_time" not in data:
            data["actual_departure_time"] = data["departure_time"]
        if "arrival_time" in data and "actual_arrival_time" not in data:
            data["actual_arrival_time"] = data["arrival_time"]

        # Contract field aliases
        if "contract_amount_ht" in data and ("amount_ht" not in data or data["amount_ht"] is None):
            data["amount_ht"] = data["contract_amount_ht"]
        if "amount_ht" in data and ("contract_amount_ht" not in data or data["contract_amount_ht"] is None):
            data["contract_amount_ht"] = data["amount_ht"]
        if "periodic_visits_per_year" in data and ("included_visits" not in data or data["included_visits"] is None):
            data["included_visits"] = data["periodic_visits_per_year"]
        if "included_visits" in data and ("periodic_visits_per_year" not in data or data["periodic_visits_per_year"] is None):
            data["periodic_visits_per_year"] = data["included_visits"]
        if "renewal_period_months" in data and ("periodicity_months" not in data or data["periodicity_months"] is None):
            data["periodicity_months"] = data["renewal_period_months"]
        if "periodicity_months" in data and ("renewal_period_months" not in data or data["renewal_period_months"] is None):
            data["renewal_period_months"] = data["periodicity_months"]

        # Request field aliases
        if "issue_description" in data and ("client_symptom" not in data or not data["client_symptom"]):
            data["client_symptom"] = data["issue_description"]
        if "client_symptom" in data and ("issue_description" not in data or not data["issue_description"]):
            data["issue_description"] = data["client_symptom"]

        # Request origin enum normalization
        origin = data.get("request_origin")
        if origin == "CLIENT_COMPLAINT":
            data["request_origin"] = "CUSTOMER_CLAIM"
        elif origin == "PREVENTIVE_CONTRACT":
            data["request_origin"] = "CONTRACT_PREVENTIVE"
        elif origin == "PERIODIC_EXPIRY":
            data["request_origin"] = "REGULATORY_DEADLINE"
        elif origin == "INSTALLATION_REQUEST":
            data["request_origin"] = "OTHER"

        # Commercial coverage enum normalization
        coverage = data.get("commercial_coverage")
        if coverage == "GOODWILL_GESTURE":
            data["commercial_coverage"] = "PENDING_REVIEW"

        # Contract type enum normalization
        ctype = data.get("contract_type")
        if ctype == "PREVENTIVE_AND_CURATIVE":
            data["contract_type"] = "PREVENTIVE_CORRECTIVE"
        elif ctype == "CALIBRATION_ONLY":
            data["contract_type"] = "LEGAL_METROLOGY"

        # Metrological conformity enum normalization
        m_conf = data.get("metrological_conformity")
        if m_conf == "CONFORM":
            data["metrological_conformity"] = "CONFORME"
        elif m_conf == "NON_CONFORM":
            data["metrological_conformity"] = "NON_CONFORME"
        elif m_conf in ("NOT_APPLICABLE", "NON_APPLICABLE"):
            data["metrological_conformity"] = "NON_APPLICABLE"

        cleaned = {}
        for k, v in data.items():
            if isinstance(v, str):
                v_str = v.strip()
                if v_str == "" and (
                    "date" in k
                    or "_at" in k
                    or "start" in k
                    or "end" in k
                    or "time" in k
                    or k.endswith("_id")
                    or "cost" in k
                    or "capacity" in k
                    or "scale_interval" in k
                    or "graduation" in k
                    or "hours" in k
                    or "amount" in k
                    or "visits" in k
                    or "periodicity" in k
                    or "conformity" in k
                    or "decision" in k
                    or "result" in k
                    or "status" in k
                ):
                    cleaned[k] = None
                else:
                    cleaned[k] = v
            elif isinstance(v, dict):
                cleaned[k] = _sanitize_empty_strings(v)
            elif isinstance(v, list):
                cleaned[k] = [_sanitize_empty_strings(item) if isinstance(item, dict) else item for item in v]
            else:
                cleaned[k] = v
        return cleaned
    return data



# ----------------------------------------------------
# MINIMAL SHARED SCHEMAS
# ----------------------------------------------------
class CustomerMini(BaseModel):
    id: int
    legal_name: Optional[str] = None
    trade_name: Optional[str] = None
    company_name: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    city: Optional[str] = None
    address: Optional[str] = None
    ice: Optional[str] = None

    model_config = ConfigDict(from_attributes=True, extra="allow")


class TechnicianMini(BaseModel):
    id: int
    first_name: str
    last_name: str
    employee_code: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    job_title: Optional[str] = None
    position: Optional[str] = None

    model_config = ConfigDict(from_attributes=True, extra="allow")


class VehicleMini(BaseModel):
    id: int
    registration_number: Optional[str] = None
    brand: Optional[str] = None
    model: Optional[str] = None
    status: Optional[str] = None

    model_config = ConfigDict(from_attributes=True, extra="allow")


class UserMini(BaseModel):
    id: int
    email: str
    first_name: Optional[str] = None
    last_name: Optional[str] = None

    model_config = ConfigDict(from_attributes=True, extra="allow")


class ProductMini(BaseModel):
    id: int
    sku: Optional[str] = None
    reference: Optional[str] = None
    name: Optional[str] = None
    price: Optional[float] = None

    model_config = ConfigDict(from_attributes=True, extra="allow")


class QuoteMini(BaseModel):
    id: int
    reference: str
    status: str
    total_ttc: Optional[float] = None

    model_config = ConfigDict(from_attributes=True, extra="allow")


# ----------------------------------------------------
# EQUIPMENT SCHEMAS (Parc Instruments Clients IPFNA/IPFA)
# ----------------------------------------------------
class EquipmentBase(BaseModel):
    equipment_code: Optional[str] = None
    customer_id: int
    designation: str
    equipment_type: EquipmentType = EquipmentType.PONTS_BASCULES
    instrument_category: InstrumentCategory = InstrumentCategory.IPFNA
    accuracy_class: Optional[AccuracyClass] = AccuracyClass.CLASSE_III
    brand: Optional[str] = None
    model: Optional[str] = None
    serial_number: Optional[str] = None
    client_asset_number: Optional[str] = None
    model_approval_number: Optional[str] = None
    site_name: Optional[str] = None
    site_address: Optional[str] = None
    city: Optional[str] = None
    installation_date: Optional[datetime] = None

    capacity_max: Optional[float] = None
    capacity_min: Optional[float] = None
    scale_interval_e: Optional[float] = None
    scale_interval_d: Optional[float] = None
    graduation: Optional[float] = None
    num_scale_intervals_n: Optional[int] = None

    sealing_notes: Optional[str] = None
    verification_sticker: Optional[str] = None
    last_verification_date: Optional[datetime] = None
    next_verification_date: Optional[datetime] = None
    warranty_end_date: Optional[datetime] = None
    has_active_contract: bool = False

    status: EquipmentStatus = EquipmentStatus.OPERATIONAL
    notes: Optional[str] = None

    @model_validator(mode="before")
    @classmethod
    def sanitize_inputs(cls, data: Any) -> Any:
        return _sanitize_empty_strings(data)


class EquipmentCreate(EquipmentBase):
    pass


class EquipmentUpdate(BaseModel):
    customer_id: Optional[int] = None
    designation: Optional[str] = None
    equipment_type: Optional[EquipmentType] = None
    instrument_category: Optional[InstrumentCategory] = None
    accuracy_class: Optional[AccuracyClass] = None
    brand: Optional[str] = None
    model: Optional[str] = None
    serial_number: Optional[str] = None
    client_asset_number: Optional[str] = None
    model_approval_number: Optional[str] = None
    site_name: Optional[str] = None
    site_address: Optional[str] = None
    city: Optional[str] = None
    installation_date: Optional[datetime] = None

    capacity_max: Optional[float] = None
    capacity_min: Optional[float] = None
    scale_interval_e: Optional[float] = None
    scale_interval_d: Optional[float] = None
    graduation: Optional[float] = None
    num_scale_intervals_n: Optional[int] = None

    sealing_notes: Optional[str] = None
    verification_sticker: Optional[str] = None
    last_verification_date: Optional[datetime] = None
    next_verification_date: Optional[datetime] = None
    warranty_end_date: Optional[datetime] = None
    has_active_contract: Optional[bool] = None

    status: Optional[EquipmentStatus] = None
    notes: Optional[str] = None

    @model_validator(mode="before")
    @classmethod
    def sanitize_inputs(cls, data: Any) -> Any:
        return _sanitize_empty_strings(data)


class EquipmentMini(BaseModel):
    id: int
    equipment_code: str
    designation: str
    instrument_category: InstrumentCategory = InstrumentCategory.IPFNA
    equipment_type: EquipmentType = EquipmentType.PONTS_BASCULES
    brand: Optional[str] = None
    model: Optional[str] = None
    serial_number: Optional[str] = None
    capacity_max: Optional[float] = None
    scale_interval_e: Optional[float] = None
    status: EquipmentStatus

    model_config = ConfigDict(from_attributes=True)


class EquipmentResponse(BaseModel):
    id: int
    equipment_code: str
    customer_id: int
    designation: str
    equipment_type: EquipmentType
    instrument_category: InstrumentCategory
    accuracy_class: Optional[AccuracyClass] = None
    brand: Optional[str] = None
    model: Optional[str] = None
    serial_number: Optional[str] = None
    client_asset_number: Optional[str] = None
    model_approval_number: Optional[str] = None
    site_name: Optional[str] = None
    site_address: Optional[str] = None
    city: Optional[str] = None
    installation_date: Optional[datetime] = None

    capacity_max: Optional[float] = None
    capacity_min: Optional[float] = None
    scale_interval_e: Optional[float] = None
    scale_interval_d: Optional[float] = None
    graduation: Optional[float] = None
    num_scale_intervals_n: Optional[int] = None

    sealing_notes: Optional[str] = None
    verification_sticker: Optional[str] = None
    last_verification_date: Optional[datetime] = None
    next_verification_date: Optional[datetime] = None
    warranty_end_date: Optional[datetime] = None
    has_active_contract: bool = False

    status: EquipmentStatus
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    customer: Optional[CustomerMini] = None
    interventions_count: int = 0

    model_config = ConfigDict(from_attributes=True, extra="allow")


# ----------------------------------------------------
# MAINTENANCE CONTRACT SCHEMAS
# ----------------------------------------------------
class MaintenanceContractCreate(BaseModel):
    customer_id: int
    title: str
    contract_type: ContractType = ContractType.PREVENTIVE_ONLY
    status: ContractStatus = ContractStatus.ACTIVE
    start_date: datetime
    end_date: datetime
    periodicity_months: int = 6
    included_visits: int = 2
    amount_ht: float = 0.0
    notes: Optional[str] = None
    equipment_ids: Optional[List[int]] = []

    # Frontend alias compatibility fields
    contract_amount_ht: Optional[float] = None
    periodic_visits_per_year: Optional[int] = None
    renewal_period_months: Optional[int] = None

    @model_validator(mode="before")
    @classmethod
    def sanitize_inputs(cls, data: Any) -> Any:
        return _sanitize_empty_strings(data)

    @model_validator(mode="after")
    def validate_dates(self) -> "MaintenanceContractCreate":
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("end_date must be greater than or equal to start_date")
        return self


class MaintenanceContractUpdate(BaseModel):
    title: Optional[str] = None
    contract_type: Optional[ContractType] = None
    status: Optional[ContractStatus] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    periodicity_months: Optional[int] = None
    included_visits: Optional[int] = None
    completed_visits: Optional[int] = None
    amount_ht: Optional[float] = None
    notes: Optional[str] = None
    equipment_ids: Optional[List[int]] = None

    # Frontend alias compatibility fields
    contract_amount_ht: Optional[float] = None
    periodic_visits_per_year: Optional[int] = None
    renewal_period_months: Optional[int] = None

    @model_validator(mode="before")
    @classmethod
    def sanitize_inputs(cls, data: Any) -> Any:
        return _sanitize_empty_strings(data)

    @model_validator(mode="after")
    def validate_dates(self) -> "MaintenanceContractUpdate":
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("end_date must be greater than or equal to start_date")
        return self


class MaintenanceContractResponse(BaseModel):
    id: int
    contract_number: str
    customer_id: int
    title: str
    contract_type: ContractType
    status: ContractStatus
    start_date: datetime
    end_date: datetime
    periodicity_months: int
    included_visits: int
    completed_visits: int
    amount_ht: float
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    customer: Optional[CustomerMini] = None
    equipments: List[EquipmentMini] = []

    # Frontend display aliases
    contract_amount_ht: Optional[float] = None
    periodic_visits_per_year: Optional[int] = None
    completed_visits_count: Optional[int] = None
    renewal_period_months: Optional[int] = None

    model_config = ConfigDict(from_attributes=True, extra="allow")

    @model_validator(mode="after")
    def populate_frontend_aliases(self) -> "MaintenanceContractResponse":
        if self.contract_amount_ht is None:
            self.contract_amount_ht = float(self.amount_ht) if self.amount_ht is not None else 0.0
        if self.periodic_visits_per_year is None:
            self.periodic_visits_per_year = self.included_visits
        if self.completed_visits_count is None:
            self.completed_visits_count = self.completed_visits
        if self.renewal_period_months is None:
            self.renewal_period_months = self.periodicity_months
        return self


# ----------------------------------------------------
# INTERVENTION REQUEST SCHEMAS (Demandes Client)
# ----------------------------------------------------
class InterventionRequestCreate(BaseModel):
    customer_id: int
    equipment_id: Optional[int] = None
    request_date: Optional[datetime] = None
    contact_name: Optional[str] = None
    contact_phone: Optional[str] = None
    contact_email: Optional[str] = None
    site_location: Optional[str] = None
    request_origin: RequestOrigin = RequestOrigin.CUSTOMER_CLAIM
    intervention_type: InterventionType = InterventionType.CORRECTIVE_MAINTENANCE
    urgency_level: InterventionPriority = InterventionPriority.NORMAL
    client_symptom: str
    problem_details: Optional[str] = None
    commercial_coverage: CommercialCoverage = CommercialCoverage.PENDING_REVIEW
    quote_id: Optional[int] = None
    customer_po_number: Optional[str] = None
    authorization_reference: Optional[str] = None
    is_authorized: bool = False
    internal_comments: Optional[str] = None

    # Frontend alias compatibility fields
    issue_description: Optional[str] = None

    @model_validator(mode="before")
    @classmethod
    def sanitize_inputs(cls, data: Any) -> Any:
        return _sanitize_empty_strings(data)


class InterventionRequestUpdate(BaseModel):
    customer_id: Optional[int] = None
    equipment_id: Optional[int] = None
    contact_name: Optional[str] = None
    contact_phone: Optional[str] = None
    contact_email: Optional[str] = None
    site_location: Optional[str] = None
    request_origin: Optional[RequestOrigin] = None
    intervention_type: Optional[InterventionType] = None
    urgency_level: Optional[InterventionPriority] = None
    client_symptom: Optional[str] = None
    problem_details: Optional[str] = None
    commercial_coverage: Optional[CommercialCoverage] = None
    quote_id: Optional[int] = None
    customer_po_number: Optional[str] = None
    authorization_reference: Optional[str] = None
    is_authorized: Optional[bool] = None
    status: Optional[RequestStatus] = None
    internal_comments: Optional[str] = None

    # Frontend alias compatibility fields
    issue_description: Optional[str] = None

    @model_validator(mode="before")
    @classmethod
    def sanitize_inputs(cls, data: Any) -> Any:
        return _sanitize_empty_strings(data)


class ConvertToWorkOrderRequest(BaseModel):
    quote_id: Optional[int] = None
    customer_po_number: Optional[str] = None
    authorization_reference: Optional[str] = None
    commercial_coverage: Optional[CommercialCoverage] = None

    model_config = ConfigDict(from_attributes=True, extra="allow")

    @model_validator(mode="before")
    @classmethod
    def sanitize_inputs(cls, data: Any) -> Any:
        return _sanitize_empty_strings(data) if isinstance(data, dict) else data



class InterventionRequestResponse(BaseModel):
    id: int
    request_number: str
    customer_id: int
    equipment_id: Optional[int] = None
    request_date: datetime
    contact_name: Optional[str] = None
    contact_phone: Optional[str] = None
    contact_email: Optional[str] = None
    site_location: Optional[str] = None
    request_origin: RequestOrigin
    intervention_type: InterventionType
    urgency_level: InterventionPriority
    client_symptom: str
    problem_details: Optional[str] = None
    commercial_coverage: CommercialCoverage
    quote_id: Optional[int] = None
    customer_po_number: Optional[str] = None
    authorization_reference: Optional[str] = None
    is_authorized: bool
    status: RequestStatus
    internal_comments: Optional[str] = None
    created_by: int
    created_at: datetime
    updated_at: datetime

    customer: Optional[CustomerMini] = None
    equipment: Optional[EquipmentMini] = None
    quote: Optional[QuoteMini] = None
    creator: Optional[UserMini] = None

    # Frontend alias compatibility field
    issue_description: Optional[str] = None

    model_config = ConfigDict(from_attributes=True, extra="allow")

    @model_validator(mode="after")
    def populate_frontend_aliases(self) -> "InterventionRequestResponse":
        if self.issue_description is None:
            self.issue_description = self.client_symptom
        return self


# ----------------------------------------------------
# TASK & PART SCHEMAS
# ----------------------------------------------------
class InterventionTaskBase(BaseModel):
    description: str
    status: TaskStatus = TaskStatus.PENDING
    notes: Optional[str] = None
    completed_at: Optional[datetime] = None
    order_index: int = 0

    @model_validator(mode="before")
    @classmethod
    def sanitize_inputs(cls, data: Any) -> Any:
        return _sanitize_empty_strings(data)


class InterventionTaskCreate(InterventionTaskBase):
    pass


class InterventionTaskUpdate(BaseModel):
    description: Optional[str] = None
    status: Optional[TaskStatus] = None
    notes: Optional[str] = None
    completed_at: Optional[datetime] = None
    order_index: Optional[int] = None

    @model_validator(mode="before")
    @classmethod
    def sanitize_inputs(cls, data: Any) -> Any:
        return _sanitize_empty_strings(data)


class InterventionTaskResponse(BaseModel):
    id: int
    intervention_id: int
    description: str
    status: TaskStatus
    notes: Optional[str] = None
    completed_at: Optional[datetime] = None
    order_index: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class InterventionPartBase(BaseModel):
    product_id: Optional[int] = None
    designation: str
    quantity: float = 1.0
    unit_price: float = 0.0
    tax_rate: float = 20.0
    total_ht: Optional[float] = None
    total_ttc: Optional[float] = None

    @model_validator(mode="before")
    @classmethod
    def sanitize_inputs(cls, data: Any) -> Any:
        return _sanitize_empty_strings(data)


class InterventionPartCreate(InterventionPartBase):
    pass


class InterventionPartUpdate(BaseModel):
    product_id: Optional[int] = None
    designation: Optional[str] = None
    quantity: Optional[float] = None
    unit_price: Optional[float] = None
    tax_rate: Optional[float] = None
    total_ht: Optional[float] = None
    total_ttc: Optional[float] = None

    @model_validator(mode="before")
    @classmethod
    def sanitize_inputs(cls, data: Any) -> Any:
        return _sanitize_empty_strings(data)


class InterventionPartResponse(BaseModel):
    id: int
    intervention_id: int
    product_id: Optional[int] = None
    designation: str
    quantity: float
    unit_price: float
    tax_rate: float
    total_ht: float
    total_ttc: float
    created_at: datetime
    product: Optional[ProductMini] = None

    model_config = ConfigDict(from_attributes=True)


# ----------------------------------------------------
# INTERVENTION (Ordre de Travail & Rapport) SCHEMAS
# ----------------------------------------------------
class InterventionBase(BaseModel):
    intervention_code: Optional[str] = None
    work_order_code: Optional[str] = None
    request_id: Optional[int] = None
    customer_id: int
    equipment_id: Optional[int] = None
    site: Optional[str] = None
    assigned_technician_id: Optional[int] = None
    vehicle_id: Optional[int] = None

    date_start: Optional[datetime] = None
    date_end: Optional[datetime] = None
    scheduled_start: Optional[datetime] = None
    scheduled_end: Optional[datetime] = None
    actual_departure_time: Optional[datetime] = None
    actual_arrival_time: Optional[datetime] = None
    actual_completion_time: Optional[datetime] = None
    travel_hours: float = 0.0
    work_hours: float = 0.0

    intervention_type: InterventionType = InterventionType.PREVENTIVE_MAINTENANCE
    priority: InterventionPriority = InterventionPriority.NORMAL
    status: InterventionStatus = InterventionStatus.SCHEDULED

    # Multi-dimensional statuses
    administrative_status: AdministrativeStatus = AdministrativeStatus.DRAFT
    execution_status: ExecutionStatus = ExecutionStatus.UNSCHEDULED
    technical_result: TechnicalResult = TechnicalResult.PENDING
    report_status: ReportStatus = ReportStatus.DRAFT
    financial_status: FinancialStatus = FinancialStatus.PENDING

    # Phase A: Initial State
    problem_description: Optional[str] = None
    initial_visual_condition: Optional[str] = None
    initial_sealings_condition: Optional[str] = None
    initial_zero_condition: Optional[str] = None

    # Phase B: Diagnostic
    diagnosis: Optional[str] = None
    controls_performed: Optional[str] = None
    root_cause_identified: Optional[str] = None
    unverified_hypotheses: Optional[str] = None

    # Phase C: Operations
    work_performed: Optional[str] = None
    adjustments_made: Optional[str] = None
    tools_and_standards_used: Optional[str] = None

    # Phase D: Metrological Tests
    metrological_test_conditions: Optional[str] = None
    standard_weights_details: Optional[str] = None
    metrological_tests_data: Optional[Union[Dict[str, Any], List[Any]]] = None
    metrological_conformity: MetrologicalConformity = MetrologicalConformity.NON_APPLICABLE

    # Phase E: Conclusion
    observations: Optional[str] = None
    recommendations: Optional[str] = None
    commissioning_decision: CommissioningDecision = CommissioningDecision.PENDING
    commissioning_notes: Optional[str] = None
    next_steps: Optional[str] = None
    subsequent_actions_required: Optional[str] = None
    next_maintenance_date: Optional[datetime] = None
    next_maintenance_mileage: Optional[float] = None

    # Costs
    labor_cost: float = 0.0
    parts_cost: float = 0.0
    travel_cost: float = 0.0
    other_cost: float = 0.0
    total_cost: Optional[float] = None

    # Commercial linkages
    quote_id: Optional[int] = None
    sale_id: Optional[int] = None
    invoice_id: Optional[int] = None
    notes: Optional[str] = None

    # Signatures
    technician_signature: Optional[str] = None
    client_signatory_name: Optional[str] = None
    client_signed_at: Optional[datetime] = None
    client_signature_data: Optional[str] = None

    @model_validator(mode="before")
    @classmethod
    def sanitize_inputs(cls, data: Any) -> Any:
        return _sanitize_empty_strings(data)


class InterventionCreate(InterventionBase):
    tasks: Optional[List[InterventionTaskCreate]] = []
    parts: Optional[List[InterventionPartCreate]] = []


class InterventionUpdate(BaseModel):
    customer_id: Optional[int] = None
    equipment_id: Optional[int] = None
    request_id: Optional[int] = None
    site: Optional[str] = None
    assigned_technician_id: Optional[int] = None
    vehicle_id: Optional[int] = None

    date_start: Optional[datetime] = None
    date_end: Optional[datetime] = None
    scheduled_start: Optional[datetime] = None
    scheduled_end: Optional[datetime] = None
    actual_departure_time: Optional[datetime] = None
    actual_arrival_time: Optional[datetime] = None
    actual_completion_time: Optional[datetime] = None
    travel_hours: Optional[float] = None
    work_hours: Optional[float] = None

    intervention_type: Optional[InterventionType] = None
    priority: Optional[InterventionPriority] = None
    status: Optional[InterventionStatus] = None

    administrative_status: Optional[AdministrativeStatus] = None
    execution_status: Optional[ExecutionStatus] = None
    technical_result: Optional[TechnicalResult] = None
    report_status: Optional[ReportStatus] = None
    financial_status: Optional[FinancialStatus] = None

    problem_description: Optional[str] = None
    initial_visual_condition: Optional[str] = None
    initial_sealings_condition: Optional[str] = None
    initial_zero_condition: Optional[str] = None

    diagnosis: Optional[str] = None
    controls_performed: Optional[str] = None
    root_cause_identified: Optional[str] = None
    unverified_hypotheses: Optional[str] = None

    work_performed: Optional[str] = None
    adjustments_made: Optional[str] = None
    tools_and_standards_used: Optional[str] = None

    metrological_test_conditions: Optional[str] = None
    standard_weights_details: Optional[str] = None
    metrological_tests_data: Optional[Union[Dict[str, Any], List[Any]]] = None
    metrological_conformity: Optional[MetrologicalConformity] = None

    observations: Optional[str] = None
    recommendations: Optional[str] = None
    commissioning_decision: Optional[CommissioningDecision] = None
    commissioning_notes: Optional[str] = None
    next_steps: Optional[str] = None
    subsequent_actions_required: Optional[str] = None
    next_maintenance_date: Optional[datetime] = None
    next_maintenance_mileage: Optional[float] = None

    labor_cost: Optional[float] = None
    parts_cost: Optional[float] = None
    travel_cost: Optional[float] = None
    other_cost: Optional[float] = None
    total_cost: Optional[float] = None

    quote_id: Optional[int] = None
    sale_id: Optional[int] = None
    invoice_id: Optional[int] = None
    notes: Optional[str] = None

    technician_signature: Optional[str] = None
    client_signatory_name: Optional[str] = None
    client_signed_at: Optional[datetime] = None
    client_signature_data: Optional[str] = None

    tasks: Optional[List[InterventionTaskCreate]] = None
    parts: Optional[List[InterventionPartCreate]] = None

    @model_validator(mode="before")
    @classmethod
    def sanitize_inputs(cls, data: Any) -> Any:
        return _sanitize_empty_strings(data)


# Workflow-specific request schemas
class InterventionPlanCreate(BaseModel):
    assigned_technician_id: int
    vehicle_id: Optional[int] = None
    scheduled_start: datetime
    scheduled_end: Optional[datetime] = None
    instructions: Optional[str] = None

    @model_validator(mode="before")
    @classmethod
    def sanitize_inputs(cls, data: Any) -> Any:
        return _sanitize_empty_strings(data)

    @model_validator(mode="after")
    def validate_dates(self) -> "InterventionPlanCreate":
        if self.scheduled_start and self.scheduled_end and self.scheduled_end < self.scheduled_start:
            raise ValueError("La date de fin prévue doit être postérieure ou égale à la date de début.")
        return self


class InterventionValidationUpdate(BaseModel):
    approved: bool
    validation_notes: Optional[str] = None


class InterventionClosureUpdate(BaseModel):
    financial_status: FinancialStatus
    closure_notes: Optional[str] = None
    invoice_id: Optional[int] = None


class InterventionStatusUpdate(BaseModel):
    status: InterventionStatus
    date_end: Optional[datetime] = None
    observations: Optional[str] = None
    work_performed: Optional[str] = None


class InterventionResponse(BaseModel):
    id: int
    intervention_code: str
    work_order_code: Optional[str] = None
    request_id: Optional[int] = None
    customer_id: int
    equipment_id: Optional[int] = None
    site: Optional[str] = None
    assigned_technician_id: Optional[int] = None
    vehicle_id: Optional[int] = None

    date_start: datetime
    date_end: Optional[datetime] = None
    scheduled_start: Optional[datetime] = None
    scheduled_end: Optional[datetime] = None
    actual_departure_time: Optional[datetime] = None
    actual_arrival_time: Optional[datetime] = None
    actual_completion_time: Optional[datetime] = None
    travel_hours: float
    work_hours: float

    intervention_type: InterventionType
    priority: InterventionPriority
    status: InterventionStatus

    administrative_status: AdministrativeStatus
    execution_status: ExecutionStatus
    technical_result: TechnicalResult
    report_status: ReportStatus
    financial_status: FinancialStatus

    problem_description: Optional[str] = None
    initial_visual_condition: Optional[str] = None
    initial_sealings_condition: Optional[str] = None
    initial_zero_condition: Optional[str] = None

    diagnosis: Optional[str] = None
    controls_performed: Optional[str] = None
    root_cause_identified: Optional[str] = None
    unverified_hypotheses: Optional[str] = None

    work_performed: Optional[str] = None
    adjustments_made: Optional[str] = None
    tools_and_standards_used: Optional[str] = None

    metrological_test_conditions: Optional[str] = None
    standard_weights_details: Optional[str] = None
    metrological_tests_data: Optional[Union[Dict[str, Any], List[Any]]] = None
    metrological_conformity: MetrologicalConformity

    observations: Optional[str] = None
    recommendations: Optional[str] = None
    commissioning_decision: CommissioningDecision
    commissioning_notes: Optional[str] = None
    next_steps: Optional[str] = None
    subsequent_actions_required: Optional[str] = None
    next_maintenance_date: Optional[datetime] = None
    next_maintenance_mileage: Optional[float] = None

    labor_cost: float
    parts_cost: float
    travel_cost: float
    other_cost: float
    total_cost: float

    quote_id: Optional[int] = None
    sale_id: Optional[int] = None
    invoice_id: Optional[int] = None
    notes: Optional[str] = None

    technician_signature: Optional[str] = None
    validated_by_id: Optional[int] = None
    validated_at: Optional[datetime] = None
    validation_notes: Optional[str] = None

    client_signatory_name: Optional[str] = None
    client_signed_at: Optional[datetime] = None
    client_signature_data: Optional[str] = None

    closed_by_id: Optional[int] = None
    closed_at: Optional[datetime] = None
    closure_notes: Optional[str] = None
    is_locked: bool = False

    created_by: int
    created_at: datetime
    updated_at: datetime

    customer: Optional[CustomerMini] = None
    equipment: Optional[EquipmentResponse] = None
    technician: Optional[TechnicianMini] = None
    vehicle: Optional[VehicleMini] = None
    validator: Optional[UserMini] = None
    tasks: List[InterventionTaskResponse] = []
    parts: List[InterventionPartResponse] = []
    # Frontend compatibility alias fields
    symptom_observed: Optional[str] = None
    initial_condition: Optional[str] = None
    seals_condition: Optional[str] = None
    root_cause: Optional[str] = None
    standard_weights_used: Optional[str] = None
    test_procedure: Optional[str] = None
    reserves_and_restrictions: Optional[str] = None
    next_actions: Optional[str] = None
    departure_time: Optional[datetime] = None
    arrival_time: Optional[datetime] = None

    @model_validator(mode="before")
    @classmethod
    def populate_aliases(cls, data: Any) -> Any:
        if hasattr(data, "__dict__"):
            data_dict = {}
            if hasattr(data, "__table__"):
                for col in data.__table__.columns:
                    data_dict[col.name] = getattr(data, col.name)
            else:
                data_dict = {k: v for k, v in data.__dict__.items() if not k.startswith("_")}
            data_dict["customer"] = getattr(data, "customer", None)
            data_dict["equipment"] = getattr(data, "equipment", None)
            data_dict["technician"] = getattr(data, "technician", None)
            data_dict["vehicle"] = getattr(data, "vehicle", None)
            data_dict["validator"] = getattr(data, "validator", None)
            data_dict["quote"] = getattr(data, "quote", None)
            data_dict["tasks"] = getattr(data, "tasks", [])
            data_dict["parts"] = getattr(data, "parts", [])
            data = data_dict

        if isinstance(data, dict):
            if not data.get("symptom_observed"):
                data["symptom_observed"] = data.get("initial_visual_condition") or data.get("problem_description")
            if not data.get("initial_condition"):
                data["initial_condition"] = data.get("initial_visual_condition")
            if not data.get("seals_condition"):
                data["seals_condition"] = data.get("initial_sealings_condition")
            if not data.get("root_cause"):
                data["root_cause"] = data.get("root_cause_identified")
            if not data.get("standard_weights_used"):
                data["standard_weights_used"] = data.get("standard_weights_details") or data.get("tools_and_standards_used")
            if not data.get("test_procedure"):
                data["test_procedure"] = data.get("metrological_test_conditions")
            if not data.get("reserves_and_restrictions"):
                data["reserves_and_restrictions"] = data.get("commissioning_notes") or data.get("observations")
            if not data.get("next_actions"):
                data["next_actions"] = data.get("next_steps") or data.get("subsequent_actions_required")
            if not data.get("departure_time"):
                data["departure_time"] = data.get("actual_departure_time")
            if not data.get("arrival_time"):
                data["arrival_time"] = data.get("actual_arrival_time")

        return data

    model_config = ConfigDict(from_attributes=True)



# ----------------------------------------------------
# STATS SCHEMA
# ----------------------------------------------------
class MaintenanceStatsResponse(BaseModel):
    interventions_month: int = 0
    in_progress_count: int = 0
    completed_count: int = 0
    urgent_count: int = 0
    scheduled_count: int = 0
    equipment_count: int = 0
    monthly_cost: float = 0.0
    annual_cost: float = 0.0
    upcoming_maintenance_equipment_count: int = 0

    # Extended SAV KPIs
    open_requests_count: int = 0
    pending_validation_reports_count: int = 0
    waiting_parts_count: int = 0
    to_invoice_count: int = 0
    active_contracts_count: int = 0
    ipfna_count: int = 0
    ipfa_count: int = 0
