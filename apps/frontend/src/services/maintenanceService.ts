import { api } from '@/lib/api';
import {
  ConvertToWorkOrderRequest,
  Equipment,
  EquipmentCreate,
  Intervention,
  InterventionClosureUpdate,
  InterventionCreate,
  InterventionPart,
  InterventionPartCreate,
  InterventionPlanCreate,
  InterventionRequest,
  InterventionRequestCreate,
  InterventionTask,
  InterventionTaskCreate,
  InterventionValidationUpdate,
  MaintenanceContract,
  MaintenanceContractCreate,
  MaintenanceStats,
} from '@/types/maintenance';

function cleanParams<T extends Record<string, any>>(params?: T): Record<string, any> | undefined {
  if (!params) return undefined;
  const cleaned: Record<string, any> = {};
  for (const [key, value] of Object.entries(params)) {
    if (value === '' || value === null || value === undefined || value === 'ALL') {
      continue;
    }
    cleaned[key] = value;
  }
  return Object.keys(cleaned).length > 0 ? cleaned : undefined;
}

export const maintenanceService = {
  // ----------------------------------------------------
  // STATS & PREVIEWS
  // ----------------------------------------------------
  async getStats(year?: number, month?: number): Promise<MaintenanceStats> {
    const params: Record<string, number> = {};
    if (year) params.year = year;
    if (month) params.month = month;
    const response = await api.get<MaintenanceStats>('/api/v1/maintenance/stats', { params: cleanParams(params) });
    return response.data;
  },

  async getNextInterventionCode(): Promise<string> {
    const response = await api.get<{ code: string }>('/api/v1/maintenance/next-code');
    return response.data.code;
  },

  async getNextEquipmentCode(): Promise<string> {
    const response = await api.get<{ code: string }>('/api/v1/maintenance/equipments/next-code');
    return response.data.code;
  },

  async getNextRequestCode(): Promise<string> {
    const response = await api.get<{ code: string }>('/api/v1/maintenance/requests/next-code');
    return response.data.code;
  },

  async getNextContractCode(): Promise<string> {
    const response = await api.get<{ code: string }>('/api/v1/maintenance/contracts/next-code');
    return response.data.code;
  },

  // ----------------------------------------------------
  // EQUIPMENTS (Customer Weighing Instruments)
  // ----------------------------------------------------
  async getEquipments(params?: {
    customer_id?: number;
    equipment_type?: string;
    instrument_category?: string;
    status?: string;
    search?: string;
  }): Promise<Equipment[]> {
    const response = await api.get<Equipment[]>('/api/v1/maintenance/equipments', { params: cleanParams(params) });
    return response.data;
  },

  async getEquipmentById(id: number): Promise<Equipment> {
    const response = await api.get<Equipment>(`/api/v1/maintenance/equipments/${id}`);
    return response.data;
  },

  async createEquipment(data: EquipmentCreate): Promise<Equipment> {
    const response = await api.post<Equipment>('/api/v1/maintenance/equipments', data);
    return response.data;
  },

  async updateEquipment(id: number, data: Partial<EquipmentCreate>): Promise<Equipment> {
    const response = await api.put<Equipment>(`/api/v1/maintenance/equipments/${id}`, data);
    return response.data;
  },

  async deleteEquipment(id: number): Promise<void> {
    await api.delete(`/api/v1/maintenance/equipments/${id}`);
  },

  async getEquipmentHistory(id: number): Promise<Intervention[]> {
    const response = await api.get<Intervention[]>(`/api/v1/maintenance/equipments/${id}/history`);
    return response.data;
  },

  // ----------------------------------------------------
  // SERVICE REQUESTS (Demandes d'intervention)
  // ----------------------------------------------------
  async getRequests(params?: {
    customer_id?: number;
    equipment_id?: number;
    status?: string;
    search?: string;
  }): Promise<InterventionRequest[]> {
    const response = await api.get<InterventionRequest[]>('/api/v1/maintenance/requests', { params: cleanParams(params) });
    return response.data;
  },

  async getRequestById(id: number): Promise<InterventionRequest> {
    const response = await api.get<InterventionRequest>(`/api/v1/maintenance/requests/${id}`);
    return response.data;
  },

  async createRequest(data: InterventionRequestCreate): Promise<InterventionRequest> {
    const payload = {
      ...data,
      client_symptom: data.client_symptom || data.issue_description || '',
      issue_description: data.issue_description || data.client_symptom || '',
    };
    const response = await api.post<InterventionRequest>('/api/v1/maintenance/requests', payload);
    return response.data;
  },

  async updateRequest(id: number, data: Partial<InterventionRequestCreate>): Promise<InterventionRequest> {
    const payload = {
      ...data,
      ...(data.client_symptom || data.issue_description ? {
        client_symptom: data.client_symptom || data.issue_description,
        issue_description: data.issue_description || data.client_symptom,
      } : {}),
    };
    const response = await api.put<InterventionRequest>(`/api/v1/maintenance/requests/${id}`, payload);
    return response.data;
  },

  async deleteRequest(id: number): Promise<void> {
    await api.delete(`/api/v1/maintenance/requests/${id}`);
  },

  async convertRequestToWorkOrder(id: number, data?: ConvertToWorkOrderRequest): Promise<Intervention> {
    const response = await api.post<Intervention>(
      `/api/v1/maintenance/requests/${id}/convert-to-work-order`,
      data || {}
    );
    return response.data;
  },

  // ----------------------------------------------------
  // MAINTENANCE CONTRACTS
  // ----------------------------------------------------
  async getContracts(params?: {
    customer_id?: number;
    contract_type?: string;
    status?: string;
    search?: string;
  }): Promise<MaintenanceContract[]> {
    const response = await api.get<MaintenanceContract[]>('/api/v1/maintenance/contracts', { params: cleanParams(params) });
    return response.data;
  },

  async getContractById(id: number): Promise<MaintenanceContract> {
    const response = await api.get<MaintenanceContract>(`/api/v1/maintenance/contracts/${id}`);
    return response.data;
  },

  async createContract(data: MaintenanceContractCreate): Promise<MaintenanceContract> {
    const payload = {
      ...data,
      amount_ht: data.amount_ht ?? data.contract_amount_ht ?? 0,
      contract_amount_ht: data.contract_amount_ht ?? data.amount_ht ?? 0,
      included_visits: data.included_visits ?? data.periodic_visits_per_year ?? 2,
      periodic_visits_per_year: data.periodic_visits_per_year ?? data.included_visits ?? 2,
      periodicity_months: data.periodicity_months ?? data.renewal_period_months ?? 6,
      renewal_period_months: data.renewal_period_months ?? data.periodicity_months ?? 6,
    };
    const response = await api.post<MaintenanceContract>('/api/v1/maintenance/contracts', payload);
    return response.data;
  },

  async updateContract(id: number, data: Partial<MaintenanceContractCreate>): Promise<MaintenanceContract> {
    const payload = {
      ...data,
      ...(data.amount_ht !== undefined || data.contract_amount_ht !== undefined ? {
        amount_ht: data.amount_ht ?? data.contract_amount_ht,
        contract_amount_ht: data.contract_amount_ht ?? data.amount_ht,
      } : {}),
      ...(data.included_visits !== undefined || data.periodic_visits_per_year !== undefined ? {
        included_visits: data.included_visits ?? data.periodic_visits_per_year,
        periodic_visits_per_year: data.periodic_visits_per_year ?? data.included_visits,
      } : {}),
      ...(data.periodicity_months !== undefined || data.renewal_period_months !== undefined ? {
        periodicity_months: data.periodicity_months ?? data.renewal_period_months,
        renewal_period_months: data.renewal_period_months ?? data.periodicity_months,
      } : {}),
    };
    const response = await api.put<MaintenanceContract>(`/api/v1/maintenance/contracts/${id}`, payload);
    return response.data;
  },

  async deleteContract(id: number): Promise<void> {
    await api.delete(`/api/v1/maintenance/contracts/${id}`);
  },

  // ----------------------------------------------------
  // WORK ORDERS & INTERVENTIONS
  // ----------------------------------------------------
  async getInterventions(params?: {
    customer_id?: number;
    equipment_id?: number;
    technician_id?: number;
    vehicle_id?: number;
    intervention_type?: string;
    status?: string;
    administrative_status?: string;
    execution_status?: string;
    technical_result?: string;
    report_status?: string;
    financial_status?: string;
    priority?: string;
    year?: number;
    month?: number;
    search?: string;
  }): Promise<Intervention[]> {
    const response = await api.get<Intervention[]>('/api/v1/maintenance/interventions', { params: cleanParams(params) });
    return response.data;
  },

  async getInterventionById(id: number): Promise<Intervention> {
    const response = await api.get<Intervention>(`/api/v1/maintenance/interventions/${id}`);
    return response.data;
  },

  async createIntervention(data: InterventionCreate): Promise<Intervention> {
    const response = await api.post<Intervention>('/api/v1/maintenance/interventions', data);
    return response.data;
  },

  async updateIntervention(id: number, data: Partial<Intervention>): Promise<Intervention> {
    const response = await api.put<Intervention>(`/api/v1/maintenance/interventions/${id}`, data);
    return response.data;
  },

  async updateInterventionStatus(
    id: number,
    data: { status: string; observations?: string; work_performed?: string }
  ): Promise<Intervention> {
    const response = await api.patch<Intervention>(`/api/v1/maintenance/interventions/${id}/status`, data);
    return response.data;
  },

  async planIntervention(id: number, data: InterventionPlanCreate): Promise<Intervention> {
    const response = await api.post<Intervention>(`/api/v1/maintenance/interventions/${id}/plan`, data);
    return response.data;
  },

  async validateTechnicalReport(id: number, data: InterventionValidationUpdate): Promise<Intervention> {
    const response = await api.post<Intervention>(`/api/v1/maintenance/interventions/${id}/validate-report`, data);
    return response.data;
  },

  async closeIntervention(id: number, data: InterventionClosureUpdate): Promise<Intervention> {
    const response = await api.post<Intervention>(`/api/v1/maintenance/interventions/${id}/close`, data);
    return response.data;
  },

  async deleteIntervention(id: number): Promise<void> {
    await api.delete(`/api/v1/maintenance/interventions/${id}`);
  },

  async addTask(interventionId: number, data: InterventionTaskCreate): Promise<InterventionTask> {
    const response = await api.post<InterventionTask>(`/api/v1/maintenance/interventions/${interventionId}/tasks`, data);
    return response.data;
  },

  async updateTask(taskId: number, data: Partial<InterventionTaskCreate>): Promise<InterventionTask> {
    const response = await api.put<InterventionTask>(`/api/v1/maintenance/tasks/${taskId}`, data);
    return response.data;
  },

  async deleteTask(taskId: number): Promise<void> {
    await api.delete(`/api/v1/maintenance/tasks/${taskId}`);
  },

  async addPart(interventionId: number, data: InterventionPartCreate): Promise<InterventionPart> {
    const response = await api.post<InterventionPart>(`/api/v1/maintenance/interventions/${interventionId}/parts`, data);
    return response.data;
  },

  async updatePart(partId: number, data: Partial<InterventionPartCreate>): Promise<InterventionPart> {
    const response = await api.put<InterventionPart>(`/api/v1/maintenance/parts/${partId}`, data);
    return response.data;
  },

  async deletePart(partId: number): Promise<void> {
    await api.delete(`/api/v1/maintenance/parts/${partId}`);
  },

  // Fleet vehicles for work order vehicle assignment
  async getFleetVehicles(): Promise<any[]> {
    try {
      const response = await api.get('/api/v1/vehicles');
      return response.data;
    } catch {
      return [];
    }
  },

  // Invoicing integration
  async createInvoiceForIntervention(
    id: number,
    data?: { payment_terms?: string; payment_method?: string; notes?: string }
  ): Promise<any> {
    const response = await api.post(`/api/v1/maintenance/interventions/${id}/create-invoice`, data || {});
    return response.data;
  },
};
