export enum EquipmentType {
  PONTS_BASCULES = 'PONTS_BASCULES',
  BALANCES_INDUSTRIELLES = 'BALANCES_INDUSTRIELLES',
  BALANCES_PLATEFORMES = 'BALANCES_PLATEFORMES',
  INDICATEURS_POIDS = 'INDICATEURS_POIDS',
  CAPTEURS_CHARGE = 'CAPTEURS_CHARGE',
  TERMINAUX_PESAGE = 'TERMINAUX_PESAGE',
  IMPRIMANTES_TICKETS = 'IMPRIMANTES_TICKETS',
  AUTRE = 'AUTRE',
}

export enum InstrumentCategory {
  IPFNA = 'IPFNA',
  IPFA = 'IPFA',
}

export enum AccuracyClass {
  CLASSE_I = 'CLASSE_I',
  CLASSE_II = 'CLASSE_II',
  CLASSE_III = 'CLASSE_III',
  CLASSE_IIII = 'CLASSE_IIII',
  CLASSE_X = 'CLASSE_X',
  CLASSE_Y = 'CLASSE_Y',
}

export enum EquipmentStatus {
  OPERATIONAL = 'OPERATIONAL',
  UNDER_MAINTENANCE = 'UNDER_MAINTENANCE',
  OUT_OF_SERVICE = 'OUT_OF_SERVICE',
  DECOMMISSIONED = 'DECOMMISSIONED',
}

export enum RequestOrigin {
  CUSTOMER_CLAIM = 'CUSTOMER_CLAIM',
  CONTRACT_PREVENTIVE = 'CONTRACT_PREVENTIVE',
  REGULATORY_DEADLINE = 'REGULATORY_DEADLINE',
  INTERNAL_REQUEST = 'INTERNAL_REQUEST',
  OTHER = 'OTHER',
  // Backward compatibility aliases
  CLIENT_COMPLAINT = 'CUSTOMER_CLAIM',
  PREVENTIVE_CONTRACT = 'CONTRACT_PREVENTIVE',
  PERIODIC_EXPIRY = 'REGULATORY_DEADLINE',
  INSTALLATION_REQUEST = 'OTHER',
}

export enum RequestStatus {
  RECEIVED = 'RECEIVED',
  QUALIFIED = 'QUALIFIED',
  WAITING_QUOTE = 'WAITING_QUOTE',
  WAITING_CUSTOMER_PO = 'WAITING_CUSTOMER_PO',
  IN_WORK_ORDER = 'IN_WORK_ORDER',
  REJECTED = 'REJECTED',
  CLOSED = 'CLOSED',
}

export enum CommercialCoverage {
  UNDER_WARRANTY = 'UNDER_WARRANTY',
  UNDER_CONTRACT = 'UNDER_CONTRACT',
  BILLABLE = 'BILLABLE',
  PENDING_REVIEW = 'PENDING_REVIEW',
  NON_BILLABLE = 'NON_BILLABLE',
  // Backward compatibility alias
  GOODWILL_GESTURE = 'PENDING_REVIEW',
  FREE = 'NON_BILLABLE',
}

export enum AdministrativeStatus {
  DRAFT = 'DRAFT',
  QUALIFIED = 'QUALIFIED',
  AUTHORIZED = 'AUTHORIZED',
  CLOSED = 'CLOSED',
  CANCELLED = 'CANCELLED',
}

export enum ExecutionStatus {
  UNSCHEDULED = 'UNSCHEDULED',
  SCHEDULED = 'SCHEDULED',
  IN_PROGRESS = 'IN_PROGRESS',
  SUSPENDED = 'SUSPENDED',
  COMPLETED = 'COMPLETED',
}

export enum TechnicalResult {
  PENDING = 'PENDING',
  REPAIRED_TESTED = 'REPAIRED_TESTED',
  MAINTENANCE_DONE = 'MAINTENANCE_DONE',
  PARTIALLY_RESOLVED = 'PARTIALLY_RESOLVED',
  UNRESOLVED = 'UNRESOLVED',
  ABORTED = 'ABORTED',
  WAITING_PARTS = 'WAITING_PARTS',
  ADDITIONAL_VISIT_REQUIRED = 'ADDITIONAL_VISIT_REQUIRED',
}

export enum ReportStatus {
  DRAFT = 'DRAFT',
  PENDING_VALIDATION = 'PENDING_VALIDATION',
  VALIDATED = 'VALIDATED',
  REJECTED = 'REJECTED',
}

export enum FinancialStatus {
  PENDING = 'PENDING',
  UNDER_WARRANTY = 'UNDER_WARRANTY',
  UNDER_CONTRACT = 'UNDER_CONTRACT',
  TO_INVOICE = 'TO_INVOICE',
  INVOICED = 'INVOICED',
  NON_BILLABLE = 'NON_BILLABLE',
}

export enum CommissioningDecision {
  PENDING = 'PENDING',
  AUTHORIZED = 'AUTHORIZED',
  RESTRICTED = 'RESTRICTED',
  REFUSED = 'REFUSED',
  NOT_APPLICABLE = 'NOT_APPLICABLE',
}

export enum MetrologicalConformity {
  NOT_APPLICABLE = 'NON_APPLICABLE',
  NON_APPLICABLE = 'NON_APPLICABLE',
  CONFORM = 'CONFORME',
  CONFORME = 'CONFORME',
  NON_CONFORM = 'NON_CONFORME',
  NON_CONFORME = 'NON_CONFORME',
  NOT_CHECKED = 'NOT_CHECKED',
  RESERVES = 'RESERVES',
}

export enum ContractType {
  PREVENTIVE_ONLY = 'PREVENTIVE_ONLY',
  PREVENTIVE_CORRECTIVE = 'PREVENTIVE_CORRECTIVE',
  LEGAL_METROLOGY = 'LEGAL_METROLOGY',
  FULL_SERVICE = 'FULL_SERVICE',
  // Backward compatibility aliases
  PREVENTIVE_AND_CURATIVE = 'PREVENTIVE_CORRECTIVE',
  CALIBRATION_ONLY = 'LEGAL_METROLOGY',
}

export enum ContractStatus {
  DRAFT = 'DRAFT',
  ACTIVE = 'ACTIVE',
  EXPIRED = 'EXPIRED',
  SUSPENDED = 'SUSPENDED',
  TERMINATED = 'TERMINATED',
}

export enum InterventionType {
  PREVENTIVE_MAINTENANCE = 'PREVENTIVE_MAINTENANCE',
  CORRECTIVE_MAINTENANCE = 'CORRECTIVE_MAINTENANCE',
  BREAKDOWN_REPAIR = 'BREAKDOWN_REPAIR',
  CALIBRATION = 'CALIBRATION',
  INSTALLATION = 'INSTALLATION',
  INSPECTION = 'INSPECTION',
  METROLOGY_LEGAL = 'METROLOGY_LEGAL',
  STAMPING = 'STAMPING',
  OTHER = 'OTHER',
}

export enum InterventionPriority {
  LOW = 'LOW',
  NORMAL = 'NORMAL',
  HIGH = 'HIGH',
  CRITICAL = 'CRITICAL',
}

export enum InterventionStatus {
  SCHEDULED = 'SCHEDULED',
  PENDING = 'PENDING',
  IN_PROGRESS = 'IN_PROGRESS',
  COMPLETED = 'COMPLETED',
  CANCELLED = 'CANCELLED',
}

export enum TaskStatus {
  PENDING = 'PENDING',
  IN_PROGRESS = 'IN_PROGRESS',
  COMPLETED = 'COMPLETED',
  CANCELLED = 'CANCELLED',
}

export interface CustomerMini {
  id: number;
  company_name?: string | null;
  legal_name?: string | null;
  trade_name?: string | null;
  first_name?: string | null;
  last_name?: string | null;
  email?: string | null;
  phone?: string | null;
  city?: string | null;
  address?: string | null;
  ice?: string | null;
  tax_id?: string | null;
}

export interface TechnicianMini {
  id: number;
  first_name: string;
  last_name: string;
  employee_code?: string | null;
  email?: string | null;
  phone?: string | null;
  position?: string | null;
  job_title?: string | null;
  role?: string | null;
}

export interface VehicleMini {
  id: number;
  registration_number?: string | null;
  brand?: string | null;
  model?: string | null;
  status?: string | null;
}

export interface UserMini {
  id: number;
  email: string;
  first_name?: string | null;
  last_name?: string | null;
}

export interface QuoteMini {
  id: number;
  reference: string;
  status: string;
  total_ttc?: number | null;
}

export interface Equipment {
  id: number;
  equipment_code: string;
  customer_id: number;
  designation: string;
  equipment_type: EquipmentType;
  instrument_category: InstrumentCategory;
  accuracy_class?: AccuracyClass | null;
  brand?: string | null;
  model?: string | null;
  serial_number?: string | null;
  client_asset_number?: string | null;
  model_approval_number?: string | null;
  site_name?: string | null;
  site_address?: string | null;
  city?: string | null;
  installation_date?: string | null;
  capacity_max?: number | null;
  capacity_min?: number | null;
  scale_interval_e?: number | null;
  scale_interval_d?: number | null;
  graduation?: number | null;
  num_scale_intervals_n?: number | null;
  sealing_notes?: string | null;
  verification_sticker?: string | null;
  last_verification_date?: string | null;
  next_verification_date?: string | null;
  warranty_end_date?: string | null;
  has_active_contract: boolean;
  status: EquipmentStatus;
  notes?: string | null;
  created_at: string;
  updated_at: string;
  customer?: CustomerMini | null;
  interventions_count?: number;
}

export interface EquipmentCreate {
  equipment_code?: string;
  customer_id: number;
  designation: string;
  equipment_type: EquipmentType;
  instrument_category?: InstrumentCategory;
  accuracy_class?: AccuracyClass | null;
  brand?: string;
  model?: string;
  serial_number?: string;
  client_asset_number?: string;
  model_approval_number?: string;
  site_name?: string;
  site_address?: string;
  city?: string;
  installation_date?: string | null;
  capacity_max?: number | null;
  capacity_min?: number | null;
  scale_interval_e?: number | null;
  scale_interval_d?: number | null;
  graduation?: number | null;
  num_scale_intervals_n?: number | null;
  sealing_notes?: string;
  verification_sticker?: string;
  last_verification_date?: string | null;
  next_verification_date?: string | null;
  warranty_end_date?: string | null;
  has_active_contract?: boolean;
  status?: EquipmentStatus;
  notes?: string;
}

export interface InterventionRequest {
  id: number;
  request_number: string;
  customer_id: number;
  equipment_id?: number | null;
  request_date: string;
  contact_name?: string | null;
  contact_phone?: string | null;
  contact_email?: string | null;
  site_location?: string | null;
  request_origin: RequestOrigin;
  intervention_type: InterventionType;
  urgency_level: InterventionPriority;
  client_symptom: string;
  issue_description?: string | null;
  problem_details?: string | null;
  commercial_coverage: CommercialCoverage;
  quote_id?: number | null;
  customer_po_number?: string | null;
  authorization_reference?: string | null;
  is_authorized: boolean;
  status: RequestStatus;
  internal_comments?: string | null;
  created_by: number;
  created_at: string;
  updated_at: string;
  customer?: CustomerMini | null;
  equipment?: Equipment | null;
  quote?: QuoteMini | null;
  creator?: UserMini | null;
}

export interface InterventionRequestCreate {
  customer_id: number;
  equipment_id?: number | null;
  request_date?: string;
  contact_name?: string;
  contact_phone?: string;
  contact_email?: string;
  site_location?: string;
  request_origin?: RequestOrigin;
  intervention_type: InterventionType;
  urgency_level?: InterventionPriority;
  client_symptom: string;
  issue_description?: string;
  problem_details?: string;
  commercial_coverage?: CommercialCoverage;
  quote_id?: number | null;
  customer_po_number?: string;
  authorization_reference?: string;
  is_authorized?: boolean;
  internal_comments?: string;
}

export interface ConvertToWorkOrderRequest {
  quote_id?: number | null;
  customer_po_number?: string | null;
  authorization_reference?: string | null;
  commercial_coverage?: CommercialCoverage | string | null;
}

export interface MaintenanceContract {
  id: number;
  contract_number: string;
  customer_id: number;
  title: string;
  contract_type: ContractType;
  status: ContractStatus;
  start_date: string;
  end_date: string;
  periodicity_months?: number;
  renewal_period_months?: number;
  included_visits?: number;
  periodic_visits_per_year?: number;
  completed_visits?: number;
  completed_visits_count?: number;
  next_scheduled_visit?: string | null;
  amount_ht?: number;
  contract_amount_ht?: number;
  currency?: string;
  notes?: string | null;
  created_by?: number;
  created_at: string;
  updated_at: string;
  customer?: CustomerMini | null;
  equipments: Equipment[];
}

export interface MaintenanceContractCreate {
  customer_id: number;
  title: string;
  contract_type?: ContractType;
  status?: ContractStatus;
  start_date: string;
  end_date: string;
  periodicity_months?: number;
  renewal_period_months?: number;
  included_visits?: number;
  periodic_visits_per_year?: number;
  next_scheduled_visit?: string | null;
  amount_ht?: number;
  contract_amount_ht?: number;
  currency?: string;
  notes?: string;
  equipment_ids?: number[];
}

export interface InterventionTask {
  id: number;
  intervention_id: number;
  description: string;
  status: TaskStatus;
  notes?: string | null;
  completed_at?: string | null;
  order_index: number;
  created_at: string;
}

export interface InterventionTaskCreate {
  description: string;
  status?: TaskStatus;
  notes?: string;
  completed_at?: string | null;
  order_index?: number;
}

export interface InterventionPart {
  id: number;
  intervention_id: number;
  product_id?: number | null;
  designation: string;
  quantity: number;
  unit_price: number;
  tax_rate: number;
  total_ht: number;
  total_ttc: number;
  created_at: string;
  product?: {
    id: number;
    reference?: string | null;
    name: string;
    price?: number | null;
  } | null;
}

export interface InterventionPartCreate {
  product_id?: number | null;
  designation: string;
  quantity: number;
  unit_price: number;
  tax_rate?: number;
}

export interface MetrologicalTestRow {
  test_point?: string;
  charge_kg?: number;
  indicated_kg?: number;
  error_kg?: number;
  max_permitted_error_kg?: number;
  conformity?: 'CONFORM' | 'NON_CONFORM' | 'CONFORME' | 'NON_CONFORME';
}

export interface Intervention {
  id: number;
  intervention_code: string;
  work_order_code?: string | null;
  request_id?: number | null;
  customer_id: number;
  equipment_id?: number | null;
  site?: string | null;
  assigned_technician_id?: number | null;
  vehicle_id?: number | null;
  scheduled_start?: string | null;
  scheduled_end?: string | null;
  departure_time?: string | null;
  arrival_time?: string | null;
  actual_departure_time?: string | null;
  actual_arrival_time?: string | null;
  actual_completion_time?: string | null;
  travel_hours?: number;
  work_hours?: number;
  date_start: string;
  date_end?: string | null;
  intervention_type: InterventionType;
  priority: InterventionPriority;
  status: InterventionStatus;
  administrative_status: AdministrativeStatus;
  execution_status: ExecutionStatus;
  technical_result: TechnicalResult;
  report_status: ReportStatus;
  financial_status: FinancialStatus;
  commissioning_decision: CommissioningDecision;
  metrological_conformity: MetrologicalConformity;

  // Phase A: Initial Condition
  problem_description?: string | null;
  symptom_observed?: string | null;
  initial_visual_condition?: string | null;
  initial_condition?: string | null;
  seals_condition?: string | null;
  initial_sealings_condition?: string | null;
  as_found_observations?: string | null;

  // Phase B: Diagnostic
  diagnosis?: string | null;
  root_cause?: string | null;
  root_cause_identified?: string | null;
  unverified_hypotheses?: string | null;

  // Phase C: Operations & Parts
  work_performed?: string | null;
  initial_settings?: string | null;
  final_settings?: string | null;

  // Phase D: Metrological Tests
  standard_weights_used?: string | null;
  standard_weights_details?: string | null;
  test_procedure?: string | null;
  metrological_test_conditions?: string | null;
  metrological_tests_data?: MetrologicalTestRow[] | null;

  // Phase E: Conclusion & Commissioning
  reserves_and_restrictions?: string | null;
  commissioning_notes?: string | null;
  next_actions?: string | null;
  next_steps?: string | null;
  observations?: string | null;
  recommendations?: string | null;
  next_maintenance_date?: string | null;
  next_maintenance_mileage?: number | null;

  // Financials
  labor_cost: number;
  parts_cost: number;
  travel_cost: number;
  other_cost: number;
  total_cost: number;
  quote_id?: number | null;
  sale_id?: number | null;
  invoice_id?: number | null;
  notes?: string | null;

  // Workflow Locking & Validation
  is_locked: boolean;
  validated_by_id?: number | null;
  validated_at?: string | null;
  validation_notes?: string | null;
  closed_by_id?: number | null;
  closed_at?: string | null;
  closure_notes?: string | null;

  // Signatures
  technician_signature?: string | null;
  technician_signature_date?: string | null;
  client_signature_date?: string | null;
  client_signed_at?: string | null;
  client_signatory_name?: string | null;

  created_by: number;
  created_at: string;
  updated_at: string;

  customer?: CustomerMini | null;
  equipment?: Equipment | null;
  technician?: TechnicianMini | null;
  vehicle?: VehicleMini | null;
  validator?: UserMini | null;
  tasks: InterventionTask[];
  parts: InterventionPart[];
}

export interface InterventionCreate {
  intervention_code?: string;
  work_order_code?: string;
  request_id?: number | null;
  customer_id: number;
  equipment_id?: number | null;
  site?: string;
  assigned_technician_id?: number | null;
  vehicle_id?: number | null;
  scheduled_start?: string | null;
  scheduled_end?: string | null;
  date_start?: string;
  date_end?: string | null;
  intervention_type: InterventionType;
  priority: InterventionPriority;
  status: InterventionStatus;
  problem_description?: string;
  diagnosis?: string;
  work_performed?: string;
  observations?: string;
  recommendations?: string;
  next_maintenance_date?: string | null;
  labor_cost?: number;
  parts_cost?: number;
  travel_cost?: number;
  other_cost?: number;
  total_cost?: number;
  quote_id?: number | null;
  sale_id?: number | null;
  invoice_id?: number | null;
  notes?: string;
  tasks?: InterventionTaskCreate[];
  parts?: InterventionPartCreate[];
}

export interface InterventionPlanCreate {
  assigned_technician_id: number;
  vehicle_id?: number | null;
  scheduled_start: string;
  scheduled_end: string;
  instructions?: string;
}

export interface InterventionValidationUpdate {
  approved: boolean;
  validation_notes?: string;
}

export interface InterventionClosureUpdate {
  financial_status: FinancialStatus;
  invoice_id?: number | null;
  closure_notes?: string;
}

export interface MaintenanceStats {
  interventions_month: number;
  in_progress_count: number;
  completed_count: number;
  urgent_count: number;
  scheduled_count: number;
  equipment_count: number;
  monthly_cost: number;
  annual_cost: number;
  upcoming_maintenance_equipment_count: number;
  // Extended SAV KPIs
  open_requests_count?: number;
  scheduled_interventions_count?: number;
  overdue_interventions_count?: number;
  reports_pending_validation_count?: number;
  waiting_parts_interventions_count?: number;
  to_invoice_interventions_count?: number;
  upcoming_contract_visits_count?: number;
  equipments_by_category?: {
    IPFNA: number;
    IPFA: number;
  };
}
