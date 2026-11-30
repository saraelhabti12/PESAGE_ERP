import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { api, getApiErrorMessage } from '@/lib/api';
import { maintenanceService } from '@/services/maintenanceService';
import { customerService } from '@/services/customerService';
import {
  AccuracyClass,
  AdministrativeStatus,
  CommissioningDecision,
  CommercialCoverage,
  ContractStatus,
  ContractType,
  Equipment,
  EquipmentCreate,
  EquipmentStatus,
  EquipmentType,
  ExecutionStatus,
  FinancialStatus,
  InstrumentCategory,
  Intervention,
  InterventionCreate,
  InterventionPriority,
  InterventionRequest,
  InterventionRequestCreate,
  InterventionStatus,
  InterventionType,
  MaintenanceContract,
  MaintenanceContractCreate,
  MaintenanceStats,
  MetrologicalConformity,
  ReportStatus,
  RequestOrigin,
  RequestStatus,
  TechnicalResult,
} from '@/types/maintenance';
import { useNavigate } from 'react-router-dom';
import { BusinessPartner } from '@/types/partner';
import { Employee } from '@/types/employees';
import { Product } from '@/types/catalog';
import { Quote } from '@/types/quotes';
import { PageHeader } from '@/components/ui/PageHeader';
import { DataTable, Column } from '@/components/ui/DataTable';
import { Modal } from '@/components/ui/Modal';
import { FormField } from '@/components/ui/FormField';
import { useNotification } from '@/context/NotificationContext';
import { formatCurrency, formatDate } from '@/lib/formatters';
import { InterventionReportDocument } from '@/components/common/DocumentPrintTemplate';
import { DocumentPreviewModal } from '@/components/common/DocumentPreviewModal';

import {
  Wrench,
  Plus,
  Printer,
  Calendar,
  Scale,
  UserCheck,
  DollarSign,
  History,
  Edit2,
  FileText,
  FileCheck,
  Lock,
  Car,
  AlertTriangle,
  FilePlus,
  ArrowRight,
  ShieldAlert,
  ClipboardList,
  CheckCircle2,
  AlertCircle,
  ExternalLink,
  Check,
} from 'lucide-react';

const EQUIPMENT_TYPE_LABELS: Record<EquipmentType, string> = {
  [EquipmentType.PONTS_BASCULES]: 'Pont-bascule',
  [EquipmentType.BALANCES_INDUSTRIELLES]: 'Balance industrielle',
  [EquipmentType.BALANCES_PLATEFORMES]: 'Balance plateforme',
  [EquipmentType.INDICATEURS_POIDS]: 'Indicateur de poids',
  [EquipmentType.CAPTEURS_CHARGE]: 'Capteur de charge',
  [EquipmentType.TERMINAUX_PESAGE]: 'Terminal de pesage',
  [EquipmentType.IMPRIMANTES_TICKETS]: 'Imprimante tickets',
  [EquipmentType.AUTRE]: 'Autre équipement',
};

const INTERVENTION_TYPE_LABELS: Record<InterventionType, string> = {
  [InterventionType.PREVENTIVE_MAINTENANCE]: 'Maintenance préventive',
  [InterventionType.CORRECTIVE_MAINTENANCE]: 'Maintenance corrective',
  [InterventionType.BREAKDOWN_REPAIR]: 'Dépannage urgent',
  [InterventionType.CALIBRATION]: 'Étalonnage / Calibration',
  [InterventionType.INSTALLATION]: 'Installation & Mise en service',
  [InterventionType.INSPECTION]: 'Contrôle / Inspection',
  [InterventionType.METROLOGY_LEGAL]: 'Vérification métrologique légale',
  [InterventionType.STAMPING]: 'Poinçonnage officiel',
  [InterventionType.OTHER]: 'Autre',
};

const TECHNICAL_RESULT_LABELS: Record<TechnicalResult, string> = {
  [TechnicalResult.PENDING]: 'En attente',
  [TechnicalResult.REPAIRED_TESTED]: 'Réparé et testé',
  [TechnicalResult.MAINTENANCE_DONE]: 'Maintenance effectuée',
  [TechnicalResult.PARTIALLY_RESOLVED]: 'Partiellement résolu',
  [TechnicalResult.UNRESOLVED]: 'Non résolu',
  [TechnicalResult.ABORTED]: 'Intervention interrompue',
  [TechnicalResult.WAITING_PARTS]: 'En attente de pièces',
  [TechnicalResult.ADDITIONAL_VISIT_REQUIRED]: 'Visite complémentaire requise',
};

const COMMISSIONING_LABELS: Record<CommissioningDecision, { label: string; color: string }> = {
  [CommissioningDecision.AUTHORIZED]: { label: 'Remise en service autorisée', color: 'bg-emerald-100 text-emerald-800 border-emerald-300' },
  [CommissioningDecision.RESTRICTED]: { label: 'Sous restrictions techniques', color: 'bg-amber-100 text-amber-800 border-amber-300' },
  [CommissioningDecision.REFUSED]: { label: 'Refusée (Mise hors service)', color: 'bg-rose-100 text-rose-800 border-rose-300' },
  [CommissioningDecision.PENDING]: { label: 'En attente d’évaluation', color: 'bg-slate-100 text-slate-700 border-slate-300' },
  [CommissioningDecision.NOT_APPLICABLE]: { label: 'Non applicable', color: 'bg-slate-100 text-slate-600 border-slate-200' },
};

const COVERAGE_LABELS: Record<string, { label: string; color: string }> = {
  [CommercialCoverage.UNDER_WARRANTY]: { label: 'Sous Garantie', color: 'bg-blue-100 text-blue-800' },
  [CommercialCoverage.UNDER_CONTRACT]: { label: 'Sous Contrat Actif', color: 'bg-emerald-100 text-emerald-800' },
  [CommercialCoverage.BILLABLE]: { label: 'Prestation Facturable', color: 'bg-purple-100 text-purple-800' },
  [CommercialCoverage.PENDING_REVIEW]: { label: 'À qualifier', color: 'bg-amber-100 text-amber-800' },
  [CommercialCoverage.NON_BILLABLE]: { label: 'Non Facturable / Gratuit', color: 'bg-teal-100 text-teal-800' },
  FREE: { label: 'Non Facturable / Gratuit', color: 'bg-teal-100 text-teal-800' },
  GOODWILL_GESTURE: { label: 'Geste Commercial', color: 'bg-slate-100 text-slate-800' },
};

export const MaintenancePage: React.FC = () => {
  const navigate = useNavigate();
  const { showSuccess, showError } = useNotification();

  // Navigation tab: dashboard | requests | interventions | equipments | contracts
  const [activeTab, setActiveTab] = useState<'dashboard' | 'requests' | 'interventions' | 'equipments' | 'contracts'>('dashboard');

  // Core Data
  const [interventions, setInterventions] = useState<Intervention[]>([]);
  const [requests, setRequests] = useState<InterventionRequest[]>([]);
  const [contracts, setContracts] = useState<MaintenanceContract[]>([]);
  const [equipments, setEquipments] = useState<Equipment[]>([]);
  const [partners, setPartners] = useState<BusinessPartner[]>([]);
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [fleetVehicles, setFleetVehicles] = useState<any[]>([]);
  const [stats, setStats] = useState<MaintenanceStats | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  // Filters for Interventions
  const [searchTerm, setSearchTerm] = useState('');
  const [executionFilter, setExecutionFilter] = useState<string>('ALL');
  const [techResultFilter, setTechResultFilter] = useState<string>('ALL');
  const [reportFilter, setReportFilter] = useState<string>('ALL');
  const [financialFilter, setFinancialFilter] = useState<string>('ALL');
  const [categoryFilter, setCategoryFilter] = useState<string>('ALL');
  const [selectedCustomerId, setSelectedCustomerId] = useState<string>('ALL');

  // Modals visibility
  const [isRequestModalOpen, setIsRequestModalOpen] = useState(false);
  const [isPlanModalOpen, setIsPlanModalOpen] = useState(false);
  const [isExecutionModalOpen, setIsExecutionModalOpen] = useState(false);
  const [isValidateModalOpen, setIsValidateModalOpen] = useState(false);
  const [isCloseModalOpen, setIsCloseModalOpen] = useState(false);
  const [isEquipmentModalOpen, setIsEquipmentModalOpen] = useState(false);
  const [isContractModalOpen, setIsContractModalOpen] = useState(false);
  const [isHistoryModalOpen, setIsHistoryModalOpen] = useState(false);
  const [isReportModalOpen, setIsReportModalOpen] = useState(false);
  const [isConvertToWorkOrderModalOpen, setIsConvertToWorkOrderModalOpen] = useState(false);
  const [selectedRequestForWO, setSelectedRequestForWO] = useState<InterventionRequest | null>(null);
  const [customerQuotes, setCustomerQuotes] = useState<Quote[]>([]);
  const [customerSales, setCustomerSales] = useState<any[]>([]);
  const [isLoadingQuotes, setIsLoadingQuotes] = useState(false);
  const [isAcceptingQuote, setIsAcceptingQuote] = useState(false);
  const [convertForm, setConvertForm] = useState({
    commercial_coverage: CommercialCoverage.BILLABLE as CommercialCoverage | string,
    quote_id: null as number | null,
    customer_po_number: '',
    authorization_reference: '',
    auth_method: 'quote' as 'quote' | 'po',
  });
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Selected records
  const [selectedIntervention, setSelectedIntervention] = useState<Intervention | null>(null);
  const [selectedEquipment, setSelectedEquipment] = useState<Equipment | null>(null);
  const [equipmentHistory, setEquipmentHistory] = useState<Intervention[]>([]);

  // Planning Form State
  const [planForm, setPlanForm] = useState({
    assigned_technician_id: 0,
    vehicle_id: null as number | null,
    scheduled_start: '',
    scheduled_end: '',
    instructions: '',
  });

  // Validation Form State
  const [validationForm, setValidationForm] = useState({
    approved: true,
    validation_notes: '',
  });

  // Closure Form State
  const [closureForm, setClosureForm] = useState({
    financial_status: FinancialStatus.TO_INVOICE,
    invoice_id: null as number | null,
    closure_notes: '',
  });

  // Request Form State
  const [requestForm, setRequestForm] = useState<Partial<InterventionRequestCreate>>({
    customer_id: 0,
    equipment_id: null,
    request_origin: RequestOrigin.CLIENT_COMPLAINT,
    intervention_type: InterventionType.CORRECTIVE_MAINTENANCE,
    urgency_level: InterventionPriority.NORMAL,
    client_symptom: '',
    problem_details: '',
    commercial_coverage: CommercialCoverage.PENDING_REVIEW,
    customer_po_number: '',
    authorization_reference: '',
    internal_comments: '',
  });

  // Equipment Form State
  const [equipmentForm, setEquipmentForm] = useState<Partial<EquipmentCreate>>({
    customer_id: 0,
    designation: '',
    equipment_type: EquipmentType.PONTS_BASCULES,
    instrument_category: InstrumentCategory.IPFNA,
    accuracy_class: AccuracyClass.CLASSE_III,
    brand: '',
    model: '',
    serial_number: '',
    client_asset_number: '',
    model_approval_number: '',
    site_name: '',
    site_address: '',
    city: '',
    capacity_max: 60000,
    capacity_min: 400,
    scale_interval_e: 20,
    scale_interval_d: 20,
    status: EquipmentStatus.OPERATIONAL,
    notes: '',
  });

  // Contract Form State
  const [contractForm, setContractForm] = useState<Partial<MaintenanceContractCreate>>({
    customer_id: 0,
    title: '',
    contract_type: ContractType.PREVENTIVE_ONLY,
    status: ContractStatus.ACTIVE,
    start_date: new Date().toISOString().slice(0, 10),
    end_date: new Date(Date.now() + 365 * 24 * 3600 * 1000).toISOString().slice(0, 10),
    periodic_visits_per_year: 2,
    contract_amount_ht: 0,
    equipment_ids: [],
    notes: '',
  });

  // Phased Execution Form State (Phases A-E)
  const [executionForm, setExecutionForm] = useState<Partial<Intervention>>({
    problem_description: '',
    symptom_observed: '',
    initial_condition: '',
    seals_condition: '',
    diagnosis: '',
    root_cause: '',
    unverified_hypotheses: '',
    work_performed: '',
    standard_weights_used: 'Masses étalons certifiées classe M1 (N° certificat LPEE/2026)',
    test_procedure: 'Contrôles d’exactitude, linéarité et excentration',
    metrological_tests_data: [
      { test_point: 'Point zéro', charge_kg: 0, indicated_kg: 0, error_kg: 0, max_permitted_error_kg: 0, conformity: 'CONFORME' },
      { test_point: 'Charge minimale (Min)', charge_kg: 400, indicated_kg: 400, error_kg: 0, max_permitted_error_kg: 20, conformity: 'CONFORME' },
      { test_point: 'Portée moyenne (50% Max)', charge_kg: 30000, indicated_kg: 30000, error_kg: 0, max_permitted_error_kg: 40, conformity: 'CONFORME' },
      { test_point: 'Portée maximale (Max)', charge_kg: 60000, indicated_kg: 60000, error_kg: 0, max_permitted_error_kg: 60, conformity: 'CONFORME' },
    ],
    technical_result: TechnicalResult.REPAIRED_TESTED,
    commissioning_decision: CommissioningDecision.AUTHORIZED,
    metrological_conformity: MetrologicalConformity.CONFORME,
    reserves_and_restrictions: '',
    next_actions: '',
    departure_time: '',
    arrival_time: '',
    travel_hours: 0,
    work_hours: 0,
  });

  // ----------------------------------------------------
  // LOAD DATA
  // ----------------------------------------------------
  const fetchData = useCallback(async () => {
    setIsLoading(true);
    try {
      const [
        statsData,
        interventionsData,
        requestsData,
        contractsData,
        equipmentsData,
        partnersData,
        employeesData,
        productsData,
        vehiclesData,
      ] = await Promise.all([
        maintenanceService.getStats().catch(() => null),
        maintenanceService.getInterventions().catch(() => []),
        maintenanceService.getRequests().catch(() => []),
        maintenanceService.getContracts().catch(() => []),
        maintenanceService.getEquipments().catch(() => []),
        customerService.getCustomers({ size: 500 }).catch(() => []),
        api.get('/api/v1/employees').then((res) => Array.isArray(res.data) ? res.data : (res.data?.items || [])).catch(() => []),
        api.get('/api/v1/products').then((res) => Array.isArray(res.data) ? res.data : (res.data?.items || [])).catch(() => []),
        maintenanceService.getFleetVehicles().catch(() => []),
      ]);

      if (statsData) setStats(statsData);
      setInterventions(interventionsData || []);
      setRequests(requestsData || []);
      setContracts(contractsData || []);
      setEquipments(equipmentsData || []);
      setPartners(partnersData || []);
      setEmployees(employeesData || []);
      setProducts(productsData || []);
      setFleetVehicles(vehiclesData || []);
    } catch (err) {
      showError(getApiErrorMessage(err, 'Erreur lors du chargement des données SAV'));
    } finally {
      setIsLoading(false);
    }
  }, [showError]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  // ----------------------------------------------------
  // FILTERED INTERVENTIONS
  // ----------------------------------------------------
  const filteredInterventions = useMemo(() => {
    return interventions.filter((item) => {
      if (executionFilter !== 'ALL' && item.execution_status !== executionFilter) return false;
      if (techResultFilter !== 'ALL' && item.technical_result !== techResultFilter) return false;
      if (reportFilter !== 'ALL' && item.report_status !== reportFilter) return false;
      if (financialFilter !== 'ALL' && item.financial_status !== financialFilter) return false;
      if (categoryFilter !== 'ALL' && item.equipment?.instrument_category !== categoryFilter) return false;
      if (selectedCustomerId !== 'ALL' && item.customer_id !== Number(selectedCustomerId)) return false;

      if (searchTerm) {
        const query = searchTerm.toLowerCase();
        const code = item.intervention_code?.toLowerCase() || '';
        const ot = item.work_order_code?.toLowerCase() || '';
        const client = (item.customer?.legal_name || item.customer?.trade_name || '').toLowerCase();
        const equip = (item.equipment?.designation || item.equipment?.serial_number || '').toLowerCase();
        const tech = (item.technician ? `${item.technician.first_name} ${item.technician.last_name}` : '').toLowerCase();
        if (!code.includes(query) && !ot.includes(query) && !client.includes(query) && !equip.includes(query) && !tech.includes(query)) {
          return false;
        }
      }
      return true;
    });
  }, [interventions, executionFilter, techResultFilter, reportFilter, financialFilter, categoryFilter, selectedCustomerId, searchTerm]);

  // ----------------------------------------------------
  // ACTION HANDLERS
  // ----------------------------------------------------
  const handleCreateRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!requestForm.customer_id) {
      showError('Veuillez sélectionner un client.');
      return;
    }
    if (!requestForm.client_symptom?.trim()) {
      showError('Veuillez renseigner le symptôme déclaré par le client.');
      return;
    }

    setIsSubmitting(true);
    try {
      await maintenanceService.createRequest(requestForm as InterventionRequestCreate);
      showSuccess('Demande d’intervention SAV enregistrée.');
      setIsRequestModalOpen(false);
      setRequestForm({
        customer_id: 0,
        equipment_id: null,
        request_origin: RequestOrigin.CLIENT_COMPLAINT,
        intervention_type: InterventionType.CORRECTIVE_MAINTENANCE,
        urgency_level: InterventionPriority.NORMAL,
        client_symptom: '',
        problem_details: '',
        commercial_coverage: CommercialCoverage.PENDING_REVIEW,
      });
      fetchData();
    } catch (err) {
      showError(getApiErrorMessage(err, 'Erreur lors de la création de la demande'));
    } finally {
      setIsSubmitting(false);
    }
  };

  const openConvertToWorkOrderModal = async (req: InterventionRequest) => {
    setSelectedRequestForWO(req);
    const initialCoverage = req.commercial_coverage || CommercialCoverage.BILLABLE;
    setConvertForm({
      commercial_coverage: initialCoverage,
      quote_id: req.quote_id || null,
      customer_po_number: req.customer_po_number || '',
      authorization_reference: req.authorization_reference || '',
      auth_method: req.quote_id ? 'quote' : req.customer_po_number ? 'po' : 'quote',
    });
    setIsConvertToWorkOrderModalOpen(true);
    setCustomerQuotes([]);
    setCustomerSales([]);

    if (req.customer_id) {
      setIsLoadingQuotes(true);
      try {
        const [quotesRes, salesRes] = await Promise.all([
          api.get<Quote[]>(`/api/v1/quotes?customer_id=${req.customer_id}`).catch(() => ({ data: [] as Quote[] })),
          api.get<any[]>(`/api/v1/sales?customer_id=${req.customer_id}`).catch(() => ({ data: [] })),
        ]);
        const loadedQuotes = Array.isArray(quotesRes.data) ? quotesRes.data : ((quotesRes.data as any)?.items || []);
        const loadedSales = Array.isArray(salesRes.data) ? salesRes.data : ((salesRes.data as any)?.items || []);
        setCustomerQuotes(loadedQuotes);
        setCustomerSales(loadedSales);

        if (!req.quote_id) {
          const acceptedQuote = loadedQuotes.find((q: Quote) => q.status === 'ACCEPTED');
          if (acceptedQuote) {
            setConvertForm((prev) => ({ ...prev, quote_id: acceptedQuote.id, auth_method: 'quote' }));
          }
        }
      } catch (err) {
        console.error('Erreur chargement devis / commandes client:', err);
      } finally {
        setIsLoadingQuotes(false);
      }
    }
  };

  const handleAcceptQuoteFromModal = async (quoteId: number) => {
    setIsAcceptingQuote(true);
    try {
      await api.post(`/api/v1/quotes/${quoteId}/accept`);
      showSuccess('Devis validé et accepté avec succès.');
      if (selectedRequestForWO?.customer_id) {
        const quotesRes = await api.get<Quote[]>(`/api/v1/quotes?customer_id=${selectedRequestForWO.customer_id}`).catch(() => ({ data: [] as Quote[] }));
        const loaded = Array.isArray(quotesRes.data) ? quotesRes.data : ((quotesRes.data as any)?.items || []);
        setCustomerQuotes(loaded);
        setConvertForm((prev) => ({ ...prev, quote_id: quoteId, auth_method: 'quote' }));
      }
    } catch (err) {
      showError(getApiErrorMessage(err, 'Impossible de valider le devis'));
    } finally {
      setIsAcceptingQuote(false);
    }
  };

  const handleConfirmConvertToWorkOrder = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedRequestForWO) return;

    setIsSubmitting(true);
    try {
      await maintenanceService.convertRequestToWorkOrder(selectedRequestForWO.id, {
        quote_id: convertForm.commercial_coverage === CommercialCoverage.BILLABLE && convertForm.quote_id ? Number(convertForm.quote_id) : null,
        customer_po_number: convertForm.commercial_coverage === CommercialCoverage.BILLABLE && convertForm.customer_po_number.trim() ? convertForm.customer_po_number.trim() : null,
        authorization_reference: convertForm.authorization_reference.trim() || null,
        commercial_coverage: convertForm.commercial_coverage,
      });
      showSuccess(`Ordre de travail généré avec succès pour la demande ${selectedRequestForWO.request_number}.`);
      setIsConvertToWorkOrderModalOpen(false);
      fetchData();
      setActiveTab('interventions');
    } catch (err) {
      showError(getApiErrorMessage(err, 'Impossible de convertir en ordre de travail'));
    } finally {
      setIsSubmitting(false);
    }
  };

  const openPlanModal = (intervention: Intervention) => {
    if (intervention.is_locked) {
      showError('Ce dossier est validé et verrouillé. Modification de la planification impossible.');
      return;
    }
    setSelectedIntervention(intervention);
    setPlanForm({
      assigned_technician_id: intervention.assigned_technician_id || 0,
      vehicle_id: intervention.vehicle_id || null,
      scheduled_start: intervention.scheduled_start ? intervention.scheduled_start.slice(0, 16) : new Date().toISOString().slice(0, 16),
      scheduled_end: intervention.scheduled_end ? intervention.scheduled_end.slice(0, 16) : '',
      instructions: '',
    });
    setIsPlanModalOpen(true);
  };

  const handlePlanSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedIntervention) return;
    if (!planForm.assigned_technician_id) {
      showError('Veuillez affecter un technicien responsable.');
      return;
    }
    if (!planForm.scheduled_start) {
      showError('Veuillez définir la date et heure d’intervention prévue.');
      return;
    }
    if (planForm.scheduled_end && planForm.scheduled_end < planForm.scheduled_start) {
      showError('La date de fin prévue doit être postérieure ou égale à la date de début.');
      return;
    }

    setIsSubmitting(true);
    try {
      const payload: any = {
        assigned_technician_id: Number(planForm.assigned_technician_id),
        vehicle_id: planForm.vehicle_id ? Number(planForm.vehicle_id) : null,
        scheduled_start: planForm.scheduled_start,
        scheduled_end: planForm.scheduled_end?.trim() ? planForm.scheduled_end : null,
        instructions: planForm.instructions?.trim() || null,
      };
      await maintenanceService.planIntervention(selectedIntervention.id, payload);
      showSuccess(`Ordre de travail ${selectedIntervention.work_order_code || selectedIntervention.intervention_code} planifié avec succès.`);
      setIsPlanModalOpen(false);
      fetchData();
    } catch (err) {
      showError(getApiErrorMessage(err, 'Erreur lors de la planification'));
    } finally {
      setIsSubmitting(false);
    }
  };

  const openExecutionModal = (intervention: Intervention) => {
    if (intervention.is_locked) {
      showError('Ce rapport est validé et verrouillé. Modification directe interdite.');
      return;
    }
    setSelectedIntervention(intervention);
    const rawTests = Array.isArray(intervention.metrological_tests_data)
      ? intervention.metrological_tests_data
      : Array.isArray((intervention.metrological_tests_data as any)?.tests)
      ? (intervention.metrological_tests_data as any).tests
      : [];
    const existingTests = rawTests.map((t: any) => ({
      ...t,
      conformity: t.conformity === 'CONFORM' ? 'CONFORME' : t.conformity === 'NON_CONFORM' ? 'NON_CONFORME' : (t.conformity || 'CONFORME'),
    }));

    setExecutionForm({
      problem_description: intervention.problem_description || '',
      symptom_observed: intervention.symptom_observed || intervention.initial_visual_condition || '',
      initial_condition: intervention.initial_condition || '',
      seals_condition: intervention.seals_condition || intervention.initial_sealings_condition || 'Scellements de protection intacts',
      diagnosis: intervention.diagnosis || '',
      root_cause: intervention.root_cause || intervention.root_cause_identified || '',
      unverified_hypotheses: intervention.unverified_hypotheses || '',
      work_performed: intervention.work_performed || '',
      standard_weights_used: intervention.standard_weights_used || intervention.standard_weights_details || 'Masses étalons classe M1 certifiées',
      test_procedure: intervention.test_procedure || intervention.metrological_test_conditions || 'Essais d’exactitude, linéarité et excentration',
      metrological_tests_data: existingTests.length > 0
        ? existingTests
        : [
            { test_point: 'Point zéro', charge_kg: 0, indicated_kg: 0, error_kg: 0, max_permitted_error_kg: 0, conformity: 'CONFORME' },
            { test_point: 'Charge minimale (Min)', charge_kg: intervention.equipment?.capacity_min || 400, indicated_kg: intervention.equipment?.capacity_min || 400, error_kg: 0, max_permitted_error_kg: 20, conformity: 'CONFORME' },
            { test_point: 'Mi-portée (50% Max)', charge_kg: (intervention.equipment?.capacity_max || 60000) / 2, indicated_kg: (intervention.equipment?.capacity_max || 60000) / 2, error_kg: 0, max_permitted_error_kg: 40, conformity: 'CONFORME' },
            { test_point: 'Portée maximale (Max)', charge_kg: intervention.equipment?.capacity_max || 60000, indicated_kg: intervention.equipment?.capacity_max || 60000, error_kg: 0, max_permitted_error_kg: 60, conformity: 'CONFORME' },
          ],
      technical_result: intervention.technical_result || TechnicalResult.PENDING,
      commissioning_decision: intervention.commissioning_decision || CommissioningDecision.PENDING,
      metrological_conformity: (intervention.metrological_conformity as string) === 'CONFORM'
        ? MetrologicalConformity.CONFORME
        : (intervention.metrological_conformity || MetrologicalConformity.CONFORME),
      reserves_and_restrictions: intervention.reserves_and_restrictions || intervention.commissioning_notes || '',
      next_actions: intervention.next_actions || intervention.next_steps || '',
      departure_time: intervention.departure_time ? intervention.departure_time.slice(0, 16) : '',
      arrival_time: intervention.arrival_time ? intervention.arrival_time.slice(0, 16) : '',
      travel_hours: intervention.travel_hours || 0,
      work_hours: intervention.work_hours || 0,
    });
    setIsExecutionModalOpen(true);
  };

  const handleExecutionSubmit = async (e?: React.FormEvent, isFinishing: boolean = false) => {
    if (e) e.preventDefault();
    if (!selectedIntervention) return;

    // Determination of completion mode:
    // Explicit completion request (isFinishing === true) or status manually set to COMPLETED
    const shouldComplete = isFinishing || executionForm.execution_status === ExecutionStatus.COMPLETED;

    if (shouldComplete) {
      if (!executionForm.work_performed?.trim()) {
        showError('Phase C : Veuillez renseigner le détail des opérations réalisées pour finaliser l’intervention.');
        return;
      }
      if (!executionForm.technical_result || executionForm.technical_result === TechnicalResult.PENDING) {
        showError('Phase E : Le résultat technique final doit être explicite.');
        return;
      }
      if (!executionForm.commissioning_decision || executionForm.commissioning_decision === CommissioningDecision.PENDING) {
        showError('Phase E : La décision de remise en service doit être explicite.');
        return;
      }
    }

    const sanitizedDeparture = executionForm.departure_time?.trim() ? executionForm.departure_time : null;
    const sanitizedArrival = executionForm.arrival_time?.trim() ? executionForm.arrival_time : null;
    const conformity = (executionForm.metrological_conformity as string) === 'CONFORM'
      ? MetrologicalConformity.CONFORME
      : (executionForm.metrological_conformity || MetrologicalConformity.CONFORME);

    const testsData = Array.isArray(executionForm.metrological_tests_data)
      ? executionForm.metrological_tests_data.map((t: any) => ({
          ...t,
          conformity: t.conformity === 'CONFORM' ? 'CONFORME' : t.conformity === 'NON_CONFORM' ? 'NON_CONFORME' : (t.conformity || 'CONFORME'),
        }))
      : executionForm.metrological_tests_data;

    const targetExecutionStatus = shouldComplete
      ? ExecutionStatus.COMPLETED
      : (executionForm.execution_status || ExecutionStatus.IN_PROGRESS);

    const targetReportStatus = shouldComplete
      ? ReportStatus.PENDING_VALIDATION
      : (selectedIntervention.report_status === ReportStatus.VALIDATED ? ReportStatus.VALIDATED : ReportStatus.DRAFT);

    setIsSubmitting(true);
    try {
      await maintenanceService.updateIntervention(selectedIntervention.id, {
        ...executionForm,
        departure_time: sanitizedDeparture as any,
        actual_departure_time: sanitizedDeparture as any,
        arrival_time: sanitizedArrival as any,
        actual_arrival_time: sanitizedArrival as any,
        metrological_conformity: conformity,
        metrological_tests_data: testsData,
        initial_visual_condition: executionForm.symptom_observed || undefined,
        initial_sealings_condition: executionForm.seals_condition || undefined,
        root_cause_identified: executionForm.root_cause || undefined,
        standard_weights_details: executionForm.standard_weights_used || undefined,
        metrological_test_conditions: executionForm.test_procedure || undefined,
        commissioning_notes: executionForm.reserves_and_restrictions || undefined,
        next_steps: executionForm.next_actions || undefined,
        report_status: targetReportStatus,
        execution_status: targetExecutionStatus,
      });
      if (shouldComplete) {
        showSuccess('Rapport technique finalisé avec succès. Dossier soumis pour visa métrologique.');
      } else {
        showSuccess('Avancement de l’intervention enregistré avec succès.');
      }
      setIsExecutionModalOpen(false);
      fetchData();
    } catch (err) {
      showError(getApiErrorMessage(err, 'Erreur lors de la sauvegarde'));
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleCreateInvoice = async (intervention: Intervention) => {
    if (!window.confirm(`Confirmez-vous la génération de la facture client pour l'intervention ${intervention.intervention_code} ?`)) {
      return;
    }
    setIsSubmitting(true);
    try {
      await maintenanceService.createInvoiceForIntervention(intervention.id);
      showSuccess(`Facture client générée avec succès pour l'intervention ${intervention.intervention_code}.`);
      fetchData();
    } catch (err) {
      showError(getApiErrorMessage(err, 'Impossible de générer la facture client'));
    } finally {
      setIsSubmitting(false);
    }
  };

  const openValidateModal = (intervention: Intervention) => {
    setSelectedIntervention(intervention);
    setValidationForm({
      approved: true,
      validation_notes: '',
    });
    setIsValidateModalOpen(true);
  };

  const handleValidateSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedIntervention) return;

    setIsSubmitting(true);
    try {
      await maintenanceService.validateTechnicalReport(selectedIntervention.id, validationForm);
      showSuccess(validationForm.approved ? 'Rapport validé et verrouillé avec succès.' : 'Rapport rejeté pour compléments.');
      setIsValidateModalOpen(false);
      fetchData();
    } catch (err) {
      showError(getApiErrorMessage(err, 'Erreur lors de la validation'));
    } finally {
      setIsSubmitting(false);
    }
  };

  const openCloseModal = (intervention: Intervention) => {
    setSelectedIntervention(intervention);
    setClosureForm({
      financial_status: intervention.financial_status === FinancialStatus.PENDING ? FinancialStatus.TO_INVOICE : intervention.financial_status,
      invoice_id: intervention.invoice_id || null,
      closure_notes: '',
    });
    setIsCloseModalOpen(true);
  };

  const handleCloseSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedIntervention) return;

    setIsSubmitting(true);
    try {
      await maintenanceService.closeIntervention(selectedIntervention.id, closureForm);
      showSuccess(`Dossier ${selectedIntervention.intervention_code} clôturé avec succès.`);
      setIsCloseModalOpen(false);
      fetchData();
    } catch (err) {
      showError(getApiErrorMessage(err, 'Clôture impossible'));
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleViewEquipmentHistory = async (eq: Equipment) => {
    setSelectedEquipment(eq);
    try {
      const history = await maintenanceService.getEquipmentHistory(eq.id);
      setEquipmentHistory(history);
      setIsHistoryModalOpen(true);
    } catch (err) {
      showError(getApiErrorMessage(err, 'Impossible de charger l’historique de l’instrument'));
    }
  };

  const handlePrintReport = (intervention: Intervention) => {
    setSelectedIntervention(intervention);
    setIsReportModalOpen(true);
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <PageHeader
        title="SAV & Interventions Métrologiques (IPFNA / IPFA)"
        subtitle="Gestion complète des interventions clients, parc d’instruments de pesage, ordres de travail et métrologie légale"
        icon={Scale}
        actions={
          <div className="flex items-center space-x-3">
            <button
              onClick={() => setIsRequestModalOpen(true)}
              className="flex items-center space-x-2 px-4 py-2 bg-gradient-to-r from-[#001BB7] to-[#1F41BB] text-white rounded-xl shadow-md hover:shadow-lg transition font-medium text-sm"
            >
              <FilePlus className="w-4 h-4" />
              <span>Nouvelle Demande SAV</span>
            </button>
            <button
              onClick={() => setIsEquipmentModalOpen(true)}
              className="flex items-center space-x-2 px-4 py-2 bg-white text-slate-800 border border-slate-300 rounded-xl hover:bg-slate-50 transition font-medium text-sm shadow-sm"
            >
              <Scale className="w-4 h-4 text-[#FF5B36]" />
              <span>Ajouter Instrument</span>
            </button>
          </div>
        }
      />

      {/* Navigation Tabs */}
      <div className="flex border-b border-slate-200 gap-2 bg-white p-2 rounded-2xl shadow-sm">
        <button
          onClick={() => setActiveTab('dashboard')}
          className={`flex items-center space-x-2 px-4 py-2.5 rounded-xl text-sm font-semibold transition ${
            activeTab === 'dashboard'
              ? 'bg-[#001BB7] text-white shadow-md'
              : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
          }`}
        >
          <ClipboardList className="w-4 h-4" />
          <span>Tableau de Bord SAV</span>
        </button>

        <button
          onClick={() => setActiveTab('requests')}
          className={`flex items-center space-x-2 px-4 py-2.5 rounded-xl text-sm font-semibold transition ${
            activeTab === 'requests'
              ? 'bg-[#001BB7] text-white shadow-md'
              : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
          }`}
        >
          <FileText className="w-4 h-4" />
          <span>Demandes Client</span>
          {requests.filter((r) => r.status === RequestStatus.RECEIVED || r.status === RequestStatus.QUALIFIED).length > 0 && (
            <span className="ml-1 px-2 py-0.5 rounded-full text-xs bg-[#FF5B36] text-white font-black">
              {requests.filter((r) => r.status === RequestStatus.RECEIVED || r.status === RequestStatus.QUALIFIED).length}
            </span>
          )}
        </button>

        <button
          onClick={() => setActiveTab('interventions')}
          className={`flex items-center space-x-2 px-4 py-2.5 rounded-xl text-sm font-semibold transition ${
            activeTab === 'interventions'
              ? 'bg-[#001BB7] text-white shadow-md'
              : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
          }`}
        >
          <Wrench className="w-4 h-4" />
          <span>Ordres de Travail & Interventions</span>
          <span className="ml-1 px-2 py-0.5 rounded-full text-xs bg-slate-200 text-slate-800 font-bold">
            {interventions.length}
          </span>
        </button>

        <button
          onClick={() => setActiveTab('equipments')}
          className={`flex items-center space-x-2 px-4 py-2.5 rounded-xl text-sm font-semibold transition ${
            activeTab === 'equipments'
              ? 'bg-[#001BB7] text-white shadow-md'
              : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
          }`}
        >
          <Scale className="w-4 h-4" />
          <span>Parc Instruments (IPFNA / IPFA)</span>
          <span className="ml-1 px-2 py-0.5 rounded-full text-xs bg-slate-200 text-slate-800 font-bold">
            {equipments.length}
          </span>
        </button>

        <button
          onClick={() => setActiveTab('contracts')}
          className={`flex items-center space-x-2 px-4 py-2.5 rounded-xl text-sm font-semibold transition ${
            activeTab === 'contracts'
              ? 'bg-[#001BB7] text-white shadow-md'
              : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
          }`}
        >
          <FileCheck className="w-4 h-4" />
          <span>Contrats de Maintenance</span>
          <span className="ml-1 px-2 py-0.5 rounded-full text-xs bg-slate-200 text-slate-800 font-bold">
            {contracts.length}
          </span>
        </button>
      </div>

      {/* ---------------------------------------------------- */}
      {/* TAB 1: TABLEAU DE BORD SAV                           */}
      {/* ---------------------------------------------------- */}
      {activeTab === 'dashboard' && (
        <div className="space-y-6">
          {/* KPI Cards Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="p-5 rounded-2xl bg-white border border-slate-200 shadow-sm flex items-center justify-between">
              <div>
                <p className="text-xs font-bold text-slate-500 uppercase tracking-wider">Demandes Ouvertes</p>
                <p className="text-2xl font-black text-slate-900 mt-1">{stats?.open_requests_count ?? 0}</p>
                <p className="text-xs text-amber-700 font-medium mt-1">En attente d’ordre de travail</p>
              </div>
              <div className="p-3 bg-amber-50 rounded-xl text-amber-600">
                <FileText className="w-6 h-6" />
              </div>
            </div>

            <div className="p-5 rounded-2xl bg-white border border-slate-200 shadow-sm flex items-center justify-between">
              <div>
                <p className="text-xs font-bold text-slate-500 uppercase tracking-wider">OT Planifiés & En cours</p>
                <p className="text-2xl font-black text-[#001BB7] mt-1">
                  {(stats?.scheduled_interventions_count ?? 0) + (stats?.in_progress_count ?? 0)}
                </p>
                <p className="text-xs text-blue-700 font-medium mt-1">Techniciens & véhicules affectés</p>
              </div>
              <div className="p-3 bg-blue-50 rounded-xl text-[#001BB7]">
                <Wrench className="w-6 h-6" />
              </div>
            </div>

            <div className="p-5 rounded-2xl bg-white border border-slate-200 shadow-sm flex items-center justify-between">
              <div>
                <p className="text-xs font-bold text-slate-500 uppercase tracking-wider">Rapports à Valider</p>
                <p className="text-2xl font-black text-[#FF5B36] mt-1">{stats?.reports_pending_validation_count ?? 0}</p>
                <p className="text-xs text-rose-700 font-medium mt-1">Visa responsable technique requis</p>
              </div>
              <div className="p-3 bg-rose-50 rounded-xl text-[#FF5B36]">
                <ShieldAlert className="w-6 h-6" />
              </div>
            </div>

            <div className="p-5 rounded-2xl bg-white border border-slate-200 shadow-sm flex items-center justify-between">
              <div>
                <p className="text-xs font-bold text-slate-500 uppercase tracking-wider">Dossiers à Facturer</p>
                <p className="text-2xl font-black text-emerald-700 mt-1">{stats?.to_invoice_interventions_count ?? 0}</p>
                <p className="text-xs text-emerald-700 font-medium mt-1">Prestations hors contrat validées</p>
              </div>
              <div className="p-3 bg-emerald-50 rounded-xl text-emerald-700">
                <DollarSign className="w-6 h-6" />
              </div>
            </div>
          </div>

          {/* Secondary stats row */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="p-5 rounded-2xl bg-white border border-slate-200 shadow-sm space-y-3">
              <div className="flex items-center justify-between">
                <span className="font-extrabold text-sm text-slate-900">Parc Clients par Catégorie</span>
                <Scale className="w-4 h-4 text-[#001BB7]" />
              </div>
              <div className="grid grid-cols-2 gap-3 pt-2">
                <div className="p-3 rounded-xl bg-blue-50 border border-blue-200 text-center">
                  <span className="text-xs font-bold text-blue-900 block">IPFNA (Non automatique)</span>
                  <span className="text-xl font-black text-blue-900 mt-1 block">
                    {stats?.equipments_by_category?.IPFNA ?? 0}
                  </span>
                  <span className="text-[10px] text-blue-700">Ponts, balances industrielles</span>
                </div>
                <div className="p-3 rounded-xl bg-purple-50 border border-purple-200 text-center">
                  <span className="text-xs font-bold text-purple-900 block">IPFA (Automatique)</span>
                  <span className="text-xl font-black text-purple-900 mt-1 block">
                    {stats?.equipments_by_category?.IPFA ?? 0}
                  </span>
                  <span className="text-[10px] text-purple-700">Trieuses, ensacheuses</span>
                </div>
              </div>
            </div>

            <div className="p-5 rounded-2xl bg-white border border-slate-200 shadow-sm space-y-3">
              <div className="flex items-center justify-between">
                <span className="font-extrabold text-sm text-slate-900">Suivi des Contrats & Préventif</span>
                <Calendar className="w-4 h-4 text-emerald-600" />
              </div>
              <div className="space-y-2 pt-1 text-xs">
                <div className="flex justify-between py-1 border-b border-slate-100">
                  <span className="text-slate-600">Contrats actifs :</span>
                  <span className="font-bold text-slate-900">{contracts.filter((c) => c.status === ContractStatus.ACTIVE).length}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-slate-100">
                  <span className="text-slate-600">Visites préventives à venir :</span>
                  <span className="font-bold text-emerald-800">{stats?.upcoming_contract_visits_count ?? 0}</span>
                </div>
                <div className="flex justify-between py-1">
                  <span className="text-slate-600">Instruments sous contrat :</span>
                  <span className="font-bold text-slate-900">
                    {equipments.filter((e) => e.has_active_contract).length}
                  </span>
                </div>
              </div>
            </div>

            <div className="p-5 rounded-2xl bg-white border border-slate-200 shadow-sm space-y-3">
              <div className="flex items-center justify-between">
                <span className="font-extrabold text-sm text-slate-900">Alertes & Pièces</span>
                <AlertTriangle className="w-4 h-4 text-rose-600" />
              </div>
              <div className="space-y-2 pt-1 text-xs">
                <div className="flex justify-between py-1 border-b border-slate-100">
                  <span className="text-slate-600">Interventions en retard :</span>
                  <span className="font-bold text-rose-700">{stats?.overdue_interventions_count ?? 0}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-slate-100">
                  <span className="text-slate-600">Bloquées en attente de pièces :</span>
                  <span className="font-bold text-amber-700">{stats?.waiting_parts_interventions_count ?? 0}</span>
                </div>
                <div className="flex justify-between py-1">
                  <span className="text-slate-600">Flotte véhicules disponible :</span>
                  <span className="font-bold text-slate-900">{fleetVehicles.length} véhicules</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ---------------------------------------------------- */}
      {/* TAB 2: DEMANDES D'INTERVENTION CLIENT                */}
      {/* ---------------------------------------------------- */}
      {activeTab === 'requests' && (
        <div className="space-y-4 bg-white p-5 rounded-2xl shadow-sm border border-slate-200">
          <div className="flex justify-between items-center">
            <div>
              <h3 className="font-bold text-base text-slate-900">Demandes d'intervention enregistrées</h3>
              <p className="text-xs text-slate-500">Qualification commerciale, vérification de garantie et conversion en ordres de travail</p>
            </div>
            <button
              onClick={() => setIsRequestModalOpen(true)}
              className="flex items-center space-x-1.5 px-3.5 py-2 bg-[#001BB7] text-white rounded-xl text-xs font-bold shadow hover:bg-blue-800 transition"
            >
              <Plus className="w-4 h-4" />
              <span>Enregistrer une Demande</span>
            </button>
          </div>

          <DataTable<InterventionRequest>
            keyExtractor={(req) => req.id}
            data={requests}
            columns={[
              {
                header: 'N° Demande',
                accessor: (req) => (
                  <div>
                    <span className="font-mono font-bold text-[#001BB7] text-xs">{req.request_number}</span>
                    <span className="block text-[11px] text-slate-500">{formatDate(req.request_date)}</span>
                  </div>
                ),
              },
              {
                header: 'Client & Site',
                accessor: (req) => (
                  <div>
                    <span className="font-bold text-slate-900 block text-xs">
                      {req.customer?.legal_name || req.customer?.trade_name || `Client #${req.customer_id}`}
                    </span>
                    <span className="text-[11px] text-slate-500">{req.site_location || req.customer?.city || 'Site principal'}</span>
                  </div>
                ),
              },
              {
                header: 'Instrument de Pesage',
                accessor: (req) =>
                  req.equipment ? (
                    <div>
                      <span className="font-semibold text-slate-800 text-xs block">{req.equipment.designation}</span>
                      <span className="text-[10px] text-slate-500 font-mono">
                        {req.equipment.instrument_category} • SN: {req.equipment.serial_number || '—'}
                      </span>
                    </div>
                  ) : (
                    <span className="text-xs text-slate-400 italic">Non spécifié</span>
                  ),
              },
              {
                header: 'Type & Symptôme Déclaré',
                accessor: (req) => (
                  <div>
                    <span className="font-bold text-xs text-slate-800 block">
                      {INTERVENTION_TYPE_LABELS[req.intervention_type] || req.intervention_type}
                    </span>
                    <span className="text-xs text-slate-600 line-clamp-1">{req.client_symptom}</span>
                  </div>
                ),
              },
              {
                header: 'Qualification Commerciale',
                accessor: (req) => {
                  const badge = COVERAGE_LABELS[req.commercial_coverage] || { label: req.commercial_coverage, color: 'bg-slate-100 text-slate-700' };
                  return (
                    <div className="space-y-1">
                      <span className={`inline-block px-2 py-0.5 rounded text-[10px] font-bold ${badge.color}`}>
                        {badge.label}
                      </span>
                      {req.customer_po_number && (
                        <span className="block text-[10px] font-mono text-slate-600">BC: {req.customer_po_number}</span>
                      )}
                    </div>
                  );
                },
              },
              {
                header: 'Statut Demande',
                accessor: (req) => (
                  <span className={`px-2 py-1 rounded-full text-[10px] font-extrabold uppercase ${
                    req.status === RequestStatus.IN_WORK_ORDER
                      ? 'bg-emerald-100 text-emerald-800'
                      : req.status === RequestStatus.QUALIFIED
                      ? 'bg-blue-100 text-blue-800'
                      : 'bg-amber-100 text-amber-800'
                  }`}>
                    {req.status === RequestStatus.IN_WORK_ORDER ? '✓ En Ordre de Travail' : req.status}
                  </span>
                ),
              },
              {
                header: 'Actions',
                accessor: (req) => (
                  <div className="flex items-center space-x-2">
                    {req.status !== RequestStatus.IN_WORK_ORDER ? (
                      <button
                        onClick={() => openConvertToWorkOrderModal(req)}
                        className="px-2.5 py-1 bg-emerald-600 text-white rounded-lg text-xs font-bold hover:bg-emerald-700 transition flex items-center space-x-1"
                        title="Convertir en Ordre de Travail (Gérer Devis / BC)"
                      >
                        <ArrowRight className="w-3.5 h-3.5" />
                        <span>Créer OT</span>
                      </button>
                    ) : (
                      <span className="text-[11px] text-emerald-700 font-semibold">OT généré</span>
                    )}
                  </div>
                ),
              },
            ]}
          />
        </div>
      )}

      {/* ---------------------------------------------------- */}
      {/* TAB 3: ORDRES DE TRAVAIL & INTERVENTIONS             */}
      {/* ---------------------------------------------------- */}
      {activeTab === 'interventions' && (
        <div className="space-y-4 bg-white p-5 rounded-2xl shadow-sm border border-slate-200">
          {/* Filters Bar */}
          <div className="grid grid-cols-1 md:grid-cols-5 gap-3 p-3 bg-slate-50 rounded-xl border border-slate-200 text-xs">
            <div>
              <label className="font-bold text-slate-600 block mb-1">Recherche</label>
              <input
                type="text"
                placeholder="Réf OT, client, instrument..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="w-full px-3 py-1.5 rounded-lg border border-slate-300 text-xs focus:ring-1 focus:ring-[#001BB7]"
              />
            </div>
            <div>
              <label className="font-bold text-slate-600 block mb-1">Statut Exécution</label>
              <select
                value={executionFilter}
                onChange={(e) => setExecutionFilter(e.target.value)}
                className="w-full px-3 py-1.5 rounded-lg border border-slate-300 text-xs"
              >
                <option value="ALL">Tous les statuts</option>
                <option value={ExecutionStatus.UNSCHEDULED}>Non planifié</option>
                <option value={ExecutionStatus.SCHEDULED}>Planifié</option>
                <option value={ExecutionStatus.IN_PROGRESS}>En cours</option>
                <option value={ExecutionStatus.COMPLETED}>Terminé</option>
              </select>
            </div>
            <div>
              <label className="font-bold text-slate-600 block mb-1">Statut Rapport</label>
              <select
                value={reportFilter}
                onChange={(e) => setReportFilter(e.target.value)}
                className="w-full px-3 py-1.5 rounded-lg border border-slate-300 text-xs"
              >
                <option value="ALL">Tous les rapports</option>
                <option value={ReportStatus.DRAFT}>Brouillon</option>
                <option value={ReportStatus.PENDING_VALIDATION}>À valider</option>
                <option value={ReportStatus.VALIDATED}>Validé & verrouillé</option>
                <option value={ReportStatus.REJECTED}>Rejeté</option>
              </select>
            </div>
            <div>
              <label className="font-bold text-slate-600 block mb-1">Statut Financier</label>
              <select
                value={financialFilter}
                onChange={(e) => setFinancialFilter(e.target.value)}
                className="w-full px-3 py-1.5 rounded-lg border border-slate-300 text-xs"
              >
                <option value="ALL">Tous statuts financiers</option>
                <option value={FinancialStatus.PENDING}>En attente</option>
                <option value={FinancialStatus.UNDER_WARRANTY}>Sous garantie</option>
                <option value={FinancialStatus.UNDER_CONTRACT}>Sous contrat</option>
                <option value={FinancialStatus.TO_INVOICE}>À facturer</option>
                <option value={FinancialStatus.INVOICED}>Facturé</option>
              </select>
            </div>
            <div>
              <label className="font-bold text-slate-600 block mb-1">Catégorie Pesage</label>
              <select
                value={categoryFilter}
                onChange={(e) => setCategoryFilter(e.target.value)}
                className="w-full px-3 py-1.5 rounded-lg border border-slate-300 text-xs"
              >
                <option value="ALL">IPFNA & IPFA</option>
                <option value="IPFNA">IPFNA (Non automatique)</option>
                <option value="IPFA">IPFA (Automatique)</option>
              </select>
            </div>
          </div>

          {/* Interventions DataTable */}
          <DataTable<Intervention>
            keyExtractor={(item) => item.id}
            data={filteredInterventions}
            columns={[
              {
                header: 'Réf. OT / Demande',
                accessor: (item) => (
                  <div>
                    <span className="font-mono font-bold text-[#001BB7] text-xs block">
                      {item.work_order_code || item.intervention_code}
                    </span>
                    <span className="text-[10px] text-slate-500 font-mono">
                      Code: {item.intervention_code}
                    </span>
                  </div>
                ),
              },
              {
                header: 'Client & Site',
                accessor: (item) => (
                  <div>
                    <span className="font-bold text-slate-900 text-xs block">
                      {item.customer?.legal_name || item.customer?.trade_name || `Client #${item.customer_id}`}
                    </span>
                    <span className="text-[11px] text-slate-500">{item.site || item.customer?.city || 'Sur site'}</span>
                  </div>
                ),
              },
              {
                header: 'Instrument (IPFNA/IPFA)',
                accessor: (item) =>
                  item.equipment ? (
                    <div>
                      <span className="font-semibold text-slate-800 text-xs block">{item.equipment.designation}</span>
                      <span className="text-[10px] text-slate-500 font-mono">
                        {item.equipment.instrument_category} • SN: {item.equipment.serial_number || '—'}
                      </span>
                    </div>
                  ) : (
                    <span className="text-xs text-slate-400 italic">Pesage général</span>
                  ),
              },
              {
                header: 'Technicien & Véhicule',
                accessor: (item) => (
                  <div>
                    <div className="flex items-center space-x-1 text-xs font-semibold text-slate-800">
                      <UserCheck className="w-3.5 h-3.5 text-slate-500" />
                      <span>{item.technician ? `${item.technician.first_name} ${item.technician.last_name}` : 'Non assigné'}</span>
                    </div>
                    {item.vehicle && (
                      <div className="flex items-center space-x-1 text-[11px] text-slate-500 mt-0.5">
                        <Car className="w-3 h-3 text-slate-400" />
                        <span>{item.vehicle.brand} ({item.vehicle.registration_number})</span>
                      </div>
                    )}
                  </div>
                ),
              },
              {
                header: 'Statuts Métrologiques & Workflow',
                accessor: (item) => {
                  const comm = COMMISSIONING_LABELS[item.commissioning_decision] || COMMISSIONING_LABELS.PENDING;
                  return (
                    <div className="space-y-1">
                      <div className="flex items-center space-x-1.5">
                        <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                          item.execution_status === ExecutionStatus.COMPLETED
                            ? 'bg-emerald-100 text-emerald-800'
                            : item.execution_status === ExecutionStatus.SCHEDULED
                            ? 'bg-blue-100 text-blue-800'
                            : 'bg-slate-100 text-slate-700'
                        }`}>
                          {item.execution_status}
                        </span>
                        <span className={`px-2 py-0.5 rounded text-[10px] font-black ${
                          item.report_status === ReportStatus.VALIDATED
                            ? 'bg-emerald-100 text-emerald-900 border border-emerald-300'
                            : item.report_status === ReportStatus.PENDING_VALIDATION
                            ? 'bg-amber-100 text-amber-900 border border-amber-300'
                            : 'bg-slate-100 text-slate-700'
                        }`}>
                          {item.report_status === ReportStatus.VALIDATED ? '✓ RAPPORT VALIDÉ' : item.report_status}
                        </span>
                      </div>
                      <span className={`inline-block px-1.5 py-0.5 rounded text-[9px] border font-semibold ${comm.color}`}>
                        {comm.label}
                      </span>
                    </div>
                  );
                },
              },
              {
                header: 'Statut Financier',
                accessor: (item) => (
                  <div>
                    <div className="flex items-center space-x-1">
                      <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                        item.financial_status === FinancialStatus.INVOICED
                          ? 'bg-emerald-100 text-emerald-800'
                          : item.financial_status === FinancialStatus.TO_INVOICE
                          ? 'bg-purple-100 text-purple-800'
                          : item.financial_status === FinancialStatus.UNDER_CONTRACT
                          ? 'bg-blue-100 text-blue-800'
                          : 'bg-slate-100 text-slate-700'
                      }`}>
                        {item.financial_status}
                      </span>
                      {item.invoice_id && (
                        <span className="text-[10px] font-mono bg-blue-50 text-blue-800 border border-blue-200 px-1.5 py-0.5 rounded font-semibold">
                          FAC #{item.invoice_id}
                        </span>
                      )}
                    </div>
                    {item.total_cost > 0 && (
                      <span className="block text-[10px] font-mono text-slate-500 mt-0.5">
                        Coût : {formatCurrency(item.total_cost)}
                      </span>
                    )}
                  </div>
                ),
              },
              {
                header: 'Actions',
                accessor: (item) => (
                  <div className="flex items-center space-x-1.5">
                    {/* Planification */}
                    <button
                      onClick={() => openPlanModal(item)}
                      className={`p-1.5 rounded-lg ${
                        item.is_locked ? 'text-slate-400 cursor-not-allowed' : 'text-blue-700 hover:bg-blue-50'
                      }`}
                      title={item.is_locked ? 'Dossier validé et verrouillé' : 'Planifier / Affecter'}
                    >
                      <Calendar className="w-4 h-4" />
                    </button>

                    {/* Saisie technique */}
                    <button
                      onClick={() => openExecutionModal(item)}
                      className={`p-1.5 rounded-lg ${
                        item.is_locked ? 'text-slate-400 cursor-not-allowed' : 'text-emerald-700 hover:bg-emerald-50'
                      }`}
                      title={item.is_locked ? 'Rapport validé et verrouillé' : 'Saisir / Modifier Exécution (Phases A-E)'}
                    >
                      {item.is_locked ? <Lock className="w-4 h-4" /> : <Edit2 className="w-4 h-4" />}
                    </button>

                    {/* Validation technique */}
                    {item.report_status === ReportStatus.PENDING_VALIDATION && (
                      <button
                        onClick={() => openValidateModal(item)}
                        className="p-1.5 text-amber-700 hover:bg-amber-50 rounded-lg"
                        title="Valider Rapport Technique (Responsable SAV)"
                      >
                        <ShieldAlert className="w-4 h-4" />
                      </button>
                    )}

                    {/* Clôture */}
                    {item.report_status === ReportStatus.VALIDATED && item.administrative_status !== AdministrativeStatus.CLOSED && (
                      <button
                        onClick={() => openCloseModal(item)}
                        className="p-1.5 text-purple-700 hover:bg-purple-50 rounded-lg"
                        title="Clôturer le dossier (Administratif & Financier)"
                      >
                        <FileCheck className="w-4 h-4" />
                      </button>
                    )}

                    {/* Génération Facture Client */}
                    {item.financial_status === FinancialStatus.TO_INVOICE && !item.invoice_id && (
                      <button
                        onClick={() => handleCreateInvoice(item)}
                        className="p-1.5 text-emerald-700 hover:bg-emerald-50 rounded-lg"
                        title="Générer la facture client"
                      >
                        <DollarSign className="w-4 h-4" />
                      </button>
                    )}

                    {/* Imprimer A4 */}
                    <button
                      onClick={() => handlePrintReport(item)}
                      className="p-1.5 text-slate-700 hover:bg-slate-100 rounded-lg"
                      title="Imprimer Rapport A4"
                    >
                      <Printer className="w-4 h-4" />
                    </button>
                  </div>
                ),
              },
            ]}
          />
        </div>
      )}

      {/* ---------------------------------------------------- */}
      {/* TAB 4: PARC INSTRUMENTS DE PESAGE (IPFNA / IPFA)     */}
      {/* ---------------------------------------------------- */}
      {activeTab === 'equipments' && (
        <div className="space-y-4 bg-white p-5 rounded-2xl shadow-sm border border-slate-200">
          <div className="flex justify-between items-center">
            <div>
              <h3 className="font-bold text-base text-slate-900">Parc des Instruments Clients</h3>
              <p className="text-xs text-slate-500">Balances, ponts-bascules et terminaux avec caractéristiques métrologiques, échelons et scellements</p>
            </div>
            <button
              onClick={() => setIsEquipmentModalOpen(true)}
              className="flex items-center space-x-1.5 px-3.5 py-2 bg-[#001BB7] text-white rounded-xl text-xs font-bold shadow hover:bg-blue-800 transition"
            >
              <Plus className="w-4 h-4" />
              <span>Nouvel Instrument</span>
            </button>
          </div>

          <DataTable<Equipment>
            keyExtractor={(eq) => eq.id}
            data={equipments}
            columns={[
              {
                header: 'Code / Catégorie',
                accessor: (eq) => (
                  <div>
                    <span className="font-mono font-bold text-[#001BB7] text-xs block">{eq.equipment_code}</span>
                    <span className={`inline-block px-1.5 py-0.5 rounded text-[9px] font-black uppercase ${
                      eq.instrument_category === 'IPFA' ? 'bg-purple-100 text-purple-900' : 'bg-blue-100 text-blue-900'
                    }`}>
                      {eq.instrument_category === 'IPFA' ? 'IPFA' : 'IPFNA'}
                    </span>
                  </div>
                ),
              },
              {
                header: 'Désignation & Type',
                accessor: (eq) => (
                  <div>
                    <span className="font-bold text-slate-900 text-xs block">{eq.designation}</span>
                    <span className="text-[11px] text-slate-500">{EQUIPMENT_TYPE_LABELS[eq.equipment_type] || eq.equipment_type}</span>
                  </div>
                ),
              },
              {
                header: 'Client & Site',
                accessor: (eq) => (
                  <div>
                    <span className="font-semibold text-slate-800 text-xs block">
                      {eq.customer?.legal_name || eq.customer?.trade_name || `Client #${eq.customer_id}`}
                    </span>
                    <span className="text-[11px] text-slate-500">{eq.site_name || eq.city || '—'}</span>
                  </div>
                ),
              },
              {
                header: 'Marque, Modèle & Série',
                accessor: (eq) => (
                  <div className="text-xs">
                    <span className="font-medium text-slate-800">{eq.brand || '—'} {eq.model || ''}</span>
                    <span className="block font-mono text-[11px] text-slate-500">SN: {eq.serial_number || '—'}</span>
                    {eq.model_approval_number && (
                      <span className="block font-mono text-[10px] text-emerald-800">Approb: {eq.model_approval_number}</span>
                    )}
                  </div>
                ),
              },
              {
                header: 'Métrologie (Max / e / Classe)',
                accessor: (eq) => (
                  <div className="text-[11px] font-mono">
                    <span className="font-bold text-slate-900 block">Max: {eq.capacity_max ? `${eq.capacity_max} kg` : '—'}</span>
                    <span className="text-slate-600 block">
                      {eq.scale_interval_e ? `e=${eq.scale_interval_e}` : ''}
                      {eq.scale_interval_d ? ` d=${eq.scale_interval_d}` : ''}
                    </span>
                    <span className="text-slate-500 block font-sans text-[10px]">
                      {eq.accuracy_class?.replace('CLASSE_', 'Classe ') || '—'}
                    </span>
                  </div>
                ),
              },
              {
                header: 'Statut & Contrat',
                accessor: (eq) => (
                  <div className="space-y-1">
                    <span className="inline-block px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-100 text-emerald-800">
                      {eq.status}
                    </span>
                    {eq.has_active_contract ? (
                      <span className="block text-[10px] font-bold text-blue-700">✓ Contrat actif</span>
                    ) : (
                      <span className="block text-[10px] text-slate-400">Hors contrat</span>
                    )}
                  </div>
                ),
              },
              {
                header: 'Actions',
                accessor: (eq) => (
                  <div className="flex items-center space-x-1.5">
                    <button
                      onClick={() => handleViewEquipmentHistory(eq)}
                      className="p-1.5 text-blue-700 hover:bg-blue-50 rounded-lg"
                      title="Consulter l’historique des interventions"
                    >
                      <History className="w-4 h-4" />
                    </button>
                  </div>
                ),
              },
            ]}
          />
        </div>
      )}

      {/* ---------------------------------------------------- */}
      {/* TAB 5: CONTRATS DE MAINTENANCE                      */}
      {/* ---------------------------------------------------- */}
      {activeTab === 'contracts' && (
        <div className="space-y-4 bg-white p-5 rounded-2xl shadow-sm border border-slate-200">
          <div className="flex justify-between items-center">
            <div>
              <h3 className="font-bold text-base text-slate-900">Contrats de Maintenance & Échéanciers</h3>
              <p className="text-xs text-slate-500">Suivi des abonnements préventifs, périodicités et instruments rattachés</p>
            </div>
            <button
              onClick={() => setIsContractModalOpen(true)}
              className="flex items-center space-x-1.5 px-3.5 py-2 bg-[#001BB7] text-white rounded-xl text-xs font-bold shadow hover:bg-blue-800 transition"
            >
              <Plus className="w-4 h-4" />
              <span>Nouveau Contrat</span>
            </button>
          </div>

          <DataTable<MaintenanceContract>
            keyExtractor={(c) => c.id}
            data={contracts}
            columns={[
              {
                header: 'N° Contrat',
                accessor: (c) => (
                  <div>
                    <span className="font-mono font-bold text-[#001BB7] text-xs block">{c.contract_number}</span>
                    <span className="text-[11px] text-slate-500">{c.title}</span>
                  </div>
                ),
              },
              {
                header: 'Client',
                accessor: (c) => (
                  <span className="font-bold text-slate-900 text-xs">
                    {c.customer?.legal_name || c.customer?.trade_name || `Client #${c.customer_id}`}
                  </span>
                ),
              },
              {
                header: 'Type de Contrat',
                accessor: (c) => (
                  <span className="text-xs font-semibold text-slate-800">
                    {c.contract_type === ContractType.PREVENTIVE_ONLY
                      ? 'Préventif seul'
                      : c.contract_type === ContractType.PREVENTIVE_AND_CURATIVE
                      ? 'Préventif & Curatif'
                      : 'Full Service Métrologie'}
                  </span>
                ),
              },
              {
                header: 'Période & Échéances',
                accessor: (c) => (
                  <div className="text-xs">
                    <span className="text-slate-700 block">{formatDate(c.start_date)} → {formatDate(c.end_date)}</span>
                    <span className="text-[11px] text-emerald-800 font-semibold block">
                      {c.completed_visits_count} / {c.periodic_visits_per_year} visites réalisées
                    </span>
                  </div>
                ),
              },
              {
                header: 'Montant HT',
                accessor: (c) => (
                  <span className="font-mono font-bold text-slate-900 text-xs">
                    {formatCurrency(c.contract_amount_ht)}
                  </span>
                ),
              },
              {
                header: 'Statut',
                accessor: (c) => (
                  <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                    c.status === ContractStatus.ACTIVE ? 'bg-emerald-100 text-emerald-800' : 'bg-slate-100 text-slate-700'
                  }`}>
                    {c.status}
                  </span>
                ),
              },
            ]}
          />
        </div>
      )}

      {/* ---------------------------------------------------- */}
      {/* MODAL 1: NOUVELLE DEMANDE SAV                        */}
      {/* ---------------------------------------------------- */}
      <Modal
        isOpen={isRequestModalOpen}
        onClose={() => setIsRequestModalOpen(false)}
        title="Créer une Demande d'Intervention SAV"
        maxWidth="2xl"
      >
        <form onSubmit={handleCreateRequest} className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <FormField label="Client *" required>
              <select
                value={requestForm.customer_id || ''}
                onChange={(e) => {
                  const custId = Number(e.target.value);
                  setRequestForm((prev) => ({ ...prev, customer_id: custId, equipment_id: null }));
                }}
                className="w-full px-3 py-2 border rounded-xl text-sm"
                required
              >
                <option value="">Sélectionnez un client...</option>
                {partners.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.legal_name || p.trade_name || `Client #${p.id}`}
                  </option>
                ))}
              </select>
            </FormField>

            <FormField label="Instrument concerné">
              <select
                value={requestForm.equipment_id || ''}
                onChange={(e) => setRequestForm((prev) => ({ ...prev, equipment_id: e.target.value ? Number(e.target.value) : null }))}
                className="w-full px-3 py-2 border rounded-xl text-sm"
              >
                <option value="">Sélectionner un instrument du parc...</option>
                {equipments
                  .filter((eq) => !requestForm.customer_id || eq.customer_id === requestForm.customer_id)
                  .map((eq) => (
                    <option key={eq.id} value={eq.id}>
                      [{eq.instrument_category}] {eq.designation} (SN: {eq.serial_number || '—'})
                    </option>
                  ))}
              </select>
            </FormField>
          </div>

          <div className="grid grid-cols-3 gap-4">
            <FormField label="Type d'intervention">
              <select
                value={requestForm.intervention_type}
                onChange={(e) => setRequestForm((prev) => ({ ...prev, intervention_type: e.target.value as InterventionType }))}
                className="w-full px-3 py-2 border rounded-xl text-sm"
              >
                {Object.entries(INTERVENTION_TYPE_LABELS).map(([k, v]) => (
                  <option key={k} value={k}>{v}</option>
                ))}
              </select>
            </FormField>

            <FormField label="Origine de la demande">
              <select
                value={requestForm.request_origin}
                onChange={(e) => setRequestForm((prev) => ({ ...prev, request_origin: e.target.value as RequestOrigin }))}
                className="w-full px-3 py-2 border rounded-xl text-sm"
              >
                <option value={RequestOrigin.CUSTOMER_CLAIM}>Réclamation client</option>
                <option value={RequestOrigin.CONTRACT_PREVENTIVE}>Échéance contrat préventif</option>
                <option value={RequestOrigin.REGULATORY_DEADLINE}>Échéance vérification réglementaire</option>
                <option value={RequestOrigin.INTERNAL_REQUEST}>Demande interne</option>
                <option value={RequestOrigin.OTHER}>Autre / Installation</option>
              </select>
            </FormField>

            <FormField label="Niveau d'urgence">
              <select
                value={requestForm.urgency_level}
                onChange={(e) => setRequestForm((prev) => ({ ...prev, urgency_level: e.target.value as InterventionPriority }))}
                className="w-full px-3 py-2 border rounded-xl text-sm"
              >
                <option value={InterventionPriority.LOW}>Basse</option>
                <option value={InterventionPriority.NORMAL}>Normale</option>
                <option value={InterventionPriority.HIGH}>Haute</option>
                <option value={InterventionPriority.CRITICAL}>Critique (Arrêt pont-bascule)</option>
              </select>
            </FormField>
          </div>

          <FormField label="Symptôme déclaré par le client *" required>
            <textarea
              rows={2}
              value={requestForm.client_symptom}
              onChange={(e) => setRequestForm((prev) => ({ ...prev, client_symptom: e.target.value }))}
              placeholder="Ex: Poids instable sur la travée 2, dérive de zéro de 80 kg après passage camion..."
              className="w-full px-3 py-2 border rounded-xl text-sm"
              required
            />
          </FormField>

          <div className="grid grid-cols-2 gap-4">
            <FormField label="Couverture commerciale estimée">
              <select
                value={requestForm.commercial_coverage}
                onChange={(e) => setRequestForm((prev) => ({ ...prev, commercial_coverage: e.target.value as CommercialCoverage }))}
                className="w-full px-3 py-2 border rounded-xl text-sm"
              >
                <option value={CommercialCoverage.PENDING_REVIEW}>À qualifier (automatique)</option>
                <option value={CommercialCoverage.UNDER_WARRANTY}>Sous garantie</option>
                <option value={CommercialCoverage.UNDER_CONTRACT}>Sous contrat de maintenance</option>
                <option value={CommercialCoverage.NON_BILLABLE}>Non facturable / Prise en charge</option>
                <option value={CommercialCoverage.BILLABLE}>Prestation facturable</option>
              </select>
            </FormField>

            <FormField label="Réf. Bon de commande client (si facturable)">
              <input
                type="text"
                value={requestForm.customer_po_number || ''}
                onChange={(e) => setRequestForm((prev) => ({ ...prev, customer_po_number: e.target.value }))}
                placeholder="Ex: BC-ATLAS-2026-09"
                className="w-full px-3 py-2 border rounded-xl text-sm"
              />
            </FormField>
          </div>

          <div className="flex justify-end space-x-3 pt-3 border-t">
            <button
              type="button"
              onClick={() => setIsRequestModalOpen(false)}
              className="px-4 py-2 border rounded-xl text-sm hover:bg-slate-50"
            >
              Annuler
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="px-5 py-2 bg-[#001BB7] text-white rounded-xl text-sm font-bold hover:bg-blue-800 disabled:opacity-50"
            >
              {isSubmitting ? 'Enregistrement...' : 'Enregistrer la demande'}
            </button>
          </div>
        </form>
      </Modal>

      {/* ---------------------------------------------------- */}
      {/* MODAL 2: PLANIFICATION & RESSOURCES (TECHNICIEN/VÉHICULE) */}
      {/* ---------------------------------------------------- */}
      <Modal
        isOpen={isPlanModalOpen}
        onClose={() => setIsPlanModalOpen(false)}
        title={`Planifier l'Ordre de Travail ${selectedIntervention?.work_order_code || selectedIntervention?.intervention_code || ''}`}
        maxWidth="lg"
      >
        <form onSubmit={handlePlanSubmit} className="space-y-4">
          <FormField label="Technicien Responsable *" required>
            <select
              value={planForm.assigned_technician_id || ''}
              onChange={(e) => setPlanForm((prev) => ({ ...prev, assigned_technician_id: Number(e.target.value) }))}
              className="w-full px-3 py-2 border rounded-xl text-sm"
              required
            >
              <option value="">Sélectionner un technicien...</option>
              {employees.map((emp) => (
                <option key={emp.id} value={emp.id}>
                  {emp.first_name} {emp.last_name} {emp.job_title ? `(${emp.job_title})` : ''}
                </option>
              ))}
            </select>
          </FormField>

          <FormField label="Véhicule de Flotte Affecté">
            <select
              value={planForm.vehicle_id || ''}
              onChange={(e) => setPlanForm((prev) => ({ ...prev, vehicle_id: e.target.value ? Number(e.target.value) : null }))}
              className="w-full px-3 py-2 border rounded-xl text-sm"
            >
              <option value="">Aucun véhicule ou déplacement tiers...</option>
              {fleetVehicles.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.brand} {v.model} - Immat: {v.registration_number}
                </option>
              ))}
            </select>
          </FormField>

          <div className="grid grid-cols-2 gap-4">
            <FormField label="Début prévu *" required>
              <input
                type="datetime-local"
                value={planForm.scheduled_start}
                onChange={(e) => setPlanForm((prev) => ({ ...prev, scheduled_start: e.target.value }))}
                className="w-full px-3 py-2 border rounded-xl text-sm"
                required
              />
            </FormField>

            <FormField label="Fin prévue">
              <input
                type="datetime-local"
                value={planForm.scheduled_end}
                onChange={(e) => setPlanForm((prev) => ({ ...prev, scheduled_end: e.target.value }))}
                className="w-full px-3 py-2 border rounded-xl text-sm"
              />
            </FormField>
          </div>

          <FormField label="Instructions d'intervention pour le technicien">
            <textarea
              rows={2}
              value={planForm.instructions}
              onChange={(e) => setPlanForm((prev) => ({ ...prev, instructions: e.target.value }))}
              placeholder="Précautions d'accès au site, masses étalons classe M1 requises..."
              className="w-full px-3 py-2 border rounded-xl text-sm"
            />
          </FormField>

          <div className="flex justify-end space-x-3 pt-3 border-t">
            <button
              type="button"
              onClick={() => setIsPlanModalOpen(false)}
              className="px-4 py-2 border rounded-xl text-sm hover:bg-slate-50"
            >
              Annuler
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="px-5 py-2 bg-[#001BB7] text-white rounded-xl text-sm font-bold hover:bg-blue-800 disabled:opacity-50"
            >
              {isSubmitting ? 'Planification...' : 'Confirmer la Planification'}
            </button>
          </div>
        </form>
      </Modal>

      {/* ---------------------------------------------------- */}
      {/* MODAL 3: SAISIE TECHNIQUE COMPLÈTE (PHASES A À E)    */}
      {/* ---------------------------------------------------- */}
      <Modal
        isOpen={isExecutionModalOpen}
        onClose={() => setIsExecutionModalOpen(false)}
        title={`Rapport Technique Métrologique — ${selectedIntervention?.intervention_code || ''}`}
        maxWidth="4xl"
      >
        <form onSubmit={(e) => handleExecutionSubmit(e, false)} className="space-y-5 max-h-[75vh] overflow-y-auto pr-2">
          {/* Statut d'avancement de l'Ordre de Travail */}
          <div className="p-3.5 rounded-xl bg-blue-50/70 border border-blue-200 flex flex-wrap items-center justify-between gap-3">
            <div>
              <span className="text-xs font-bold text-blue-900 block">Statut d'exécution de l'Ordre de Travail :</span>
              <p className="text-[11px] text-blue-700">
                {executionForm.execution_status === ExecutionStatus.COMPLETED
                  ? 'Exécution terminée sur site — Le résultat technique final et la décision de remise en service sont obligatoires.'
                  : 'Intervention en cours ou suspendue — Vous pouvez enregistrer l’avancement sans résultat technique final.'}
              </p>
            </div>
            <div className="flex items-center gap-2">
              <label className="text-xs font-bold text-slate-700 whitespace-nowrap">Statut réel :</label>
              <select
                value={executionForm.execution_status || ExecutionStatus.IN_PROGRESS}
                onChange={(e) => setExecutionForm((prev) => ({ ...prev, execution_status: e.target.value as ExecutionStatus }))}
                className="px-3 py-1.5 border rounded-lg text-xs font-bold bg-white text-slate-800 shadow-sm"
              >
                <option value={ExecutionStatus.IN_PROGRESS}>En cours d'exécution</option>
                <option value={ExecutionStatus.SUSPENDED}>Suspendue (attente pièces / accord)</option>
                <option value={ExecutionStatus.COMPLETED}>Exécution terminée (Rapport final)</option>
              </select>
            </div>
          </div>

          {/* Phase A */}
          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3">
            <h4 className="font-extrabold text-sm text-[#001BB7] uppercase tracking-wider flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-[#001BB7]" />
              <span>Phase A : État Initial & Constatations</span>
            </h4>
            <div className="grid grid-cols-2 gap-4">
              <FormField label="Symptôme constaté sur site">
                <input
                  type="text"
                  value={executionForm.symptom_observed || ''}
                  onChange={(e) => setExecutionForm((prev) => ({ ...prev, symptom_observed: e.target.value }))}
                  placeholder="Ex: Erreur d’excentration supérieure à 2 e"
                  className="w-full px-3 py-1.5 border rounded-lg text-sm"
                />
              </FormField>
              <FormField label="État des scellements & poinçons">
                <input
                  type="text"
                  value={executionForm.seals_condition || ''}
                  onChange={(e) => setExecutionForm((prev) => ({ ...prev, seals_condition: e.target.value }))}
                  placeholder="Ex: Plombs de protection de boîte intacts"
                  className="w-full px-3 py-1.5 border rounded-lg text-sm"
                />
              </FormField>
            </div>
            <FormField label="État apparent de l'équipement & anomalies initiales">
              <textarea
                rows={2}
                value={executionForm.initial_condition || ''}
                onChange={(e) => setExecutionForm((prev) => ({ ...prev, initial_condition: e.target.value }))}
                placeholder="Ex: Présence de boue sous les butées longitudinales, tablier légèrement décalé..."
                className="w-full px-3 py-1.5 border rounded-lg text-sm"
              />
            </FormField>
          </div>

          {/* Phase B */}
          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3">
            <h4 className="font-extrabold text-sm text-[#001BB7] uppercase tracking-wider flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-[#001BB7]" />
              <span>Phase B : Diagnostic & Cause Racine</span>
            </h4>
            <div className="grid grid-cols-2 gap-4">
              <FormField label="Diagnostic technique">
                <input
                  type="text"
                  value={executionForm.diagnosis || ''}
                  onChange={(e) => setExecutionForm((prev) => ({ ...prev, diagnosis: e.target.value }))}
                  placeholder="Ex: Capteur N°3 en court-circuit partiel"
                  className="w-full px-3 py-1.5 border rounded-lg text-sm"
                />
              </FormField>
              <FormField label="Cause identifiée">
                <input
                  type="text"
                  value={executionForm.root_cause || ''}
                  onChange={(e) => setExecutionForm((prev) => ({ ...prev, root_cause: e.target.value }))}
                  placeholder="Ex: Infiltration d’humidité suite orage"
                  className="w-full px-3 py-1.5 border rounded-lg text-sm"
                />
              </FormField>
            </div>
          </div>

          {/* Phase C */}
          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3">
            <h4 className="font-extrabold text-sm text-[#001BB7] uppercase tracking-wider flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-[#001BB7]" />
              <span>Phase C : Opérations Techniques Réalisées *</span>
            </h4>
            <FormField label="Descriptif chronologique des actions effectuées *" required>
              <textarea
                rows={3}
                value={executionForm.work_performed || ''}
                onChange={(e) => setExecutionForm((prev) => ({ ...prev, work_performed: e.target.value }))}
                placeholder="1. Nettoyage de fosse. 2. Remplacement capteur charge 30T. 3. Réglage butées à 2mm. 4. Étalonnage zéro et sensibilité."
                className="w-full px-3 py-2 border rounded-lg text-sm"
                required
              />
            </FormField>
          </div>

          {/* Phase D */}
          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3">
            <h4 className="font-extrabold text-sm text-[#001BB7] uppercase tracking-wider flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="w-2 h-2 rounded-full bg-[#001BB7]" />
                <span>Phase D : Essais Métrologiques (IPFNA / IPFA)</span>
              </div>
              <span className="text-xs font-mono font-normal text-slate-500">Norme NM 15.1.001 / EN 45501</span>
            </h4>
            <div className="grid grid-cols-2 gap-4">
              <FormField label="Masses étalons utilisées">
                <input
                  type="text"
                  value={executionForm.standard_weights_used || ''}
                  onChange={(e) => setExecutionForm((prev) => ({ ...prev, standard_weights_used: e.target.value }))}
                  className="w-full px-3 py-1.5 border rounded-lg text-sm font-mono"
                />
              </FormField>
              <FormField label="Procédure d'essai métrologique">
                <input
                  type="text"
                  value={executionForm.test_procedure || ''}
                  onChange={(e) => setExecutionForm((prev) => ({ ...prev, test_procedure: e.target.value }))}
                  className="w-full px-3 py-1.5 border rounded-lg text-sm"
                />
              </FormField>
            </div>

            {/* Test points table */}
            <div className="pt-2">
              <span className="font-bold text-xs text-slate-700 block mb-1">Points d'essai métrologiques (Charges / Indications / Erreurs) :</span>
              <table className="w-full text-xs border rounded bg-white">
                <thead className="bg-slate-100 text-slate-800 font-bold border-b">
                  <tr>
                    <th className="p-2 text-left">Point d'essai</th>
                    <th className="p-2 text-right">Charge (kg)</th>
                    <th className="p-2 text-right">Indication (kg)</th>
                    <th className="p-2 text-right">Erreur (kg)</th>
                    <th className="p-2 text-right">EMT autorisée (kg)</th>
                    <th className="p-2 text-center">Conformité</th>
                  </tr>
                </thead>
                <tbody className="divide-y font-mono">
                  {(executionForm.metrological_tests_data || []).map((row, idx) => (
                    <tr key={idx}>
                      <td className="p-2 font-sans font-medium">{row.test_point}</td>
                      <td className="p-2 text-right">
                        <input
                          type="number"
                          value={row.charge_kg ?? ''}
                          onChange={(e) => {
                            const val = Number(e.target.value);
                            const updated = [...(executionForm.metrological_tests_data || [])];
                            updated[idx].charge_kg = val;
                            updated[idx].error_kg = (updated[idx].indicated_kg || 0) - val;
                            setExecutionForm((prev) => ({ ...prev, metrological_tests_data: updated }));
                          }}
                          className="w-20 px-1 py-0.5 border rounded text-right text-xs"
                        />
                      </td>
                      <td className="p-2 text-right">
                        <input
                          type="number"
                          value={row.indicated_kg ?? ''}
                          onChange={(e) => {
                            const val = Number(e.target.value);
                            const updated = [...(executionForm.metrological_tests_data || [])];
                            updated[idx].indicated_kg = val;
                            updated[idx].error_kg = val - (updated[idx].charge_kg || 0);
                            setExecutionForm((prev) => ({ ...prev, metrological_tests_data: updated }));
                          }}
                          className="w-20 px-1 py-0.5 border rounded text-right text-xs font-bold"
                        />
                      </td>
                      <td className="p-2 text-right font-bold text-slate-900">
                        {row.error_kg !== undefined ? `${row.error_kg > 0 ? '+' : ''}${row.error_kg}` : '0'}
                      </td>
                      <td className="p-2 text-right text-slate-600">±{row.max_permitted_error_kg || 20}</td>
                      <td className="p-2 text-center font-sans font-bold text-emerald-700">
                        {row.conformity === 'CONFORM' ? '✓ CONFORME' : 'NON CONFORME'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Phase E */}
          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3">
            <div className="flex items-center justify-between">
              <h4 className="font-extrabold text-sm text-[#001BB7] uppercase tracking-wider flex items-center gap-2">
                <span className="w-2 h-2 rounded-full bg-[#001BB7]" />
                <span>Phase E : Conclusion & Remise en Service</span>
              </h4>
              <span className={`text-[11px] font-bold px-2 py-0.5 rounded ${
                executionForm.execution_status === ExecutionStatus.COMPLETED
                  ? 'bg-amber-100 text-amber-900 border border-amber-300'
                  : 'bg-slate-200 text-slate-700'
              }`}>
                {executionForm.execution_status === ExecutionStatus.COMPLETED
                  ? 'Obligatoire pour clôturer / finaliser'
                  : 'Optionnel en cours d’exécution'}
              </span>
            </div>

            <div className="grid grid-cols-3 gap-4">
              <FormField
                label={`Résultat technique final ${executionForm.execution_status === ExecutionStatus.COMPLETED ? '*' : ''}`}
                required={executionForm.execution_status === ExecutionStatus.COMPLETED}
              >
                <select
                  value={executionForm.technical_result || TechnicalResult.PENDING}
                  onChange={(e) => setExecutionForm((prev) => ({ ...prev, technical_result: e.target.value as TechnicalResult }))}
                  className="w-full px-3 py-1.5 border rounded-lg text-sm font-bold bg-white"
                >
                  <option value={TechnicalResult.PENDING}>-- En attente / Non finalisé --</option>
                  <option value={TechnicalResult.REPAIRED_TESTED}>Réparé et testé avec succès</option>
                  <option value={TechnicalResult.MAINTENANCE_DONE}>Maintenance effectuée avec succès</option>
                  <option value={TechnicalResult.PARTIALLY_RESOLVED}>Partiellement résolu</option>
                  <option value={TechnicalResult.WAITING_PARTS}>En attente de pièces de rechange</option>
                  <option value={TechnicalResult.ADDITIONAL_VISIT_REQUIRED}>Visite complémentaire requise</option>
                  <option value={TechnicalResult.UNRESOLVED}>Non résolu</option>
                  <option value={TechnicalResult.ABORTED}>Intervention interrompue / Abandonnée</option>
                </select>
              </FormField>

              <FormField
                label={`Décision de remise en service ${executionForm.execution_status === ExecutionStatus.COMPLETED ? '*' : ''}`}
                required={executionForm.execution_status === ExecutionStatus.COMPLETED}
              >
                <select
                  value={executionForm.commissioning_decision || CommissioningDecision.PENDING}
                  onChange={(e) => setExecutionForm((prev) => ({ ...prev, commissioning_decision: e.target.value as CommissioningDecision }))}
                  className="w-full px-3 py-1.5 border rounded-lg text-sm font-bold bg-white"
                >
                  <option value={CommissioningDecision.PENDING}>-- En attente de décision --</option>
                  <option value={CommissioningDecision.AUTHORIZED}>Remise en service AUTORISÉE</option>
                  <option value={CommissioningDecision.RESTRICTED}>Remise en service SOUS RESTRICTIONS</option>
                  <option value={CommissioningDecision.REFUSED}>Remise en service REFUSÉE (Hors service)</option>
                  <option value={CommissioningDecision.NOT_APPLICABLE}>Non applicable</option>
                </select>
              </FormField>

              <FormField label="Conformité métrologique globale">
                <select
                  value={executionForm.metrological_conformity}
                  onChange={(e) => setExecutionForm((prev) => ({ ...prev, metrological_conformity: e.target.value as MetrologicalConformity }))}
                  className="w-full px-3 py-1.5 border rounded-lg text-sm font-bold bg-white"
                >
                  <option value={MetrologicalConformity.CONFORME}>Conforme</option>
                  <option value={MetrologicalConformity.NON_CONFORME}>Non conforme</option>
                  <option value={MetrologicalConformity.NON_APPLICABLE}>Non applicable</option>
                </select>
              </FormField>
            </div>

            <FormField label="Réserves éventuelles / Restrictions">
              <input
                type="text"
                value={executionForm.reserves_and_restrictions || ''}
                onChange={(e) => setExecutionForm((prev) => ({ ...prev, reserves_and_restrictions: e.target.value }))}
                placeholder="Ex: Vitesse de passage limitée à 5 km/h sur le tablier..."
                className="w-full px-3 py-1.5 border rounded-lg text-sm bg-white"
              />
            </FormField>

            <FormField label="Actions suivantes / Recommandations">
              <input
                type="text"
                value={executionForm.next_actions || ''}
                onChange={(e) => setExecutionForm((prev) => ({ ...prev, next_actions: e.target.value }))}
                placeholder="Ex: Prévoir étalonnage officiel LMDM semestriel..."
                className="w-full px-3 py-1.5 border rounded-lg text-sm bg-white"
              />
            </FormField>
          </div>

          <div className="flex justify-between items-center pt-3 border-t">
            <button
              type="button"
              onClick={() => setIsExecutionModalOpen(false)}
              className="px-4 py-2 border rounded-xl text-sm hover:bg-slate-50 text-slate-700"
            >
              Fermer
            </button>
            <div className="flex items-center space-x-3">
              <button
                type="button"
                disabled={isSubmitting}
                onClick={() => handleExecutionSubmit(undefined, false)}
                className="px-4 py-2 border border-blue-600 text-blue-700 bg-blue-50 rounded-xl text-sm font-semibold hover:bg-blue-100 disabled:opacity-50"
              >
                {isSubmitting ? 'Enregistrement...' : 'Enregistrer l’avancement (En cours)'}
              </button>
              <button
                type="button"
                disabled={isSubmitting}
                onClick={() => handleExecutionSubmit(undefined, true)}
                className="px-5 py-2 bg-emerald-600 text-white rounded-xl text-sm font-bold hover:bg-emerald-700 disabled:opacity-50 shadow-sm"
              >
                {isSubmitting ? 'Finalisation...' : 'Finaliser le Rapport (Terminé)'}
              </button>
            </div>
          </div>
        </form>
      </Modal>

      {/* ---------------------------------------------------- */}
      {/* MODAL 4: VALIDATION TECHNIQUE PAR LE RESPONSABLE SAV */}
      {/* ---------------------------------------------------- */}
      <Modal
        isOpen={isValidateModalOpen}
        onClose={() => setIsValidateModalOpen(false)}
        title={`Validation du Rapport Technique — ${selectedIntervention?.intervention_code || ''}`}
        maxWidth="lg"
      >
        <form onSubmit={handleValidateSubmit} className="space-y-4">
          <p className="text-xs text-slate-600 leading-relaxed">
            En validant ce rapport, vous confirmez que les contrôles, opérations et mesures métrologiques ont été réalisés conformément aux exigences techniques et réglementaires. 
            <strong className="block text-slate-900 mt-1">Le rapport sera verrouillé et ne pourra plus être modifié directement.</strong>
          </p>

          <FormField label="Décision de validation">
            <div className="flex items-center space-x-4 pt-1">
              <label className="flex items-center space-x-2 text-sm font-semibold text-emerald-800">
                <input
                  type="radio"
                  name="val_approve"
                  checked={validationForm.approved === true}
                  onChange={() => setValidationForm((prev) => ({ ...prev, approved: true }))}
                />
                <span>Approuver & Verrouiller le rapport</span>
              </label>
              <label className="flex items-center space-x-2 text-sm font-semibold text-rose-800">
                <input
                  type="radio"
                  name="val_approve"
                  checked={validationForm.approved === false}
                  onChange={() => setValidationForm((prev) => ({ ...prev, approved: false }))}
                />
                <span>Rejeter pour compléments</span>
              </label>
            </div>
          </FormField>

          <FormField label="Commentaires / Visa de validation">
            <textarea
              rows={3}
              value={validationForm.validation_notes}
              onChange={(e) => setValidationForm((prev) => ({ ...prev, validation_notes: e.target.value }))}
              placeholder="Ex: Contrôle des tolérances classe III vérifié avec succès. Données complètes."
              className="w-full px-3 py-2 border rounded-xl text-sm"
            />
          </FormField>

          <div className="flex justify-end space-x-3 pt-3 border-t">
            <button
              type="button"
              onClick={() => setIsValidateModalOpen(false)}
              className="px-4 py-2 border rounded-xl text-sm hover:bg-slate-50"
            >
              Annuler
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="px-5 py-2 bg-[#001BB7] text-white rounded-xl text-sm font-bold hover:bg-blue-800 disabled:opacity-50"
            >
              {isSubmitting ? 'Validation...' : 'Confirmer le Visa'}
            </button>
          </div>
        </form>
      </Modal>

      {/* ---------------------------------------------------- */}
      {/* MODAL 5: CLÔTURE ADMINISTRATIVE & FINANCIÈRE        */}
      {/* ---------------------------------------------------- */}
      <Modal
        isOpen={isCloseModalOpen}
        onClose={() => setIsCloseModalOpen(false)}
        title={`Clôture Définitive du Dossier — ${selectedIntervention?.intervention_code || ''}`}
        maxWidth="lg"
      >
        <form onSubmit={handleCloseSubmit} className="space-y-4">
          <p className="text-xs text-slate-600 leading-relaxed">
            La clôture définitive vérifie la complétude de l’intervention et statut sur le traitement financier (facturation ou rattachement garantie/contrat).
          </p>

          <FormField label="Statut financier à la clôture *" required>
            <select
              value={closureForm.financial_status}
              onChange={(e) => setClosureForm((prev) => ({ ...prev, financial_status: e.target.value as FinancialStatus }))}
              className="w-full px-3 py-2 border rounded-xl text-sm font-semibold"
              required
            >
              <option value={FinancialStatus.TO_INVOICE}>À facturer (Prestation facturable)</option>
              <option value={FinancialStatus.UNDER_CONTRACT}>Couvert par contrat de maintenance</option>
              <option value={FinancialStatus.UNDER_WARRANTY}>Couvert par garantie constructeur</option>
              <option value={FinancialStatus.INVOICED}>Déjà facturé</option>
              <option value={FinancialStatus.NON_BILLABLE}>Non facturable (Geste / Interne)</option>
            </select>
          </FormField>

          <FormField label="Observations de clôture">
            <textarea
              rows={2}
              value={closureForm.closure_notes}
              onChange={(e) => setClosureForm((prev) => ({ ...prev, closure_notes: e.target.value }))}
              placeholder="Ex: Dossier technique complet. Transmis à la facturation client."
              className="w-full px-3 py-2 border rounded-xl text-sm"
            />
          </FormField>

          <div className="flex justify-end space-x-3 pt-3 border-t">
            <button
              type="button"
              onClick={() => setIsCloseModalOpen(false)}
              className="px-4 py-2 border rounded-xl text-sm hover:bg-slate-50"
            >
              Annuler
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="px-5 py-2 bg-purple-700 text-white rounded-xl text-sm font-bold hover:bg-purple-800 disabled:opacity-50"
            >
              {isSubmitting ? 'Clôture...' : 'Confirmer la Clôture Définitive'}
            </button>
          </div>
        </form>
      </Modal>

      {/* ---------------------------------------------------- */}
      {/* MODAL 6: HISTORIQUE CHRONOLOGIQUE D'UN INSTRUMENT   */}
      {/* ---------------------------------------------------- */}
      <Modal
        isOpen={isHistoryModalOpen}
        onClose={() => setIsHistoryModalOpen(false)}
        title={`Historique Métrologique — ${selectedEquipment?.designation || ''} (SN: ${selectedEquipment?.serial_number || '—'})`}
        maxWidth="2xl"
      >
        <div className="space-y-4 max-h-[70vh] overflow-y-auto pr-1">
          {equipmentHistory.length === 0 ? (
            <p className="text-sm text-slate-500 italic p-4 text-center">
              Aucune intervention enregistrée pour cet instrument.
            </p>
          ) : (
            equipmentHistory.map((item) => (
              <div key={item.id} className="p-3.5 rounded-xl border border-slate-200 bg-slate-50 space-y-2 text-xs">
                <div className="flex justify-between items-center">
                  <span className="font-mono font-bold text-[#001BB7] text-sm">
                    {item.work_order_code || item.intervention_code}
                  </span>
                  <span className="font-bold text-slate-600">{formatDate(item.date_start)}</span>
                </div>
                <div className="flex flex-wrap gap-2 text-[11px]">
                  <span className="px-2 py-0.5 rounded bg-blue-100 text-blue-900 font-bold">
                    {INTERVENTION_TYPE_LABELS[item.intervention_type] || item.intervention_type}
                  </span>
                  <span className="px-2 py-0.5 rounded bg-emerald-100 text-emerald-900 font-bold">
                    {TECHNICAL_RESULT_LABELS[item.technical_result] || item.technical_result}
                  </span>
                  <span className="px-2 py-0.5 rounded bg-purple-100 text-purple-900 font-bold">
                    {item.commissioning_decision}
                  </span>
                </div>
                {item.work_performed && (
                  <p className="text-slate-700 bg-white p-2 rounded border border-slate-200">
                    <strong className="text-slate-900">Travaux réalisés :</strong> {item.work_performed}
                  </p>
                )}
                {item.parts && item.parts.length > 0 && (
                  <div className="pt-1">
                    <span className="font-bold text-slate-800">Pièces remplacées :</span>{' '}
                    {item.parts.map((p) => `${p.designation} (x${p.quantity})`).join(', ')}
                  </div>
                )}
              </div>
            ))
          )}
        </div>
      </Modal>

      {/* ---------------------------------------------------- */}
      {/* MODAL 7: FICHE NOUVEL INSTRUMENT CLIENT (IPFNA/IPFA) */}
      {/* ---------------------------------------------------- */}
      <Modal
        isOpen={isEquipmentModalOpen}
        onClose={() => setIsEquipmentModalOpen(false)}
        title="Ajouter un Instrument au Parc Client"
        maxWidth="2xl"
      >
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            if (!equipmentForm.customer_id) {
              showError('Veuillez sélectionner un client.');
              return;
            }
            if (!equipmentForm.designation?.trim()) {
              showError('Veuillez renseigner la désignation de l’instrument.');
              return;
            }
            setIsSubmitting(true);
            try {
              await maintenanceService.createEquipment(equipmentForm as EquipmentCreate);
              showSuccess('Instrument de pesage enregistré avec succès dans le parc client.');
              setIsEquipmentModalOpen(false);
              fetchData();
            } catch (err) {
              showError(getApiErrorMessage(err, 'Erreur lors de l’enregistrement de l’équipement'));
            } finally {
              setIsSubmitting(false);
            }
          }}
          className="space-y-4 max-h-[75vh] overflow-y-auto pr-1"
        >
          <div className="grid grid-cols-2 gap-4">
            <FormField label="Client propriétaire *" required>
              <select
                value={equipmentForm.customer_id || ''}
                onChange={(e) => setEquipmentForm((prev) => ({ ...prev, customer_id: Number(e.target.value) }))}
                className="w-full px-3 py-2 border rounded-xl text-sm"
                required
              >
                <option value="">Sélectionnez un client...</option>
                {partners.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.legal_name || p.trade_name || `Client #${p.id}`}
                  </option>
                ))}
              </select>
            </FormField>

            <FormField label="Catégorie d'instrument *" required>
              <select
                value={equipmentForm.instrument_category}
                onChange={(e) => setEquipmentForm((prev) => ({ ...prev, instrument_category: e.target.value as InstrumentCategory }))}
                className="w-full px-3 py-2 border rounded-xl text-sm font-bold text-[#001BB7]"
                required
              >
                <option value={InstrumentCategory.IPFNA}>IPFNA (Non Automatique - Ponts, Balances)</option>
                <option value={InstrumentCategory.IPFA}>IPFA (Automatique - Trieuses, Ensacheuses)</option>
              </select>
            </FormField>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <FormField label="Désignation *" required>
              <input
                type="text"
                value={equipmentForm.designation || ''}
                onChange={(e) => setEquipmentForm((prev) => ({ ...prev, designation: e.target.value }))}
                placeholder="Ex: Pont-bascule métallique 60T (Fosse)"
                className="w-full px-3 py-2 border rounded-xl text-sm"
                required
              />
            </FormField>

            <FormField label="Type d'instrument">
              <select
                value={equipmentForm.equipment_type}
                onChange={(e) => setEquipmentForm((prev) => ({ ...prev, equipment_type: e.target.value as EquipmentType }))}
                className="w-full px-3 py-2 border rounded-xl text-sm"
              >
                {Object.entries(EQUIPMENT_TYPE_LABELS).map(([k, v]) => (
                  <option key={k} value={k}>{v}</option>
                ))}
              </select>
            </FormField>
          </div>

          <div className="grid grid-cols-3 gap-3">
            <FormField label="Marque">
              <input
                type="text"
                value={equipmentForm.brand || ''}
                onChange={(e) => setEquipmentForm((prev) => ({ ...prev, brand: e.target.value }))}
                placeholder="Ex: Pesage 2000 Pro"
                className="w-full px-3 py-1.5 border rounded-lg text-sm"
              />
            </FormField>
            <FormField label="Modèle">
              <input
                type="text"
                value={equipmentForm.model || ''}
                onChange={(e) => setEquipmentForm((prev) => ({ ...prev, model: e.target.value }))}
                placeholder="Ex: PB-60T-18M"
                className="w-full px-3 py-1.5 border rounded-lg text-sm"
              />
            </FormField>
            <FormField label="N° de Série">
              <input
                type="text"
                value={equipmentForm.serial_number || ''}
                onChange={(e) => setEquipmentForm((prev) => ({ ...prev, serial_number: e.target.value }))}
                placeholder="Ex: SN-2026-PB-088"
                className="w-full px-3 py-1.5 border rounded-lg text-sm font-mono"
              />
            </FormField>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <FormField label="N° de Parc Client (si applicable)">
              <input
                type="text"
                value={equipmentForm.client_asset_number || ''}
                onChange={(e) => setEquipmentForm((prev) => ({ ...prev, client_asset_number: e.target.value }))}
                placeholder="Ex: PARC-PB-01"
                className="w-full px-3 py-1.5 border rounded-lg text-sm font-mono"
              />
            </FormField>
            <FormField label="N° Approbation de Modèle (LMDM / CE)">
              <input
                type="text"
                value={equipmentForm.model_approval_number || ''}
                onChange={(e) => setEquipmentForm((prev) => ({ ...prev, model_approval_number: e.target.value }))}
                placeholder="Ex: LMDM/2024/APP-88"
                className="w-full px-3 py-1.5 border rounded-lg text-sm font-mono"
              />
            </FormField>
          </div>

          {/* Metrological Specs */}
          <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
            <span className="font-bold text-xs text-slate-800 uppercase block">Caractéristiques Métrologiques</span>
            <div className="grid grid-cols-4 gap-3 text-xs">
              <FormField label="Portée Max (kg)">
                <input
                  type="number"
                  value={equipmentForm.capacity_max || ''}
                  onChange={(e) => setEquipmentForm((prev) => ({ ...prev, capacity_max: Number(e.target.value) }))}
                  className="w-full px-2 py-1 border rounded text-right font-mono"
                />
              </FormField>
              <FormField label="Portée Min (kg)">
                <input
                  type="number"
                  value={equipmentForm.capacity_min || ''}
                  onChange={(e) => setEquipmentForm((prev) => ({ ...prev, capacity_min: Number(e.target.value) }))}
                  className="w-full px-2 py-1 border rounded text-right font-mono"
                />
              </FormField>
              <FormField label="Échelon e (kg)">
                <input
                  type="number"
                  value={equipmentForm.scale_interval_e || ''}
                  onChange={(e) => setEquipmentForm((prev) => ({ ...prev, scale_interval_e: Number(e.target.value) }))}
                  className="w-full px-2 py-1 border rounded text-right font-mono"
                />
              </FormField>
              <FormField label="Classe">
                <select
                  value={equipmentForm.accuracy_class || ''}
                  onChange={(e) => setEquipmentForm((prev) => ({ ...prev, accuracy_class: e.target.value as AccuracyClass }))}
                  className="w-full px-2 py-1 border rounded"
                >
                  <option value={AccuracyClass.CLASSE_III}>Classe III (Moyenne)</option>
                  <option value={AccuracyClass.CLASSE_II}>Classe II (Fine)</option>
                  <option value={AccuracyClass.CLASSE_I}>Classe I (Spéciale)</option>
                  <option value={AccuracyClass.CLASSE_IIII}>Classe IIII (Ordinaire)</option>
                  <option value={AccuracyClass.CLASSE_X}>Classe X (IPFA)</option>
                  <option value={AccuracyClass.CLASSE_Y}>Classe Y (IPFA)</option>
                </select>
              </FormField>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <FormField label="Site d'installation">
              <input
                type="text"
                value={equipmentForm.site_name || ''}
                onChange={(e) => setEquipmentForm((prev) => ({ ...prev, site_name: e.target.value }))}
                placeholder="Ex: Usine Aïn Sebaâ"
                className="w-full px-3 py-1.5 border rounded-lg text-sm"
              />
            </FormField>
            <FormField label="Ville">
              <input
                type="text"
                value={equipmentForm.city || ''}
                onChange={(e) => setEquipmentForm((prev) => ({ ...prev, city: e.target.value }))}
                placeholder="Ex: Casablanca"
                className="w-full px-3 py-1.5 border rounded-lg text-sm"
              />
            </FormField>
          </div>

          <div className="flex justify-end space-x-3 pt-3 border-t">
            <button
              type="button"
              onClick={() => setIsEquipmentModalOpen(false)}
              className="px-4 py-2 border rounded-xl text-sm hover:bg-slate-50"
            >
              Annuler
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="px-5 py-2 bg-[#001BB7] text-white rounded-xl text-sm font-bold hover:bg-blue-800 disabled:opacity-50"
            >
              {isSubmitting ? 'Enregistrement...' : 'Enregistrer l’instrument'}
            </button>
          </div>
        </form>
      </Modal>

      {/* ---------------------------------------------------- */}
      {/* MODAL 8: NOUVEAU CONTRAT DE MAINTENANCE             */}
      {/* ---------------------------------------------------- */}
      <Modal
        isOpen={isContractModalOpen}
        onClose={() => setIsContractModalOpen(false)}
        title="Créer un Contrat de Maintenance SAV"
        maxWidth="lg"
      >
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            if (!contractForm.customer_id) {
              showError('Veuillez sélectionner un client.');
              return;
            }
            if (!contractForm.title?.trim()) {
              showError('Veuillez renseigner le titre du contrat.');
              return;
            }
            setIsSubmitting(true);
            try {
              const payload: MaintenanceContractCreate = {
                customer_id: Number(contractForm.customer_id),
                title: contractForm.title || '',
                contract_type: contractForm.contract_type || ContractType.PREVENTIVE_ONLY,
                status: contractForm.status || ContractStatus.ACTIVE,
                start_date: contractForm.start_date || new Date().toISOString().slice(0, 10),
                end_date: contractForm.end_date || new Date(Date.now() + 365 * 24 * 3600 * 1000).toISOString().slice(0, 10),
                amount_ht: Number(contractForm.contract_amount_ht) || 0,
                contract_amount_ht: Number(contractForm.contract_amount_ht) || 0,
                included_visits: Number(contractForm.periodic_visits_per_year) || 2,
                periodic_visits_per_year: Number(contractForm.periodic_visits_per_year) || 2,
                notes: contractForm.notes,
                equipment_ids: contractForm.equipment_ids || [],
              };
              await maintenanceService.createContract(payload);
              showSuccess('Contrat de maintenance créé avec succès.');
              setIsContractModalOpen(false);
              fetchData();
            } catch (err) {
              showError(getApiErrorMessage(err, 'Erreur lors de la création du contrat'));
            } finally {
              setIsSubmitting(false);
            }
          }}
          className="space-y-4"
        >
          <FormField label="Client *" required>
            <select
              value={contractForm.customer_id || ''}
              onChange={(e) => setContractForm((prev) => ({ ...prev, customer_id: Number(e.target.value) }))}
              className="w-full px-3 py-2 border rounded-xl text-sm"
              required
            >
              <option value="">Sélectionnez un client...</option>
              {partners.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.legal_name || p.trade_name || `Client #${p.id}`}
                </option>
              ))}
            </select>
          </FormField>

          <FormField label="Titre du contrat *" required>
            <input
              type="text"
              value={contractForm.title || ''}
              onChange={(e) => setContractForm((prev) => ({ ...prev, title: e.target.value }))}
              placeholder="Ex: Contrat Entretien Préventif Semestriel Pont-Bascule"
              className="w-full px-3 py-2 border rounded-xl text-sm"
              required
            />
          </FormField>

          <div className="grid grid-cols-2 gap-4">
            <FormField label="Type de contrat">
              <select
                value={contractForm.contract_type}
                onChange={(e) => setContractForm((prev) => ({ ...prev, contract_type: e.target.value as ContractType }))}
                className="w-full px-3 py-2 border rounded-xl text-sm"
              >
                <option value={ContractType.PREVENTIVE_ONLY}>Préventif seul</option>
                <option value={ContractType.PREVENTIVE_CORRECTIVE}>Préventif & Curatif (dépannages inclus)</option>
                <option value={ContractType.LEGAL_METROLOGY}>Métrologie légale (suivi poinçon)</option>
                <option value={ContractType.FULL_SERVICE}>Full Service</option>
              </select>
            </FormField>

            <FormField label="Visites annuelles prévues">
              <input
                type="number"
                value={contractForm.periodic_visits_per_year || 2}
                onChange={(e) => setContractForm((prev) => ({ ...prev, periodic_visits_per_year: Number(e.target.value) }))}
                className="w-full px-3 py-2 border rounded-xl text-sm"
              />
            </FormField>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <FormField label="Date de début *" required>
              <input
                type="date"
                value={contractForm.start_date}
                onChange={(e) => setContractForm((prev) => ({ ...prev, start_date: e.target.value }))}
                className="w-full px-3 py-2 border rounded-xl text-sm"
                required
              />
            </FormField>

            <FormField label="Date de fin *" required>
              <input
                type="date"
                value={contractForm.end_date}
                onChange={(e) => setContractForm((prev) => ({ ...prev, end_date: e.target.value }))}
                className="w-full px-3 py-2 border rounded-xl text-sm"
                required
              />
            </FormField>
          </div>

          <FormField label="Montant Annuel HT (MAD)">
            <input
              type="number"
              value={contractForm.contract_amount_ht || 0}
              onChange={(e) => setContractForm((prev) => ({ ...prev, contract_amount_ht: Number(e.target.value) }))}
              className="w-full px-3 py-2 border rounded-xl text-sm font-mono"
            />
          </FormField>

          <div className="flex justify-end space-x-3 pt-3 border-t">
            <button
              type="button"
              onClick={() => setIsContractModalOpen(false)}
              className="px-4 py-2 border rounded-xl text-sm hover:bg-slate-50"
            >
              Annuler
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="px-5 py-2 bg-[#001BB7] text-white rounded-xl text-sm font-bold hover:bg-blue-800 disabled:opacity-50"
            >
              {isSubmitting ? 'Création...' : 'Créer le contrat'}
            </button>
          </div>
        </form>
      </Modal>

      {/* ---------------------------------------------------- */}
      {/* MODAL 10: CONVERTIR DEMANDE EN ORDRE DE TRAVAIL      */}
      {/* ---------------------------------------------------- */}
      {selectedRequestForWO && (
        <Modal
          isOpen={isConvertToWorkOrderModalOpen}
          onClose={() => setIsConvertToWorkOrderModalOpen(false)}
          title={`Génération de l'Ordre de Travail (OT) - ${selectedRequestForWO.request_number}`}
          maxWidth="2xl"
        >
          <form onSubmit={handleConfirmConvertToWorkOrder} className="space-y-4">
            {/* Context Summary Card */}
            <div className="bg-slate-50 border border-slate-200 rounded-xl p-3.5 space-y-2">
              <div className="flex justify-between items-start">
                <div>
                  <span className="text-[11px] font-bold text-slate-500 uppercase tracking-wider block">Demande & Client</span>
                  <span className="font-bold text-slate-900 text-sm">
                    {selectedRequestForWO.customer?.legal_name || selectedRequestForWO.customer?.trade_name || `Client #${selectedRequestForWO.customer_id}`}
                  </span>
                  <span className="text-xs text-slate-500 block">
                    Demande n° {selectedRequestForWO.request_number} du {formatDate(selectedRequestForWO.request_date)}
                  </span>
                </div>
                <div className="text-right">
                  <span className="text-[11px] font-bold text-slate-500 uppercase tracking-wider block">Instrument</span>
                  <span className="font-semibold text-slate-800 text-xs block">
                    {selectedRequestForWO.equipment ? selectedRequestForWO.equipment.designation : 'Non rattaché'}
                  </span>
                  {selectedRequestForWO.equipment && (
                    <span className="text-[10px] text-slate-500 font-mono">
                      {selectedRequestForWO.equipment.instrument_category} • SN: {selectedRequestForWO.equipment.serial_number || '—'}
                    </span>
                  )}
                </div>
              </div>

              <div className="pt-2 border-t border-slate-200/80">
                <span className="text-[11px] font-bold text-slate-500 block">Symptôme constaté :</span>
                <p className="text-xs text-slate-700 italic">« {selectedRequestForWO.client_symptom} »</p>
              </div>
            </div>

            {/* Commercial Coverage Qualification */}
            <div className="space-y-2">
              <FormField label="Régime de Prise en Charge Commerciale *" required>
                <select
                  value={convertForm.commercial_coverage}
                  onChange={(e) => setConvertForm((prev) => ({ ...prev, commercial_coverage: e.target.value }))}
                  className="w-full px-3 py-2 border rounded-xl text-sm font-medium bg-white focus:ring-2 focus:ring-[#001BB7]"
                >
                  <option value={CommercialCoverage.BILLABLE}>Prestation Facturable (Devis ou BC client requis)</option>
                  <option value={CommercialCoverage.UNDER_WARRANTY}>Sous Garantie (Prise en charge constructeur/SAV)</option>
                  <option value={CommercialCoverage.UNDER_CONTRACT}>Sous Contrat de Maintenance (Inclus dans l'abonnement)</option>
                  <option value={CommercialCoverage.NON_BILLABLE}>Non Facturable / Prise en charge commerciale gratuite</option>
                </select>
              </FormField>
            </div>

            {/* If Non-Billable / Warranty / Contract */}
            {(convertForm.commercial_coverage === CommercialCoverage.UNDER_WARRANTY ||
              convertForm.commercial_coverage === CommercialCoverage.UNDER_CONTRACT ||
              convertForm.commercial_coverage === CommercialCoverage.NON_BILLABLE) && (
              <div className="p-3.5 bg-emerald-50 border border-emerald-200 rounded-xl space-y-2">
                <div className="flex items-start space-x-2.5">
                  <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0 mt-0.5" />
                  <div>
                    <h4 className="text-xs font-bold text-emerald-900">Prise en charge autorisée sans facturation client</h4>
                    <p className="text-xs text-emerald-700 mt-0.5">
                      Cette intervention est qualifiée sous régime non facturable (garantie, contrat ou geste commercial). Aucun devis préalable ni bon de commande client n'est exigé pour générer l'Ordre de Travail.
                    </p>
                  </div>
                </div>

                <FormField label="Référence d'accord interne / N° Garantie / N° Contrat (optionnel)">
                  <input
                    type="text"
                    value={convertForm.authorization_reference}
                    onChange={(e) => setConvertForm((prev) => ({ ...prev, authorization_reference: e.target.value }))}
                    placeholder="Ex: ACCORD-DIR-SAV-01 ou N° Contrat CTR-2026-004"
                    className="w-full px-3 py-1.5 border border-emerald-300 rounded-lg text-xs bg-white"
                  />
                </FormField>
              </div>
            )}

            {/* If Billable */}
            {convertForm.commercial_coverage === CommercialCoverage.BILLABLE && (
              <div className="space-y-3.5 p-3.5 bg-amber-50/60 border border-amber-200 rounded-xl">
                <div className="flex items-start space-x-2">
                  <AlertCircle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                  <div className="text-xs text-amber-800">
                    <span className="font-bold">Autorisation commerciale obligatoire :</span> Pour une prestation facturable, vous devez obligatoirement associer soit un <strong>Devis client accepté</strong>, soit renseigner un <strong>Bon de Commande client (BC)</strong>.
                  </div>
                </div>

                {/* Auth Method Selector */}
                <div className="flex space-x-2 bg-slate-100 p-1 rounded-xl text-xs font-bold">
                  <button
                    type="button"
                    onClick={() => setConvertForm((prev) => ({ ...prev, auth_method: 'quote' }))}
                    className={`flex-1 py-1.5 px-3 rounded-lg transition ${
                      convertForm.auth_method === 'quote' ? 'bg-white shadow text-[#001BB7]' : 'text-slate-600 hover:text-slate-900'
                    }`}
                  >
                    1. Devis Client (Validé / Accepté)
                  </button>
                  <button
                    type="button"
                    onClick={() => setConvertForm((prev) => ({ ...prev, auth_method: 'po' }))}
                    className={`flex-1 py-1.5 px-3 rounded-lg transition ${
                      convertForm.auth_method === 'po' ? 'bg-white shadow text-[#001BB7]' : 'text-slate-600 hover:text-slate-900'
                    }`}
                  >
                    2. Bon de Commande Client (BC)
                  </button>
                </div>

                {/* Method 1: Quote */}
                {convertForm.auth_method === 'quote' && (
                  <div className="space-y-3 bg-white p-3 rounded-xl border border-slate-200">
                    <div className="flex justify-between items-center">
                      <label className="text-xs font-bold text-slate-800">Sélectionner un Devis Client :</label>
                      <button
                        type="button"
                        onClick={() => navigate('/quotes')}
                        className="text-[11px] font-bold text-[#001BB7] hover:underline flex items-center space-x-1"
                      >
                        <span>Créer un nouveau devis</span>
                        <ExternalLink className="w-3 h-3" />
                      </button>
                    </div>

                    {isLoadingQuotes ? (
                      <p className="text-xs text-slate-500 italic py-2">Recherche des devis du client...</p>
                    ) : customerQuotes.length === 0 ? (
                      <div className="p-3 bg-slate-50 border border-slate-200 rounded-lg text-xs text-slate-600 space-y-2">
                        <p>Aucun devis existant pour ce client.</p>
                        <p className="text-[11px] text-slate-500">
                          Vous pouvez soit créer un devis dans le module Devis, soit renseigner un Bon de commande client dans l'onglet ci-dessus.
                        </p>
                      </div>
                    ) : (
                      <div className="space-y-2">
                        <select
                          value={convertForm.quote_id || ''}
                          onChange={(e) => setConvertForm((prev) => ({ ...prev, quote_id: e.target.value ? Number(e.target.value) : null }))}
                          className="w-full px-3 py-2 border rounded-xl text-xs font-mono"
                        >
                          <option value="">-- Sélectionner un devis --</option>
                          {customerQuotes.map((q) => (
                            <option key={q.id} value={q.id}>
                              {q.reference} — {formatCurrency(q.total_ttc)} ({q.status}) — du {formatDate(q.quote_date)}
                            </option>
                          ))}
                        </select>

                        {/* Selected Quote Status & Actions */}
                        {(() => {
                          const selectedQuote = customerQuotes.find((q) => q.id === Number(convertForm.quote_id));
                          if (!selectedQuote) return null;

                          if (selectedQuote.status === 'ACCEPTED') {
                            return (
                              <div className="p-2.5 bg-emerald-50 border border-emerald-200 rounded-lg flex items-center space-x-2 text-xs text-emerald-800">
                                <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                                <div>
                                  <span className="font-bold">Devis accepté ({selectedQuote.reference}) : </span>
                                  <span>Montant {formatCurrency(selectedQuote.total_ttc)}. Prise en charge validée.</span>
                                </div>
                              </div>
                            );
                          }

                          return (
                            <div className="p-2.5 bg-amber-50 border border-amber-200 rounded-lg space-y-2 text-xs text-amber-900">
                              <div className="flex items-center space-x-1.5">
                                <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0" />
                                <span>
                                  Ce devis est au statut <strong>{selectedQuote.status}</strong>. Pour lancer l'OT, le devis doit être validé/accepté.
                                </span>
                              </div>
                              <div className="flex items-center space-x-2 pt-1">
                                <button
                                  type="button"
                                  disabled={isAcceptingQuote}
                                  onClick={() => handleAcceptQuoteFromModal(selectedQuote.id)}
                                  className="px-3 py-1.5 bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg text-xs font-bold shadow-sm transition flex items-center space-x-1 disabled:opacity-50"
                                >
                                  <Check className="w-3.5 h-3.5" />
                                  <span>{isAcceptingQuote ? 'Validation...' : 'Valider et Accepter ce Devis'}</span>
                                </button>
                                <button
                                  type="button"
                                  onClick={() => navigate('/quotes')}
                                  className="px-2.5 py-1.5 border border-amber-300 rounded-lg text-xs font-semibold text-amber-800 hover:bg-amber-100"
                                >
                                  Consulter dans Devis
                                </button>
                              </div>
                            </div>
                          );
                        })()}
                      </div>
                    )}
                  </div>
                )}

                {/* Method 2: Purchase Order */}
                {convertForm.auth_method === 'po' && (
                  <div className="space-y-3 bg-white p-3 rounded-xl border border-slate-200">
                    <FormField label="Numéro de Bon de Commande Client (BC) *" required>
                      <input
                        type="text"
                        value={convertForm.customer_po_number}
                        onChange={(e) => setConvertForm((prev) => ({ ...prev, customer_po_number: e.target.value }))}
                        placeholder="Ex: BC-CLIENT-2026-987"
                        className="w-full px-3 py-2 border rounded-xl text-xs font-mono"
                        required
                      />
                    </FormField>

                    {customerSales.length > 0 && (
                      <div className="text-[11px] text-slate-500">
                        <span className="font-semibold block mb-1">Ou associer à une commande client enregistrée :</span>
                        <select
                          onChange={(e) => {
                            if (e.target.value) {
                              setConvertForm((prev) => ({ ...prev, customer_po_number: e.target.value }));
                            }
                          }}
                          className="w-full px-2.5 py-1.5 border rounded-lg text-xs font-mono bg-slate-50"
                        >
                          <option value="">-- Choisir parmi les commandes du client --</option>
                          {customerSales.map((s) => (
                            <option key={s.id} value={s.reference}>
                              {s.reference} — {formatCurrency(s.total_ttc)} ({s.status}) — du {formatDate(s.order_date)}
                            </option>
                          ))}
                        </select>
                      </div>
                    )}

                    <FormField label="Réf. Autorisation / Contact signataire (optionnel)">
                      <input
                        type="text"
                        value={convertForm.authorization_reference}
                        onChange={(e) => setConvertForm((prev) => ({ ...prev, authorization_reference: e.target.value }))}
                        placeholder="Ex: Validé par M. Alami (Directeur d'Usine)"
                        className="w-full px-3 py-1.5 border rounded-lg text-xs"
                      />
                    </FormField>
                  </div>
                )}
              </div>
            )}

            {/* Validation Feedback & Footer */}
            {(() => {
              const isNonBillable =
                convertForm.commercial_coverage === CommercialCoverage.UNDER_WARRANTY ||
                convertForm.commercial_coverage === CommercialCoverage.UNDER_CONTRACT ||
                convertForm.commercial_coverage === CommercialCoverage.NON_BILLABLE;
              const selectedQuote = customerQuotes.find((q) => q.id === Number(convertForm.quote_id));
              const isQuoteOk = Boolean(selectedQuote && selectedQuote.status === 'ACCEPTED');
              const isPoOk = Boolean(convertForm.customer_po_number && convertForm.customer_po_number.trim().length > 0);
              const canSubmit = isNonBillable || isQuoteOk || isPoOk;

              return (
                <div className="pt-3 border-t flex items-center justify-between">
                  <div className="text-xs">
                    {!canSubmit && (
                      <span className="text-rose-600 font-semibold flex items-center space-x-1">
                        <AlertTriangle className="w-3.5 h-3.5" />
                        <span>Sélectionnez un devis accepté ou renseignez un bon de commande.</span>
                      </span>
                    )}
                    {canSubmit && (
                      <span className="text-emerald-700 font-semibold flex items-center space-x-1">
                        <CheckCircle2 className="w-3.5 h-3.5" />
                        <span>Conditions commerciales remplies. Prêt pour génération OT.</span>
                      </span>
                    )}
                  </div>

                  <div className="flex space-x-3">
                    <button
                      type="button"
                      onClick={() => setIsConvertToWorkOrderModalOpen(false)}
                      className="px-4 py-2 border rounded-xl text-sm hover:bg-slate-50 font-medium"
                    >
                      Annuler
                    </button>
                    <button
                      type="submit"
                      disabled={!canSubmit || isSubmitting}
                      className="px-5 py-2 bg-emerald-600 text-white rounded-xl text-sm font-bold hover:bg-emerald-700 disabled:opacity-50 transition flex items-center space-x-1.5 shadow"
                    >
                      <ArrowRight className="w-4 h-4" />
                      <span>{isSubmitting ? 'Génération en cours...' : 'Générer l\'Ordre de Travail'}</span>
                    </button>
                  </div>
                </div>
              );
            })()}
          </form>
        </Modal>
      )}

      {/* ---------------------------------------------------- */}
      {/* MODAL 9: IMPRESSION A4 DU RAPPORT TECHNIQUE          */}
      {/* ---------------------------------------------------- */}
      {selectedIntervention && (
        <DocumentPreviewModal
          isOpen={isReportModalOpen}
          onClose={() => setIsReportModalOpen(false)}
          title={`Rapport Technique SAV - ${selectedIntervention.work_order_code || selectedIntervention.intervention_code}`}
        >
          <InterventionReportDocument intervention={selectedIntervention} />
        </DocumentPreviewModal>
      )}
    </div>
  );
};
export default MaintenancePage;
