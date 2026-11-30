// ============================================================
// ENUMS
// ============================================================
export enum VehicleStatus {
  ACTIVE = 'ACTIVE',
  IN_SERVICE = 'IN_SERVICE',
  MAINTENANCE = 'MAINTENANCE',
  DECOMMISSIONED = 'DECOMMISSIONED',
  // Legacy aliases
  AVAILABLE = 'ACTIVE',
  IN_USE = 'IN_SERVICE',
  OUT_OF_SERVICE = 'DECOMMISSIONED',
}

export enum FuelType {
  DIESEL = 'DIESEL',
  GASOLINE = 'GASOLINE',
  HYBRID = 'HYBRID',
  ELECTRIC = 'ELECTRIC',
}

export enum MaintenanceType {
  OIL_CHANGE = 'OIL_CHANGE',
  INSPECTION = 'INSPECTION',
  BRAKES = 'BRAKES',
  TIRES = 'TIRES',
  BATTERY = 'BATTERY',
  ENGINE = 'ENGINE',
  AC = 'AC',
  REPAIR = 'REPAIR',
  CHECK = 'CHECK',
  OTHER = 'OTHER',
}

export enum OperationStatus {
  PLANNED = 'PLANNED',
  IN_PROGRESS = 'IN_PROGRESS',
  COMPLETED = 'COMPLETED',
  CANCELLED = 'CANCELLED',
}

export enum MaintenanceAlertStatus {
  OK = 'OK',
  SOON = 'SOON',
  DUE = 'DUE',
  OVERDUE = 'OVERDUE',
  UNKNOWN = 'UNKNOWN',
}

export enum OdometerSource {
  MANUAL = 'MANUAL',
  MAINTENANCE = 'MAINTENANCE',
  FUEL = 'FUEL',
  CORRECTION = 'CORRECTION',
}

// ============================================================
// CORE VEHICLE
// ============================================================
export interface Vehicle {
  id: number;
  vehicle_code: string;
  code: string; // computed alias
  registration_number: string;
  brand: string;
  model: string;
  vehicle_type?: string | null;
  year?: number | null;
  vin?: string | null;
  first_registration_date?: string | null;
  date_in_service?: string | null;
  engine_capacity?: string | null;
  current_mileage: number;
  mileage: number; // computed alias
  last_odometer_date?: string | null;
  fuel_type: FuelType;
  fuel_capacity?: number | null;
  status: VehicleStatus;
  default_driver_id?: number | null;
  driver_id?: number | null; // computed alias
  insurance_expiry?: string | null;
  insurance_reference?: string | null;
  technical_inspection_expiry?: string | null;
  registration_expiry?: string | null;
  tax_expiry?: string | null;
  notes?: string | null;
  created_at: string;
  updated_at: string;
  default_driver?: EmployeeSummary | null;
  driver?: EmployeeSummary | null; // computed alias
  maintenances?: VehicleMaintenance[];
  fuel_logs?: FuelLog[];
  media?: VehicleMedia[];
}

export interface VehicleCreate {
  registration_number: string;
  brand: string;
  model: string;
  vehicle_code?: string;
  vehicle_type?: string;
  year?: number;
  vin?: string;
  first_registration_date?: string | null;
  date_in_service?: string | null;
  engine_capacity?: string;
  current_mileage?: number;
  mileage?: number; // convenience alias
  fuel_type?: FuelType | string;
  fuel_capacity?: number;
  status?: VehicleStatus | string;
  default_driver_id?: number | null;
  driver_id?: number | null; // convenience alias
  insurance_expiry?: string | null;
  insurance_reference?: string;
  technical_inspection_expiry?: string | null;
  registration_expiry?: string | null;
  tax_expiry?: string | null;
  notes?: string;
}

export interface VehicleUpdate {
  registration_number?: string;
  brand?: string;
  model?: string;
  vehicle_type?: string;
  year?: number;
  vin?: string;
  engine_capacity?: string;
  current_mileage?: number;
  fuel_type?: FuelType;
  fuel_capacity?: number;
  status?: VehicleStatus;
  default_driver_id?: number | null;
  insurance_expiry?: string | null;
  insurance_reference?: string;
  technical_inspection_expiry?: string | null;
  registration_expiry?: string | null;
  tax_expiry?: string | null;
  notes?: string;
}

// ============================================================
// EMPLOYEE SUMMARY (embedded in vehicle responses)
// ============================================================
export interface EmployeeSummary {
  id: number;
  employee_code?: string;
  first_name: string;
  last_name: string;
  phone?: string | null;
  email?: string | null;
  job_title?: string | null;
  department?: string | null;
  is_active: boolean;
}

// ============================================================
// ODOMETER READINGS
// ============================================================
export interface OdometerReading {
  id: number;
  vehicle_id: number;
  reading_date: string;
  odometer_km: number;
  source: OdometerSource;
  is_correction: boolean;
  correction_reason?: string | null;
  reference_id?: number | null;
  notes?: string | null;
  recorded_by?: number | null;
  created_at: string;
  recorder?: { id: number; first_name: string; last_name: string } | null;
}

export interface OdometerReadingCreate {
  vehicle_id: number;
  odometer_km: number;
  reading_date?: string | null;
  source?: OdometerSource;
  is_correction?: boolean;
  correction_reason?: string | null;
  notes?: string | null;
}

// ============================================================
// MAINTENANCE CATALOG
// ============================================================
export interface MaintenanceCatalogEntry {
  id: number;
  code: string;
  label: string;
  description?: string | null;
  category?: string | null;
  default_interval_km?: number | null;
  default_interval_months?: number | null;
  default_alert_km?: number | null;
  default_alert_days?: number | null;
  applicable_vehicle_types?: string | null;
  checklist?: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface MaintenanceCatalogCreate {
  code: string;
  label: string;
  description?: string;
  category?: string;
  default_interval_km?: number;
  default_interval_months?: number;
  default_alert_km?: number;
  default_alert_days?: number;
  is_active?: boolean;
}

// ============================================================
// MAINTENANCE PLANS
// ============================================================
export interface MaintenancePlan {
  id: number;
  vehicle_id: number;
  catalog_id: number;
  interval_km?: number | null;
  interval_months?: number | null;
  alert_km?: number | null;
  alert_days?: number | null;
  last_service_date?: string | null;
  last_service_odometer?: number | null;
  next_due_date_override?: string | null;
  next_due_odometer_override?: number | null;
  is_active: boolean;
  notes?: string | null;
  created_at: string;
  updated_at: string;
  catalog_entry?: MaintenanceCatalogEntry | null;
  // Computed fields
  next_due_odometer?: number | null;
  next_due_date?: string | null;
  remaining_km?: number | null;
  remaining_days?: number | null;
  alert_status: MaintenanceAlertStatus;
  alert_status_label: string;
}

export interface MaintenancePlanCreate {
  vehicle_id: number;
  catalog_id: number;
  interval_km?: number | null;
  interval_months?: number | null;
  alert_km?: number | null;
  alert_days?: number | null;
  next_due_date_override?: string | null;
  next_due_odometer_override?: number | null;
  is_active?: boolean;
  notes?: string | null;
}

// ============================================================
// MAINTENANCE PARTS
// ============================================================
export interface MaintenancePart {
  id: number;
  operation_id: number;
  product_id?: number | null;
  designation: string;
  reference?: string | null;
  unit?: string | null;
  notes?: string | null;
  quantity: number;
  unit_price: number;
  total_price: number;
  created_at: string;
}

export interface MaintenancePartCreate {
  product_id?: number | null;
  designation: string;
  reference?: string;
  unit?: string;
  notes?: string;
  quantity: number;
  unit_price: number;
}

// ============================================================
// MAINTENANCE OPERATIONS
// ============================================================
export interface MaintenanceOperation {
  id: number;
  vehicle_id: number;
  catalog_id?: number | null;
  plan_id?: number | null;
  operation_date: string;
  odometer_km: number;
  status: OperationStatus;
  operation_label: string;
  work_order_ref?: string | null;
  problem_description?: string | null;
  diagnosis?: string | null;
  work_performed?: string | null;
  garage_name?: string | null;
  technician_name?: string | null;
  invoice_reference?: string | null;
  labor_cost: number;
  parts_cost: number;
  other_cost: number;
  total_cost: number;
  next_due_odometer?: number | null;
  next_due_date?: string | null;
  notes?: string | null;
  created_by: number;
  created_at: string;
  updated_at: string;
  parts: MaintenancePart[];
  catalog_entry?: MaintenanceCatalogEntry | null;
  creator?: { id: number; first_name: string; last_name: string } | null;
}

export interface MaintenanceOperationCreate {
  vehicle_id: number;
  catalog_id?: number | null;
  plan_id?: number | null;
  operation_date?: string | null;
  odometer_km: number;
  status?: OperationStatus;
  operation_label: string;
  work_order_ref?: string;
  problem_description?: string;
  diagnosis?: string;
  work_performed?: string;
  garage_name?: string;
  technician_name?: string;
  invoice_reference?: string;
  labor_cost?: number;
  parts_cost?: number;
  other_cost?: number;
  next_due_odometer?: number;
  next_due_date?: string | null;
  notes?: string;
  parts?: MaintenancePartCreate[];
}

// ============================================================
// LEGACY MAINTENANCE RECORD
// ============================================================
export interface VehicleMaintenance {
  id: number;
  vehicle_id: number;
  maintenance_type: MaintenanceType | string;
  maintenance_date: string;
  mileage: number;
  mileage_at_maintenance?: number;
  description: string;
  supplier?: string | null;
  service_provider?: string | null;
  labor_cost: number;
  parts_cost: number;
  total_cost: number;
  next_maintenance_date?: string | null;
  next_maintenance_mileage?: number | null;
  notes?: string | null;
  created_by: number;
  created_at: string;
}

export interface VehicleMaintenanceCreate {
  vehicle_id: number;
  maintenance_type: MaintenanceType | string;
  maintenance_date?: string;
  mileage: number;
  mileage_at_maintenance?: number;
  description: string;
  supplier?: string;
  service_provider?: string;
  labor_cost?: number;
  parts_cost?: number;
  next_maintenance_date?: string | null;
  next_maintenance_mileage?: number | null;
  notes?: string;
}

// ============================================================
// FUEL LOG
// ============================================================
export interface FuelLog {
  id: number;
  vehicle_id: number;
  date: string;
  mileage: number;
  liters: number;
  quantity_liters?: number;
  price_per_liter: number;
  total_cost: number;
  station?: string | null;
  station_name?: string | null;
  driver_id?: number | null;
  notes?: string | null;
  created_by: number;
  created_at: string;
  vehicle?: Vehicle | null;
  driver?: EmployeeSummary | null;
}

export interface FuelLogCreate {
  vehicle_id: number;
  date?: string;
  mileage: number;
  liters?: number;
  quantity_liters?: number;
  price_per_liter: number;
  station?: string;
  station_name?: string;
  fuel_type?: FuelType | string;
  driver_id?: number | null;
  notes?: string;
}

// ============================================================
// FLEET DASHBOARD & STATS
// ============================================================
export interface FleetDashboardStats {
  total_vehicles: number;
  active_vehicles: number;
  in_maintenance: number;
  decommissioned: number;
  maintenance_due_soon: number;
  maintenance_overdue: number;
  services_this_month: number;
  maintenance_spend_this_month: number;
  maintenance_spend_this_year: number;
  fuel_spend_this_month: number;
  total_fleet_spend_this_month: number;
}

export interface VehicleStatistics {
  fuel_cost_month: number;
  maintenance_cost_month: number;
  fuel_cost_year: number;
  maintenance_cost_year: number;
  total_vehicle_expenses: number;
  total_kilometers: number;
  cost_per_km?: number | null;
}

export type VehicleStats = VehicleStatistics;

// Upcoming maintenance alert item
export interface UpcomingMaintenanceItem {
  plan_id: number;
  catalog_id: number;
  catalog_code: string;
  catalog_label: string;
  interval_km?: number | null;
  interval_months?: number | null;
  alert_km?: number | null;
  alert_days?: number | null;
  last_service_date?: string | null;
  last_service_odometer?: number | null;
  next_due_odometer?: number | null;
  next_due_date?: string | null;
  remaining_km?: number | null;
  remaining_days?: number | null;
  alert_status: MaintenanceAlertStatus;
  alert_status_label: string;
}

// ============================================================
// LABEL / DISPLAY HELPERS
// ============================================================
export const VEHICLE_STATUS_LABELS: Record<string, string> = {
  ACTIVE: 'En service',
  IN_SERVICE: 'En mission',
  MAINTENANCE: 'En maintenance',
  DECOMMISSIONED: 'Réformé',
};

export const FUEL_TYPE_LABELS: Record<string, string> = {
  DIESEL: 'Diesel',
  GASOLINE: 'Essence',
  HYBRID: 'Hybride',
  ELECTRIC: 'Électrique',
};

export const OPERATION_STATUS_LABELS: Record<string, string> = {
  PLANNED: 'Planifiée',
  IN_PROGRESS: 'En cours',
  COMPLETED: 'Terminée',
  CANCELLED: 'Annulée',
};

export const ALERT_STATUS_LABELS: Record<string, string> = {
  OK: 'À jour',
  SOON: 'Bientôt',
  DUE: 'À effectuer',
  OVERDUE: 'En retard',
  UNKNOWN: 'Non configuré',
};

// ============================================================
// VEHICLE MEDIA (PHOTOS, VIDEOS, 360° SEQUENCES)
// ============================================================
export enum VehicleMediaType {
  PHOTO = 'PHOTO',
  VIDEO = 'VIDEO',
}

export interface VehicleMedia {
  id: number;
  vehicle_id: number;
  media_type: VehicleMediaType;
  filename: string;
  stored_filename: string;
  file_type: string;
  file_size: number;
  category?: string | null;
  caption?: string | null;
  is_360: boolean;
  sequence_order: number;
  uploaded_by?: number | null;
  uploader_name?: string | null;
  created_at: string;
  updated_at: string;
  url: string;
  download_url: string;
  thumbnail_url: string;
}

export interface VehicleMediaCreate {
  category?: string;
  caption?: string;
  is_360?: boolean;
  sequence_order?: number;
}

export interface VehicleMediaUpdate {
  category?: string | null;
  caption?: string | null;
  is_360?: boolean;
  sequence_order?: number;
}

export interface VehicleMediaReorderItem {
  id: number;
  sequence_order: number;
}

export const PHOTO_ANGLE_CATEGORIES = [
  { value: 'Face avant', label: 'Face avant' },
  { value: 'Face arrière', label: 'Face arrière' },
  { value: 'Côté gauche', label: 'Côté gauche' },
  { value: 'Côté droit', label: 'Côté droit' },
  { value: 'Vue avant gauche', label: 'Vue avant gauche' },
  { value: 'Vue avant droite', label: 'Vue avant droite' },
  { value: 'Vue arrière gauche', label: 'Vue arrière gauche' },
  { value: 'Vue arrière droite', label: 'Vue arrière droite' },
  { value: 'Intérieur', label: 'Intérieur / Habitacle' },
  { value: 'Tableau de bord', label: 'Tableau de bord' },
  { value: 'Moteur', label: 'Moteur / Compartiment' },
  { value: 'Pneumatiques', label: 'Pneumatiques' },
  { value: 'Documents / Autre', label: 'Documents / Autre' },
] as const;

export type PhotoAngleCategory = typeof PHOTO_ANGLE_CATEGORIES[number]['value'];
