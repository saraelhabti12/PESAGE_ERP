export type PlanningCategory =
  | 'COMMERCIAL'
  | 'ACHAT'
  | 'MAINTENANCE'
  | 'FLOTTE'
  | 'STOCK'
  | 'ADMINISTRATIF'
  | 'AUTRE';

export type PlanningPriority = 'LOW' | 'NORMAL' | 'HIGH' | 'URGENT';

export type PlanningStatus =
  | 'TODO'
  | 'IN_PROGRESS'
  | 'COMPLETED'
  | 'POSTPONED'
  | 'CANCELLED';

export interface PlanningEvent {
  id: number;
  title: string;
  description?: string | null;
  category: PlanningCategory;
  priority: PlanningPriority;
  status: PlanningStatus;
  start_date: string;
  end_date?: string | null;
  all_day: boolean;
  reminder_minutes?: number | null;
  assigned_to?: number | null;
  is_automatic: boolean;
  source_type?: string | null;
  source_id?: number | null;
  source_ref?: string | null;
  event_rule_code?: string | null;
  notes?: string | null;
  is_overdue?: boolean;
  created_by?: number | null;
  created_at: string;
  updated_at: string;
  assigned_user_name?: string | null;
  creator_name?: string | null;
}

export interface PlanningEventCreate {
  title: string;
  description?: string | null;
  category?: PlanningCategory;
  priority?: PlanningPriority;
  status?: PlanningStatus;
  start_date: string;
  end_date?: string | null;
  all_day?: boolean;
  reminder_minutes?: number | null;
  assigned_to?: number | null;
  notes?: string | null;
}

export interface PlanningEventUpdate {
  title?: string;
  description?: string | null;
  category?: PlanningCategory;
  priority?: PlanningPriority;
  status?: PlanningStatus;
  start_date?: string;
  end_date?: string | null;
  all_day?: boolean;
  reminder_minutes?: number | null;
  assigned_to?: number | null;
  notes?: string | null;
}

export interface PlanningStats {
  total_events: number;
  overdue_events: number;
  today_events: number;
  upcoming_7_days: number;
  completed_events: number;
  by_category: Record<string, number>;
  by_priority: Record<string, number>;
  by_status: Record<string, number>;
}

export interface PlanningRule {
  id: number;
  rule_code: string;
  category: PlanningCategory;
  label: string;
  description?: string | null;
  is_enabled: boolean;
  lead_days: number;
  default_reminder_minutes: number;
  default_priority: PlanningPriority;
  auto_complete_on_source_closure: boolean;
  created_at: string;
  updated_at: string;
}

export interface PlanningRuleUpdate {
  is_enabled?: boolean;
  lead_days?: number;
  default_reminder_minutes?: number;
  default_priority?: PlanningPriority;
  auto_complete_on_source_closure?: boolean;
}

export interface PlanningSyncResponse {
  success: boolean;
  message: string;
  created_count: number;
  updated_count: number;
  completed_count: number;
  synced_at: string;
}

export interface PlanningFilterParams {
  category?: PlanningCategory;
  priority?: PlanningPriority;
  status?: PlanningStatus;
  is_automatic?: boolean;
  start_date?: string;
  end_date?: string;
  search?: string;
  only_overdue?: boolean;
}
