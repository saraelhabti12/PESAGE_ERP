import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { api, API_BASE_URL, getApiErrorMessage, getAuthenticatedMediaUrl } from '@/lib/api';
import {
  Vehicle,
  VehicleMedia,
  VehicleCreate,
  VehicleStatus,
  FuelType,
  OperationStatus,
  MaintenanceAlertStatus,
  OdometerSource,
  OdometerReading,
  OdometerReadingCreate,
  MaintenanceCatalogEntry,
  MaintenancePlan,
  MaintenancePlanCreate,
  MaintenanceOperation,
  MaintenanceOperationCreate,
  MaintenancePartCreate,
  FuelLog,
  FuelLogCreate,
  FleetDashboardStats,
  VehicleStatistics,
  UpcomingMaintenanceItem,
  VEHICLE_STATUS_LABELS,
  FUEL_TYPE_LABELS,
  OPERATION_STATUS_LABELS,
  ALERT_STATUS_LABELS,
} from '@/types/vehicles';
import { Employee } from '@/types/employees';
import { Product } from '@/types/catalog';
import { PageHeader } from '@/components/ui/PageHeader';
import { SearchBar } from '@/components/ui/SearchBar';
import { DataTable, Column } from '@/components/ui/DataTable';
import { Modal } from '@/components/ui/Modal';
import { FormField } from '@/components/ui/FormField';
import { useNotification } from '@/context/NotificationContext';
import { formatCurrency, formatDate } from '@/lib/formatters';
import { AttachmentsSection } from '@/components/common/AttachmentsSection';
import { VehicleMediaSection } from '@/components/vehicles/VehicleMediaSection';
import { VehicleFormMediaManager, FormStagedMedia } from '@/components/vehicles/VehicleFormMediaManager';

import {
  Truck,
  Car,
  Wrench,
  Plus,
  Edit2,
  Eye,
  Gauge,
  Fuel,
  AlertTriangle,
  CheckCircle2,
  Clock,
  Calendar,
  DollarSign,
  Download,
  UserCheck,
  FileText,
  ArrowLeft,
  Shield,
  FileCheck,
  Activity,
  Layers,
  AlertCircle,
  X,
  Trash2,
  RefreshCw,
  Camera,
} from 'lucide-react';

// Helpers
const normalizeMatricule = (val: string): string => {
  return (val || '').replace(/[\s\-_/.]/g, '').toUpperCase();
};

const roundDecimal = (val: number): number => {
  return Math.round((val + Number.EPSILON) * 100) / 100;
};

export const VehiclesPage: React.FC = () => {
  const { showSuccess, showError } = useNotification();

  // Top level views: 'fleet' (all vehicles) or 'dossier' (specific vehicle detail)
  const [selectedVehicle, setSelectedVehicle] = useState<Vehicle | null>(null);
  const [fleetTab, setFleetTab] = useState<'vehicles' | 'operations' | 'fuel' | 'catalog'>('vehicles');
  const [dossierTab, setDossierTab] = useState<
    'overview' | 'media' | 'technical' | 'odometer' | 'history' | 'upcoming' | 'fuel' | 'costs' | 'documents' | 'notes'
  >('overview');

  // Staged Media for Vehicle Create/Edit Form
  const [formStagedMedia, setFormStagedMedia] = useState<FormStagedMedia[]>([]);

  // Master Data
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [catalog, setCatalog] = useState<MaintenanceCatalogEntry[]>([]);
  const [fleetStats, setFleetStats] = useState<FleetDashboardStats | null>(null);
  const [globalOperations, setGlobalOperations] = useState<MaintenanceOperation[]>([]);
  const [fuelLogs, setFuelLogs] = useState<FuelLog[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  // Selected Vehicle Specific Data
  const [vehicleOdometerHistory, setVehicleOdometerHistory] = useState<OdometerReading[]>([]);
  const [vehicleOperations, setVehicleOperations] = useState<MaintenanceOperation[]>([]);
  const [vehicleUpcoming, setVehicleUpcoming] = useState<UpcomingMaintenanceItem[]>([]);
  const [vehiclePlans, setVehiclePlans] = useState<MaintenancePlan[]>([]);
  const [vehicleStats, setVehicleStats] = useState<VehicleStatistics | null>(null);
  const [vehicleFuelLogs, setVehicleFuelLogs] = useState<FuelLog[]>([]);
  const [isDossierLoading, setIsDossierLoading] = useState(false);

  // Filters
  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [vehicleTypeFilter, setVehicleTypeFilter] = useState<string>('ALL');

  // Vehicle History Filters
  const [historySearch, setHistorySearch] = useState('');
  const [historyCatalogFilter, setHistoryCatalogFilter] = useState<string>('ALL');
  const [historyStatusFilter, setHistoryStatusFilter] = useState<string>('ALL');
  const [historyYearFilter, setHistoryYearFilter] = useState<string>('ALL');
  const [historyMonthFilter, setHistoryMonthFilter] = useState<string>('ALL');
  const [historyGarageFilter, setHistoryGarageFilter] = useState<string>('');

  // Modals
  const [isVehicleModalOpen, setIsVehicleModalOpen] = useState(false);
  const [editingVehicle, setEditingVehicle] = useState<Vehicle | null>(null);
  const [isOdometerModalOpen, setIsOdometerModalOpen] = useState(false);
  const [isPlanModalOpen, setIsPlanModalOpen] = useState(false);
  const [editingPlan, setEditingPlan] = useState<MaintenancePlan | null>(null);
  const [isOperationModalOpen, setIsOperationModalOpen] = useState(false);
  const [editingOperation, setEditingOperation] = useState<MaintenanceOperation | null>(null);
  const [isFuelModalOpen, setIsFuelModalOpen] = useState(false);
  const [isQuickDriverModalOpen, setIsQuickDriverModalOpen] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Quick Driver Form
  const [quickDriverForm, setQuickDriverForm] = useState({
    first_name: '',
    last_name: '',
    phone: '',
    email: '',
    job_title: 'Chauffeur / Livreur',
    department: 'Logistique & Transport',
  });

  // Vehicle Form
  const [vehicleForm, setVehicleForm] = useState<VehicleCreate>({
    brand: '',
    model: '',
    registration_number: '',
    vehicle_type: 'Utilitaire léger',
    status: VehicleStatus.ACTIVE,
    year: new Date().getFullYear(),
    current_mileage: 0,
    fuel_type: FuelType.DIESEL,
    fuel_capacity: 70,
    engine_capacity: '',
    vin: '',
    first_registration_date: '',
    date_in_service: '',
    default_driver_id: null,
    insurance_expiry: '',
    insurance_reference: '',
    technical_inspection_expiry: '',
    tax_expiry: '',
    notes: '',
  });

  // Odometer Form
  const [odometerForm, setOdometerForm] = useState<{
    vehicle_id: number;
    odometer_km: number;
    reading_date: string;
    is_correction: boolean;
    correction_reason: string;
    notes: string;
  }>({
    vehicle_id: 0,
    odometer_km: 0,
    reading_date: new Date().toISOString().split('T')[0],
    is_correction: false,
    correction_reason: '',
    notes: '',
  });

  // Maintenance Plan Form
  const [planForm, setPlanForm] = useState<MaintenancePlanCreate>({
    vehicle_id: 0,
    catalog_id: 0,
    interval_km: 10000,
    interval_months: 12,
    alert_km: 1000,
    alert_days: 30,
    notes: '',
  });

  // Maintenance Operation Form
  const [operationForm, setOperationForm] = useState<{
    vehicle_id: number;
    catalog_id: number | null;
    operation_label: string;
    operation_date: string;
    odometer_km: number;
    status: OperationStatus;
    work_order_ref: string;
    problem_description: string;
    diagnosis: string;
    work_performed: string;
    garage_name: string;
    technician_name: string;
    invoice_reference: string;
    labor_cost: number;
    other_cost: number;
    notes: string;
    parts: MaintenancePartCreate[];
  }>({
    vehicle_id: 0,
    catalog_id: null,
    operation_label: 'Vidange moteur complète',
    operation_date: new Date().toISOString().split('T')[0],
    odometer_km: 0,
    status: OperationStatus.COMPLETED,
    work_order_ref: '',
    problem_description: '',
    diagnosis: '',
    work_performed: '',
    garage_name: 'Garage Central Pesage',
    technician_name: '',
    invoice_reference: '',
    labor_cost: 0,
    other_cost: 0,
    notes: '',
    parts: [],
  });

  // Fuel Form
  const [fuelForm, setFuelForm] = useState<FuelLogCreate>({
    vehicle_id: 0,
    date: new Date().toISOString().split('T')[0],
    liters: 0,
    quantity_liters: 0,
    price_per_liter: 13.5,
    mileage: 0,
    station_name: 'Afriquia / Total',
    driver_id: null,
    notes: '',
  });

  // ============================================================
  // DATA FETCHING
  // ============================================================
  const fetchFleetData = useCallback(async () => {
    setIsLoading(true);
    try {
      const [vRes, empRes, catRes, statsRes, fuelRes, prodRes] = await Promise.all([
        api.get<Vehicle[]>('/api/v1/vehicles').catch(() => ({ data: [] as Vehicle[] })),
        api.get<Employee[]>('/api/v1/employees').catch(() => ({ data: [] as Employee[] })),
        api.get<MaintenanceCatalogEntry[]>('/api/v1/vehicles/maintenance-catalog').catch(() => ({ data: [] as MaintenanceCatalogEntry[] })),
        api.get<FleetDashboardStats>('/api/v1/vehicles/fleet/dashboard').catch(() => ({ data: null })),
        api.get<FuelLog[]>('/api/v1/vehicles/fuel-logs').catch(() => ({ data: [] as FuelLog[] })),
        api.get<Product[]>('/api/v1/products?size=500').catch(() => ({ data: [] as Product[] })),
      ]);

      setVehicles(Array.isArray(vRes.data) ? vRes.data : ((vRes.data as any)?.items || []));
      const emps = Array.isArray(empRes.data) ? empRes.data : ((empRes.data as any)?.items || []);
      setEmployees(emps.filter((e: Employee) => e.is_active));
      setCatalog(Array.isArray(catRes.data) ? catRes.data : ((catRes.data as any)?.items || []));
      if (statsRes.data) setFleetStats(statsRes.data);
      setFuelLogs(Array.isArray(fuelRes.data) ? fuelRes.data : ((fuelRes.data as any)?.items || []));
      setProducts(Array.isArray(prodRes.data) ? prodRes.data : ((prodRes.data as any)?.items || []));
    } catch (err) {
      showError(getApiErrorMessage(err, 'Erreur lors du chargement des données de la flotte.'));
    } finally {
      setIsLoading(false);
    }
  }, [showError]);

  useEffect(() => {
    fetchFleetData();
  }, [fetchFleetData]);

  // Fetch Vehicle Dossier Data
  const fetchVehicleDossier = useCallback(
    async (vehicleId: number) => {
      setIsDossierLoading(true);
      try {
        const [vRes, odoRes, opsRes, upRes, plansRes, statsRes, fuelRes, mediaRes] = await Promise.all([
          api.get<Vehicle>(`/api/v1/vehicles/${vehicleId}`),
          api.get<OdometerReading[]>(`/api/v1/vehicles/${vehicleId}/odometer`),
          api.get<MaintenanceOperation[]>(`/api/v1/vehicles/${vehicleId}/operations`),
          api.get<UpcomingMaintenanceItem[]>(`/api/v1/vehicles/${vehicleId}/upcoming`),
          api.get<MaintenancePlan[]>(`/api/v1/vehicles/${vehicleId}/plans`),
          api.get<VehicleStatistics>(`/api/v1/vehicles/${vehicleId}/stats`),
          api.get<FuelLog[]>('/api/v1/vehicles/fuel-logs', { params: { vehicle_id: vehicleId } }),
          api.get<VehicleMedia[]>(`/api/v1/vehicles/${vehicleId}/media`),
        ]);

        const fullVehicle: Vehicle = {
          ...vRes.data,
          media: Array.isArray(mediaRes.data) ? mediaRes.data : (vRes.data.media || []),
        };

        setSelectedVehicle(fullVehicle);
        setVehicleOdometerHistory(odoRes.data);
        setVehicleOperations(opsRes.data);
        setVehicleUpcoming(upRes.data);
        setVehiclePlans(plansRes.data);
        setVehicleStats(statsRes.data);
        setVehicleFuelLogs(fuelRes.data);
      } catch (err) {
        showError(getApiErrorMessage(err, 'Erreur lors du chargement du dossier véhicule.'));
      } finally {
        setIsDossierLoading(false);
      }
    },
    [showError]
  );

  const handleOpenDossier = (vehicle: Vehicle) => {
    setSelectedVehicle(vehicle);
    setDossierTab('overview');
    fetchVehicleDossier(vehicle.id);
  };

  const handleBackToFleet = () => {
    setSelectedVehicle(null);
    fetchFleetData();
  };

  // ============================================================
  // VEHICLE CRUD
  // ============================================================
  const handleOpenCreateVehicle = () => {
    setFormStagedMedia([]);
    setEditingVehicle(null);
    setVehicleForm({
      brand: '',
      model: '',
      registration_number: '',
      vehicle_type: 'Utilitaire léger',
      status: VehicleStatus.ACTIVE,
      year: new Date().getFullYear(),
      current_mileage: 0,
      fuel_type: FuelType.DIESEL,
      fuel_capacity: 70,
      engine_capacity: '',
      vin: '',
      first_registration_date: '',
      date_in_service: '',
      default_driver_id: null,
      insurance_expiry: '',
      insurance_reference: '',
      technical_inspection_expiry: '',
      tax_expiry: '',
      notes: '',
    });
    setIsVehicleModalOpen(true);
  };

  const handleOpenEditVehicle = async (v: Vehicle) => {
    setFormStagedMedia([]);
    setEditingVehicle(v);
    setVehicleForm({
      brand: v.brand,
      model: v.model,
      registration_number: v.registration_number,
      vehicle_type: v.vehicle_type || 'Utilitaire léger',
      status: v.status || VehicleStatus.ACTIVE,
      year: v.year || new Date().getFullYear(),
      current_mileage: v.current_mileage ?? v.mileage ?? 0,
      fuel_type: (v.fuel_type as FuelType) || FuelType.DIESEL,
      fuel_capacity: v.fuel_capacity || 70,
      engine_capacity: v.engine_capacity || '',
      vin: v.vin || '',
      first_registration_date: v.first_registration_date ? v.first_registration_date.split('T')[0] : '',
      date_in_service: v.date_in_service ? v.date_in_service.split('T')[0] : '',
      default_driver_id: v.default_driver_id ?? v.driver_id ?? null,
      insurance_expiry: v.insurance_expiry ? v.insurance_expiry.split('T')[0] : '',
      insurance_reference: v.insurance_reference || '',
      technical_inspection_expiry: v.technical_inspection_expiry ? v.technical_inspection_expiry.split('T')[0] : '',
      tax_expiry: v.tax_expiry ? v.tax_expiry.split('T')[0] : '',
      notes: v.notes || '',
    });
    setIsVehicleModalOpen(true);
    try {
      const res = await api.get<Vehicle>(`/api/v1/vehicles/${v.id}`);
      setEditingVehicle(res.data);
    } catch {
      // Keep initial
    }
  };

  const handleDeleteExistingMediaInForm = async (mediaId: number) => {
    if (!editingVehicle) return;
    try {
      await api.delete(`/api/v1/vehicles/${editingVehicle.id}/media/${mediaId}`);
      showSuccess('Média supprimé avec succès.');
      const res = await api.get<Vehicle>(`/api/v1/vehicles/${editingVehicle.id}`);
      setEditingVehicle(res.data);
      if (selectedVehicle?.id === editingVehicle.id) {
        setSelectedVehicle(res.data);
      }
    } catch (err) {
      showError(getApiErrorMessage(err, 'Erreur lors de la suppression du média.'));
    }
  };

  const handleSaveVehicle = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!vehicleForm.brand.trim() || !vehicleForm.model.trim() || !vehicleForm.registration_number.trim()) {
      showError('Marque, modèle et matricule sont obligatoires.');
      return;
    }

    setIsSubmitting(true);
    try {
      const payload: VehicleCreate = {
        brand: vehicleForm.brand.trim(),
        model: vehicleForm.model.trim(),
        registration_number: vehicleForm.registration_number.trim().toUpperCase(),
        vehicle_type: vehicleForm.vehicle_type || 'Utilitaire léger',
        status: vehicleForm.status || VehicleStatus.ACTIVE,
        fuel_type: vehicleForm.fuel_type || FuelType.DIESEL,
        fuel_capacity: vehicleForm.fuel_capacity ? Number(vehicleForm.fuel_capacity) : undefined,
        current_mileage: Number(vehicleForm.current_mileage) || 0,
        year: vehicleForm.year ? Number(vehicleForm.year) : undefined,
        engine_capacity: vehicleForm.engine_capacity?.trim() || undefined,
        vin: vehicleForm.vin?.trim() || undefined,
        first_registration_date: vehicleForm.first_registration_date
          ? new Date(vehicleForm.first_registration_date).toISOString()
          : null,
        date_in_service: vehicleForm.date_in_service
          ? new Date(vehicleForm.date_in_service).toISOString()
          : null,
        default_driver_id: vehicleForm.default_driver_id ? Number(vehicleForm.default_driver_id) : null,
        insurance_expiry: vehicleForm.insurance_expiry
          ? new Date(vehicleForm.insurance_expiry).toISOString()
          : null,
        insurance_reference: vehicleForm.insurance_reference?.trim() || undefined,
        technical_inspection_expiry: vehicleForm.technical_inspection_expiry
          ? new Date(vehicleForm.technical_inspection_expiry).toISOString()
          : null,
        tax_expiry: vehicleForm.tax_expiry
          ? new Date(vehicleForm.tax_expiry).toISOString()
          : null,
        notes: vehicleForm.notes?.trim() || undefined,
      };

      let targetVehicleId = editingVehicle?.id;
      if (editingVehicle) {
        await api.put(`/api/v1/vehicles/${editingVehicle.id}`, payload);
        showSuccess(`Véhicule ${payload.brand} ${payload.model} mis à jour.`);
      } else {
        const createRes = await api.post<Vehicle>('/api/v1/vehicles', payload);
        targetVehicleId = createRes.data.id;
        showSuccess(`Véhicule ${payload.brand} ${payload.model} enregistré.`);
      }

      // Upload any staged media files if provided!
      if (formStagedMedia.length > 0 && targetVehicleId) {
        for (const item of formStagedMedia) {
          const formData = new FormData();
          formData.append('file', item.file);
          formData.append('media_type', item.mediaType);
          if (item.category) formData.append('category', item.category);
          if (item.caption) formData.append('caption', item.caption);
          formData.append('is_360', String(item.is360));
          formData.append('sequence_order', String(item.sequenceOrder));

          await api.post(`/api/v1/vehicles/${targetVehicleId}/media`, formData);
        }
        formStagedMedia.forEach((f) => URL.revokeObjectURL(f.previewUrl));
        setFormStagedMedia([]);
      }

      await fetchFleetData();
      if (selectedVehicle) {
        await fetchVehicleDossier(selectedVehicle.id);
      }
      setIsVehicleModalOpen(false);
    } catch (err) {
      showError(getApiErrorMessage(err, "Erreur lors de l'enregistrement du véhicule."));
    } finally {
      setIsSubmitting(false);
    }
  };

  // ============================================================
  // ODOMETER READING MODAL
  // ============================================================
  const handleOpenOdometerModal = (targetVehicle?: Vehicle) => {
    const v = targetVehicle || selectedVehicle;
    if (!v) {
      if (vehicles.length > 0) {
        setOdometerForm({
          vehicle_id: vehicles[0].id,
          odometer_km: vehicles[0].current_mileage ?? 0,
          reading_date: new Date().toISOString().split('T')[0],
          is_correction: false,
          correction_reason: '',
          notes: '',
        });
      }
    } else {
      setOdometerForm({
        vehicle_id: v.id,
        odometer_km: v.current_mileage ?? 0,
        reading_date: new Date().toISOString().split('T')[0],
        is_correction: false,
        correction_reason: '',
        notes: '',
      });
    }
    setIsOdometerModalOpen(true);
  };

  const handleSaveOdometer = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!odometerForm.vehicle_id) {
      showError('Veuillez sélectionner un véhicule.');
      return;
    }
    if (odometerForm.is_correction && !odometerForm.correction_reason.trim()) {
      showError('Un motif de correction explicite est obligatoire pour rectifier le compteur.');
      return;
    }

    setIsSubmitting(true);
    try {
      const payload: OdometerReadingCreate = {
        vehicle_id: odometerForm.vehicle_id,
        odometer_km: Number(odometerForm.odometer_km),
        reading_date: new Date(odometerForm.reading_date).toISOString(),
        source: odometerForm.is_correction ? OdometerSource.CORRECTION : OdometerSource.MANUAL,
        is_correction: odometerForm.is_correction,
        correction_reason: odometerForm.is_correction ? odometerForm.correction_reason.trim() : null,
        notes: odometerForm.notes?.trim() || null,
      };

      await api.post(`/api/v1/vehicles/${odometerForm.vehicle_id}/odometer`, payload);
      await fetchFleetData();
      if (selectedVehicle && selectedVehicle.id === odometerForm.vehicle_id) {
        await fetchVehicleDossier(selectedVehicle.id);
      }
      showSuccess(`Kilométrage de ${payload.odometer_km.toLocaleString()} km enregistré avec succès.`);
      setIsOdometerModalOpen(false);
    } catch (err) {
      showError(getApiErrorMessage(err, "Erreur lors de l'enregistrement du kilométrage."));
    } finally {
      setIsSubmitting(false);
    }
  };

  // ============================================================
  // MAINTENANCE PLAN MODAL
  // ============================================================
  const handleOpenPlanModal = (targetVehicle?: Vehicle, preselectedCatalogId?: number, existingPlan?: MaintenancePlan) => {
    const v = targetVehicle || selectedVehicle;
    const vId = v ? v.id : vehicles.length > 0 ? vehicles[0].id : 0;
    const catId = existingPlan ? existingPlan.catalog_id : (preselectedCatalogId || (catalog.length > 0 ? catalog[0].id : 0));
    const catEntry = catalog.find((c) => c.id === catId);

    setEditingPlan(existingPlan || null);
    setPlanForm({
      vehicle_id: vId,
      catalog_id: catId,
      interval_km: existingPlan?.interval_km ?? catEntry?.default_interval_km ?? 10000,
      interval_months: existingPlan?.interval_months ?? catEntry?.default_interval_months ?? 12,
      alert_km: existingPlan?.alert_km ?? catEntry?.default_alert_km ?? 1000,
      alert_days: existingPlan?.alert_days ?? catEntry?.default_alert_days ?? 30,
      notes: existingPlan?.notes ?? '',
    });
    setIsPlanModalOpen(true);
  };

  const handleSavePlan = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!planForm.vehicle_id || !planForm.catalog_id) {
      showError('Véhicule et type d’intervention sont obligatoires.');
      return;
    }

    setIsSubmitting(true);
    try {
      if (editingPlan) {
        await api.put(`/api/v1/vehicles/${planForm.vehicle_id}/plans/${editingPlan.id}`, planForm);
        showSuccess('Règle de maintenance préventive mise à jour.');
      } else {
        await api.post(`/api/v1/vehicles/${planForm.vehicle_id}/plans`, planForm);
        showSuccess('Règle de maintenance préventive configurée.');
      }
      await fetchFleetData();
      if (selectedVehicle && selectedVehicle.id === planForm.vehicle_id) {
        await fetchVehicleDossier(selectedVehicle.id);
      }
      setIsPlanModalOpen(false);
      setEditingPlan(null);
    } catch (err) {
      showError(getApiErrorMessage(err, "Erreur lors de la configuration de la règle."));
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleDeletePlan = async (planId: number) => {
    if (!selectedVehicle || !window.confirm('Supprimer cette règle de maintenance préventive ?')) return;
    try {
      await api.delete(`/api/v1/vehicles/${selectedVehicle.id}/plans/${planId}`);
      await fetchFleetData();
      await fetchVehicleDossier(selectedVehicle.id);
      showSuccess('Règle de maintenance supprimée.');
    } catch (err) {
      showError(getApiErrorMessage(err, "Erreur suppression règle."));
    }
  };

  // ============================================================
  // MAINTENANCE OPERATION MODAL
  // ============================================================
  const handleOpenOperationModal = (targetVehicle?: Vehicle, prefillCatalogId?: number) => {
    const v = targetVehicle || selectedVehicle;
    const vId = v ? v.id : vehicles.length > 0 ? vehicles[0].id : 0;
    const currentKm = v ? (v.current_mileage ?? 0) : 0;
    const catEntry = prefillCatalogId ? catalog.find((c) => c.id === prefillCatalogId) : null;

    setEditingOperation(null);
    setOperationForm({
      vehicle_id: vId,
      catalog_id: prefillCatalogId || null,
      operation_label: catEntry ? catEntry.label : 'Vidange moteur complète',
      operation_date: new Date().toISOString().split('T')[0],
      odometer_km: currentKm,
      status: OperationStatus.COMPLETED,
      work_order_ref: '',
      problem_description: '',
      diagnosis: '',
      work_performed: catEntry ? `Entretien selon catalogue : ${catEntry.label}` : '',
      garage_name: 'Garage Central Pesage',
      technician_name: '',
      invoice_reference: '',
      labor_cost: 0,
      other_cost: 0,
      notes: '',
      parts: [],
    });
    setIsOperationModalOpen(true);
  };

  const handleOpenEditOperation = (op: MaintenanceOperation) => {
    setEditingOperation(op);
    setOperationForm({
      vehicle_id: op.vehicle_id,
      catalog_id: op.catalog_id || null,
      operation_label: op.operation_label,
      operation_date: op.operation_date ? op.operation_date.split('T')[0] : new Date().toISOString().split('T')[0],
      odometer_km: op.odometer_km,
      status: op.status,
      work_order_ref: op.work_order_ref || '',
      problem_description: op.problem_description || '',
      diagnosis: op.diagnosis || '',
      work_performed: op.work_performed || '',
      garage_name: op.garage_name || '',
      technician_name: op.technician_name || '',
      invoice_reference: op.invoice_reference || '',
      labor_cost: op.labor_cost || 0,
      other_cost: op.other_cost || 0,
      notes: op.notes || '',
      parts: (op.parts || []).map((p) => ({
        product_id: p.product_id || null,
        designation: p.designation,
        reference: p.reference || '',
        unit: p.unit || 'Pièce',
        notes: p.notes || '',
        quantity: Number(p.quantity) || 1,
        unit_price: Number(p.unit_price) || 0,
      })),
    });
    setIsOperationModalOpen(true);
  };

  // Manual Parts dynamic management
  const handleAddPartToOperation = () => {
    setOperationForm((prev) => ({
      ...prev,
      parts: [
        ...prev.parts,
        {
          product_id: null,
          designation: '',
          reference: '',
          unit: 'Pièce',
          notes: '',
          quantity: 1,
          unit_price: 0,
        },
      ],
    }));
  };

  const handleQuickAddPart = (designation: string, unit: string = 'Pièce', defaultQty: number = 1) => {
    setOperationForm((prev) => ({
      ...prev,
      parts: [
        ...prev.parts,
        {
          product_id: null,
          designation,
          reference: '',
          unit,
          notes: '',
          quantity: defaultQty,
          unit_price: 0,
        },
      ],
    }));
  };

  const handleRemovePartFromOperation = (index: number) => {
    setOperationForm((prev) => ({
      ...prev,
      parts: prev.parts.filter((_, i) => i !== index),
    }));
  };

  const handleUpdatePartInOperation = (index: number, updates: Partial<MaintenancePartCreate>) => {
    setOperationForm((prev) => {
      const newParts = [...prev.parts];
      newParts[index] = { ...newParts[index], ...updates };
      return { ...prev, parts: newParts };
    });
  };

  const partsTotalCost = useMemo(() => {
    return roundDecimal(
      operationForm.parts.reduce(
        (sum, p) => sum + (Number(p.quantity) || 0) * (Number(p.unit_price) || 0),
        0
      )
    );
  }, [operationForm.parts]);

  const operationGrandTotal = useMemo(() => {
    return roundDecimal(
      (Number(operationForm.labor_cost) || 0) +
      (Number(operationForm.other_cost) || 0) +
      partsTotalCost
    );
  }, [operationForm.labor_cost, operationForm.other_cost, partsTotalCost]);

  const handleSaveOperation = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!operationForm.vehicle_id || !operationForm.operation_label.trim()) {
      showError('Véhicule et libellé de l’intervention sont obligatoires.');
      return;
    }

    setIsSubmitting(true);
    try {
      const payload: MaintenanceOperationCreate = {
        vehicle_id: operationForm.vehicle_id,
        catalog_id: operationForm.catalog_id ? Number(operationForm.catalog_id) : null,
        operation_label: operationForm.operation_label.trim(),
        operation_date: new Date(operationForm.operation_date).toISOString(),
        odometer_km: Number(operationForm.odometer_km) || 0,
        status: operationForm.status,
        work_order_ref: operationForm.work_order_ref.trim() || undefined,
        problem_description: operationForm.problem_description.trim() || undefined,
        diagnosis: operationForm.diagnosis.trim() || undefined,
        work_performed: operationForm.work_performed.trim() || undefined,
        garage_name: operationForm.garage_name.trim() || undefined,
        technician_name: operationForm.technician_name.trim() || undefined,
        invoice_reference: operationForm.invoice_reference.trim() || undefined,
        labor_cost: Number(operationForm.labor_cost) || 0,
        other_cost: Number(operationForm.other_cost) || 0,
        parts_cost: partsTotalCost,
        notes: operationForm.notes.trim() || undefined,
        parts: operationForm.parts.map((p) => ({
          product_id: null,
          designation: p.designation.trim(),
          reference: p.reference?.trim() || undefined,
          unit: p.unit?.trim() || undefined,
          notes: p.notes?.trim() || undefined,
          quantity: Number(p.quantity) || 1,
          unit_price: Number(p.unit_price) || 0,
        })),
      };

      if (editingOperation) {
        await api.put(`/api/v1/vehicles/${operationForm.vehicle_id}/operations/${editingOperation.id}`, payload);
        showSuccess(`Opération « ${payload.operation_label} » mise à jour avec succès.`);
      } else {
        await api.post(`/api/v1/vehicles/${operationForm.vehicle_id}/operations`, payload);
        showSuccess(`Opération « ${payload.operation_label} » enregistrée avec succès.`);
      }

      await fetchFleetData();
      if (selectedVehicle && selectedVehicle.id === operationForm.vehicle_id) {
        await fetchVehicleDossier(selectedVehicle.id);
      }
      setIsOperationModalOpen(false);
      setEditingOperation(null);
    } catch (err) {
      showError(getApiErrorMessage(err, "Erreur lors de l'enregistrement de l'opération."));
    } finally {
      setIsSubmitting(false);
    }
  };

  // ============================================================
  // FUEL MANAGEMENT
  // ============================================================
  const handleOpenFuelModal = (targetVehicle?: Vehicle) => {
    const v = targetVehicle || selectedVehicle;
    const vId = v ? v.id : vehicles.length > 0 ? vehicles[0].id : 0;
    const currentKm = v ? (v.current_mileage ?? 0) : 0;

    setFuelForm({
      vehicle_id: vId,
      date: new Date().toISOString().split('T')[0],
      liters: 50,
      quantity_liters: 50,
      price_per_liter: 13.5,
      mileage: currentKm,
      station_name: 'Afriquia',
      station: 'Afriquia',
      fuel_type: v?.fuel_type || FuelType.DIESEL,
      driver_id: v?.default_driver_id || null,
      notes: '',
    });
    setIsFuelModalOpen(true);
  };

  const handleSaveFuel = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!fuelForm.vehicle_id) {
      showError('Veuillez sélectionner un véhicule.');
      return;
    }
    const liters = Number(fuelForm.quantity_liters || fuelForm.liters);
    if (!liters || liters <= 0) {
      showError('Le volume en litres doit être supérieur à zéro.');
      return;
    }
    const price = Number(fuelForm.price_per_liter);
    if (price < 0) {
      showError('Le prix au litre ne peut pas être négatif.');
      return;
    }

    setIsSubmitting(true);
    try {
      const payload: FuelLogCreate = {
        vehicle_id: fuelForm.vehicle_id,
        date: fuelForm.date ? new Date(fuelForm.date).toISOString() : new Date().toISOString(),
        liters: liters,
        quantity_liters: liters,
        price_per_liter: price,
        mileage: Number(fuelForm.mileage) || 0,
        station_name: fuelForm.station_name?.trim() || fuelForm.station?.trim() || undefined,
        fuel_type: fuelForm.fuel_type,
        driver_id: fuelForm.driver_id ? Number(fuelForm.driver_id) : null,
        notes: fuelForm.notes?.trim() || undefined,
      };

      await api.post('/api/v1/vehicles/fuel-logs', payload);
      await fetchFleetData();
      if (selectedVehicle && selectedVehicle.id === fuelForm.vehicle_id) {
        await fetchVehicleDossier(selectedVehicle.id);
      }
      showSuccess(`Plein de ${liters} L enregistré avec succès.`);
      setIsFuelModalOpen(false);
    } catch (err) {
      showError(getApiErrorMessage(err, "Erreur lors de l'enregistrement du plein de carburant."));
    } finally {
      setIsSubmitting(false);
    }
  };

  // ============================================================
  // QUICK DRIVER CREATION
  // ============================================================
  const handleQuickCreateDriver = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!quickDriverForm.first_name.trim() || !quickDriverForm.last_name.trim()) {
      showError('Nom et prénom sont obligatoires.');
      return;
    }

    setIsSubmitting(true);
    try {
      const res = await api.post<Employee>('/api/v1/employees', {
        first_name: quickDriverForm.first_name.trim(),
        last_name: quickDriverForm.last_name.trim(),
        phone: quickDriverForm.phone.trim() || undefined,
        email: quickDriverForm.email.trim() || undefined,
        job_title: quickDriverForm.job_title.trim() || 'Chauffeur',
        department: quickDriverForm.department.trim() || 'Logistique',
        is_active: true,
      });

      showSuccess(`Chauffeur ${res.data.first_name} ${res.data.last_name} ajouté au Personnel.`);
      const empRes = await api.get<Employee[]>('/api/v1/employees');
      setEmployees(empRes.data.filter((e) => e.is_active));
      setVehicleForm((prev) => ({ ...prev, default_driver_id: res.data.id }));
      setIsQuickDriverModalOpen(false);
      setQuickDriverForm({
        first_name: '',
        last_name: '',
        phone: '',
        email: '',
        job_title: 'Chauffeur / Livreur',
        department: 'Logistique & Transport',
      });
    } catch (err) {
      showError(getApiErrorMessage(err, 'Erreur création chauffeur.'));
    } finally {
      setIsSubmitting(false);
    }
  };

  // ============================================================
  // SEARCH & FILTERING (NORMALIZED MATRICULE)
  // ============================================================
  const filteredVehicles = useMemo(() => {
    const rawSearch = searchTerm.trim();
    const normSearch = normalizeMatricule(rawSearch);

    return vehicles.filter((v) => {
      // Normalized search on matricule, brand, model, vin, code
      const normMatricule = normalizeMatricule(v.registration_number);
      const matchMatricule = normMatricule.includes(normSearch);
      const matchBrand = v.brand.toLowerCase().includes(rawSearch.toLowerCase());
      const matchModel = v.model.toLowerCase().includes(rawSearch.toLowerCase());
      const matchVin = v.vin ? v.vin.toLowerCase().includes(rawSearch.toLowerCase()) : false;
      const matchCode = (v.vehicle_code || v.code || '').toLowerCase().includes(rawSearch.toLowerCase());

      const matchSearch = rawSearch === '' || matchMatricule || matchBrand || matchModel || matchVin || matchCode;
      const matchStatus = statusFilter === 'ALL' || v.status === statusFilter;
      const matchType = vehicleTypeFilter === 'ALL' || v.vehicle_type === vehicleTypeFilter;

      return matchSearch && matchStatus && matchType;
    });
  }, [vehicles, searchTerm, statusFilter, vehicleTypeFilter]);

  // Filtered Vehicle Operations inside Dossier
  const filteredDossierOperations = useMemo(() => {
    return vehicleOperations.filter((op) => {
      const matchText =
        historySearch.trim() === '' ||
        op.operation_label.toLowerCase().includes(historySearch.toLowerCase()) ||
        (op.garage_name || '').toLowerCase().includes(historySearch.toLowerCase()) ||
        (op.work_performed || '').toLowerCase().includes(historySearch.toLowerCase()) ||
        (op.invoice_reference || '').toLowerCase().includes(historySearch.toLowerCase());

      const matchCat =
        historyCatalogFilter === 'ALL' ||
        (op.catalog_id && String(op.catalog_id) === historyCatalogFilter);

      const matchStatus = historyStatusFilter === 'ALL' || op.status === historyStatusFilter;

      const opDate = new Date(op.operation_date);
      const matchYear = historyYearFilter === 'ALL' || String(opDate.getFullYear()) === historyYearFilter;
      const matchMonth =
        historyMonthFilter === 'ALL' || String(opDate.getMonth() + 1) === historyMonthFilter;

      const matchGarage =
        historyGarageFilter.trim() === '' ||
        (op.garage_name || '').toLowerCase().includes(historyGarageFilter.toLowerCase());

      return matchText && matchCat && matchStatus && matchYear && matchMonth && matchGarage;
    });
  }, [
    vehicleOperations,
    historySearch,
    historyCatalogFilter,
    historyStatusFilter,
    historyYearFilter,
    historyMonthFilter,
    historyGarageFilter,
  ]);

  // Export Excel / CSV
  const handleExportFleet = () => {
    const token = localStorage.getItem('access_token');
    const url = `${API_BASE_URL}/api/v1/exports/vehicles`;
    fetch(url, { headers: { Authorization: `Bearer ${token}` } })
      .then((res) => res.blob())
      .then((blob) => {
        const downloadUrl = window.URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = downloadUrl;
        link.setAttribute('download', 'parc_et_vehicules.xlsx');
        document.body.appendChild(link);
        link.click();
        link.remove();
        showSuccess('Export Excel de la flotte téléchargé.');
      })
      .catch((e) => showError(getApiErrorMessage(e, "Erreur lors de l'exportation.")));
  };

  // ============================================================
  // STATUS BADGE RENDERERS
  // ============================================================
  const renderAlertBadge = (status: MaintenanceAlertStatus, label?: string) => {
    const displayLabel = label || ALERT_STATUS_LABELS[status] || status;
    switch (status) {
      case MaintenanceAlertStatus.OK:
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-400 border border-emerald-200 dark:border-emerald-800">
            <CheckCircle2 className="w-3.5 h-3.5" />
            {displayLabel}
          </span>
        );
      case MaintenanceAlertStatus.SOON:
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-50 text-amber-700 dark:bg-amber-950/40 dark:text-amber-400 border border-amber-200 dark:border-amber-800 animate-pulse">
            <Clock className="w-3.5 h-3.5" />
            {displayLabel}
          </span>
        );
      case MaintenanceAlertStatus.DUE:
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-orange-50 text-orange-700 dark:bg-orange-950/40 dark:text-orange-400 border border-orange-200 dark:border-orange-800">
            <AlertTriangle className="w-3.5 h-3.5" />
            {displayLabel}
          </span>
        );
      case MaintenanceAlertStatus.OVERDUE:
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-rose-100 text-rose-800 dark:bg-rose-950/50 dark:text-rose-400 border border-rose-300 dark:border-rose-800">
            <AlertCircle className="w-3.5 h-3.5 text-rose-600" />
            {displayLabel}
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-400">
            {displayLabel}
          </span>
        );
    }
  };

  const renderVehicleStatusBadge = (status: VehicleStatus | string) => {
    switch (status) {
      case VehicleStatus.ACTIVE:
        return (
          <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800 dark:bg-emerald-900/30 dark:text-emerald-400">
            En service
          </span>
        );
      case VehicleStatus.IN_SERVICE:
        return (
          <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-blue-100 text-blue-800 dark:bg-blue-900/30 dark:text-blue-400">
            En mission
          </span>
        );
      case VehicleStatus.MAINTENANCE:
        return (
          <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-100 text-amber-800 dark:bg-amber-900/30 dark:text-amber-400">
            En maintenance
          </span>
        );
      case VehicleStatus.DECOMMISSIONED:
        return (
          <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-rose-100 text-rose-800 dark:bg-rose-900/30 dark:text-rose-400">
            Réformé
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-gray-100 text-gray-800 dark:bg-gray-800 dark:text-gray-300">
            {status}
          </span>
        );
    }
  };

  // ============================================================
  // TABLE COLUMNS (FLEET VIEW)
  // ============================================================
  const vehicleColumns: Column<Vehicle>[] = [
    {
      header: 'Véhicule',
      accessor: (v) => (
        <div className="flex items-center gap-3">
          <div className="p-2 rounded-xl bg-blue-50 dark:bg-blue-950/40 text-pesage-blue dark:text-blue-400 border border-blue-100 dark:border-blue-900/30">
            {v.vehicle_type === 'Camion' || v.vehicle_type === 'Poids lourd' ? (
              <Truck className="w-5 h-5" />
            ) : (
              <Car className="w-5 h-5" />
            )}
          </div>
          <div>
            <span className="font-bold text-gray-900 dark:text-white block hover:text-pesage-blue cursor-pointer"
                  onClick={() => handleOpenDossier(v)}>
              {v.brand} {v.model}
            </span>
            <div className="flex items-center gap-2 text-xs text-gray-500">
              <span>{v.vehicle_code || v.code}</span>
              {v.vehicle_type && (
                <>
                  <span>•</span>
                  <span className="font-medium text-gray-600 dark:text-gray-400">{v.vehicle_type}</span>
                </>
              )}
            </div>
          </div>
        </div>
      ),
    },
    {
      header: 'Matricule',
      accessor: (v) => (
        <div className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-gray-900 text-amber-400 font-mono font-bold text-xs tracking-wider border border-gray-800 shadow-inner">
          <span className="text-[10px] text-gray-400 uppercase">MA</span>
          <span>{v.registration_number}</span>
        </div>
      ),
    },
    {
      header: 'Chauffeur / Affectation',
      accessor: (v) => {
        const driverName = v.default_driver
          ? `${v.default_driver.first_name} ${v.default_driver.last_name}`
          : v.driver
          ? `${v.driver.first_name} ${v.driver.last_name}`
          : null;
        return (
          <span className="text-xs text-gray-700 dark:text-gray-300 flex items-center gap-1.5">
            <UserCheck className="w-3.5 h-3.5 text-gray-400" />
            {driverName || <span className="text-gray-400 italic">Non assigné</span>}
          </span>
        );
      },
    },
    {
      header: 'Compteur Actuel',
      accessor: (v) => (
        <div>
          <span className="text-xs font-mono font-bold text-gray-900 dark:text-white flex items-center gap-1">
            <Gauge className="w-3.5 h-3.5 text-emerald-600" />
            {(v.current_mileage ?? v.mileage ?? 0).toLocaleString()} km
          </span>
          {v.last_odometer_date && (
            <span className="text-[10px] text-gray-400 block">
              Relevé : {formatDate(v.last_odometer_date)}
            </span>
          )}
        </div>
      ),
    },
    {
      header: 'Documents',
      accessor: (v) => (
        <div className="text-xs space-y-0.5">
          <div className="flex items-center gap-1 text-gray-600 dark:text-gray-400">
            <Shield className="w-3 h-3 text-blue-500" />
            <span>Assur: {v.insurance_expiry ? formatDate(v.insurance_expiry) : '—'}</span>
          </div>
          <div className="flex items-center gap-1 text-gray-600 dark:text-gray-400">
            <FileCheck className="w-3 h-3 text-purple-500" />
            <span>CT: {v.technical_inspection_expiry ? formatDate(v.technical_inspection_expiry) : '—'}</span>
          </div>
        </div>
      ),
    },
    {
      header: 'Statut',
      accessor: (v) => renderVehicleStatusBadge(v.status),
    },
    {
      header: 'Actions',
      accessor: (v) => (
        <div className="flex items-center justify-end gap-1.5">
          <button
            type="button"
            onClick={() => handleOpenDossier(v)}
            className="px-2.5 py-1 text-xs font-bold text-pesage-blue dark:text-blue-400 bg-blue-50 dark:bg-blue-950/40 hover:bg-blue-100 rounded-lg transition-colors flex items-center gap-1"
            title="Consulter le dossier complet"
          >
            <Eye className="w-3.5 h-3.5" />
            <span>Dossier</span>
          </button>
          <button
            type="button"
            onClick={() => handleOpenOdometerModal(v)}
            className="p-1.5 text-emerald-600 hover:bg-emerald-50 dark:hover:bg-emerald-950/30 rounded-lg transition-colors"
            title="Enregistrer le kilométrage"
          >
            <Gauge className="w-4 h-4" />
          </button>
          <button
            type="button"
            onClick={() => handleOpenOperationModal(v)}
            className="p-1.5 text-amber-600 hover:bg-amber-50 dark:hover:bg-amber-950/30 rounded-lg transition-colors"
            title="Nouvelle opération de maintenance"
          >
            <Wrench className="w-4 h-4" />
          </button>
          <button
            type="button"
            onClick={() => handleOpenEditVehicle(v)}
            className="p-1.5 text-gray-500 hover:text-pesage-blue hover:bg-gray-100 dark:hover:bg-gray-800 rounded-lg transition-colors"
            title="Modifier le véhicule"
          >
            <Edit2 className="w-4 h-4" />
          </button>
        </div>
      ),
    },
  ];

  // ============================================================
  // RENDER: UNIFIED WORKSPACE (DOSSIER OR FLEET + SHARED MODALS)
  // ============================================================
  return (
    <div className="space-y-6">
      {selectedVehicle ? (
        <div className="space-y-6">
        {/* Dossier Header */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 bg-white dark:bg-gray-800 p-6 rounded-2xl border border-gray-100 dark:border-gray-700 shadow-sm">
          <div className="flex items-start gap-4">
            <button
              type="button"
              onClick={handleBackToFleet}
              className="mt-1 p-2 text-gray-500 hover:text-gray-900 dark:hover:text-white hover:bg-gray-100 dark:hover:bg-gray-700 rounded-xl transition-colors"
              title="Retour à la liste"
            >
              <ArrowLeft className="w-5 h-5" />
            </button>
            <div>
              <div className="flex items-center gap-3 flex-wrap">
                <h1 className="text-2xl font-bold text-gray-900 dark:text-white">
                  {selectedVehicle.brand} {selectedVehicle.model}
                </h1>
                <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg bg-gray-900 text-amber-400 font-mono font-bold text-sm tracking-wider border border-gray-800 shadow-inner">
                  <span className="text-[10px] text-gray-400">MA</span>
                  <span>{selectedVehicle.registration_number}</span>
                </div>
                {renderVehicleStatusBadge(selectedVehicle.status)}
                {selectedVehicle.vehicle_type && (
                  <span className="px-2.5 py-0.5 rounded-full text-xs font-medium bg-gray-100 text-gray-700 dark:bg-gray-700 dark:text-gray-300">
                    {selectedVehicle.vehicle_type}
                  </span>
                )}
              </div>
              <div className="mt-2 flex items-center gap-4 text-xs text-gray-500 flex-wrap">
                <span>Code : <strong>{selectedVehicle.vehicle_code || selectedVehicle.code}</strong></span>
                <span>•</span>
                <span>Chauffeur : <strong>{selectedVehicle.default_driver ? `${selectedVehicle.default_driver.first_name} ${selectedVehicle.default_driver.last_name}` : 'Non assigné'}</strong></span>
                <span>•</span>
                <span>Carburant : <strong>{FUEL_TYPE_LABELS[selectedVehicle.fuel_type] || selectedVehicle.fuel_type}</strong></span>
                <span>•</span>
                <span className="flex items-center gap-1 text-emerald-600 dark:text-emerald-400 font-bold font-mono">
                  <Gauge className="w-4 h-4" />
                  {(selectedVehicle.current_mileage ?? 0).toLocaleString()} km
                </span>
              </div>
            </div>
          </div>

          {/* Quick Actions in Dossier */}
          <div className="flex items-center gap-2 flex-wrap">
            <button
              type="button"
              onClick={() => handleOpenOdometerModal(selectedVehicle)}
              className="btn-secondary px-3.5 py-2 text-xs"
            >
              <Gauge className="w-4 h-4 text-emerald-600" />
              <span>Relever Compteur</span>
            </button>
            <button
              type="button"
              onClick={() => handleOpenPlanModal(selectedVehicle)}
              className="btn-secondary px-3.5 py-2 text-xs"
            >
              <Layers className="w-4 h-4 text-purple-600" />
              <span>Ajouter Règle</span>
            </button>
            <button
              type="button"
              onClick={() => handleOpenOperationModal(selectedVehicle)}
              className="btn-primary px-3.5 py-2 text-xs"
            >
              <Wrench className="w-4 h-4" />
              <span>Nouvelle Opération</span>
            </button>
            <button
              type="button"
              onClick={() => handleOpenFuelModal(selectedVehicle)}
              className="btn-secondary px-3.5 py-2 text-xs"
            >
              <Fuel className="w-4 h-4 text-blue-600" />
              <span>Ajouter un Plein</span>
            </button>
            <button
              type="button"
              onClick={() => handleOpenEditVehicle(selectedVehicle)}
              className="p-2 text-gray-500 hover:text-pesage-blue hover:bg-gray-100 dark:hover:bg-gray-700 rounded-xl transition-colors"
              title="Modifier les informations"
            >
              <Edit2 className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Dossier Tabs */}
        <div className="flex items-center gap-2 border-b border-gray-200 dark:border-gray-700 overflow-x-auto pb-1">
          {[
            { id: 'overview', label: "Vue d'ensemble", icon: Activity },
            { id: 'media', label: `Galerie & Médias 360° (${selectedVehicle.media?.length ?? 0})`, icon: Camera },
            { id: 'technical', label: 'Infos Techniques & Échéances', icon: FileText },
            { id: 'odometer', label: `Kilométrage (${vehicleOdometerHistory.length})`, icon: Gauge },
            { id: 'history', label: `Historique Maintenance (${vehicleOperations.length})`, icon: Wrench },
            { id: 'upcoming', label: `Maintenance à Venir (${vehicleUpcoming.length})`, icon: Clock },
            { id: 'fuel', label: `Pleins Carburant (${vehicleFuelLogs.length})`, icon: Fuel },
            { id: 'costs', label: 'Dépenses & Coûts', icon: DollarSign },
            { id: 'documents', label: 'Documents & Fichiers', icon: FileCheck },
          ].map((tab) => {
            const Icon = tab.icon;
            const isActive = dossierTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setDossierTab(tab.id as any)}
                className={`flex items-center gap-2 pb-3 px-4 text-xs font-bold transition-all border-b-2 whitespace-nowrap ${
                  isActive
                    ? 'border-pesage-blue text-pesage-blue dark:border-blue-500 dark:text-blue-400'
                    : 'border-transparent text-gray-500 hover:text-gray-800 dark:hover:text-gray-200'
                }`}
              >
                <Icon className="w-4 h-4" />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>

        {isDossierLoading ? (
          <div className="p-12 text-center text-gray-500">
            <RefreshCw className="w-8 h-8 animate-spin mx-auto text-pesage-blue mb-2" />
            <span>Chargement du dossier...</span>
          </div>
        ) : (
          <>
            {/* TAB: VUE D'ENSEMBLE */}
            {dossierTab === 'overview' && (
              <div className="space-y-6">
                {/* Urgent Alerts Banner if any */}
                {vehicleUpcoming.some(
                  (u) =>
                    u.alert_status === MaintenanceAlertStatus.OVERDUE ||
                    u.alert_status === MaintenanceAlertStatus.DUE
                ) && (
                  <div className="p-4 rounded-2xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 flex items-start gap-3">
                    <AlertCircle className="w-5 h-5 text-rose-600 flex-shrink-0 mt-0.5" />
                    <div className="flex-1 text-sm text-rose-900 dark:text-rose-200">
                      <strong className="font-bold">Interventions prioritaires requises : </strong>
                      <span>
                        Ce véhicule a des opérations arrivées à échéance ou en retard. Veuillez planifier ou enregistrer les entretiens correspondants sans attendre.
                      </span>
                    </div>
                  </div>
                )}

                {/* Media Showcase Card in Overview */}
                {selectedVehicle.media && selectedVehicle.media.length > 0 && (
                  <div className="bg-gradient-to-r from-slate-900 via-slate-800 to-slate-900 rounded-2xl p-4 sm:p-5 text-white shadow-md border border-slate-700/60 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
                    <div className="flex items-center gap-4">
                      {selectedVehicle.media.find((m) => m.media_type === 'PHOTO') ? (
                        <div className="w-20 h-14 rounded-xl overflow-hidden bg-black shrink-0 border border-white/10 shadow">
                          <img
                            src={getAuthenticatedMediaUrl(selectedVehicle.media.find((m) => m.media_type === 'PHOTO')!.url)}
                            alt=""
                            className="w-full h-full object-cover"
                          />
                        </div>
                      ) : (
                        <div className="w-14 h-14 rounded-xl bg-blue-600/30 text-blue-400 flex items-center justify-center shrink-0">
                          <Camera className="w-7 h-7" />
                        </div>
                      )}
                      <div>
                        <div className="flex items-center gap-2">
                          <h4 className="text-sm font-bold text-white">Photos & Médias du Véhicule</h4>
                          {selectedVehicle.media.some((m) => m.is_360) && (
                            <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-purple-600 text-white">
                              360° Disponible
                            </span>
                          )}
                        </div>
                        <p className="text-xs text-slate-300 mt-0.5">
                          {selectedVehicle.media.filter((m) => m.media_type === 'PHOTO').length} photo(s) sous différents angles
                          {selectedVehicle.media.some((m) => m.media_type === 'VIDEO') ? ' • Vidéo de présentation incluse' : ''}
                        </p>
                      </div>
                    </div>

                    <button
                      type="button"
                      onClick={() => setDossierTab('media')}
                      className="px-4 py-2 rounded-xl text-xs font-semibold bg-blue-600 hover:bg-blue-500 text-white shadow-sm transition active:scale-95 shrink-0"
                    >
                      Ouvrir la galerie & vue 360°
                    </button>
                  </div>
                )}

                {/* KPI Metrics for this Vehicle */}
                <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                  <div className="bg-white dark:bg-gray-800 p-5 rounded-2xl border border-gray-100 dark:border-gray-700 shadow-sm">
                    <span className="text-xs font-semibold text-gray-500 uppercase">Compteur Actuel</span>
                    <div className="mt-2 text-2xl font-bold font-mono text-gray-900 dark:text-white flex items-center gap-1.5">
                      <Gauge className="w-6 h-6 text-emerald-600" />
                      {(selectedVehicle.current_mileage ?? 0).toLocaleString()} km
                    </div>
                    <p className="mt-1 text-xs text-gray-400">
                      {selectedVehicle.last_odometer_date
                        ? `Dernier relevé : ${formatDate(selectedVehicle.last_odometer_date)}`
                        : 'Aucun relevé enregistré'}
                    </p>
                  </div>

                  <div className="bg-white dark:bg-gray-800 p-5 rounded-2xl border border-gray-100 dark:border-gray-700 shadow-sm">
                    <span className="text-xs font-semibold text-gray-500 uppercase">Opérations Réalisées</span>
                    <div className="mt-2 text-2xl font-bold text-gray-900 dark:text-white">
                      {vehicleOperations.filter((o) => o.status === OperationStatus.COMPLETED).length}
                    </div>
                    <p className="mt-1 text-xs text-gray-400">Total interventions terminées</p>
                  </div>

                  <div className="bg-white dark:bg-gray-800 p-5 rounded-2xl border border-gray-100 dark:border-gray-700 shadow-sm">
                    <span className="text-xs font-semibold text-gray-500 uppercase">Dépenses Entretien</span>
                    <div className="mt-2 text-2xl font-bold font-mono text-gray-900 dark:text-white">
                      {formatCurrency(vehicleStats?.maintenance_cost_year || 0)}
                    </div>
                    <p className="mt-1 text-xs text-gray-400">Cumul annuel entretien</p>
                  </div>

                  <div className="bg-white dark:bg-gray-800 p-5 rounded-2xl border border-gray-100 dark:border-gray-700 shadow-sm">
                    <span className="text-xs font-semibold text-gray-500 uppercase">Coût au Kilomètre</span>
                    <div className="mt-2 text-2xl font-bold font-mono text-pesage-blue dark:text-blue-400">
                      {vehicleStats?.cost_per_km ? `${vehicleStats.cost_per_km.toFixed(2)} DH/km` : '—'}
                    </div>
                    <p className="mt-1 text-xs text-gray-400">Indicateur de rentabilité</p>
                  </div>
                </div>

                {/* Upcoming Maintenance Preview */}
                <div className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-100 dark:border-gray-700 p-6 shadow-sm">
                  <div className="flex items-center justify-between mb-4">
                    <div>
                      <h2 className="text-base font-bold text-gray-900 dark:text-white">
                        Échéances de Maintenance Préventive
                      </h2>
                      <p className="text-xs text-gray-500">
                        Calcul automatique selon les intervalles kilométriques et temporels configurés.
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => handleOpenPlanModal(selectedVehicle)}
                      className="btn-secondary px-3 py-1.5 text-xs"
                    >
                      <Plus className="w-3.5 h-3.5" />
                      <span>Ajouter une règle</span>
                    </button>
                  </div>

                  {vehicleUpcoming.length === 0 ? (
                    <div className="p-8 text-center text-gray-400 bg-gray-50 dark:bg-gray-900/50 rounded-xl space-y-3">
                      <Clock className="w-8 h-8 mx-auto opacity-40 text-pesage-blue" />
                      <p className="text-sm font-semibold text-gray-700 dark:text-gray-300">
                        Aucun plan préventif configuré pour ce véhicule.
                      </p>
                      <p className="text-xs text-gray-400 max-w-md mx-auto">
                        Configurez les intervalles (ex: vidange tous les 10 000 km) pour activer le calcul automatique des échéances.
                      </p>
                      <button
                        type="button"
                        onClick={() => handleOpenPlanModal(selectedVehicle)}
                        className="btn-primary px-4 py-2 text-xs inline-flex items-center gap-1.5"
                      >
                        <Plus className="w-4 h-4" />
                        <span>Configurer un plan préventif</span>
                      </button>
                    </div>
                  ) : (
                    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                      {vehicleUpcoming.map((item) => (
                        <div
                          key={item.plan_id}
                          className="p-4 rounded-xl border border-gray-200 dark:border-gray-700 bg-gray-50/50 dark:bg-gray-900/30 flex flex-col justify-between"
                        >
                          <div>
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-bold text-sm text-gray-900 dark:text-white">
                                {item.catalog_label}
                              </span>
                              {renderAlertBadge(item.alert_status, item.alert_status_label)}
                            </div>
                            <div className="mt-3 space-y-1.5 text-xs text-gray-600 dark:text-gray-400">
                              <div>
                                Intervalle :{' '}
                                <strong>
                                  {item.interval_km ? `${item.interval_km.toLocaleString()} km` : ''}
                                  {item.interval_km && item.interval_months ? ' / ' : ''}
                                  {item.interval_months ? `${item.interval_months} mois` : ''}
                                </strong>
                              </div>
                              {item.next_due_odometer && (
                                <div>
                                  Échéance cible :{' '}
                                  <strong className="font-mono text-gray-900 dark:text-white">
                                    {item.next_due_odometer.toLocaleString()} km
                                  </strong>
                                </div>
                              )}
                              {item.remaining_km !== null && item.remaining_km !== undefined && (
                                <div className="font-bold">
                                  {item.remaining_km >= 0 ? (
                                    <span className="text-emerald-600 dark:text-emerald-400">
                                      Reste {item.remaining_km.toLocaleString()} km
                                    </span>
                                  ) : (
                                    <span className="text-rose-600 dark:text-rose-400 font-mono">
                                      Dépassé de {Math.abs(item.remaining_km).toLocaleString()} km !
                                    </span>
                                  )}
                                </div>
                              )}
                            </div>
                          </div>

                          <div className="mt-4 pt-3 border-t border-gray-200 dark:border-gray-700 flex items-center justify-end">
                            <button
                              type="button"
                              onClick={() => handleOpenOperationModal(selectedVehicle, item.catalog_id)}
                              className="text-xs font-bold text-pesage-blue hover:underline flex items-center gap-1"
                            >
                              <span>Effectuer l'entretien</span>
                              <Wrench className="w-3.5 h-3.5" />
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Recent Operations Preview */}
                <div className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-100 dark:border-gray-700 p-6 shadow-sm">
                  <div className="flex items-center justify-between mb-4">
                    <h2 className="text-base font-bold text-gray-900 dark:text-white">
                      Dernières Interventions de Maintenance
                    </h2>
                    <button
                      type="button"
                      onClick={() => setDossierTab('history')}
                      className="text-xs font-bold text-pesage-blue hover:underline"
                    >
                      Voir tout l'historique →
                    </button>
                  </div>
                  {vehicleOperations.length === 0 ? (
                    <p className="text-xs text-gray-400 italic">Aucune opération enregistrée à ce jour.</p>
                  ) : (
                    <div className="divide-y divide-gray-100 dark:divide-gray-800">
                      {vehicleOperations.slice(0, 5).map((op) => (
                        <div key={op.id} className="py-3 flex items-center justify-between text-xs">
                          <div>
                            <span className="font-bold text-gray-900 dark:text-white block">
                              {op.operation_label}
                            </span>
                            <span className="text-gray-400">
                              {formatDate(op.operation_date)} • {op.odometer_km.toLocaleString()} km • {op.garage_name || 'Interne'}
                            </span>
                          </div>
                          <div className="text-right">
                            <span className="font-bold font-mono text-gray-900 dark:text-white block">
                              {formatCurrency(op.total_cost)}
                            </span>
                            <span className="text-[10px] text-gray-400">{OPERATION_STATUS_LABELS[op.status] || op.status}</span>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* TAB: INFOS TECHNIQUES */}
            {dossierTab === 'technical' && (
              <div className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-100 dark:border-gray-700 p-6 shadow-sm space-y-6">
                <h2 className="text-base font-bold text-gray-900 dark:text-white border-b pb-3">
                  Spécifications Techniques et Identification
                </h2>

                <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-4 text-sm">
                  <div className="p-3.5 rounded-xl bg-gray-50 dark:bg-gray-900/50 border border-gray-200 dark:border-gray-700">
                    <span className="text-xs text-gray-400 block">Immatriculation (Matricule)</span>
                    <strong className="font-mono text-gray-900 dark:text-white font-bold text-base">
                      {selectedVehicle.registration_number}
                    </strong>
                  </div>
                  <div className="p-3.5 rounded-xl bg-gray-50 dark:bg-gray-900/50 border border-gray-200 dark:border-gray-700">
                    <span className="text-xs text-gray-400 block">Marque & Modèle</span>
                    <strong className="text-gray-900 dark:text-white font-medium text-base">
                      {selectedVehicle.brand} {selectedVehicle.model}
                    </strong>
                  </div>
                  <div className="p-3.5 rounded-xl bg-gray-50 dark:bg-gray-900/50 border border-gray-200 dark:border-gray-700">
                    <span className="text-xs text-gray-400 block">Statut du Véhicule</span>
                    <div className="mt-1">
                      {renderVehicleStatusBadge(selectedVehicle.status)}
                    </div>
                  </div>
                  <div className="p-3.5 rounded-xl bg-gray-50 dark:bg-gray-900/50 border border-gray-200 dark:border-gray-700">
                    <span className="text-xs text-gray-400 block">Kilométrage Actuel</span>
                    <div className="flex items-center gap-1.5 text-emerald-600 dark:text-emerald-400 font-bold font-mono text-base mt-1">
                      <Gauge className="w-4 h-4" />
                      <span>{(selectedVehicle.current_mileage ?? 0).toLocaleString()} km</span>
                    </div>
                    <span className="text-[11px] text-gray-400 block mt-0.5">
                      Dernier relevé : {selectedVehicle.last_odometer_date ? formatDate(selectedVehicle.last_odometer_date) : 'Initial'}
                    </span>
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-6 text-sm">
                  <div>
                    <span className="text-xs text-gray-400 block">N° de Châssis / VIN</span>
                    <strong className="font-mono text-gray-900 dark:text-white font-bold">
                      {selectedVehicle.vin || '—'}
                    </strong>
                  </div>
                  <div>
                    <span className="text-xs text-gray-400 block">Type de Véhicule</span>
                    <strong className="text-gray-900 dark:text-white font-medium">
                      {selectedVehicle.vehicle_type || 'Utilitaire léger'}
                    </strong>
                  </div>
                  <div>
                    <span className="text-xs text-gray-400 block">Année de Fabrication</span>
                    <strong className="text-gray-900 dark:text-white font-medium">
                      {selectedVehicle.year || '—'}
                    </strong>
                  </div>
                  <div>
                    <span className="text-xs text-gray-400 block">Motorisation / Cylindrée</span>
                    <strong className="text-gray-900 dark:text-white font-medium">
                      {selectedVehicle.engine_capacity || '—'}
                    </strong>
                  </div>
                  <div>
                    <span className="text-xs text-gray-400 block">Carburant</span>
                    <strong className="text-gray-900 dark:text-white font-medium">
                      {FUEL_TYPE_LABELS[selectedVehicle.fuel_type] || selectedVehicle.fuel_type}
                    </strong>
                  </div>
                  <div>
                    <span className="text-xs text-gray-400 block">Capacité du Réservoir</span>
                    <strong className="text-gray-900 dark:text-white font-medium">
                      {selectedVehicle.fuel_capacity ? `${selectedVehicle.fuel_capacity} Litres` : '—'}
                    </strong>
                  </div>
                  <div>
                    <span className="text-xs text-gray-400 block">1ère Mise en Circulation</span>
                    <strong className="text-gray-900 dark:text-white font-medium">
                      {selectedVehicle.first_registration_date ? formatDate(selectedVehicle.first_registration_date) : '—'}
                    </strong>
                  </div>
                  <div>
                    <span className="text-xs text-gray-400 block">Date de Mise en Service Entreprise</span>
                    <strong className="text-gray-900 dark:text-white font-medium">
                      {selectedVehicle.date_in_service ? formatDate(selectedVehicle.date_in_service) : '—'}
                    </strong>
                  </div>
                  <div>
                    <span className="text-xs text-gray-400 block">Chauffeur Titulaire</span>
                    <strong className="text-gray-900 dark:text-white font-medium">
                      {selectedVehicle.default_driver
                        ? `${selectedVehicle.default_driver.first_name} ${selectedVehicle.default_driver.last_name}`
                        : 'Aucun chauffeur assigné'}
                    </strong>
                  </div>
                </div>

                {/* Échéances d'Entretien Préventif Validées */}
                <div className="pt-4 border-t space-y-3">
                  <div className="flex items-center justify-between">
                    <div>
                      <h3 className="text-sm font-bold text-gray-900 dark:text-white">
                        Échéances d'Entretien Préventif Configurées ({vehicleUpcoming.length})
                      </h3>
                      <p className="text-xs text-gray-500">
                        Suivi des seuils kilométriques et temporels prévus pour ce véhicule.
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => handleOpenPlanModal(selectedVehicle)}
                      className="btn-secondary px-3 py-1.5 text-xs flex items-center gap-1.5"
                    >
                      <Plus className="w-3.5 h-3.5" />
                      <span>Configurer une règle</span>
                    </button>
                  </div>

                  {vehicleUpcoming.length === 0 ? (
                    <div className="p-6 text-center text-gray-400 bg-gray-50 dark:bg-gray-900/50 rounded-xl space-y-2">
                      <Clock className="w-7 h-7 mx-auto opacity-40 text-pesage-blue" />
                      <p className="text-sm font-semibold text-gray-700 dark:text-gray-300">
                        Aucun plan préventif configuré pour ce véhicule.
                      </p>
                      <p className="text-xs text-gray-400 max-w-sm mx-auto">
                        Associez ce véhicule aux types d'intervention du catalogue pour calculer les échéances.
                      </p>
                      <button
                        type="button"
                        onClick={() => handleOpenPlanModal(selectedVehicle)}
                        className="btn-primary px-3.5 py-1.5 text-xs inline-flex items-center gap-1"
                      >
                        <Plus className="w-3.5 h-3.5" />
                        <span>Configurer un plan préventif</span>
                      </button>
                    </div>
                  ) : (
                    <div className="border border-gray-100 dark:border-gray-700 rounded-xl overflow-hidden">
                      <table className="w-full text-xs text-left">
                        <thead className="bg-gray-50 dark:bg-gray-900/50 text-gray-500 border-b">
                          <tr>
                            <th className="py-2.5 px-3">Opération</th>
                            <th className="py-2.5 px-3">Intervalle Configuré</th>
                            <th className="py-2.5 px-3">Prochaine Échéance</th>
                            <th className="py-2.5 px-3">Kilomètres Restants</th>
                            <th className="py-2.5 px-3">Jours Restants</th>
                            <th className="py-2.5 px-3">Statut</th>
                            <th className="py-2.5 px-3 text-right">Action</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-gray-100 dark:divide-gray-800">
                          {vehicleUpcoming.map((item) => (
                            <tr key={item.plan_id} className="hover:bg-gray-50 dark:hover:bg-gray-900/30">
                              <td className="py-2.5 px-3 font-semibold text-gray-900 dark:text-white">
                                {item.catalog_label}
                                <span className="block text-[10px] font-mono text-gray-400">
                                  {item.catalog_code}
                                </span>
                              </td>
                              <td className="py-2.5 px-3">
                                {item.interval_km ? `${item.interval_km.toLocaleString()} km` : ''}
                                {item.interval_km && item.interval_months ? ' / ' : ''}
                                {item.interval_months ? `${item.interval_months} mois` : ''}
                                {!item.interval_km && !item.interval_months && (
                                  <span className="italic text-gray-400">À configurer selon le véhicule</span>
                                )}
                              </td>
                              <td className="py-2.5 px-3 font-mono font-medium">
                                {item.next_due_odometer ? `${item.next_due_odometer.toLocaleString()} km` : '—'}
                                {item.next_due_date && (
                                  <span className="block text-[11px] text-gray-400 font-sans">
                                    {formatDate(item.next_due_date)}
                                  </span>
                                )}
                              </td>
                              <td className="py-2.5 px-3 font-mono font-bold">
                                {item.remaining_km !== null && item.remaining_km !== undefined ? (
                                  item.remaining_km < 0 ? (
                                    <span className="text-rose-600 dark:text-rose-400">
                                      Dépassé de {Math.abs(item.remaining_km).toLocaleString()} km
                                    </span>
                                  ) : (
                                    <span className="text-emerald-600 dark:text-emerald-400">
                                      {item.remaining_km.toLocaleString()} km
                                    </span>
                                  )
                                ) : (
                                  '—'
                                )}
                              </td>
                              <td className="py-2.5 px-3 font-mono">
                                {item.remaining_days !== null && item.remaining_days !== undefined ? (
                                  item.remaining_days < 0 ? (
                                    <span className="text-rose-600 font-bold">
                                      Dépassé ({Math.abs(item.remaining_days)} j)
                                    </span>
                                  ) : (
                                    <span>{item.remaining_days} jour(s)</span>
                                  )
                                ) : (
                                  '—'
                                )}
                              </td>
                              <td className="py-2.5 px-3">
                                {renderAlertBadge(item.alert_status, item.alert_status_label)}
                              </td>
                              <td className="py-2.5 px-3 text-right">
                                <button
                                  type="button"
                                  onClick={() => handleOpenOperationModal(selectedVehicle, item.catalog_id)}
                                  className="text-pesage-blue hover:underline font-bold text-xs inline-flex items-center gap-1"
                                >
                                  <Wrench className="w-3 h-3" />
                                  <span>Entretenir</span>
                                </button>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>

                <h3 className="text-sm font-bold text-gray-900 dark:text-white border-b pb-2 pt-4">
                  Échéances Administratives & Documents Réglementaires
                </h3>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-6 text-sm">
                  <div className="p-4 rounded-xl bg-gray-50 dark:bg-gray-900/50 border border-gray-200 dark:border-gray-700">
                    <div className="flex items-center gap-2 mb-2 text-blue-600 font-bold">
                      <Shield className="w-4 h-4" />
                      <span>Assurance Flotte</span>
                    </div>
                    <div className="text-xs text-gray-500">Date d'expiration :</div>
                    <div className="text-base font-bold text-gray-900 dark:text-white">
                      {selectedVehicle.insurance_expiry ? formatDate(selectedVehicle.insurance_expiry) : 'Non renseignée'}
                    </div>
                    {selectedVehicle.insurance_reference && (
                      <div className="text-xs text-gray-500 mt-1">Police : {selectedVehicle.insurance_reference}</div>
                    )}
                  </div>

                  <div className="p-4 rounded-xl bg-gray-50 dark:bg-gray-900/50 border border-gray-200 dark:border-gray-700">
                    <div className="flex items-center gap-2 mb-2 text-purple-600 font-bold">
                      <FileCheck className="w-4 h-4" />
                      <span>Contrôle Technique</span>
                    </div>
                    <div className="text-xs text-gray-500">Date d'expiration :</div>
                    <div className="text-base font-bold text-gray-900 dark:text-white">
                      {selectedVehicle.technical_inspection_expiry
                        ? formatDate(selectedVehicle.technical_inspection_expiry)
                        : 'Non renseignée'}
                    </div>
                  </div>

                  <div className="p-4 rounded-xl bg-gray-50 dark:bg-gray-900/50 border border-gray-200 dark:border-gray-700">
                    <div className="flex items-center gap-2 mb-2 text-emerald-600 font-bold">
                      <Calendar className="w-4 h-4" />
                      <span>Taxe / Vignette Annuelle</span>
                    </div>
                    <div className="text-xs text-gray-500">Date d'expiration :</div>
                    <div className="text-base font-bold text-gray-900 dark:text-white">
                      {selectedVehicle.tax_expiry ? formatDate(selectedVehicle.tax_expiry) : 'Non renseignée'}
                    </div>
                  </div>
                </div>

                {selectedVehicle.notes && (
                  <div className="pt-4 border-t">
                    <span className="text-xs text-gray-400 block font-bold mb-1">Notes internes</span>
                    <p className="text-xs text-gray-700 dark:text-gray-300 whitespace-pre-line bg-gray-50 dark:bg-gray-900/50 p-4 rounded-xl">
                      {selectedVehicle.notes}
                    </p>
                  </div>
                )}
              </div>
            )}

            {/* TAB: KILOMÉTRAGE */}
            {dossierTab === 'odometer' && (
              <div className="space-y-4">
                <div className="flex items-center justify-between bg-white dark:bg-gray-800 p-4 rounded-2xl border border-gray-100 dark:border-gray-700 shadow-sm">
                  <div>
                    <h2 className="text-sm font-bold text-gray-900 dark:text-white">
                      Relevés Chronologiques du Compteur
                    </h2>
                    <p className="text-xs text-gray-500">
                      Historique immuable avec piste d'audit des corrections et sources.
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleOpenOdometerModal(selectedVehicle)}
                    className="btn-primary px-3.5 py-2 text-xs"
                  >
                    <Plus className="w-4 h-4" />
                    <span>Nouveau Relevé</span>
                  </button>
                </div>

                <div className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-100 dark:border-gray-700 shadow-sm overflow-hidden">
                  <table className="w-full text-xs text-left">
                    <thead className="bg-gray-50 dark:bg-gray-900/50 text-gray-500 uppercase tracking-wider font-semibold border-b">
                      <tr>
                        <th className="py-3 px-4">Date du Relevé</th>
                        <th className="py-3 px-4">Kilométrage</th>
                        <th className="py-3 px-4">Origine / Source</th>
                        <th className="py-3 px-4">Correction ?</th>
                        <th className="py-3 px-4">Enregistré par</th>
                        <th className="py-3 px-4">Notes</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-100 dark:divide-gray-800">
                      {vehicleOdometerHistory.length === 0 ? (
                        <tr>
                          <td colSpan={6} className="py-8 text-center text-gray-400">
                            Aucun relevé kilométrique enregistré.
                          </td>
                        </tr>
                      ) : (
                        vehicleOdometerHistory.map((reading) => (
                          <tr key={reading.id} className="hover:bg-gray-50 dark:hover:bg-gray-900/30">
                            <td className="py-3 px-4 font-medium text-gray-900 dark:text-white">
                              {formatDate(reading.reading_date)}
                            </td>
                            <td className="py-3 px-4 font-mono font-bold text-emerald-600 dark:text-emerald-400">
                              {reading.odometer_km.toLocaleString()} km
                            </td>
                            <td className="py-3 px-4">
                              <span className="px-2 py-0.5 rounded text-[11px] bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300">
                                {reading.source}
                              </span>
                            </td>
                            <td className="py-3 px-4">
                              {reading.is_correction ? (
                                <span className="inline-flex items-center gap-1 text-amber-600 font-bold" title={reading.correction_reason || ''}>
                                  <AlertTriangle className="w-3.5 h-3.5" />
                                  <span>{reading.correction_reason || 'Rectifié'}</span>
                                </span>
                              ) : (
                                <span className="text-gray-400">—</span>
                              )}
                            </td>
                            <td className="py-3 px-4 text-gray-600 dark:text-gray-400">
                              {reading.recorder
                                ? `${reading.recorder.first_name} ${reading.recorder.last_name}`
                                : 'Système'}
                            </td>
                            <td className="py-3 px-4 text-gray-500 italic">
                              {reading.notes || '—'}
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {/* TAB: HISTORIQUE MAINTENANCE */}
            {dossierTab === 'history' && (
              <div className="space-y-4">
                {/* Filters */}
                <div className="bg-white dark:bg-gray-800 p-4 rounded-2xl border border-gray-100 dark:border-gray-700 shadow-sm space-y-3">
                  <div className="flex flex-col md:flex-row gap-3 items-center justify-between">
                    <div className="w-full md:w-80">
                      <SearchBar
                        value={historySearch}
                        onChange={setHistorySearch}
                        placeholder="Rechercher par libellé, garage, facture..."
                      />
                    </div>
                    <div className="flex items-center gap-2 flex-wrap w-full md:w-auto">
                      <select
                        value={historyCatalogFilter}
                        onChange={(e) => setHistoryCatalogFilter(e.target.value)}
                        className="px-3 py-1.5 rounded-xl border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-900 text-xs"
                      >
                        <option value="ALL">Tous types d'intervention</option>
                        {catalog.map((c) => (
                          <option key={c.id} value={c.id}>
                            {c.label}
                          </option>
                        ))}
                      </select>

                      <select
                        value={historyStatusFilter}
                        onChange={(e) => setHistoryStatusFilter(e.target.value)}
                        className="px-3 py-1.5 rounded-xl border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-900 text-xs"
                      >
                        <option value="ALL">Tous les statuts</option>
                        <option value="COMPLETED">Terminée</option>
                        <option value="IN_PROGRESS">En cours</option>
                        <option value="PLANNED">Planifiée</option>
                        <option value="CANCELLED">Annulée</option>
                      </select>

                      <select
                        value={historyYearFilter}
                        onChange={(e) => setHistoryYearFilter(e.target.value)}
                        className="px-3 py-1.5 rounded-xl border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-900 text-xs"
                      >
                        <option value="ALL">Toutes années</option>
                        <option value="2026">2026</option>
                        <option value="2025">2025</option>
                        <option value="2024">2024</option>
                      </select>

                      <select
                        value={historyMonthFilter}
                        onChange={(e) => setHistoryMonthFilter(e.target.value)}
                        className="px-3 py-1.5 rounded-xl border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-900 text-xs"
                      >
                        <option value="ALL">Tous mois</option>
                        {Array.from({ length: 12 }, (_, i) => i + 1).map((m) => (
                          <option key={m} value={m}>
                            Mois {m}
                          </option>
                        ))}
                      </select>

                      <button
                        type="button"
                        onClick={() => handleOpenOperationModal(selectedVehicle)}
                        className="btn-primary px-3 py-1.5 text-xs ml-auto"
                      >
                        <Plus className="w-3.5 h-3.5" />
                        <span>Nouvelle Opération</span>
                      </button>
                    </div>
                  </div>
                </div>

                {/* Operations List */}
                <div className="space-y-3">
                  {filteredDossierOperations.length === 0 ? (
                    <div className="bg-white dark:bg-gray-800 p-12 text-center text-gray-400 rounded-2xl border">
                      <Wrench className="w-8 h-8 mx-auto mb-2 opacity-40" />
                      <p className="font-semibold text-sm">Aucune opération trouvée.</p>
                      <p className="text-xs text-gray-400 mt-1">
                        Modifiez vos critères de recherche ou enregistrez une nouvelle intervention.
                      </p>
                    </div>
                  ) : (
                    filteredDossierOperations.map((op) => (
                      <div
                        key={op.id}
                        className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-100 dark:border-gray-700 p-5 shadow-sm space-y-4"
                      >
                        <div className="flex flex-col md:flex-row md:items-center justify-between gap-2 border-b pb-3">
                          <div>
                            <div className="flex items-center gap-2">
                              <span className="font-bold text-base text-gray-900 dark:text-white">
                                {op.operation_label}
                              </span>
                              <span
                                className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold ${
                                  op.status === OperationStatus.COMPLETED
                                    ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/30 dark:text-emerald-400'
                                    : op.status === OperationStatus.IN_PROGRESS
                                    ? 'bg-blue-100 text-blue-800'
                                    : 'bg-amber-100 text-amber-800'
                                }`}
                              >
                                {OPERATION_STATUS_LABELS[op.status] || op.status}
                              </span>
                            </div>
                            <div className="text-xs text-gray-500 mt-1 flex items-center gap-3">
                              <span>Date : <strong>{formatDate(op.operation_date)}</strong></span>
                              <span>•</span>
                              <span>Compteur : <strong>{op.odometer_km.toLocaleString()} km</strong></span>
                              {op.garage_name && (
                                <>
                                  <span>•</span>
                                  <span>Prestataire : <strong>{op.garage_name}</strong></span>
                                </>
                              )}
                              {op.invoice_reference && (
                                <>
                                  <span>•</span>
                                  <span>Facture : <strong>{op.invoice_reference}</strong></span>
                                </>
                              )}
                            </div>
                          </div>

                          <div className="flex items-center gap-3">
                            <div className="text-right">
                              <span className="text-xl font-bold font-mono text-gray-900 dark:text-white block">
                                {formatCurrency(op.total_cost)}
                              </span>
                              <span className="text-[11px] text-gray-400">
                                MO: {formatCurrency(op.labor_cost)} | Pièces: {formatCurrency(op.parts_cost)}
                                {op.other_cost > 0 && ` | Autre: ${formatCurrency(op.other_cost)}`}
                              </span>
                            </div>
                            <button
                              type="button"
                              onClick={() => handleOpenEditOperation(op)}
                              className="p-2 text-gray-500 hover:text-pesage-blue hover:bg-gray-100 dark:hover:bg-gray-700 rounded-xl transition-colors"
                              title="Modifier cette opération"
                            >
                              <Edit2 className="w-4 h-4" />
                            </button>
                          </div>
                        </div>

                        {/* Description & Work */}
                        {(op.work_performed || op.diagnosis || op.problem_description) && (
                          <div className="text-xs space-y-1.5 text-gray-700 dark:text-gray-300 bg-gray-50 dark:bg-gray-900/30 p-3 rounded-xl">
                            {op.problem_description && (
                              <div>
                                <strong className="text-gray-900 dark:text-white">Motif : </strong>
                                {op.problem_description}
                              </div>
                            )}
                            {op.diagnosis && (
                              <div>
                                <strong className="text-gray-900 dark:text-white">Diagnostic : </strong>
                                {op.diagnosis}
                              </div>
                            )}
                            {op.work_performed && (
                              <div>
                                <strong className="text-gray-900 dark:text-white">Travaux réalisés : </strong>
                                {op.work_performed}
                              </div>
                            )}
                          </div>
                        )}

                        {/* Parts Table */}
                        {op.parts && op.parts.length > 0 && (
                          <div className="text-xs">
                            <span className="font-bold text-gray-900 dark:text-white block mb-1.5">
                              Pièces détachées & consommables utilisés ({op.parts.length}) :
                            </span>
                            <div className="border border-gray-100 dark:border-gray-700 rounded-xl overflow-hidden">
                              <table className="w-full text-left">
                                <thead className="bg-gray-50 dark:bg-gray-900/50 text-gray-500 text-[11px]">
                                  <tr>
                                    <th className="py-2 px-3">Désignation</th>
                                    <th className="py-2 px-3">Réf</th>
                                    <th className="py-2 px-3">Unité</th>
                                    <th className="py-2 px-3 text-right">Quantité</th>
                                    <th className="py-2 px-3 text-right">Prix Unitaire</th>
                                    <th className="py-2 px-3 text-right">Total</th>
                                    <th className="py-2 px-3">Remarques</th>
                                  </tr>
                                </thead>
                                <tbody className="divide-y divide-gray-100 dark:divide-gray-800">
                                  {op.parts.map((p) => (
                                    <tr key={p.id}>
                                      <td className="py-2 px-3 font-medium text-gray-900 dark:text-white">
                                        {p.designation}
                                      </td>
                                      <td className="py-2 px-3 font-mono text-gray-400">{p.reference || '—'}</td>
                                      <td className="py-2 px-3 text-gray-500">{p.unit || 'Pièce'}</td>
                                      <td className="py-2 px-3 text-right font-mono">{p.quantity}</td>
                                      <td className="py-2 px-3 text-right font-mono">{formatCurrency(p.unit_price)}</td>
                                      <td className="py-2 px-3 text-right font-mono font-bold">
                                        {formatCurrency(p.total_price)}
                                      </td>
                                      <td className="py-2 px-3 text-gray-500 italic">{p.notes || '—'}</td>
                                    </tr>
                                  ))}
                                </tbody>
                              </table>
                            </div>
                          </div>
                        )}
                      </div>
                    ))
                  )}
                </div>
              </div>
            )}

            {/* TAB: MAINTENANCE A VENIR */}
            {dossierTab === 'upcoming' && (
              <div className="space-y-4">
                <div className="flex items-center justify-between bg-white dark:bg-gray-800 p-4 rounded-2xl border border-gray-100 dark:border-gray-700 shadow-sm">
                  <div>
                    <h2 className="text-sm font-bold text-gray-900 dark:text-white">
                      Règles de Maintenance & Prochaines Échéances ({vehicleUpcoming.length})
                    </h2>
                    <p className="text-xs text-gray-500">
                      Chaque règle calcule la prochaine échéance kilométrique et calendaire indépendamment.
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleOpenPlanModal(selectedVehicle)}
                    className="btn-primary px-3.5 py-2 text-xs flex items-center gap-1.5"
                  >
                    <Plus className="w-4 h-4" />
                    <span>Nouvelle Règle</span>
                  </button>
                </div>

                {vehicleUpcoming.length === 0 ? (
                  <div className="bg-white dark:bg-gray-800 p-12 text-center text-gray-400 rounded-2xl border space-y-3">
                    <Clock className="w-10 h-10 mx-auto opacity-30 text-pesage-blue" />
                    <p className="font-bold text-base text-gray-800 dark:text-gray-200">
                      Aucun plan préventif configuré pour ce véhicule.
                    </p>
                    <p className="text-xs text-gray-500 max-w-md mx-auto">
                      Définissez des règles de maintenance préventive (vidange, filtres, courroie, freins...) pour anticiper les interventions et calculer les prochaines échéances.
                    </p>
                    <button
                      type="button"
                      onClick={() => handleOpenPlanModal(selectedVehicle)}
                      className="btn-primary px-4 py-2 text-xs inline-flex items-center gap-1.5"
                    >
                      <Plus className="w-4 h-4" />
                      <span>Configurer un plan préventif</span>
                    </button>
                  </div>
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {vehicleUpcoming.map((plan) => (
                      <div
                        key={plan.plan_id}
                        className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-100 dark:border-gray-700 p-5 shadow-sm space-y-4"
                      >
                        <div className="flex items-center justify-between border-b pb-3">
                          <div>
                            <span className="font-bold text-base text-gray-900 dark:text-white">
                              {plan.catalog_label}
                            </span>
                            <span className="text-xs font-mono text-pesage-blue block">
                              {plan.catalog_code}
                            </span>
                          </div>
                          {renderAlertBadge(plan.alert_status, plan.alert_status_label)}
                        </div>

                        <div className="grid grid-cols-2 gap-3 text-xs">
                          <div className="p-2.5 rounded-xl bg-gray-50 dark:bg-gray-900/50">
                            <span className="text-gray-400 block text-[11px]">Intervalle km</span>
                            <strong className="text-gray-900 dark:text-white font-mono">
                              {plan.interval_km ? `${plan.interval_km.toLocaleString()} km` : 'À configurer selon le véhicule'}
                            </strong>
                          </div>
                          <div className="p-2.5 rounded-xl bg-gray-50 dark:bg-gray-900/50">
                            <span className="text-gray-400 block text-[11px]">Intervalle mois</span>
                            <strong className="text-gray-900 dark:text-white font-mono">
                              {plan.interval_months ? `${plan.interval_months} mois` : 'À configurer selon le véhicule'}
                            </strong>
                          </div>
                          <div className="p-2.5 rounded-xl bg-gray-50 dark:bg-gray-900/50">
                            <span className="text-gray-400 block text-[11px]">Dernière intervention</span>
                            <strong className="text-gray-900 dark:text-white font-mono">
                              {plan.last_service_odometer ? `${plan.last_service_odometer.toLocaleString()} km` : 'Aucune'}
                            </strong>
                          </div>
                          <div className="p-2.5 rounded-xl bg-gray-50 dark:bg-gray-900/50">
                            <span className="text-gray-400 block text-[11px]">Prochaine échéance</span>
                            <strong className="text-gray-900 dark:text-white font-mono">
                              {plan.next_due_odometer ? `${plan.next_due_odometer.toLocaleString()} km` : '—'}
                            </strong>
                          </div>
                        </div>

                        {/* Remaining Calculation Callout */}
                        <div className="p-3 rounded-xl bg-blue-50 dark:bg-blue-950/30 border border-blue-100 dark:border-blue-900/40 text-xs">
                          <div className="font-bold text-gray-900 dark:text-white mb-1">
                            Calcul en temps réel :
                          </div>
                          {plan.remaining_km !== null && plan.remaining_km !== undefined && (
                            <div className="text-xs">
                              Kilomètres restants :{' '}
                              <strong
                                className={
                                  plan.remaining_km < 0
                                    ? 'text-rose-600 font-mono'
                                    : plan.remaining_km <= 1000
                                    ? 'text-amber-600 font-mono'
                                    : 'text-emerald-600 font-mono'
                                }
                              >
                                {plan.remaining_km.toLocaleString()} km
                              </strong>
                            </div>
                          )}
                          {plan.remaining_days !== null && plan.remaining_days !== undefined && (
                            <div className="text-xs mt-0.5">
                              Jours restants :{' '}
                              <strong
                                className={
                                  plan.remaining_days < 0
                                    ? 'text-rose-600 font-mono'
                                    : 'text-gray-800 dark:text-gray-200 font-mono'
                                }
                              >
                                {plan.remaining_days} jour(s)
                              </strong>
                            </div>
                          )}
                        </div>

                        <div className="flex items-center justify-between gap-2 pt-2 border-t">
                          <div className="flex items-center gap-1.5">
                            <button
                              type="button"
                              onClick={() => {
                                const existing = vehiclePlans.find((p) => p.id === plan.plan_id);
                                handleOpenPlanModal(selectedVehicle, plan.catalog_id, existing);
                              }}
                              className="px-2.5 py-1 text-xs text-gray-600 dark:text-gray-300 hover:text-pesage-blue hover:bg-gray-100 dark:hover:bg-gray-700 rounded-lg flex items-center gap-1 transition-colors"
                              title="Modifier cette règle"
                            >
                              <Edit2 className="w-3.5 h-3.5" />
                              <span>Modifier</span>
                            </button>
                            <button
                              type="button"
                              onClick={() => handleDeletePlan(plan.plan_id)}
                              className="px-2.5 py-1 text-xs text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950/30 rounded-lg flex items-center gap-1 transition-colors"
                              title="Supprimer cette règle"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                              <span>Supprimer</span>
                            </button>
                          </div>
                          <button
                            type="button"
                            onClick={() => handleOpenOperationModal(selectedVehicle, plan.catalog_id)}
                            className="btn-primary px-3 py-1.5 text-xs flex items-center gap-1.5"
                          >
                            <Wrench className="w-3.5 h-3.5" />
                            <span>Enregistrer intervention</span>
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* TAB: PLEINS CARBURANT DU VÉHICULE */}
            {dossierTab === 'fuel' && (
              <div className="space-y-4">
                <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 bg-white dark:bg-gray-800 p-4 rounded-2xl border border-gray-100 dark:border-gray-700 shadow-sm">
                  <div>
                    <h2 className="text-sm font-bold text-gray-900 dark:text-white">
                      Historique des Pleins de Carburant ({vehicleFuelLogs.length})
                    </h2>
                    <p className="text-xs text-gray-500">
                      Suivi précis de la consommation, du kilométrage et des coûts en carburant pour ce véhicule.
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleOpenFuelModal(selectedVehicle)}
                    className="btn-primary px-3.5 py-2 text-xs flex items-center gap-1.5"
                  >
                    <Plus className="w-4 h-4" />
                    <span>Ajouter un Plein</span>
                  </button>
                </div>

                {/* KPI stats for fuel */}
                <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-4">
                  <div className="p-4 rounded-2xl bg-blue-50 dark:bg-blue-950/30 border border-blue-200 dark:border-blue-800">
                    <span className="text-xs font-semibold text-blue-800 dark:text-blue-300 uppercase">
                      Total Consommé (L)
                    </span>
                    <div className="mt-2 text-2xl font-bold font-mono text-blue-900 dark:text-blue-200">
                      {vehicleFuelLogs
                        .reduce((sum, f) => sum + (Number(f.quantity_liters ?? f.liters) || 0), 0)
                        .toLocaleString()}{' '}
                      L
                    </div>
                  </div>

                  <div className="p-4 rounded-2xl bg-emerald-50 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-800">
                    <span className="text-xs font-semibold text-emerald-800 dark:text-emerald-300 uppercase">
                      Dépenses Carburant
                    </span>
                    <div className="mt-2 text-2xl font-bold font-mono text-emerald-900 dark:text-emerald-200">
                      {formatCurrency(
                        vehicleFuelLogs.reduce((sum, f) => sum + (Number(f.total_cost) || 0), 0)
                      )}
                    </div>
                  </div>

                  <div className="p-4 rounded-2xl bg-purple-50 dark:bg-purple-950/30 border border-purple-200 dark:border-purple-800">
                    <span className="text-xs font-semibold text-purple-800 dark:text-purple-300 uppercase">
                      Prix Moyen / L
                    </span>
                    <div className="mt-2 text-2xl font-bold font-mono text-purple-900 dark:text-purple-200">
                      {vehicleFuelLogs.length > 0
                        ? (
                            vehicleFuelLogs.reduce((sum, f) => sum + Number(f.price_per_liter || 0), 0) /
                            vehicleFuelLogs.length
                          ).toFixed(2) + ' DH'
                        : '—'}
                    </div>
                  </div>

                  <div className="p-4 rounded-2xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800">
                    <span className="text-xs font-semibold text-amber-800 dark:text-amber-300 uppercase">
                      Nombre de Pleins
                    </span>
                    <div className="mt-2 text-2xl font-bold font-mono text-amber-900 dark:text-amber-200">
                      {vehicleFuelLogs.length}
                    </div>
                  </div>
                </div>

                {/* Fuel Log Table */}
                <div className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-100 dark:border-gray-700 shadow-sm overflow-hidden">
                  <table className="w-full text-xs text-left">
                    <thead className="bg-gray-50 dark:bg-gray-900/50 text-gray-500 uppercase font-semibold border-b">
                      <tr>
                        <th className="py-3 px-4">Date</th>
                        <th className="py-3 px-4 font-mono">Volume</th>
                        <th className="py-3 px-4 font-mono">Prix / L</th>
                        <th className="py-3 px-4 font-mono">Total (DH)</th>
                        <th className="py-3 px-4">Compteur</th>
                        <th className="py-3 px-4">Station</th>
                        <th className="py-3 px-4">Chauffeur</th>
                        <th className="py-3 px-4">Notes</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-100 dark:divide-gray-800">
                      {vehicleFuelLogs.length === 0 ? (
                        <tr>
                          <td colSpan={8} className="py-12 text-center text-gray-400">
                            <Fuel className="w-8 h-8 mx-auto mb-2 opacity-40 text-blue-500" />
                            <p className="font-semibold text-sm">Aucun plein de carburant enregistré.</p>
                            <p className="text-xs text-gray-400 mt-1">
                              Enregistrez chaque ravitaillement pour calculer la consommation moyenne aux 100 km.
                            </p>
                            <button
                              type="button"
                              onClick={() => handleOpenFuelModal(selectedVehicle)}
                              className="btn-primary px-3.5 py-1.5 text-xs inline-flex items-center gap-1 mt-3"
                            >
                              <Plus className="w-3.5 h-3.5" />
                              <span>Ajouter le premier plein</span>
                            </button>
                          </td>
                        </tr>
                      ) : (
                        vehicleFuelLogs.map((f) => (
                          <tr key={f.id} className="hover:bg-gray-50 dark:hover:bg-gray-900/30">
                            <td className="py-3 px-4 font-medium text-gray-900 dark:text-white">
                              {formatDate(f.date)}
                            </td>
                            <td className="py-3 px-4 font-mono font-bold text-gray-900 dark:text-white">
                              {Number(f.quantity_liters ?? f.liters).toLocaleString()} L
                            </td>
                            <td className="py-3 px-4 font-mono text-gray-500">
                              {Number(f.price_per_liter).toFixed(2)} DH
                            </td>
                            <td className="py-3 px-4 font-mono font-bold text-pesage-blue dark:text-blue-400">
                              {formatCurrency(f.total_cost)}
                            </td>
                            <td className="py-3 px-4 font-mono text-gray-700 dark:text-gray-300">
                              {f.mileage ? `${f.mileage.toLocaleString()} km` : '—'}
                            </td>
                            <td className="py-3 px-4 text-gray-600 dark:text-gray-400">
                              {f.station_name || f.station || '—'}
                            </td>
                            <td className="py-3 px-4 text-gray-600 dark:text-gray-400">
                              {f.driver ? `${f.driver.first_name} ${f.driver.last_name}` : '—'}
                            </td>
                            <td className="py-3 px-4 text-gray-400 italic">
                              {f.notes || '—'}
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {/* TAB: DEPENSES & COUTS */}
            {dossierTab === 'costs' && (
              <div className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-100 dark:border-gray-700 p-6 shadow-sm space-y-6">
                <h2 className="text-base font-bold text-gray-900 dark:text-white border-b pb-3">
                  Suivi Financier & Rentabilité du Véhicule
                </h2>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                  <div className="p-5 rounded-2xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800">
                    <span className="text-xs font-semibold text-amber-800 dark:text-amber-300 uppercase">
                      Entretien & Réparations (Mois)
                    </span>
                    <div className="mt-2 text-2xl font-bold font-mono text-amber-900 dark:text-amber-200">
                      {formatCurrency(vehicleStats?.maintenance_cost_month || 0)}
                    </div>
                    <p className="text-xs text-amber-700 dark:text-amber-400 mt-1">
                      Année : {formatCurrency(vehicleStats?.maintenance_cost_year || 0)}
                    </p>
                  </div>

                  <div className="p-5 rounded-2xl bg-blue-50 dark:bg-blue-950/30 border border-blue-200 dark:border-blue-800">
                    <span className="text-xs font-semibold text-blue-800 dark:text-blue-300 uppercase">
                      Carburant (Mois)
                    </span>
                    <div className="mt-2 text-2xl font-bold font-mono text-blue-900 dark:text-blue-200">
                      {formatCurrency(vehicleStats?.fuel_cost_month || 0)}
                    </div>
                    <p className="text-xs text-blue-700 dark:text-blue-400 mt-1">
                      Année : {formatCurrency(vehicleStats?.fuel_cost_year || 0)}
                    </p>
                  </div>

                  <div className="p-5 rounded-2xl bg-purple-50 dark:bg-purple-950/30 border border-purple-200 dark:border-purple-800">
                    <span className="text-xs font-semibold text-purple-800 dark:text-purple-300 uppercase">
                      Dépenses Totales Cumulées
                    </span>
                    <div className="mt-2 text-2xl font-bold font-mono text-purple-900 dark:text-purple-200">
                      {formatCurrency(vehicleStats?.total_vehicle_expenses || 0)}
                    </div>
                    <p className="text-xs text-purple-700 dark:text-purple-400 mt-1">
                      Coût au km : {vehicleStats?.cost_per_km ? `${vehicleStats.cost_per_km.toFixed(2)} DH/km` : '—'}
                    </p>
                  </div>
                </div>

                <div className="p-4 rounded-xl bg-gray-50 dark:bg-gray-900/50 border text-xs text-gray-500">
                  <strong className="text-gray-700 dark:text-gray-300">Règle de gestion financière :</strong> Les dépenses d'entretien et carburant sont des charges d'exploitation de la flotte interne et sont synchronisées sans double comptage avec le module Dépenses & Caisse.
                </div>
              </div>
            )}

            {/* TAB: DOCUMENTS & ATTACHMENTS */}
            {dossierTab === 'documents' && (
              <div className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-100 dark:border-gray-700 p-6 shadow-sm">
                <AttachmentsSection
                  entityType="vehicle"
                  entityId={selectedVehicle.id}
                  title="Documents & Justificatifs du Véhicule"
                  subtitle="Téléchargez la carte grise, contrat d'assurance, factures d'entretien et rapports de contrôle technique."
                  canUpload={true}
                  canDelete={true}
                />
              </div>
            )}

            {/* TAB: VEHICLE MEDIA GALLERY & 360 */}
            {dossierTab === 'media' && (
              <VehicleMediaSection
                vehicle={selectedVehicle}
                canManage={true}
                onRefreshVehicle={() => fetchVehicleDossier(selectedVehicle.id)}
              />
            )}
          </>
        )}
        </div>
      ) : (
        <>
          <PageHeader
        title="Parc Véhicules & Flotte"
        description="Gestion complète des véhicules, relevés kilométriques, entretiens préventifs et historique par matricule."
        actions={
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={handleExportFleet}
              className="btn-secondary px-3.5 py-2 text-xs"
            >
              <Download className="w-4 h-4 text-emerald-600" />
              <span>Exporter Excel</span>
            </button>
            <button
              type="button"
              onClick={() => handleOpenOdometerModal()}
              className="btn-secondary px-3.5 py-2 text-xs"
            >
              <Gauge className="w-4 h-4 text-emerald-600" />
              <span>Relever Compteur</span>
            </button>
            <button
              type="button"
              onClick={() => handleOpenOperationModal()}
              className="btn-secondary px-3.5 py-2 text-xs"
            >
              <Wrench className="w-4 h-4 text-amber-600" />
              <span>Nouvelle Opération</span>
            </button>
            <button
              type="button"
              onClick={handleOpenCreateVehicle}
              className="btn-primary px-4 py-2 text-xs"
            >
              <Plus className="w-4 h-4" />
              <span>Nouveau Véhicule</span>
            </button>
          </div>
        }
      />

      {/* Real-time Fleet Metrics Dashboard */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div className="bg-white dark:bg-gray-800 p-5 rounded-2xl border border-gray-100 dark:border-gray-700 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-gray-500">
              Total Flotte
            </span>
            <div className="p-2 rounded-xl bg-blue-50 dark:bg-blue-950/40 text-pesage-blue dark:text-blue-400">
              <Truck className="w-5 h-5" />
            </div>
          </div>
          <div className="mt-3 text-2xl font-bold text-gray-900 dark:text-white">
            {fleetStats?.total_vehicles || vehicles.length}
          </div>
          <p className="mt-1 text-xs text-gray-500">
            {fleetStats?.active_vehicles || 0} en service • {fleetStats?.in_maintenance || 0} en maintenance
          </p>
        </div>

        <div className="bg-white dark:bg-gray-800 p-5 rounded-2xl border border-gray-100 dark:border-gray-700 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-gray-500">
              Entretiens à Venir
            </span>
            <div className="p-2 rounded-xl bg-amber-50 dark:bg-amber-950/40 text-amber-600">
              <Clock className="w-5 h-5" />
            </div>
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-2xl font-bold text-amber-600 font-mono">
              {fleetStats?.maintenance_due_soon || 0}
            </span>
            <span className="text-xs text-gray-400">bientôt</span>
            {(fleetStats?.maintenance_overdue ?? 0) > 0 && (
              <span className="ml-auto text-xs px-2 py-0.5 rounded-full font-bold bg-rose-100 text-rose-800 dark:bg-rose-950/40 dark:text-rose-400">
                {fleetStats?.maintenance_overdue} en retard !
              </span>
            )}
          </div>
          <p className="mt-1 text-xs text-gray-500">Alertes sur seuils configurés</p>
        </div>

        <div className="bg-white dark:bg-gray-800 p-5 rounded-2xl border border-gray-100 dark:border-gray-700 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-gray-500">
              Entretiens du Mois
            </span>
            <div className="p-2 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 text-emerald-600">
              <Wrench className="w-5 h-5" />
            </div>
          </div>
          <div className="mt-3 text-2xl font-bold font-mono text-gray-900 dark:text-white">
            {formatCurrency(fleetStats?.maintenance_spend_this_month || 0)}
          </div>
          <p className="mt-1 text-xs text-gray-500">
            {fleetStats?.services_this_month || 0} intervention(s) réalisée(s)
          </p>
        </div>

        <div className="bg-white dark:bg-gray-800 p-5 rounded-2xl border border-gray-100 dark:border-gray-700 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-gray-500">
              Dépenses Totales Mois
            </span>
            <div className="p-2 rounded-xl bg-purple-50 dark:bg-purple-950/40 text-purple-600">
              <DollarSign className="w-5 h-5" />
            </div>
          </div>
          <div className="mt-3 text-2xl font-bold font-mono text-gray-900 dark:text-white">
            {formatCurrency(fleetStats?.total_fleet_spend_this_month || 0)}
          </div>
          <p className="mt-1 text-xs text-gray-500">
            Carburant + Entretiens cumulés
          </p>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex items-center gap-2 border-b border-gray-200 dark:border-gray-700">
        <button
          type="button"
          onClick={() => setFleetTab('vehicles')}
          className={`pb-3 px-4 text-xs font-bold transition-all border-b-2 ${
            fleetTab === 'vehicles'
              ? 'border-pesage-blue text-pesage-blue dark:border-blue-500 dark:text-blue-400'
              : 'border-transparent text-gray-500 hover:text-gray-800 dark:hover:text-gray-200'
          }`}
        >
          Parc Véhicules ({vehicles.length})
        </button>
        <button
          type="button"
          onClick={() => setFleetTab('catalog')}
          className={`pb-3 px-4 text-xs font-bold transition-all border-b-2 ${
            fleetTab === 'catalog'
              ? 'border-pesage-blue text-pesage-blue dark:border-blue-500 dark:text-blue-400'
              : 'border-transparent text-gray-500 hover:text-gray-800 dark:hover:text-gray-200'
          }`}
        >
          Catalogue des Entretiens ({catalog.length})
        </button>
        <button
          type="button"
          onClick={() => setFleetTab('fuel')}
          className={`pb-3 px-4 text-xs font-bold transition-all border-b-2 ${
            fleetTab === 'fuel'
              ? 'border-pesage-blue text-pesage-blue dark:border-blue-500 dark:text-blue-400'
              : 'border-transparent text-gray-500 hover:text-gray-800 dark:hover:text-gray-200'
          }`}
        >
          Pleins Carburant ({fuelLogs.length})
        </button>
      </div>

      {/* TAB: VEHICLES LIST */}
      {fleetTab === 'vehicles' && (
        <div className="space-y-4">
          {/* Search & Filters with Normalized Matricule Search */}
          <div className="bg-white dark:bg-gray-800 p-4 rounded-2xl border border-gray-100 dark:border-gray-700 shadow-sm flex flex-col md:flex-row gap-4 justify-between items-center">
            <div className="w-full md:w-96">
              <SearchBar
                value={searchTerm}
                onChange={setSearchTerm}
                placeholder="Rechercher par matricule, marque, modèle..."
              />
            </div>
            <div className="flex items-center gap-3 w-full md:w-auto flex-wrap">
              <select
                value={vehicleTypeFilter}
                onChange={(e) => setVehicleTypeFilter(e.target.value)}
                className="px-3.5 py-2 rounded-xl border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-900 text-xs font-medium"
              >
                <option value="ALL">Tous les types</option>
                <option value="Voiture particulière">Voiture particulière</option>
                <option value="Utilitaire léger">Utilitaire léger</option>
                <option value="Camion">Camion</option>
                <option value="Fourgonnette">Fourgonnette</option>
              </select>

              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="px-3.5 py-2 rounded-xl border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-900 text-xs font-medium"
              >
                <option value="ALL">Tous les statuts</option>
                <option value="ACTIVE">En service</option>
                <option value="IN_SERVICE">En mission</option>
                <option value="MAINTENANCE">En maintenance</option>
                <option value="DECOMMISSIONED">Réformé</option>
              </select>
            </div>
          </div>

          {/* Vehicles DataTable */}
          <div className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-100 dark:border-gray-700 shadow-sm overflow-hidden">
            <DataTable
              columns={vehicleColumns}
              data={filteredVehicles}
              isLoading={isLoading}
              keyExtractor={(v) => v.id.toString()}
              emptyTitle="Aucun véhicule ne correspond à vos critères."
            />
          </div>
        </div>
      )}

      {/* TAB: CATALOG */}
      {fleetTab === 'catalog' && (
        <div className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-100 dark:border-gray-700 p-6 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-base font-bold text-gray-900 dark:text-white">
                Catalogue Standard des Interventions
              </h2>
              <p className="text-xs text-gray-500">
                Types d'opérations réutilisables avec intervalles et seuils de pré-alerte par défaut.
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {catalog.map((entry) => (
              <div
                key={entry.id}
                className="p-4 rounded-xl border border-gray-200 dark:border-gray-700 bg-gray-50/50 dark:bg-gray-900/30"
              >
                <div className="flex items-center justify-between">
                  <span className="font-bold text-sm text-gray-900 dark:text-white">
                    {entry.label}
                  </span>
                  <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-gray-200 dark:bg-gray-700 text-gray-700 dark:text-gray-300">
                    {entry.code}
                  </span>
                </div>
                {entry.description && (
                  <p className="text-xs text-gray-500 mt-1 line-clamp-2">{entry.description}</p>
                )}
                <div className="mt-3 pt-3 border-t text-xs text-gray-600 dark:text-gray-400 space-y-1">
                  <div>
                    Intervalle défaut :{' '}
                    <strong>
                      {entry.default_interval_km ? `${entry.default_interval_km.toLocaleString()} km` : ''}
                      {entry.default_interval_km && entry.default_interval_months ? ' / ' : ''}
                      {entry.default_interval_months ? `${entry.default_interval_months} mois` : ''}
                      {!entry.default_interval_km && !entry.default_interval_months && (
                        <span className="italic text-gray-400">À configurer selon le véhicule</span>
                      )}
                    </strong>
                  </div>
                  <div>
                    Pré-alerte :{' '}
                    <strong>
                      {entry.default_alert_km ? `${entry.default_alert_km.toLocaleString()} km` : '—'}
                    </strong>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* TAB: FUEL LOGS */}
      {fleetTab === 'fuel' && (
        <div className="space-y-4">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 bg-white dark:bg-gray-800 p-4 rounded-2xl border border-gray-100 dark:border-gray-700 shadow-sm">
            <div>
              <h2 className="text-sm font-bold text-gray-900 dark:text-white">
                Gestion Globale du Carburant ({fuelLogs.length} pleins enregistrés)
              </h2>
              <p className="text-xs text-gray-500">
                Suivi des approvisionnements, stations et consommations pour l'ensemble du parc automobile.
              </p>
            </div>
            <button
              type="button"
              onClick={() => handleOpenFuelModal()}
              className="btn-primary px-3.5 py-2 text-xs flex items-center gap-1.5"
            >
              <Plus className="w-4 h-4" />
              <span>Ajouter un Plein</span>
            </button>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="p-4 rounded-2xl bg-blue-50 dark:bg-blue-950/30 border border-blue-200 dark:border-blue-800">
              <span className="text-xs font-semibold text-blue-800 dark:text-blue-300 uppercase">
                Volume Total Consommé
              </span>
              <div className="mt-1 text-2xl font-bold font-mono text-blue-900 dark:text-blue-200">
                {fuelLogs
                  .reduce((sum, f) => sum + (Number(f.quantity_liters ?? f.liters) || 0), 0)
                  .toLocaleString()}{' '}
                L
              </div>
            </div>

            <div className="p-4 rounded-2xl bg-emerald-50 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-800">
              <span className="text-xs font-semibold text-emerald-800 dark:text-emerald-300 uppercase">
                Budget Total Carburant
              </span>
              <div className="mt-1 text-2xl font-bold font-mono text-emerald-900 dark:text-emerald-200">
                {formatCurrency(
                  fuelLogs.reduce((sum, f) => sum + (Number(f.total_cost) || 0), 0)
                )}
              </div>
            </div>

            <div className="p-4 rounded-2xl bg-purple-50 dark:bg-purple-950/30 border border-purple-200 dark:border-purple-800">
              <span className="text-xs font-semibold text-purple-800 dark:text-purple-300 uppercase">
                Prix Moyen au Litre
              </span>
              <div className="mt-1 text-2xl font-bold font-mono text-purple-900 dark:text-purple-200">
                {fuelLogs.length > 0
                  ? (
                      fuelLogs.reduce((sum, f) => sum + Number(f.price_per_liter || 0), 0) /
                      fuelLogs.length
                    ).toFixed(2) + ' DH'
                  : '—'}
              </div>
            </div>
          </div>

          <div className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-100 dark:border-gray-700 shadow-sm overflow-hidden">
            <table className="w-full text-xs text-left">
              <thead className="bg-gray-50 dark:bg-gray-900/50 text-gray-500 uppercase font-semibold border-b">
                <tr>
                  <th className="py-3 px-4">Date & Véhicule</th>
                  <th className="py-3 px-4 font-mono">Volume (L)</th>
                  <th className="py-3 px-4 font-mono">Prix / L</th>
                  <th className="py-3 px-4 font-mono">Total Carburant</th>
                  <th className="py-3 px-4">Kilométrage</th>
                  <th className="py-3 px-4">Station</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100 dark:divide-gray-800">
                {fuelLogs.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="py-12 text-center text-gray-400">
                      <Fuel className="w-8 h-8 mx-auto mb-2 opacity-40 text-blue-500" />
                      <p className="font-semibold text-sm">Aucun plein de carburant enregistré.</p>
                      <button
                        type="button"
                        onClick={() => handleOpenFuelModal()}
                        className="btn-primary px-3.5 py-1.5 text-xs inline-flex items-center gap-1 mt-3"
                      >
                        <Plus className="w-3.5 h-3.5" />
                        <span>Ajouter le premier plein</span>
                      </button>
                    </td>
                  </tr>
                ) : (
                  fuelLogs.map((f) => (
                    <tr key={f.id} className="hover:bg-gray-50 dark:hover:bg-gray-900/30">
                      <td className="py-3 px-4">
                        <span className="font-bold text-gray-900 dark:text-white block">
                          {f.vehicle ? `${f.vehicle.brand} ${f.vehicle.model} (${f.vehicle.registration_number})` : `Véhicule #${f.vehicle_id}`}
                        </span>
                        <span className="text-[11px] text-gray-400">{formatDate(f.date)}</span>
                      </td>
                      <td className="py-3 px-4 font-mono font-bold text-gray-900 dark:text-white">
                        {Number(f.quantity_liters ?? f.liters).toLocaleString()} L
                      </td>
                      <td className="py-3 px-4 font-mono text-gray-500">{Number(f.price_per_liter).toFixed(2)} DH</td>
                      <td className="py-3 px-4 font-mono font-bold text-pesage-blue dark:text-blue-400">
                        {formatCurrency(f.total_cost)}
                      </td>
                      <td className="py-3 px-4 font-mono text-gray-600 dark:text-gray-400">
                        {f.mileage ? `${f.mileage.toLocaleString()} km` : '—'}
                      </td>
                      <td className="py-3 px-4 text-gray-500">{f.station_name || f.station || '—'}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
        </>
      )}

      {/* ============================================================ */}
      {/* MODAL: VEHICLE CREATE / EDIT                                  */}
      {/* ============================================================ */}
      <Modal
        isOpen={isVehicleModalOpen}
        onClose={() => setIsVehicleModalOpen(false)}
        title={editingVehicle ? `Modifier : ${editingVehicle.brand} ${editingVehicle.model}` : 'Nouveau Véhicule de Flotte'}
        maxWidth="4xl"
      >
        <form onSubmit={handleSaveVehicle} className="space-y-4 text-xs">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <FormField label="Marque *" required>
              <input
                type="text"
                required
                value={vehicleForm.brand}
                onChange={(e) => setVehicleForm((p) => ({ ...p, brand: e.target.value }))}
                placeholder="ex: Renault, Dacia, Isuzu"
                className="input-field"
              />
            </FormField>

            <FormField label="Modèle *" required>
              <input
                type="text"
                required
                value={vehicleForm.model}
                onChange={(e) => setVehicleForm((p) => ({ ...p, model: e.target.value }))}
                placeholder="ex: Kangoo, Duster, D-Max"
                className="input-field"
              />
            </FormField>

            <FormField label="Matricule (Immatriculation) *" required>
              <input
                type="text"
                required
                value={vehicleForm.registration_number}
                onChange={(e) => setVehicleForm((p) => ({ ...p, registration_number: e.target.value }))}
                placeholder="ex: 12345-A-26"
                className="input-field font-mono uppercase font-bold"
              />
            </FormField>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <FormField label="Type de Véhicule">
              <select
                value={vehicleForm.vehicle_type || 'Utilitaire léger'}
                onChange={(e) => setVehicleForm((p) => ({ ...p, vehicle_type: e.target.value }))}
                className="input-field"
              >
                <option value="Voiture particulière">Voiture particulière</option>
                <option value="Utilitaire léger">Utilitaire léger</option>
                <option value="Fourgonnette">Fourgonnette</option>
                <option value="Camion">Camion / Poids lourd</option>
                <option value="Autre">Autre</option>
              </select>
            </FormField>

            <FormField label="Statut">
              <select
                value={vehicleForm.status || VehicleStatus.ACTIVE}
                onChange={(e) => setVehicleForm((p) => ({ ...p, status: e.target.value as VehicleStatus }))}
                className="input-field"
              >
                <option value={VehicleStatus.ACTIVE}>En service (Disponible)</option>
                <option value={VehicleStatus.IN_SERVICE}>En mission</option>
                <option value={VehicleStatus.MAINTENANCE}>En maintenance</option>
                <option value={VehicleStatus.DECOMMISSIONED}>Réformé</option>
              </select>
            </FormField>

            <FormField label="Kilométrage initial (km)">
              <input
                type="number"
                min="0"
                value={vehicleForm.current_mileage || 0}
                onChange={(e) => setVehicleForm((p) => ({ ...p, current_mileage: Number(e.target.value) }))}
                className="input-field font-mono"
              />
            </FormField>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <FormField label="Type Carburant">
              <select
                value={vehicleForm.fuel_type || FuelType.DIESEL}
                onChange={(e) => setVehicleForm((p) => ({ ...p, fuel_type: e.target.value as FuelType }))}
                className="input-field"
              >
                <option value={FuelType.DIESEL}>Diesel</option>
                <option value={FuelType.GASOLINE}>Essence</option>
                <option value={FuelType.HYBRID}>Hybride</option>
                <option value={FuelType.ELECTRIC}>Électrique</option>
              </select>
            </FormField>

            <FormField label="Année">
              <input
                type="number"
                value={vehicleForm.year || new Date().getFullYear()}
                onChange={(e) => setVehicleForm((p) => ({ ...p, year: Number(e.target.value) }))}
                className="input-field"
              />
            </FormField>

            <FormField label="N° de Châssis / VIN">
              <input
                type="text"
                value={vehicleForm.vin || ''}
                onChange={(e) => setVehicleForm((p) => ({ ...p, vin: e.target.value }))}
                placeholder="17 caractères"
                className="input-field font-mono uppercase"
              />
            </FormField>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <FormField label="Chauffeur / Affectation">
              <div className="flex gap-2">
                <select
                  value={vehicleForm.default_driver_id || ''}
                  onChange={(e) =>
                    setVehicleForm((p) => ({
                      ...p,
                      default_driver_id: e.target.value ? Number(e.target.value) : null,
                    }))
                  }
                  className="input-field flex-1"
                >
                  <option value="">Aucun chauffeur assigné</option>
                  {employees.map((emp) => (
                    <option key={emp.id} value={emp.id}>
                      {emp.first_name} {emp.last_name} ({emp.job_title || 'Chauffeur'})
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  onClick={() => setIsQuickDriverModalOpen(true)}
                  className="px-3 py-2 btn-secondary whitespace-nowrap"
                  title="Créer un nouveau chauffeur dans le personnel"
                >
                  <Plus className="w-4 h-4" />
                </button>
              </div>
            </FormField>

            <FormField label="Police / Réf. Assurance">
              <input
                type="text"
                value={vehicleForm.insurance_reference || ''}
                onChange={(e) => setVehicleForm((p) => ({ ...p, insurance_reference: e.target.value }))}
                placeholder="ex: AXA-98745612"
                className="input-field"
              />
            </FormField>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <FormField label="Expiration Assurance">
              <input
                type="date"
                value={vehicleForm.insurance_expiry || ''}
                onChange={(e) => setVehicleForm((p) => ({ ...p, insurance_expiry: e.target.value }))}
                className="input-field"
              />
            </FormField>

            <FormField label="Expiration Contrôle Technique">
              <input
                type="date"
                value={vehicleForm.technical_inspection_expiry || ''}
                onChange={(e) =>
                  setVehicleForm((p) => ({ ...p, technical_inspection_expiry: e.target.value }))
                }
                className="input-field"
              />
            </FormField>

            <FormField label="Expiration Taxe / Vignette">
              <input
                type="date"
                value={vehicleForm.tax_expiry || ''}
                onChange={(e) => setVehicleForm((p) => ({ ...p, tax_expiry: e.target.value }))}
                className="input-field"
              />
            </FormField>
          </div>

          <FormField label="Remarques & Notes">
            <textarea
              rows={2}
              value={vehicleForm.notes || ''}
              onChange={(e) => setVehicleForm((p) => ({ ...p, notes: e.target.value }))}
              placeholder="Équipements particuliers, état général..."
              className="input-field"
            />
          </FormField>

          {/* Vehicle Media Section (Photos, Angles, 360, Video) */}
          <VehicleFormMediaManager
            stagedFiles={formStagedMedia}
            onStagedFilesChange={setFormStagedMedia}
            existingMedia={editingVehicle?.media || []}
            onDeleteExistingMedia={handleDeleteExistingMediaInForm}
            isEditing={Boolean(editingVehicle)}
          />

          <div className="flex justify-end gap-2 pt-3 border-t">
            <button
              type="button"
              onClick={() => setIsVehicleModalOpen(false)}
              className="btn-secondary px-4 py-2"
            >
              Annuler
            </button>
            <button type="submit" disabled={isSubmitting} className="btn-primary px-5 py-2">
              {isSubmitting ? 'Enregistrement...' : editingVehicle ? 'Mettre à jour' : 'Créer le véhicule'}
            </button>
          </div>
        </form>
      </Modal>

      {/* ============================================================ */}
      {/* MODAL: ODOMETER READING                                       */}
      {/* ============================================================ */}
      <Modal
        isOpen={isOdometerModalOpen}
        onClose={() => setIsOdometerModalOpen(false)}
        title="Enregistrer un Relevé Kilométrique"
        maxWidth="2xl"
      >
        <form onSubmit={handleSaveOdometer} className="space-y-4 text-xs">
          {!selectedVehicle && (
            <FormField label="Véhicule *" required>
              <select
                required
                value={odometerForm.vehicle_id}
                onChange={(e) => {
                  const vId = Number(e.target.value);
                  const v = vehicles.find((x) => x.id === vId);
                  setOdometerForm((p) => ({
                    ...p,
                    vehicle_id: vId,
                    odometer_km: v?.current_mileage ?? 0,
                  }));
                }}
                className="input-field font-semibold"
              >
                {vehicles.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.brand} {v.model} ({v.registration_number}) — Actuel: {(v.current_mileage ?? 0).toLocaleString()} km
                  </option>
                ))}
              </select>
            </FormField>
          )}

          <div className="grid grid-cols-2 gap-3">
            <FormField label="Date du relevé *" required>
              <input
                type="date"
                required
                value={odometerForm.reading_date}
                onChange={(e) => setOdometerForm((p) => ({ ...p, reading_date: e.target.value }))}
                className="input-field"
              />
            </FormField>

            <FormField label="Nouveau Kilométrage (km) *" required>
              <input
                type="number"
                required
                min="0"
                value={odometerForm.odometer_km}
                onChange={(e) => setOdometerForm((p) => ({ ...p, odometer_km: Number(e.target.value) }))}
                className="input-field font-mono font-bold text-emerald-600 text-sm"
              />
            </FormField>
          </div>

          <div className="p-3 rounded-xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800 space-y-2">
            <label className="flex items-center gap-2 cursor-pointer font-bold text-amber-900 dark:text-amber-200">
              <input
                type="checkbox"
                checked={odometerForm.is_correction}
                onChange={(e) => setOdometerForm((p) => ({ ...p, is_correction: e.target.checked }))}
                className="rounded text-amber-600"
              />
              <span>Correction kilométrique manuelle (en cas d'erreur de saisie antérieure)</span>
            </label>
            {odometerForm.is_correction && (
              <FormField label="Motif explicite de la correction *" required>
                <input
                  type="text"
                  required
                  value={odometerForm.correction_reason}
                  onChange={(e) => setOdometerForm((p) => ({ ...p, correction_reason: e.target.value }))}
                  placeholder="ex: Rectification d'une faute de frappe lors du plein"
                  className="input-field bg-white dark:bg-gray-900"
                />
              </FormField>
            )}
          </div>

          <FormField label="Notes">
            <input
              type="text"
              value={odometerForm.notes}
              onChange={(e) => setOdometerForm((p) => ({ ...p, notes: e.target.value }))}
              placeholder="Relevé retour de mission..."
              className="input-field"
            />
          </FormField>

          <div className="flex justify-end gap-2 pt-3 border-t">
            <button
              type="button"
              onClick={() => setIsOdometerModalOpen(false)}
              className="btn-secondary px-4 py-2"
            >
              Annuler
            </button>
            <button type="submit" disabled={isSubmitting} className="btn-primary px-5 py-2">
              {isSubmitting ? 'Enregistrement...' : 'Valider le relevé'}
            </button>
          </div>
        </form>
      </Modal>

      {/* ============================================================ */}
      {/* MODAL: MAINTENANCE PLAN                                       */}
      {/* ============================================================ */}
      <Modal
        isOpen={isPlanModalOpen}
        onClose={() => setIsPlanModalOpen(false)}
        title="Configurer une Règle de Maintenance Préventive"
        maxWidth="2xl"
      >
        <form onSubmit={handleSavePlan} className="space-y-4 text-xs">
          {!selectedVehicle && (
            <FormField label="Véhicule *" required>
              <select
                required
                value={planForm.vehicle_id}
                onChange={(e) => setPlanForm((p) => ({ ...p, vehicle_id: Number(e.target.value) }))}
                className="input-field font-semibold"
              >
                {vehicles.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.brand} {v.model} ({v.registration_number})
                  </option>
                ))}
              </select>
            </FormField>
          )}

          <FormField label="Type d'Intervention (Catalogue) *" required>
            <select
              required
              value={planForm.catalog_id}
              onChange={(e) => {
                const catId = Number(e.target.value);
                const entry = catalog.find((c) => c.id === catId);
                setPlanForm((p) => ({
                  ...p,
                  catalog_id: catId,
                  interval_km: entry?.default_interval_km ?? 10000,
                  interval_months: entry?.default_interval_months ?? 12,
                  alert_km: entry?.default_alert_km ?? 1000,
                  alert_days: entry?.default_alert_days ?? 30,
                }));
              }}
              className="input-field font-semibold"
            >
              {catalog.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.label} ({c.code})
                </option>
              ))}
            </select>
          </FormField>

          <div className="grid grid-cols-2 gap-3">
            <FormField label="Intervalle Kilométrique (km)">
              <input
                type="number"
                min="0"
                value={planForm.interval_km || ''}
                onChange={(e) =>
                  setPlanForm((p) => ({
                    ...p,
                    interval_km: e.target.value ? Number(e.target.value) : undefined,
                  }))
                }
                placeholder="ex: 10000"
                className="input-field font-mono font-bold"
              />
            </FormField>

            <FormField label="Intervalle Temporel (mois)">
              <input
                type="number"
                min="0"
                value={planForm.interval_months || ''}
                onChange={(e) =>
                  setPlanForm((p) => ({
                    ...p,
                    interval_months: e.target.value ? Number(e.target.value) : undefined,
                  }))
                }
                placeholder="ex: 12"
                className="input-field font-mono font-bold"
              />
            </FormField>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <FormField label="Seuil Pré-alerte (km)">
              <input
                type="number"
                min="0"
                value={planForm.alert_km || ''}
                onChange={(e) =>
                  setPlanForm((p) => ({
                    ...p,
                    alert_km: e.target.value ? Number(e.target.value) : undefined,
                  }))
                }
                placeholder="ex: 1000"
                className="input-field font-mono"
              />
            </FormField>

            <FormField label="Seuil Pré-alerte (jours)">
              <input
                type="number"
                min="0"
                value={planForm.alert_days || ''}
                onChange={(e) =>
                  setPlanForm((p) => ({
                    ...p,
                    alert_days: e.target.value ? Number(e.target.value) : undefined,
                  }))
                }
                placeholder="ex: 30"
                className="input-field font-mono"
              />
            </FormField>
          </div>

          <FormField label="Remarques spécifiques">
            <input
              type="text"
              value={planForm.notes || ''}
              onChange={(e) => setPlanForm((p) => ({ ...p, notes: e.target.value }))}
              placeholder="Huile synthétique 5W30 préconisée..."
              className="input-field"
            />
          </FormField>

          <div className="flex justify-end gap-2 pt-3 border-t">
            <button
              type="button"
              onClick={() => setIsPlanModalOpen(false)}
              className="btn-secondary px-4 py-2"
            >
              Annuler
            </button>
            <button type="submit" disabled={isSubmitting} className="btn-primary px-5 py-2">
              {isSubmitting ? 'Enregistrement...' : 'Enregistrer la règle'}
            </button>
          </div>
        </form>
      </Modal>

      {/* ============================================================ */}
      {/* MODAL: MAINTENANCE OPERATION (AVEC PIÈCES DÉTACHÉES)           */}
      {/* ============================================================ */}
      <Modal
        isOpen={isOperationModalOpen}
        onClose={() => setIsOperationModalOpen(false)}
        title={editingOperation ? "Modifier l'Opération de Maintenance Flotte" : "Enregistrer une Opération de Maintenance Flotte"}
        maxWidth="4xl"
      >
        <form onSubmit={handleSaveOperation} className="space-y-4 text-xs">
          <div className="max-h-[72vh] overflow-y-auto px-1 pr-2 space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              {!selectedVehicle && (
                <FormField label="Véhicule *" required>
                  <select
                    required
                    value={operationForm.vehicle_id}
                    onChange={(e) => {
                      const vId = Number(e.target.value);
                      const v = vehicles.find((x) => x.id === vId);
                      setOperationForm((p) => ({
                        ...p,
                        vehicle_id: vId,
                        odometer_km: v?.current_mileage ?? 0,
                      }));
                    }}
                    className="input-field font-semibold"
                  >
                    {vehicles.map((v) => (
                      <option key={v.id} value={v.id}>
                        {v.brand} {v.model} ({v.registration_number})
                      </option>
                    ))}
                  </select>
                </FormField>
              )}

              <FormField label="Catalogue d'intervention">
                <select
                  value={operationForm.catalog_id || ''}
                  onChange={(e) => {
                    const catId = e.target.value ? Number(e.target.value) : null;
                    const cat = catalog.find((c) => c.id === catId);
                    setOperationForm((p) => ({
                      ...p,
                      catalog_id: catId,
                      operation_label: cat ? cat.label : p.operation_label,
                    }));
                  }}
                  className="input-field"
                >
                  <option value="">Intervention libre / Réparation ponctuelle</option>
                  {catalog.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.label}
                    </option>
                  ))}
                </select>
              </FormField>

              <FormField label="Libellé de l'intervention *" required>
                <input
                  type="text"
                  required
                  value={operationForm.operation_label}
                  onChange={(e) => setOperationForm((p) => ({ ...p, operation_label: e.target.value }))}
                  placeholder="ex: Vidange moteur 10 000 km"
                  className="input-field font-bold"
                />
              </FormField>

              <FormField label="Statut de l'intervention">
                <select
                  value={operationForm.status}
                  onChange={(e) =>
                    setOperationForm((p) => ({ ...p, status: e.target.value as OperationStatus }))
                  }
                  className="input-field font-semibold text-emerald-600"
                >
                  <option value={OperationStatus.COMPLETED}>Terminée (Met à jour le plan)</option>
                  <option value={OperationStatus.IN_PROGRESS}>En cours</option>
                  <option value={OperationStatus.PLANNED}>Planifiée (Devis / RDV)</option>
                </select>
              </FormField>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <FormField label="Date de l'opération *" required>
                <input
                  type="date"
                  required
                  value={operationForm.operation_date}
                  onChange={(e) => setOperationForm((p) => ({ ...p, operation_date: e.target.value }))}
                  className="input-field"
                />
              </FormField>

              <FormField label="Kilométrage au moment de l'entretien (km) *" required>
                <input
                  type="number"
                  required
                  min="0"
                  value={operationForm.odometer_km}
                  onChange={(e) =>
                    setOperationForm((p) => ({ ...p, odometer_km: Number(e.target.value) }))
                  }
                  className="input-field font-mono font-bold text-sm"
                />
              </FormField>

              <FormField label="Garage / Prestataire">
                <input
                  type="text"
                  value={operationForm.garage_name}
                  onChange={(e) => setOperationForm((p) => ({ ...p, garage_name: e.target.value }))}
                  placeholder="ex: Atelier interne / Speedy / Concessionnaire"
                  className="input-field"
                />
              </FormField>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <FormField label="Technicien / Mécanicien">
                <input
                  type="text"
                  value={operationForm.technician_name}
                  onChange={(e) => setOperationForm((p) => ({ ...p, technician_name: e.target.value }))}
                  placeholder="ex: Karim Benali"
                  className="input-field"
                />
              </FormField>

              <FormField label="N° Facture / Reçu">
                <input
                  type="text"
                  value={operationForm.invoice_reference}
                  onChange={(e) => setOperationForm((p) => ({ ...p, invoice_reference: e.target.value }))}
                  placeholder="ex: FACT-2026-0891"
                  className="input-field"
                />
              </FormField>

              <FormField label="N° Ordre de Travail / Bon">
                <input
                  type="text"
                  value={operationForm.work_order_ref}
                  onChange={(e) => setOperationForm((p) => ({ ...p, work_order_ref: e.target.value }))}
                  placeholder="ex: OT-FLOTTE-045"
                  className="input-field"
                />
              </FormField>
            </div>

            <FormField label="Travaux Réalisés">
              <textarea
                rows={5}
                value={operationForm.work_performed}
                onChange={(e) => setOperationForm((p) => ({ ...p, work_performed: e.target.value }))}
                placeholder="Remplacement huile synthétique 5W30, remplacement filtre à huile, nettoyage filtre à air, purge liquide de frein, contrôle des niveaux et pression des pneumatiques..."
                className="input-field"
              />
            </FormField>

            {/* Consumed Parts Section - 100% Manual & Autonomous (No commercial catalogue dependency) */}
            <div className="p-3.5 rounded-xl border border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-900/40 space-y-3">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div>
                  <span className="font-bold text-gray-900 dark:text-white block">
                    Pièces & Consommables Utilisés ({operationForm.parts.length})
                  </span>
                  <span className="text-[11px] text-gray-500">
                    Saisie manuelle directe pour la flotte : désignation, unité, quantité et prix d'achat.
                  </span>
                </div>
                <button
                  type="button"
                  onClick={handleAddPartToOperation}
                  className="btn-secondary px-3 py-1.5 text-xs flex items-center gap-1.5 self-start sm:self-auto"
                >
                  <Plus className="w-3.5 h-3.5" />
                  <span>Ajouter une pièce</span>
                </button>
              </div>

              {/* Quick-add chips */}
              <div className="flex items-center gap-1.5 flex-wrap pt-1">
                <span className="text-[11px] text-gray-400 font-semibold">Ajout rapide :</span>
                {[
                  { name: 'Huile moteur 5W30', unit: 'Litre', qty: 5 },
                  { name: 'Filtre à huile', unit: 'Pièce', qty: 1 },
                  { name: 'Filtre à air', unit: 'Pièce', qty: 1 },
                  { name: 'Filtre à carburant', unit: 'Pièce', qty: 1 },
                  { name: 'Liquide de refroidissement', unit: 'Litre', qty: 2 },
                  { name: 'Plaquettes de frein (Jeu)', unit: 'Jeu', qty: 1 },
                  { name: 'Batterie 12V', unit: 'Pièce', qty: 1 },
                  { name: 'Pneumatique', unit: 'Pièce', qty: 2 },
                  { name: 'Autre pièce', unit: 'Pièce', qty: 1 },
                ].map((chip) => (
                  <button
                    key={chip.name}
                    type="button"
                    onClick={() => handleQuickAddPart(chip.name, chip.unit, chip.qty)}
                    className="px-2 py-0.5 rounded-lg text-[10px] font-semibold bg-gray-200/70 hover:bg-pesage-blue hover:text-white dark:bg-gray-700 dark:hover:bg-blue-600 transition-colors"
                  >
                    + {chip.name}
                  </button>
                ))}
              </div>

              {operationForm.parts.length === 0 ? (
                <p className="text-[11px] text-gray-400 italic py-2">
                  Aucune pièce détachée enregistrée. Cliquez sur « Ajouter une pièce » ou sur les suggestions rapides ci-dessus.
                </p>
              ) : (
                <div className="space-y-2.5">
                  {operationForm.parts.map((part, index) => (
                    <div
                      key={index}
                      className="bg-white dark:bg-gray-800 p-3 rounded-xl border border-gray-200 dark:border-gray-700 shadow-sm space-y-2"
                    >
                      <div className="grid grid-cols-1 md:grid-cols-12 gap-2 items-center">
                        <div className="md:col-span-4">
                          <label className="text-[10px] text-gray-400 block mb-0.5">Désignation *</label>
                          <input
                            type="text"
                            required
                            value={part.designation}
                            onChange={(e) =>
                              handleUpdatePartInOperation(index, { designation: e.target.value })
                            }
                            placeholder="ex: Filtre à huile Purflux"
                            className="input-field text-xs font-medium"
                          />
                        </div>

                        <div className="md:col-span-2">
                          <label className="text-[10px] text-gray-400 block mb-0.5">Unité</label>
                          <select
                            value={part.unit || 'Pièce'}
                            onChange={(e) =>
                              handleUpdatePartInOperation(index, { unit: e.target.value })
                            }
                            className="input-field text-xs"
                          >
                            <option value="Pièce">Pièce</option>
                            <option value="Litre">Litre</option>
                            <option value="Jeu">Jeu</option>
                            <option value="Bidon">Bidon</option>
                            <option value="Unité">Unité</option>
                            <option value="Pack">Pack</option>
                            <option value="Autre">Autre</option>
                          </select>
                        </div>

                        <div className="md:col-span-2">
                          <label className="text-[10px] text-gray-400 block mb-0.5">Quantité *</label>
                          <input
                            type="number"
                            min="0.1"
                            step="any"
                            required
                            value={part.quantity}
                            onChange={(e) =>
                              handleUpdatePartInOperation(index, { quantity: Number(e.target.value) })
                            }
                            className="input-field text-xs font-mono font-bold text-center"
                          />
                        </div>

                        <div className="md:col-span-2">
                          <label className="text-[10px] text-gray-400 block mb-0.5">P.U. en DH *</label>
                          <input
                            type="number"
                            min="0"
                            step="0.01"
                            required
                            value={part.unit_price}
                            onChange={(e) =>
                              handleUpdatePartInOperation(index, {
                                unit_price: Number(e.target.value),
                              })
                            }
                            placeholder="0.00"
                            className="input-field text-xs font-mono font-bold text-right"
                          />
                        </div>

                        <div className="md:col-span-2 text-right">
                          <label className="text-[10px] text-gray-400 block mb-0.5">Total Ligne</label>
                          <div className="flex items-center justify-end gap-1.5">
                            <span className="font-mono font-bold text-xs text-gray-900 dark:text-white py-1 px-2 bg-gray-50 dark:bg-gray-900/50 rounded-lg border border-gray-200 dark:border-gray-700">
                              {roundDecimal(
                                (Number(part.quantity) || 0) * (Number(part.unit_price) || 0)
                              ).toFixed(2)}{' '}
                              DH
                            </span>
                            <button
                              type="button"
                              onClick={() => handleRemovePartFromOperation(index)}
                              className="p-1 text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950/30 rounded-lg transition-colors"
                              title="Supprimer la ligne"
                            >
                              <Trash2 className="w-4 h-4" />
                            </button>
                          </div>
                        </div>
                      </div>

                      {/* Optional Reference and Notes row */}
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-2 pt-1 border-t border-gray-100 dark:border-gray-700/60">
                        <input
                          type="text"
                          value={part.reference || ''}
                          onChange={(e) =>
                            handleUpdatePartInOperation(index, { reference: e.target.value })
                          }
                          placeholder="Réf OEM / Fabricant (optionnel)"
                          className="input-field text-[11px] font-mono"
                        />
                        <input
                          type="text"
                          value={part.notes || ''}
                          onChange={(e) =>
                            handleUpdatePartInOperation(index, { notes: e.target.value })
                          }
                          placeholder="Remarques (ex: Garantie 1 an, Fournisseur...)"
                          className="input-field text-[11px]"
                        />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Cost breakdown */}
            <div className="p-4 rounded-xl bg-gray-100 dark:bg-gray-800 border flex flex-col md:flex-row md:items-center justify-between gap-4">
              <div className="flex items-center gap-4 flex-wrap">
                <div>
                  <span className="text-[11px] text-gray-500 block mb-0.5">Main d'œuvre (DH)</span>
                  <input
                    type="number"
                    min="0"
                    step="0.01"
                    value={operationForm.labor_cost}
                    onChange={(e) =>
                      setOperationForm((p) => ({ ...p, labor_cost: Number(e.target.value) }))
                    }
                    className="input-field w-28 font-mono font-bold"
                  />
                </div>

                <div>
                  <span className="text-[11px] text-gray-500 block mb-0.5">Autres Frais (DH)</span>
                  <input
                    type="number"
                    min="0"
                    step="0.01"
                    value={operationForm.other_cost}
                    onChange={(e) =>
                      setOperationForm((p) => ({ ...p, other_cost: Number(e.target.value) }))
                    }
                    className="input-field w-28 font-mono font-bold"
                  />
                </div>

                <div>
                  <span className="text-[11px] text-gray-500 block mb-0.5">Total Pièces (calculé)</span>
                  <span className="font-mono font-bold text-gray-900 dark:text-white text-base">
                    {formatCurrency(partsTotalCost)}
                  </span>
                </div>
              </div>

              <div className="text-right border-t md:border-t-0 md:border-l pl-4 pt-2 md:pt-0">
                <span className="text-xs font-bold uppercase text-gray-500 block">Total Opération</span>
                <span className="text-xl font-bold font-mono text-pesage-blue dark:text-blue-400">
                  {formatCurrency(operationGrandTotal)}
                </span>
              </div>
            </div>

            <FormField label="Remarques / Notes complémentaires">
              <textarea
                rows={3}
                value={operationForm.notes}
                onChange={(e) => setOperationForm((p) => ({ ...p, notes: e.target.value }))}
                placeholder="Observations d'atelier, prochaines recommandations..."
                className="input-field"
              />
            </FormField>
          </div>

          <div className="flex justify-end gap-2 pt-3 border-t">
            <button
              type="button"
              onClick={() => setIsOperationModalOpen(false)}
              className="btn-secondary px-4 py-2"
            >
              Annuler
            </button>
            <button type="submit" disabled={isSubmitting} className="btn-primary px-5 py-2">
              {isSubmitting
                ? 'Enregistrement...'
                : editingOperation
                ? "Mettre à jour l'opération"
                : "Enregistrer l'opération"}
            </button>
          </div>
        </form>
      </Modal>

      {/* ============================================================ */}
      {/* MODAL: AJOUTER UN PLEIN DE CARBURANT                          */}
      {/* ============================================================ */}
      <Modal
        isOpen={isFuelModalOpen}
        onClose={() => setIsFuelModalOpen(false)}
        title="Enregistrer un Plein de Carburant"
        maxWidth="2xl"
      >
        <form onSubmit={handleSaveFuel} className="space-y-4 text-xs">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {!selectedVehicle && (
              <FormField label="Véhicule *" required>
                <select
                  required
                  value={fuelForm.vehicle_id}
                  onChange={(e) => {
                    const vId = Number(e.target.value);
                    const v = vehicles.find((x) => x.id === vId);
                    setFuelForm((p) => ({
                      ...p,
                      vehicle_id: vId,
                      mileage: v?.current_mileage ?? 0,
                      fuel_type: v?.fuel_type || FuelType.DIESEL,
                      driver_id: v?.default_driver_id || null,
                    }));
                  }}
                  className="input-field font-semibold"
                >
                  <option value="">Sélectionner un véhicule...</option>
                  {vehicles.map((v) => (
                    <option key={v.id} value={v.id}>
                      {v.brand} {v.model} ({v.registration_number})
                    </option>
                  ))}
                </select>
              </FormField>
            )}

            <FormField label="Date du plein *" required>
              <input
                type="date"
                required
                value={fuelForm.date}
                onChange={(e) => setFuelForm((p) => ({ ...p, date: e.target.value }))}
                className="input-field"
              />
            </FormField>

            <FormField label="Type de carburant">
              <select
                value={fuelForm.fuel_type || FuelType.DIESEL}
                onChange={(e) => setFuelForm((p) => ({ ...p, fuel_type: e.target.value as FuelType }))}
                className="input-field"
              >
                <option value={FuelType.DIESEL}>Gasoil / Diesel</option>
                <option value={FuelType.GASOLINE}>Essence Sans Plomb</option>
                <option value={FuelType.HYBRID}>Hybride</option>
                <option value={FuelType.ELECTRIC}>Électrique</option>
              </select>
            </FormField>

            <FormField label="Kilométrage au compteur (km)">
              <input
                type="number"
                min="0"
                value={fuelForm.mileage || ''}
                onChange={(e) => setFuelForm((p) => ({ ...p, mileage: Number(e.target.value) }))}
                placeholder="ex: 124500"
                className="input-field font-mono font-bold"
              />
            </FormField>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-3 p-3 rounded-xl bg-blue-50/60 dark:bg-blue-950/20 border border-blue-100 dark:border-blue-900/40">
            <FormField label="Volume en litres (L) *" required>
              <input
                type="number"
                step="0.01"
                min="0.1"
                required
                value={fuelForm.quantity_liters || fuelForm.liters || ''}
                onChange={(e) => {
                  const val = Number(e.target.value);
                  setFuelForm((p) => ({ ...p, liters: val, quantity_liters: val }));
                }}
                placeholder="50"
                className="input-field font-mono font-bold text-base"
              />
            </FormField>

            <FormField label="Prix au litre (DH) *" required>
              <input
                type="number"
                step="0.01"
                min="0"
                required
                value={fuelForm.price_per_liter || ''}
                onChange={(e) =>
                  setFuelForm((p) => ({ ...p, price_per_liter: Number(e.target.value) }))
                }
                placeholder="13.50"
                className="input-field font-mono font-bold text-base"
              />
            </FormField>

            <div>
              <span className="text-[11px] text-gray-500 font-semibold block mb-1">Total Carburant</span>
              <div className="h-10 flex items-center px-3 rounded-xl bg-white dark:bg-gray-800 border font-mono font-bold text-pesage-blue dark:text-blue-400 text-lg shadow-inner">
                {roundDecimal(
                  (Number(fuelForm.quantity_liters || fuelForm.liters) || 0) *
                  (Number(fuelForm.price_per_liter) || 0)
                ).toFixed(2)}{' '}
                DH
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <FormField label="Station Service / Enseigne">
              <input
                type="text"
                value={fuelForm.station_name || fuelForm.station || ''}
                onChange={(e) =>
                  setFuelForm((p) => ({ ...p, station_name: e.target.value, station: e.target.value }))
                }
                placeholder="ex: Afriquia Rocade Sud, Total Guéliz, Shell..."
                className="input-field"
              />
            </FormField>

            <FormField label="Chauffeur">
              <select
                value={fuelForm.driver_id || ''}
                onChange={(e) =>
                  setFuelForm((p) => ({
                    ...p,
                    driver_id: e.target.value ? Number(e.target.value) : null,
                  }))
                }
                className="input-field"
              >
                <option value="">Non renseigné / Chauffeur habituel</option>
                {employees.map((emp) => (
                  <option key={emp.id} value={emp.id}>
                    {emp.first_name} {emp.last_name} ({emp.job_title})
                  </option>
                ))}
              </select>
            </FormField>
          </div>

          <FormField label="Notes / Référence ticket">
            <textarea
              rows={2}
              value={fuelForm.notes || ''}
              onChange={(e) => setFuelForm((p) => ({ ...p, notes: e.target.value }))}
              placeholder="N° ticket, moyen de paiement (Carte carburant / Espèces), observations..."
              className="input-field"
            />
          </FormField>

          <div className="flex justify-end gap-2 pt-3 border-t">
            <button
              type="button"
              onClick={() => setIsFuelModalOpen(false)}
              className="btn-secondary px-4 py-2"
            >
              Annuler
            </button>
            <button type="submit" disabled={isSubmitting} className="btn-primary px-5 py-2">
              {isSubmitting ? 'Enregistrement...' : 'Enregistrer le Plein'}
            </button>
          </div>
        </form>
      </Modal>

      {/* ============================================================ */}
      {/* MODAL: QUICK CHAUFFEUR                                        */}
      {/* ============================================================ */}
      <Modal
        isOpen={isQuickDriverModalOpen}
        onClose={() => setIsQuickDriverModalOpen(false)}
        title="Ajout Rapide d'un Chauffeur"
        maxWidth="md"
      >
        <form onSubmit={handleQuickCreateDriver} className="space-y-3 text-xs">
          <FormField label="Prénom *" required>
            <input
              type="text"
              required
              value={quickDriverForm.first_name}
              onChange={(e) => setQuickDriverForm((p) => ({ ...p, first_name: e.target.value }))}
              placeholder="ex: Rachid"
              className="input-field"
            />
          </FormField>

          <FormField label="Nom *" required>
            <input
              type="text"
              required
              value={quickDriverForm.last_name}
              onChange={(e) => setQuickDriverForm((p) => ({ ...p, last_name: e.target.value }))}
              placeholder="ex: El Idrissi"
              className="input-field"
            />
          </FormField>

          <FormField label="Téléphone">
            <input
              type="text"
              value={quickDriverForm.phone}
              onChange={(e) => setQuickDriverForm((p) => ({ ...p, phone: e.target.value }))}
              placeholder="06..."
              className="input-field"
            />
          </FormField>

          <div className="flex justify-end gap-2 pt-2 border-t">
            <button
              type="button"
              onClick={() => setIsQuickDriverModalOpen(false)}
              className="btn-secondary px-3 py-1.5"
            >
              Annuler
            </button>
            <button type="submit" disabled={isSubmitting} className="btn-primary px-4 py-1.5">
              {isSubmitting ? 'Création...' : 'Créer le chauffeur'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
