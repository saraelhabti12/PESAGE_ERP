import React, { useState, useEffect, useMemo, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { api, getApiErrorMessage } from '@/lib/api';
import {
  PlanningEvent,
  PlanningEventCreate,
  PlanningEventUpdate,
  PlanningCategory,
  PlanningPriority,
  PlanningStatus,
  PlanningStats,
  PlanningRule,
  PlanningSyncResponse,
} from '@/types/planning';
import { useNotification } from '@/context/NotificationContext';
import { useAuth } from '@/context/AuthContext';
import { PageHeader } from '@/components/ui/PageHeader';
import { Modal } from '@/components/ui/Modal';
import { FormField } from '@/components/ui/FormField';
import { Button } from '@/components/ui/Button';
import { ConfirmDialog } from '@/components/ui/ConfirmDialog';
import {
  Calendar,
  CalendarDays,
  Clock,
  AlertTriangle,
  CheckCircle2,
  RefreshCw,
  Plus,
  Filter,
  Search,
  Sliders,
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  Edit2,
  Trash2,
  User,
  Tag,
  Layers,
  ArrowRight,
  Check,
  AlertCircle,
  Wrench,
  ShoppingCart,
  ShoppingBag,
  Truck,
  Boxes,
  Shield,
  X,
} from 'lucide-react';

type ViewMode = 'month' | 'week' | 'day' | 'agenda';

interface UserOption {
  id: number;
  first_name: string;
  last_name: string;
  email: string;
}

const CATEGORY_LABELS: Record<PlanningCategory, { label: string; color: string; bg: string; icon: React.ElementType }> = {
  COMMERCIAL: { label: 'Commercial', color: 'text-blue-600 dark:text-blue-400', bg: 'bg-blue-50 dark:bg-blue-900/30 border-blue-200 dark:border-blue-800', icon: ShoppingCart },
  ACHAT: { label: 'Achats', color: 'text-amber-600 dark:text-amber-400', bg: 'bg-amber-50 dark:bg-amber-900/30 border-amber-200 dark:border-amber-800', icon: ShoppingBag },
  MAINTENANCE: { label: 'SAV & Interventions', color: 'text-purple-600 dark:text-purple-400', bg: 'bg-purple-50 dark:bg-purple-900/30 border-purple-200 dark:border-purple-800', icon: Wrench },
  FLOTTE: { label: 'Flotte & Véhicules', color: 'text-indigo-600 dark:text-indigo-400', bg: 'bg-indigo-50 dark:bg-indigo-900/30 border-indigo-200 dark:border-indigo-800', icon: Truck },
  STOCK: { label: 'Stock & Dépôt', color: 'text-rose-600 dark:text-rose-400', bg: 'bg-rose-50 dark:bg-rose-900/30 border-rose-200 dark:border-rose-800', icon: Boxes },
  ADMINISTRATIF: { label: 'Administratif', color: 'text-slate-600 dark:text-slate-400', bg: 'bg-slate-50 dark:bg-slate-800 border-slate-200 dark:border-slate-700', icon: Shield },
  AUTRE: { label: 'Autre', color: 'text-gray-600 dark:text-gray-400', bg: 'bg-gray-50 dark:bg-gray-800 border-gray-200 dark:border-gray-700', icon: Tag },
};

const PRIORITY_LABELS: Record<PlanningPriority, { label: string; badge: string }> = {
  LOW: { label: 'Basse', badge: 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 border-slate-200 dark:border-slate-700' },
  NORMAL: { label: 'Normale', badge: 'bg-blue-100 dark:bg-blue-900/40 text-blue-800 dark:text-blue-300 border-blue-200 dark:border-blue-700' },
  HIGH: { label: 'Haute', badge: 'bg-amber-100 dark:bg-amber-900/40 text-amber-800 dark:text-amber-300 border-amber-200 dark:border-amber-700' },
  URGENT: { label: 'Urgente', badge: 'bg-red-100 dark:bg-red-900/40 text-red-800 dark:text-red-300 border-red-300 dark:border-red-700' },
};

const STATUS_LABELS: Record<PlanningStatus, { label: string; badge: string }> = {
  TODO: { label: 'À faire', badge: 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300' },
  IN_PROGRESS: { label: 'En cours', badge: 'bg-blue-100 dark:bg-blue-900/40 text-blue-800 dark:text-blue-300' },
  COMPLETED: { label: 'Terminé', badge: 'bg-emerald-100 dark:bg-emerald-900/40 text-emerald-800 dark:text-emerald-300' },
  POSTPONED: { label: 'Reporté', badge: 'bg-purple-100 dark:bg-purple-900/40 text-purple-800 dark:text-purple-300' },
  CANCELLED: { label: 'Annulé', badge: 'bg-rose-100 dark:bg-rose-900/40 text-rose-800 dark:text-rose-300' },
};

const REMINDER_OPTIONS = [
  { value: 0, label: 'Aucun' },
  { value: 15, label: '15 minutes avant' },
  { value: 30, label: '30 minutes avant' },
  { value: 60, label: '1 heure avant' },
  { value: 120, label: '2 heures avant' },
  { value: 1440, label: '1 jour avant' },
  { value: 2880, label: '2 jours avant' },
  { value: 10080, label: '1 semaine avant' },
];

export const PlanningPage: React.FC = () => {
  const navigate = useNavigate();
  const { showSuccess, showError } = useNotification();

  // Permissions: `planning.manage` (or ADMIN) may create/modify; `planning.view` alone is read-only.
  // The backend enforces the same rules and scopes the returned events to the account.
  const { can } = useAuth();
  const canManage = can(['planning.manage']);
  const canListUsers = can(['users.view']);

  // State: Data
  const [events, setEvents] = useState<PlanningEvent[]>([]);
  const [stats, setStats] = useState<PlanningStats | null>(null);
  const [rules, setRules] = useState<PlanningRule[]>([]);
  const [users, setUsers] = useState<UserOption[]>([]);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isSyncing, setIsSyncing] = useState<boolean>(false);

  // State: View & Date navigation
  const [currentDate, setCurrentDate] = useState<Date>(new Date());
  const [viewMode, setViewMode] = useState<ViewMode>('month');

  // State: Filters
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [filterCategory, setFilterCategory] = useState<string>('ALL');
  const [filterPriority, setFilterPriority] = useState<string>('ALL');
  const [filterStatus, setFilterStatus] = useState<string>('ALL');
  const [filterOrigin, setFilterOrigin] = useState<string>('ALL'); // 'ALL' | 'AUTO' | 'MANUAL'
  const [onlyOverdue, setOnlyOverdue] = useState<boolean>(false);

  // State: Modals
  const [isEventModalOpen, setIsEventModalOpen] = useState<boolean>(false);
  const [isRulesModalOpen, setIsRulesModalOpen] = useState<boolean>(false);
  const [isRescheduleModalOpen, setIsRescheduleModalOpen] = useState<boolean>(false);
  const [eventToDelete, setEventToDelete] = useState<PlanningEvent | null>(null);
  const [selectedEvent, setSelectedEvent] = useState<PlanningEvent | null>(null);

  // State: Form (Create/Edit)
  const [formData, setFormData] = useState<{
    title: string;
    description: string;
    category: PlanningCategory;
    priority: PlanningPriority;
    status: PlanningStatus;
    start_date: string;
    end_date: string;
    all_day: boolean;
    reminder_minutes: number;
    assigned_to: number | '';
    notes: string;
  }>({
    title: '',
    description: '',
    category: 'ADMINISTRATIF',
    priority: 'NORMAL',
    status: 'TODO',
    start_date: new Date().toISOString().slice(0, 16),
    end_date: '',
    all_day: false,
    reminder_minutes: 0,
    assigned_to: '',
    notes: '',
  });

  // State: Reschedule form
  const [rescheduleDate, setRescheduleDate] = useState<string>('');
  const [rescheduleReason, setRescheduleReason] = useState<string>('');

  // ---------------------------------------------------------------------------
  // Load Initial Data
  // ---------------------------------------------------------------------------
  const fetchData = useCallback(async () => {
    setIsLoading(true);
    try {
      const [eventsRes, statsRes, rulesRes, usersRes] = await Promise.all([
        api.get<PlanningEvent[]>('/api/v1/planning/events'),
        api.get<PlanningStats>('/api/v1/planning/stats'),
        api.get<PlanningRule[]>('/api/v1/planning/rules'),
        canListUsers
          ? api.get<any>('/api/v1/users').catch(() => ({ data: [] }))
          : Promise.resolve({ data: [] as any[] }),
      ]);

      setEvents(eventsRes.data || []);
      setStats(statsRes.data || null);
      setRules(rulesRes.data || []);

      const userData = Array.isArray(usersRes.data)
        ? usersRes.data
        : usersRes.data?.items || [];
      setUsers(userData);
    } catch (err) {
      showError(getApiErrorMessage(err, 'Erreur lors du chargement du planning'));
    } finally {
      setIsLoading(false);
    }
  }, [showError, canListUsers]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  // ---------------------------------------------------------------------------
  // Synchronize ERP
  // ---------------------------------------------------------------------------
  const handleSyncERP = async () => {
    if (!canManage) return;
    setIsSyncing(true);
    try {
      const res = await api.post<PlanningSyncResponse>('/api/v1/planning/sync');
      const data = res.data;
      showSuccess(
        `Synchronisation réussie : ${data.created_count} événements générés, ${data.updated_count} mis à jour.`
      );
      await fetchData();
    } catch (err) {
      showError(getApiErrorMessage(err, 'Erreur lors de la synchronisation'));
    } finally {
      setIsSyncing(false);
    }
  };

  // ---------------------------------------------------------------------------
  // Event Operations (CRUD + Status + Reschedule)
  // ---------------------------------------------------------------------------
  const handleOpenCreateModal = (prefilledDate?: Date) => {
    if (!canManage) return;
    setSelectedEvent(null);
    const dateStr = prefilledDate
      ? prefilledDate.toISOString().slice(0, 16)
      : new Date().toISOString().slice(0, 16);
    setFormData({
      title: '',
      description: '',
      category: 'ADMINISTRATIF',
      priority: 'NORMAL',
      status: 'TODO',
      start_date: dateStr,
      end_date: '',
      all_day: false,
      reminder_minutes: 0,
      assigned_to: '',
      notes: '',
    });
    setIsEventModalOpen(true);
  };

  const handleOpenEditModal = (evt: PlanningEvent) => {
    setSelectedEvent(evt);
    setFormData({
      title: evt.title,
      description: evt.description || '',
      category: evt.category,
      priority: evt.priority,
      status: evt.status,
      start_date: evt.start_date ? new Date(evt.start_date).toISOString().slice(0, 16) : '',
      end_date: evt.end_date ? new Date(evt.end_date).toISOString().slice(0, 16) : '',
      all_day: evt.all_day,
      reminder_minutes: evt.reminder_minutes ?? 0,
      assigned_to: evt.assigned_to ?? '',
      notes: evt.notes || '',
    });
    setIsEventModalOpen(true);
  };

  const handleSaveEvent = async (e: React.FormEvent) => {
    if (!canManage) {
      e.preventDefault();
      return;
    }
    e.preventDefault();
    if (!formData.title.trim()) {
      showError('Le titre de l’événement est requis.');
      return;
    }

    try {
      const payload: PlanningEventCreate | PlanningEventUpdate = {
        title: formData.title.trim(),
        description: formData.description.trim() || null,
        category: formData.category,
        priority: formData.priority,
        status: formData.status,
        start_date: new Date(formData.start_date).toISOString(),
        end_date: formData.end_date ? new Date(formData.end_date).toISOString() : null,
        all_day: formData.all_day,
        reminder_minutes: Number(formData.reminder_minutes) || null,
        assigned_to: formData.assigned_to ? Number(formData.assigned_to) : null,
        notes: formData.notes.trim() || null,
      };

      if (selectedEvent) {
        await api.put(`/api/v1/planning/events/${selectedEvent.id}`, payload);
        showSuccess('Événement mis à jour avec succès.');
      } else {
        await api.post('/api/v1/planning/events', payload);
        showSuccess('Événement créé avec succès.');
      }

      setIsEventModalOpen(false);
      await fetchData();
    } catch (err) {
      showError(getApiErrorMessage(err, 'Erreur lors de l’enregistrement'));
    }
  };

  const handleToggleComplete = async (evt: PlanningEvent) => {
    if (!canManage) return;
    try {
      if (evt.status === 'COMPLETED') {
        await api.put(`/api/v1/planning/events/${evt.id}`, { status: 'TODO' });
        showSuccess('Événement marqué comme à faire.');
      } else {
        await api.post(`/api/v1/planning/events/${evt.id}/complete`);
        showSuccess('Événement marqué comme terminé.');
      }
      await fetchData();
    } catch (err) {
      showError(getApiErrorMessage(err, 'Erreur lors de la mise à jour'));
    }
  };

  const handleOpenRescheduleModal = (evt: PlanningEvent) => {
    if (!canManage) return;
    setSelectedEvent(evt);
    setRescheduleDate(new Date(evt.start_date).toISOString().slice(0, 16));
    setRescheduleReason('');
    setIsRescheduleModalOpen(true);
  };

  const handleConfirmReschedule = async () => {
    if (!selectedEvent || !rescheduleDate) return;
    try {
      await api.post(`/api/v1/planning/events/${selectedEvent.id}/reschedule`, {
        new_start_date: new Date(rescheduleDate).toISOString(),
        reason: rescheduleReason.trim() || undefined,
      });
      showSuccess('Événement reporté avec succès.');
      setIsRescheduleModalOpen(false);
      await fetchData();
    } catch (err) {
      showError(getApiErrorMessage(err, 'Erreur lors du report'));
    }
  };

  const handleDeleteEvent = async () => {
    if (!eventToDelete) return;
    try {
      await api.delete(`/api/v1/planning/events/${eventToDelete.id}`);
      showSuccess('Événement supprimé avec succès.');
      setEventToDelete(null);
      await fetchData();
    } catch (err) {
      showError(getApiErrorMessage(err, 'Erreur lors de la suppression'));
    }
  };

  const handleSaveRule = async (ruleId: number, changes: Partial<PlanningRule>) => {
    try {
      await api.put(`/api/v1/planning/rules/${ruleId}`, changes);
      showSuccess('Règle mise à jour.');
      const res = await api.get<PlanningRule[]>('/api/v1/planning/rules');
      setRules(res.data || []);
    } catch (err) {
      showError(getApiErrorMessage(err, 'Erreur de mise à jour de la règle'));
    }
  };

  // Helper for navigating to source entity
  const navigateToSource = (evt: PlanningEvent) => {
    if (!evt.source_type) return;
    switch (evt.source_type) {
      case 'quote':
        navigate(`/devis/${evt.source_id}`);
        break;
      case 'customer_invoice':
      case 'invoice':
        navigate(`/factures-vente/${evt.source_id}`);
        break;
      case 'purchase_order':
        navigate(`/achats/${evt.source_id}`);
        break;
      case 'supplier_invoice':
        navigate(`/factures-achat/${evt.source_id}`);
        break;
      case 'work_order':
      case 'intervention':
        navigate('/maintenance');
        break;
      case 'vehicle':
        navigate('/vehicules');
        break;
      case 'stock':
        navigate('/stock');
        break;
      default:
        break;
    }
  };

  // ---------------------------------------------------------------------------
  // Date Helpers for Views
  // ---------------------------------------------------------------------------
  const changeDate = (delta: number) => {
    const next = new Date(currentDate);
    if (viewMode === 'month') {
      next.setMonth(next.getMonth() + delta);
    } else if (viewMode === 'week') {
      next.setDate(next.getDate() + delta * 7);
    } else if (viewMode === 'day') {
      next.setDate(next.getDate() + delta);
    }
    setCurrentDate(next);
  };

  const resetToToday = () => {
    setCurrentDate(new Date());
  };

  // Filtered Events
  const filteredEvents = useMemo(() => {
    return events.filter((e) => {
      // Search
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase();
        const matchesTitle = e.title.toLowerCase().includes(q);
        const matchesDesc = (e.description || '').toLowerCase().includes(q);
        const matchesRef = (e.source_ref || '').toLowerCase().includes(q);
        const matchesUser = (e.assigned_user_name || '').toLowerCase().includes(q);
        if (!matchesTitle && !matchesDesc && !matchesRef && !matchesUser) {
          return false;
        }
      }
      // Category
      if (filterCategory !== 'ALL' && e.category !== filterCategory) return false;
      // Priority
      if (filterPriority !== 'ALL' && e.priority !== filterPriority) return false;
      // Status
      if (filterStatus !== 'ALL' && e.status !== filterStatus) return false;
      // Origin
      if (filterOrigin === 'AUTO' && !e.is_automatic) return false;
      if (filterOrigin === 'MANUAL' && e.is_automatic) return false;
      // Overdue
      if (onlyOverdue && !e.is_overdue) return false;

      return true;
    });
  }, [events, searchQuery, filterCategory, filterPriority, filterStatus, filterOrigin, onlyOverdue]);

  // Month Grid Calculation
  const monthDays = useMemo(() => {
    const year = currentDate.getFullYear();
    const month = currentDate.getMonth();

    const firstDay = new Date(year, month, 1);
    const lastDay = new Date(year, month + 1, 0);

    // Monday as start of week (0: Monday, 6: Sunday)
    let startDayOfWeek = firstDay.getDay() - 1;
    if (startDayOfWeek === -1) startDayOfWeek = 6;

    const days: { date: Date; isCurrentMonth: boolean }[] = [];

    // Previous month padding
    for (let i = startDayOfWeek - 1; i >= 0; i--) {
      days.push({
        date: new Date(year, month, -i),
        isCurrentMonth: false,
      });
    }

    // Current month days
    for (let d = 1; d <= lastDay.getDate(); d++) {
      days.push({
        date: new Date(year, month, d),
        isCurrentMonth: true,
      });
    }

    // Next month padding to fill complete weeks (up to 35 or 42 cells)
    const remaining = 7 - (days.length % 7);
    if (remaining < 7) {
      for (let j = 1; j <= remaining; j++) {
        days.push({
          date: new Date(year, month + 1, j),
          isCurrentMonth: false,
        });
      }
    }

    return days;
  }, [currentDate]);

  // Week Days Calculation (Monday to Sunday)
  const weekDays = useMemo(() => {
    const curr = new Date(currentDate);
    const day = curr.getDay();
    const diff = curr.getDate() - day + (day === 0 ? -6 : 1); // adjust when day is sunday
    const monday = new Date(curr.setDate(diff));

    const days: Date[] = [];
    for (let i = 0; i < 7; i++) {
      const nextDay = new Date(monday);
      nextDay.setDate(monday.getDate() + i);
      days.push(nextDay);
    }
    return days;
  }, [currentDate]);

  // Format month title
  const currentMonthLabel = useMemo(() => {
    return new Intl.DateTimeFormat('fr-FR', {
      month: 'long',
      year: 'numeric',
    }).format(currentDate);
  }, [currentDate]);

  const currentWeekLabel = useMemo(() => {
    if (weekDays.length < 7) return '';
    const startStr = new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'short' }).format(weekDays[0]);
    const endStr = new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'short', year: 'numeric' }).format(weekDays[6]);
    return `Semaine du ${startStr} au ${endStr}`;
  }, [weekDays]);

  const currentDayLabel = useMemo(() => {
    return new Intl.DateTimeFormat('fr-FR', {
      weekday: 'long',
      day: 'numeric',
      month: 'long',
      year: 'numeric',
    }).format(currentDate);
  }, [currentDate]);

  // Map events to date string YYYY-MM-DD
  const eventsByDate = useMemo(() => {
    const map = new Map<string, PlanningEvent[]>();
    filteredEvents.forEach((evt) => {
      const d = new Date(evt.start_date);
      const key = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
      if (!map.has(key)) {
        map.set(key, []);
      }
      map.get(key)!.push(evt);
    });
    return map;
  }, [filteredEvents]);

  const isToday = (d: Date) => {
    const now = new Date();
    return (
      d.getDate() === now.getDate() &&
      d.getMonth() === now.getMonth() &&
      d.getFullYear() === now.getFullYear()
    );
  };

  return (
    <div className="space-y-6">
      {/* 1. Header with primary actions */}
      <PageHeader
        title={canManage ? 'Planning Administrateur' : 'Mon Planning'}
        subtitle={
          canManage
            ? 'Centralisation intelligente des relances, échéances, interventions et tâches ERP'
            : 'Vos tâches, relances et échéances'
        }
        icon={Calendar}
        actions={
          !canManage ? undefined : <div className="flex items-center space-x-2.5 flex-wrap gap-y-2">
            <Button
              variant="outline"
              size="sm"
              onClick={handleSyncERP}
              isLoading={isSyncing}
              icon={RefreshCw}
              title="Analyser et synchroniser tous les modules ERP (Devis, Factures, SAV, Flotte, Stock)"
            >
              Synchroniser ERP
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => setIsRulesModalOpen(true)}
              icon={Sliders}
              title="Configurer les règles automatiques et délais de relance"
            >
              Règles Automatiques
            </Button>
            <Button
              variant="primary"
              size="sm"
              onClick={() => handleOpenCreateModal()}
              icon={Plus}
            >
              Nouvel Événement
            </Button>
          </div>
        }
      />

      {/* 2. KPI Cards Banner */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3.5">
        {/* Overdue */}
        <div
          onClick={() => setOnlyOverdue(!onlyOverdue)}
          className={`p-4 rounded-xl border transition-all cursor-pointer ${
            onlyOverdue
              ? 'bg-red-500/10 border-red-500 ring-2 ring-red-500/30'
              : 'bg-app-surface border-app-border hover:border-red-400/50'
          }`}
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-app-text-muted uppercase tracking-wider">En Retard</span>
            <div className="p-2 rounded-lg bg-red-100 dark:bg-red-900/40 text-red-600 dark:text-red-400">
              <AlertTriangle className="w-4 h-4" />
            </div>
          </div>
          <div className="mt-2 flex items-baseline justify-between">
            <span className="text-2xl font-bold text-red-600 dark:text-red-400">
              {stats?.overdue_events ?? 0}
            </span>
            <span className="text-[11px] text-app-text-muted">Échéances passées</span>
          </div>
        </div>

        {/* Today */}
        <div
          onClick={() => {
            resetToToday();
            setViewMode('day');
          }}
          className="p-4 rounded-xl bg-app-surface border border-app-border hover:border-pesage-blue/50 transition-all cursor-pointer"
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-app-text-muted uppercase tracking-wider">Aujourd'hui</span>
            <div className="p-2 rounded-lg bg-amber-100 dark:bg-amber-900/40 text-amber-600 dark:text-amber-400">
              <Clock className="w-4 h-4" />
            </div>
          </div>
          <div className="mt-2 flex items-baseline justify-between">
            <span className="text-2xl font-bold text-app-text">
              {stats?.today_events ?? 0}
            </span>
            <span className="text-[11px] text-app-text-muted">Prévus ce jour</span>
          </div>
        </div>

        {/* Upcoming 7 days */}
        <div
          onClick={() => setViewMode('week')}
          className="p-4 rounded-xl bg-app-surface border border-app-border hover:border-pesage-blue/50 transition-all cursor-pointer"
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-app-text-muted uppercase tracking-wider">7 Prochains Jours</span>
            <div className="p-2 rounded-lg bg-blue-100 dark:bg-blue-900/40 text-blue-600 dark:text-blue-400">
              <CalendarDays className="w-4 h-4" />
            </div>
          </div>
          <div className="mt-2 flex items-baseline justify-between">
            <span className="text-2xl font-bold text-app-text">
              {stats?.upcoming_7_days ?? 0}
            </span>
            <span className="text-[11px] text-app-text-muted">À venir</span>
          </div>
        </div>

        {/* Completed */}
        <div
          onClick={() => setFilterStatus(filterStatus === 'COMPLETED' ? 'ALL' : 'COMPLETED')}
          className="p-4 rounded-xl bg-app-surface border border-app-border hover:border-emerald-500/50 transition-all cursor-pointer"
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-app-text-muted uppercase tracking-wider">Terminés</span>
            <div className="p-2 rounded-lg bg-emerald-100 dark:bg-emerald-900/40 text-emerald-600 dark:text-emerald-400">
              <CheckCircle2 className="w-4 h-4" />
            </div>
          </div>
          <div className="mt-2 flex items-baseline justify-between">
            <span className="text-2xl font-bold text-emerald-600 dark:text-emerald-400">
              {stats?.completed_events ?? 0}
            </span>
            <span className="text-[11px] text-app-text-muted">Clôturés</span>
          </div>
        </div>

        {/* Total Events */}
        <div
          onClick={() => {
            setFilterCategory('ALL');
            setFilterStatus('ALL');
            setFilterPriority('ALL');
            setFilterOrigin('ALL');
            setOnlyOverdue(false);
          }}
          className="p-4 rounded-xl bg-app-surface border border-app-border hover:border-purple-500/50 transition-all cursor-pointer col-span-2 md:col-span-1"
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-app-text-muted uppercase tracking-wider">Total Planning</span>
            <div className="p-2 rounded-lg bg-purple-100 dark:bg-purple-900/40 text-purple-600 dark:text-purple-400">
              <Calendar className="w-4 h-4" />
            </div>
          </div>
          <div className="mt-2 flex items-baseline justify-between">
            <span className="text-2xl font-bold text-app-text">
              {stats?.total_events ?? 0}
            </span>
            <span className="text-[11px] text-app-text-muted">Événements</span>
          </div>
        </div>
      </div>

      {/* 3. Control Bar: Navigation, Views & Filters */}
      <div className="p-4 rounded-xl bg-app-surface border border-app-border shadow-xs space-y-3.5">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
          {/* Period Navigation */}
          <div className="flex items-center space-x-2">
            <div className="flex items-center border border-app-border rounded-lg overflow-hidden bg-app-surface-subtle">
              <button
                onClick={() => changeDate(-1)}
                className="p-2 text-app-text-muted hover:text-app-text hover:bg-app-surface-hover transition-colors"
                title="Période précédente"
              >
                <ChevronLeft className="w-4 h-4" />
              </button>
              <button
                onClick={resetToToday}
                className="px-3 py-1.5 text-xs font-medium text-app-text hover:bg-app-surface-hover transition-colors border-x border-app-border"
              >
                Aujourd'hui
              </button>
              <button
                onClick={() => changeDate(1)}
                className="p-2 text-app-text-muted hover:text-app-text hover:bg-app-surface-hover transition-colors"
                title="Période suivante"
              >
                <ChevronRight className="w-4 h-4" />
              </button>
            </div>

            <h2 className="text-base font-bold text-app-text capitalize ml-2">
              {viewMode === 'month' && currentMonthLabel}
              {viewMode === 'week' && currentWeekLabel}
              {viewMode === 'day' && currentDayLabel}
              {viewMode === 'agenda' && 'Tous les événements chronologiques'}
            </h2>
          </div>

          {/* View Mode Switcher */}
          <div className="flex items-center border border-app-border rounded-lg p-1 bg-app-surface-subtle self-start lg:self-auto">
            <button
              onClick={() => setViewMode('month')}
              className={`px-3 py-1.5 rounded-md text-xs font-semibold transition-all ${
                viewMode === 'month'
                  ? 'bg-pesage-blue text-white shadow-xs'
                  : 'text-app-text-secondary hover:text-app-text'
              }`}
            >
              Mois
            </button>
            <button
              onClick={() => setViewMode('week')}
              className={`px-3 py-1.5 rounded-md text-xs font-semibold transition-all ${
                viewMode === 'week'
                  ? 'bg-pesage-blue text-white shadow-xs'
                  : 'text-app-text-secondary hover:text-app-text'
              }`}
            >
              Semaine
            </button>
            <button
              onClick={() => setViewMode('day')}
              className={`px-3 py-1.5 rounded-md text-xs font-semibold transition-all ${
                viewMode === 'day'
                  ? 'bg-pesage-blue text-white shadow-xs'
                  : 'text-app-text-secondary hover:text-app-text'
              }`}
            >
              Jour
            </button>
            <button
              onClick={() => setViewMode('agenda')}
              className={`px-3 py-1.5 rounded-md text-xs font-semibold transition-all ${
                viewMode === 'agenda'
                  ? 'bg-pesage-blue text-white shadow-xs'
                  : 'text-app-text-secondary hover:text-app-text'
              }`}
            >
              Liste / Agenda
            </button>
          </div>
        </div>

        {/* Search & Filter Controls */}
        <div className="pt-3 border-t border-app-border/60 flex flex-wrap items-center gap-2.5">
          {/* Search Bar */}
          <div className="relative flex-1 min-w-[200px]">
            <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-app-text-muted" />
            <input
              type="text"
              placeholder="Rechercher par titre, référence (DEV, FAC, OT...), client..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-9 pr-3 py-1.5 text-xs rounded-lg border border-app-border bg-app-bg text-app-text placeholder:text-app-text-muted focus:outline-hidden focus:ring-2 focus:ring-pesage-blue/40"
            />
            {searchQuery && (
              <button
                onClick={() => setSearchQuery('')}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-app-text-muted hover:text-app-text"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            )}
          </div>

          {/* Category Filter */}
          <select
            value={filterCategory}
            onChange={(e) => setFilterCategory(e.target.value)}
            className="text-xs px-2.5 py-1.5 rounded-lg border border-app-border bg-app-bg text-app-text focus:outline-hidden focus:ring-2 focus:ring-pesage-blue/40"
          >
            <option value="ALL">Toutes Catégories</option>
            <option value="COMMERCIAL">Commercial</option>
            <option value="ACHAT">Achats</option>
            <option value="MAINTENANCE">SAV & Interventions</option>
            <option value="FLOTTE">Flotte & Véhicules</option>
            <option value="STOCK">Stock & Dépôt</option>
            <option value="ADMINISTRATIF">Administratif</option>
            <option value="AUTRE">Autre</option>
          </select>

          {/* Priority Filter */}
          <select
            value={filterPriority}
            onChange={(e) => setFilterPriority(e.target.value)}
            className="text-xs px-2.5 py-1.5 rounded-lg border border-app-border bg-app-bg text-app-text focus:outline-hidden focus:ring-2 focus:ring-pesage-blue/40"
          >
            <option value="ALL">Toutes Priorités</option>
            <option value="URGENT">Urgente</option>
            <option value="HIGH">Haute</option>
            <option value="NORMAL">Normale</option>
            <option value="LOW">Basse</option>
          </select>

          {/* Status Filter */}
          <select
            value={filterStatus}
            onChange={(e) => setFilterStatus(e.target.value)}
            className="text-xs px-2.5 py-1.5 rounded-lg border border-app-border bg-app-bg text-app-text focus:outline-hidden focus:ring-2 focus:ring-pesage-blue/40"
          >
            <option value="ALL">Tous Statuts</option>
            <option value="TODO">À faire</option>
            <option value="IN_PROGRESS">En cours</option>
            <option value="COMPLETED">Terminé</option>
            <option value="POSTPONED">Reporté</option>
            <option value="CANCELLED">Annulé</option>
          </select>

          {/* Origin Filter */}
          <select
            value={filterOrigin}
            onChange={(e) => setFilterOrigin(e.target.value)}
            className="text-xs px-2.5 py-1.5 rounded-lg border border-app-border bg-app-bg text-app-text focus:outline-hidden focus:ring-2 focus:ring-pesage-blue/40"
          >
            <option value="ALL">Toutes Origines</option>
            <option value="AUTO">🤖 Automatique ERP</option>
            <option value="MANUAL">👤 Manuel</option>
          </select>

          {/* Reset Filters button */}
          {(filterCategory !== 'ALL' ||
            filterPriority !== 'ALL' ||
            filterStatus !== 'ALL' ||
            filterOrigin !== 'ALL' ||
            onlyOverdue ||
            searchQuery) && (
            <button
              onClick={() => {
                setSearchQuery('');
                setFilterCategory('ALL');
                setFilterPriority('ALL');
                setFilterStatus('ALL');
                setFilterOrigin('ALL');
                setOnlyOverdue(false);
              }}
              className="text-xs px-2.5 py-1.5 rounded-lg text-rose-500 hover:bg-rose-500/10 font-medium transition-colors"
            >
              Effacer filtres
            </button>
          )}
        </div>
      </div>

      {/* 4. MAIN VIEWS CONTAINER */}
      <div className="bg-app-surface rounded-xl border border-app-border shadow-xs overflow-hidden">
        {isLoading ? (
          <div className="p-12 text-center">
            <RefreshCw className="w-8 h-8 mx-auto animate-spin text-pesage-blue mb-3" />
            <p className="text-sm text-app-text-muted">Chargement du planning...</p>
          </div>
        ) : filteredEvents.length === 0 && viewMode === 'agenda' ? (
          <div className="p-12 text-center">
            <Calendar className="w-12 h-12 mx-auto text-app-text-muted/50 mb-3" />
            <h3 className="text-base font-semibold text-app-text">Aucun événement trouvé</h3>
            <p className="text-xs text-app-text-muted mt-1 max-w-sm mx-auto">
              Aucun événement ne correspond à vos critères actuels. Cliquez sur « Synchroniser ERP » pour générer les échéances ou ajoutez-en manuellement.
            </p>
            <div className="mt-4 flex items-center justify-center space-x-2">
              {canManage && (
              <Button size="sm" variant="outline" onClick={handleSyncERP} icon={RefreshCw}>
                Synchroniser ERP
              </Button>
              )}
              {canManage && (
              <Button size="sm" variant="primary" onClick={() => handleOpenCreateModal()} icon={Plus}>
                Créer un Événement
              </Button>
              )}
            </div>
          </div>
        ) : viewMode === 'month' ? (
          /* ================================================================= */
          /* VIEW 1: MONTH CALENDAR GRID                                        */
          /* ================================================================= */
          <div>
            {/* Days of week header */}
            <div className="grid grid-cols-7 border-b border-app-border bg-app-surface-subtle text-center text-xs font-semibold text-app-text-muted py-2.5">
              <span>Lundi</span>
              <span>Mardi</span>
              <span>Mercredi</span>
              <span>Jeudi</span>
              <span>Vendredi</span>
              <span>Samedi</span>
              <span>Dimanche</span>
            </div>

            {/* Days grid */}
            <div className="grid grid-cols-7 auto-rows-fr divide-x divide-y divide-app-border">
              {monthDays.map((dayItem, idx) => {
                const dateKey = `${dayItem.date.getFullYear()}-${String(dayItem.date.getMonth() + 1).padStart(2, '0')}-${String(dayItem.date.getDate()).padStart(2, '0')}`;
                const dayEvts = eventsByDate.get(dateKey) || [];
                const dayIsToday = isToday(dayItem.date);

                return (
                  <div
                    key={idx}
                    className={`min-h-[110px] p-1.5 transition-colors group flex flex-col justify-between ${
                      dayItem.isCurrentMonth
                        ? 'bg-app-surface hover:bg-app-surface-hover/40'
                        : 'bg-app-surface-subtle/50 text-app-text-muted/60'
                    }`}
                  >
                    {/* Day number & Quick add */}
                    <div className="flex items-center justify-between mb-1">
                      <span
                        className={`text-xs font-bold w-6 h-6 flex items-center justify-center rounded-full ${
                          dayIsToday
                            ? 'bg-pesage-blue text-white shadow-xs'
                            : dayItem.isCurrentMonth
                            ? 'text-app-text'
                            : 'text-app-text-muted'
                        }`}
                      >
                        {dayItem.date.getDate()}
                      </span>
                      {canManage && (
                      <button
                        onClick={() => handleOpenCreateModal(dayItem.date)}
                        className="opacity-0 group-hover:opacity-100 p-1 rounded-md text-app-text-muted hover:text-pesage-blue hover:bg-app-surface transition-all cursor-pointer"
                        title="Ajouter un événement à cette date"
                      >
                        <Plus className="w-3.5 h-3.5" />
                      </button>
                      )}
                    </div>

                    {/* Day event pills */}
                    <div className="space-y-1 flex-1 overflow-y-auto max-h-[90px] text-[11px]">
                      {dayEvts.slice(0, 3).map((evt) => {
                        const catMeta = CATEGORY_LABELS[evt.category];
                        return (
                          <div
                            key={evt.id}
                            onClick={() => handleOpenEditModal(evt)}
                            className={`px-1.5 py-0.5 rounded-md border truncate cursor-pointer transition-transform hover:scale-[1.02] flex items-center space-x-1 ${
                              evt.is_overdue
                                ? 'bg-red-50 dark:bg-red-950/40 border-red-300 dark:border-red-800 text-red-700 dark:text-red-300'
                                : evt.status === 'COMPLETED'
                                ? 'bg-emerald-50 dark:bg-emerald-950/30 border-emerald-200 dark:border-emerald-800 text-emerald-700 dark:text-emerald-400 line-through opacity-70'
                                : catMeta.bg + ' ' + catMeta.color
                            }`}
                            title={`${evt.title} (${catMeta.label})`}
                          >
                            {evt.is_overdue && <AlertTriangle className="w-3 h-3 text-red-500 shrink-0" />}
                            <span className="truncate">{evt.title}</span>
                          </div>
                        );
                      })}
                      {dayEvts.length > 3 && (
                        <div
                          onClick={() => {
                            setCurrentDate(dayItem.date);
                            setViewMode('day');
                          }}
                          className="text-[10px] font-semibold text-pesage-blue hover:underline cursor-pointer pl-1"
                        >
                          +{dayEvts.length - 3} autres...
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        ) : viewMode === 'week' ? (
          /* ================================================================= */
          /* VIEW 2: WEEK COLUMNS                                               */
          /* ================================================================= */
          <div className="grid grid-cols-1 md:grid-cols-7 divide-y md:divide-y-0 md:divide-x divide-app-border min-h-[500px]">
            {weekDays.map((dayDate, i) => {
              const dateKey = `${dayDate.getFullYear()}-${String(dayDate.getMonth() + 1).padStart(2, '0')}-${String(dayDate.getDate()).padStart(2, '0')}`;
              const dayEvts = eventsByDate.get(dateKey) || [];
              const dayIsToday = isToday(dayDate);
              const dayName = new Intl.DateTimeFormat('fr-FR', { weekday: 'short' }).format(dayDate);

              return (
                <div key={i} className="flex flex-col bg-app-surface">
                  {/* Column Header */}
                  <div
                    className={`p-3 border-b border-app-border text-center ${
                      dayIsToday ? 'bg-pesage-blue/10 border-b-2 border-b-pesage-blue' : 'bg-app-surface-subtle'
                    }`}
                  >
                    <div className="text-xs font-semibold uppercase text-app-text-muted">{dayName}</div>
                    <div
                      className={`text-base font-bold mt-0.5 inline-block px-2 py-0.5 rounded-full ${
                        dayIsToday ? 'bg-pesage-blue text-white' : 'text-app-text'
                      }`}
                    >
                      {dayDate.getDate()}
                    </div>
                  </div>

                  {/* Events list in day column */}
                  <div className="p-2 space-y-2 flex-1 overflow-y-auto">
                    {dayEvts.length === 0 ? (
                      <div className="h-full flex items-center justify-center p-4">
                        <span className="text-[11px] text-app-text-muted/60 italic">Aucun événement</span>
                      </div>
                    ) : (
                      dayEvts.map((evt) => {
                        const catMeta = CATEGORY_LABELS[evt.category];
                        const prioMeta = PRIORITY_LABELS[evt.priority];
                        return (
                          <div
                            key={evt.id}
                            className={`p-2.5 rounded-xl border text-xs space-y-1.5 transition-shadow hover:shadow-xs ${
                              evt.is_overdue
                                ? 'bg-red-50/60 dark:bg-red-950/30 border-red-300 dark:border-red-800'
                                : evt.status === 'COMPLETED'
                                ? 'bg-emerald-50/40 dark:bg-emerald-950/20 border-emerald-200 dark:border-emerald-800 opacity-75'
                                : 'bg-app-surface border-app-border'
                            }`}
                          >
                            <div className="flex items-center justify-between gap-1">
                              <span className={`text-[10px] px-1.5 py-0.5 rounded-md font-semibold border ${catMeta.bg} ${catMeta.color}`}>
                                {catMeta.label}
                              </span>
                              <span className={`text-[10px] px-1.5 py-0.2 rounded-md font-medium border ${prioMeta.badge}`}>
                                {prioMeta.label}
                              </span>
                            </div>

                            <div
                              onClick={() => handleOpenEditModal(evt)}
                              className="font-semibold text-app-text hover:text-pesage-blue cursor-pointer line-clamp-2"
                            >
                              {evt.title}
                            </div>

                            {evt.source_ref && (
                              <div
                                onClick={() => navigateToSource(evt)}
                                className="text-[10px] text-pesage-blue hover:underline cursor-pointer flex items-center space-x-1"
                              >
                                <span>Ref: {evt.source_ref}</span>
                                <ExternalLink className="w-2.5 h-2.5" />
                              </div>
                            )}

                            {/* Actions footer */}
                            <div className="pt-1 flex items-center justify-between border-t border-app-border/40 text-app-text-muted">
                              <span className="text-[10px]">
                                {new Date(evt.start_date).toLocaleTimeString('fr-FR', {
                                  hour: '2-digit',
                                  minute: '2-digit',
                                })}
                              </span>
                              <div className="flex items-center space-x-1">
                                {canManage && (
                                <button
                                  onClick={() => handleToggleComplete(evt)}
                                  className={`p-1 rounded-md transition-colors ${
                                    evt.status === 'COMPLETED'
                                      ? 'text-emerald-600 hover:bg-emerald-100'
                                      : 'hover:text-emerald-600 hover:bg-app-surface-subtle'
                                  }`}
                                  title={evt.status === 'COMPLETED' ? 'Marquer comme à faire' : 'Marquer comme terminé'}
                                >
                                  <Check className="w-3.5 h-3.5" />
                                </button>
                                )}
                                {canManage && (
                                <button
                                  onClick={() => handleOpenRescheduleModal(evt)}
                                  className="p-1 rounded-md hover:text-pesage-blue hover:bg-app-surface-subtle transition-colors"
                                  title="Reporter"
                                >
                                  <CalendarDays className="w-3.5 h-3.5" />
                                </button>
                                )}
                              </div>
                            </div>
                          </div>
                        );
                      })
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        ) : viewMode === 'day' ? (
          /* ================================================================= */
          /* VIEW 3: DAY VIEW                                                  */
          /* ================================================================= */
          <div className="p-4 space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-app-border">
              <div>
                <h3 className="text-lg font-bold text-app-text capitalize">{currentDayLabel}</h3>
                <p className="text-xs text-app-text-muted">
                  {(eventsByDate.get(
                    `${currentDate.getFullYear()}-${String(currentDate.getMonth() + 1).padStart(2, '0')}-${String(currentDate.getDate()).padStart(2, '0')}`
                  ) || []).length} événement(s) programmé(s)
                </p>
              </div>
              {canManage && (
              <Button size="sm" variant="primary" onClick={() => handleOpenCreateModal(currentDate)} icon={Plus}>
                Ajouter à ce jour
              </Button>
              )}
            </div>

            {/* Day events list */}
            {(() => {
              const dateKey = `${currentDate.getFullYear()}-${String(currentDate.getMonth() + 1).padStart(2, '0')}-${String(currentDate.getDate()).padStart(2, '0')}`;
              const dayEvts = eventsByDate.get(dateKey) || [];

              if (dayEvts.length === 0) {
                return (
                  <div className="py-12 text-center text-app-text-muted text-sm">
                    Aucun événement prévu pour cette journée.
                  </div>
                );
              }

              return (
                <div className="space-y-3">
                  {dayEvts.map((evt) => {
                    const catMeta = CATEGORY_LABELS[evt.category];
                    const prioMeta = PRIORITY_LABELS[evt.priority];
                    const statusMeta = STATUS_LABELS[evt.status];

                    return (
                      <div
                        key={evt.id}
                        className={`p-4 rounded-xl border flex flex-col md:flex-row md:items-center justify-between gap-4 transition-all ${
                          evt.is_overdue
                            ? 'bg-red-50/50 dark:bg-red-950/20 border-red-300 dark:border-red-800'
                            : evt.status === 'COMPLETED'
                            ? 'bg-emerald-50/40 dark:bg-emerald-950/20 border-emerald-200 dark:border-emerald-800 opacity-80'
                            : 'bg-app-surface border-app-border'
                        }`}
                      >
                        <div className="space-y-1.5 flex-1">
                          <div className="flex items-center space-x-2 flex-wrap gap-y-1">
                            <span className={`text-xs px-2 py-0.5 rounded-md font-semibold border ${catMeta.bg} ${catMeta.color}`}>
                              {catMeta.label}
                            </span>
                            <span className={`text-xs px-2 py-0.5 rounded-md font-medium border ${prioMeta.badge}`}>
                              {prioMeta.label}
                            </span>
                            <span className={`text-xs px-2 py-0.5 rounded-md font-medium ${statusMeta.badge}`}>
                              {statusMeta.label}
                            </span>
                            {evt.is_automatic && (
                              <span className="text-xs px-2 py-0.5 rounded-md font-medium bg-indigo-50 dark:bg-indigo-900/30 text-indigo-700 dark:text-indigo-300 border border-indigo-200 dark:border-indigo-800">
                                🤖 Auto ERP
                              </span>
                            )}
                            {evt.is_overdue && (
                              <span className="text-xs px-2 py-0.5 rounded-md font-bold bg-red-100 text-red-700 dark:bg-red-900/50 dark:text-red-300 border border-red-300">
                                EN RETARD
                              </span>
                            )}
                          </div>

                          <h4 className="text-sm font-bold text-app-text">{evt.title}</h4>
                          {evt.description && (
                            <p className="text-xs text-app-text-secondary">{evt.description}</p>
                          )}

                          <div className="flex items-center space-x-4 text-xs text-app-text-muted flex-wrap gap-y-1 pt-1">
                            <span className="flex items-center space-x-1">
                              <Clock className="w-3.5 h-3.5" />
                              <span>
                                {new Date(evt.start_date).toLocaleTimeString('fr-FR', {
                                  hour: '2-digit',
                                  minute: '2-digit',
                                })}
                              </span>
                            </span>
                            {evt.assigned_user_name && (
                              <span className="flex items-center space-x-1">
                                <User className="w-3.5 h-3.5" />
                                <span>{evt.assigned_user_name}</span>
                              </span>
                            )}
                            {evt.source_ref && (
                              <button
                                onClick={() => navigateToSource(evt)}
                                className="flex items-center space-x-1 text-pesage-blue hover:underline font-medium"
                              >
                                <span>Document {evt.source_ref}</span>
                                <ExternalLink className="w-3 h-3" />
                              </button>
                            )}
                          </div>
                        </div>

                        {/* Actions */}
                        <div className="flex items-center space-x-2 shrink-0">
                          {canManage && (
                          <Button
                            size="sm"
                            variant={evt.status === 'COMPLETED' ? 'outline' : 'primary'}
                            onClick={() => handleToggleComplete(evt)}
                            icon={Check}
                          >
                            {evt.status === 'COMPLETED' ? 'Rouvrir' : 'Terminer'}
                          </Button>
                          )}
                          {canManage && (
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => handleOpenRescheduleModal(evt)}
                            icon={CalendarDays}
                          >
                            Reporter
                          </Button>
                          )}
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => handleOpenEditModal(evt)}
                            icon={Edit2}
                          >
                            Modifier
                          </Button>
                          {canManage && !evt.is_automatic && (
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => setEventToDelete(evt)}
                              className="text-red-600 hover:bg-red-50 dark:hover:bg-red-950/40"
                              icon={Trash2}
                            >
                              Supprimer
                            </Button>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              );
            })()}
          </div>
        ) : (
          /* ================================================================= */
          /* VIEW 4: AGENDA / CHRONOLOGICAL LIST                              */
          /* ================================================================= */
          <div className="divide-y divide-app-border">
            {filteredEvents.map((evt) => {
              const catMeta = CATEGORY_LABELS[evt.category];
              const prioMeta = PRIORITY_LABELS[evt.priority];
              const statusMeta = STATUS_LABELS[evt.status];
              const evtDate = new Date(evt.start_date);

              return (
                <div
                  key={evt.id}
                  className={`p-4 hover:bg-app-surface-hover/30 transition-colors flex flex-col md:flex-row md:items-center justify-between gap-4 ${
                    evt.is_overdue
                      ? 'bg-red-50/40 dark:bg-red-950/10'
                      : evt.status === 'COMPLETED'
                      ? 'opacity-70'
                      : ''
                  }`}
                >
                  {/* Left: Date box + Info */}
                  <div className="flex items-start space-x-3.5 flex-1">
                    {/* Date badge */}
                    <div className="text-center p-2 rounded-xl bg-app-surface-subtle border border-app-border w-16 shrink-0">
                      <span className="block text-[10px] uppercase font-bold text-pesage-orange">
                        {evtDate.toLocaleDateString('fr-FR', { month: 'short' })}
                      </span>
                      <span className="block text-lg font-bold text-app-text leading-tight">
                        {evtDate.getDate()}
                      </span>
                      <span className="block text-[9px] text-app-text-muted">
                        {evtDate.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })}
                      </span>
                    </div>

                    {/* Details */}
                    <div className="space-y-1 flex-1">
                      <div className="flex items-center space-x-2 flex-wrap gap-y-1">
                        <span className={`text-xs px-2 py-0.5 rounded-md font-semibold border ${catMeta.bg} ${catMeta.color}`}>
                          {catMeta.label}
                        </span>
                        <span className={`text-xs px-2 py-0.5 rounded-md font-medium border ${prioMeta.badge}`}>
                          {prioMeta.label}
                        </span>
                        <span className={`text-xs px-2 py-0.5 rounded-md font-medium ${statusMeta.badge}`}>
                          {statusMeta.label}
                        </span>
                        {evt.is_automatic ? (
                          <span className="text-[11px] px-2 py-0.5 rounded-md bg-indigo-50 dark:bg-indigo-900/30 text-indigo-700 dark:text-indigo-300 border border-indigo-200 dark:border-indigo-800">
                            🤖 Automatique ERP
                          </span>
                        ) : (
                          <span className="text-[11px] px-2 py-0.5 rounded-md bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300">
                            👤 Manuel
                          </span>
                        )}
                        {evt.is_overdue && (
                          <span className="text-[11px] px-2 py-0.5 rounded-md font-bold bg-red-100 text-red-700 dark:bg-red-900/50 dark:text-red-300 border border-red-300">
                            EN RETARD
                          </span>
                        )}
                      </div>

                      <h4
                        onClick={() => handleOpenEditModal(evt)}
                        className="text-sm font-bold text-app-text hover:text-pesage-blue cursor-pointer"
                      >
                        {evt.title}
                      </h4>

                      {evt.description && (
                        <p className="text-xs text-app-text-secondary">{evt.description}</p>
                      )}

                      <div className="flex items-center space-x-3 text-xs text-app-text-muted flex-wrap gap-y-1 pt-0.5">
                        {evt.assigned_user_name && (
                          <span className="flex items-center space-x-1">
                            <User className="w-3.5 h-3.5" />
                            <span>Assigné : {evt.assigned_user_name}</span>
                          </span>
                        )}
                        {evt.source_ref && (
                          <button
                            onClick={() => navigateToSource(evt)}
                            className="flex items-center space-x-1 text-pesage-blue hover:underline font-medium"
                          >
                            <span>Réf source : {evt.source_ref}</span>
                            <ExternalLink className="w-3 h-3" />
                          </button>
                        )}
                      </div>
                    </div>
                  </div>

                  {/* Right Actions */}
                  <div className="flex items-center space-x-2 shrink-0 self-end md:self-center">
                    {canManage && (
                    <Button
                      size="sm"
                      variant={evt.status === 'COMPLETED' ? 'outline' : 'primary'}
                      onClick={() => handleToggleComplete(evt)}
                      icon={Check}
                    >
                      {evt.status === 'COMPLETED' ? 'Rouvrir' : 'Terminer'}
                    </Button>
                    )}
                    {canManage && (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => handleOpenRescheduleModal(evt)}
                      icon={CalendarDays}
                    >
                      Reporter
                    </Button>
                    )}
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => handleOpenEditModal(evt)}
                      icon={Edit2}
                    >
                      Modifier
                    </Button>
                    {canManage && !evt.is_automatic && (
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => setEventToDelete(evt)}
                        className="text-red-600 hover:bg-red-50 dark:hover:bg-red-950/40"
                        icon={Trash2}
                      >
                        Supprimer
                      </Button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* =================================================================== */}
      {/* MODAL 1: CREATE / EDIT EVENT                                         */}
      {/* =================================================================== */}
      <Modal
        isOpen={isEventModalOpen}
        onClose={() => setIsEventModalOpen(false)}
        title={selectedEvent ? (selectedEvent.is_automatic ? 'Détails de l’événement ERP' : 'Modifier l’événement') : 'Créer un Événement'}
        subtitle="Planning & Échéancier PESAGE ERP"
        maxWidth="2xl"
      >
        <form onSubmit={handleSaveEvent} className="space-y-4">
          {/* Automatic Event Notification Banner */}
          {selectedEvent?.is_automatic && (
            <div className="p-3 rounded-xl bg-blue-50 dark:bg-blue-900/30 border border-blue-200 dark:border-blue-800 text-xs text-blue-800 dark:text-blue-300 flex items-start justify-between gap-3">
              <div>
                <span className="font-bold block">Événement automatique synchronisé depuis le module ERP</span>
                <span>Réf source : {selectedEvent.source_ref} ({selectedEvent.source_type})</span>
              </div>
              {selectedEvent.source_ref && (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    setIsEventModalOpen(false);
                    navigateToSource(selectedEvent);
                  }}
                  icon={ExternalLink}
                >
                  Voir document
                </Button>
              )}
            </div>
          )}

          <FormField label="Titre de l’événement" required>
            <input
              type="text"
              value={formData.title}
              onChange={(e) => setFormData({ ...formData, title: e.target.value })}
              placeholder="Ex: Relance client devis, Contrôle technique camionnette..."
              className="w-full px-3 py-2 text-xs rounded-lg border border-app-border bg-app-bg text-app-text focus:outline-hidden focus:ring-2 focus:ring-pesage-blue/40"
              required
            />
          </FormField>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <FormField label="Catégorie" required>
              <select
                value={formData.category}
                onChange={(e) => setFormData({ ...formData, category: e.target.value as PlanningCategory })}
                className="w-full px-3 py-2 text-xs rounded-lg border border-app-border bg-app-bg text-app-text focus:outline-hidden focus:ring-2 focus:ring-pesage-blue/40"
              >
                <option value="COMMERCIAL">Commercial</option>
                <option value="ACHAT">Achats</option>
                <option value="MAINTENANCE">SAV & Interventions</option>
                <option value="FLOTTE">Flotte & Véhicules</option>
                <option value="STOCK">Stock & Dépôt</option>
                <option value="ADMINISTRATIF">Administratif</option>
                <option value="AUTRE">Autre</option>
              </select>
            </FormField>

            <FormField label="Priorité" required>
              <select
                value={formData.priority}
                onChange={(e) => setFormData({ ...formData, priority: e.target.value as PlanningPriority })}
                className="w-full px-3 py-2 text-xs rounded-lg border border-app-border bg-app-bg text-app-text focus:outline-hidden focus:ring-2 focus:ring-pesage-blue/40"
              >
                <option value="LOW">Basse</option>
                <option value="NORMAL">Normale</option>
                <option value="HIGH">Haute</option>
                <option value="URGENT">Urgente</option>
              </select>
            </FormField>

            <FormField label="Statut" required>
              <select
                value={formData.status}
                onChange={(e) => setFormData({ ...formData, status: e.target.value as PlanningStatus })}
                className="w-full px-3 py-2 text-xs rounded-lg border border-app-border bg-app-bg text-app-text focus:outline-hidden focus:ring-2 focus:ring-pesage-blue/40"
              >
                <option value="TODO">À faire</option>
                <option value="IN_PROGRESS">En cours</option>
                <option value="COMPLETED">Terminé</option>
                <option value="POSTPONED">Reporté</option>
                <option value="CANCELLED">Annulé</option>
              </select>
            </FormField>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <FormField label="Date et heure de début" required>
              <input
                type="datetime-local"
                value={formData.start_date}
                onChange={(e) => setFormData({ ...formData, start_date: e.target.value })}
                className="w-full px-3 py-2 text-xs rounded-lg border border-app-border bg-app-bg text-app-text focus:outline-hidden focus:ring-2 focus:ring-pesage-blue/40"
                required
              />
            </FormField>

            <FormField label="Date et heure de fin (optionnel)">
              <input
                type="datetime-local"
                value={formData.end_date}
                onChange={(e) => setFormData({ ...formData, end_date: e.target.value })}
                className="w-full px-3 py-2 text-xs rounded-lg border border-app-border bg-app-bg text-app-text focus:outline-hidden focus:ring-2 focus:ring-pesage-blue/40"
              />
            </FormField>
          </div>

          <div className="flex items-center space-x-3">
            <label className="flex items-center space-x-2 text-xs text-app-text cursor-pointer">
              <input
                type="checkbox"
                checked={formData.all_day}
                onChange={(e) => setFormData({ ...formData, all_day: e.target.checked })}
                className="rounded-sm border-app-border text-pesage-blue focus:ring-pesage-blue"
              />
              <span>Toute la journée</span>
            </label>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <FormField label="Rappel automatique">
              <select
                value={formData.reminder_minutes}
                onChange={(e) => setFormData({ ...formData, reminder_minutes: Number(e.target.value) })}
                className="w-full px-3 py-2 text-xs rounded-lg border border-app-border bg-app-bg text-app-text focus:outline-hidden focus:ring-2 focus:ring-pesage-blue/40"
              >
                {REMINDER_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </FormField>

            <FormField label="Personne responsable">
              <select
                value={formData.assigned_to}
                onChange={(e) => setFormData({ ...formData, assigned_to: e.target.value === '' ? '' : Number(e.target.value) })}
                className="w-full px-3 py-2 text-xs rounded-lg border border-app-border bg-app-bg text-app-text focus:outline-hidden focus:ring-2 focus:ring-pesage-blue/40"
              >
                <option value="">Aucun assigné</option>
                {users.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.first_name} {u.last_name} ({u.email})
                  </option>
                ))}
              </select>
            </FormField>
          </div>

          <FormField label="Description">
            <textarea
              rows={2}
              value={formData.description}
              onChange={(e) => setFormData({ ...formData, description: e.target.value })}
              placeholder="Détails de l’événement, objectifs, instructions..."
              className="w-full px-3 py-2 text-xs rounded-lg border border-app-border bg-app-bg text-app-text focus:outline-hidden focus:ring-2 focus:ring-pesage-blue/40"
            />
          </FormField>

          <FormField label="Notes internes">
            <textarea
              rows={2}
              value={formData.notes}
              onChange={(e) => setFormData({ ...formData, notes: e.target.value })}
              placeholder="Notes complémentaires visibles uniquement par les gestionnaires..."
              className="w-full px-3 py-2 text-xs rounded-lg border border-app-border bg-app-bg text-app-text focus:outline-hidden focus:ring-2 focus:ring-pesage-blue/40"
            />
          </FormField>

          <div className="pt-3 border-t border-app-border flex items-center justify-end space-x-2">
            <Button variant="outline" size="sm" type="button" onClick={() => setIsEventModalOpen(false)}>
              Annuler
            </Button>
            {canManage && (
            <Button variant="primary" size="sm" type="submit">
              {selectedEvent ? 'Enregistrer les modifications' : 'Créer l’événement'}
            </Button>
            )}
          </div>
        </form>
      </Modal>

      {/* =================================================================== */}
      {/* MODAL 2: RESCHEDULE MODAL                                           */}
      {/* =================================================================== */}
      <Modal
        isOpen={isRescheduleModalOpen}
        onClose={() => setIsRescheduleModalOpen(false)}
        title="Reporter l’événement"
        subtitle={selectedEvent?.title}
        maxWidth="md"
      >
        <div className="space-y-4">
          <p className="text-xs text-app-text-muted">
            Sélectionnez la nouvelle date et heure d’échéance pour cet événement.
          </p>

          <FormField label="Nouvelle date et heure" required>
            <input
              type="datetime-local"
              value={rescheduleDate}
              onChange={(e) => setRescheduleDate(e.target.value)}
              className="w-full px-3 py-2 text-xs rounded-lg border border-app-border bg-app-bg text-app-text focus:outline-hidden focus:ring-2 focus:ring-pesage-blue/40"
              required
            />
          </FormField>

          <FormField label="Motif du report (optionnel)">
            <input
              type="text"
              value={rescheduleReason}
              onChange={(e) => setRescheduleReason(e.target.value)}
              placeholder="Ex: Demande client, Pièce en attente, Report réunion..."
              className="w-full px-3 py-2 text-xs rounded-lg border border-app-border bg-app-bg text-app-text focus:outline-hidden focus:ring-2 focus:ring-pesage-blue/40"
            />
          </FormField>

          <div className="flex items-center space-x-2 pt-2">
            <Button
              size="sm"
              variant="outline"
              onClick={() => {
                const nextWeek = new Date();
                nextWeek.setDate(nextWeek.getDate() + 7);
                setRescheduleDate(nextWeek.toISOString().slice(0, 16));
              }}
            >
              +7 Jours
            </Button>
            <Button
              size="sm"
              variant="outline"
              onClick={() => {
                const nextMonth = new Date();
                nextMonth.setDate(nextMonth.getDate() + 30);
                setRescheduleDate(nextMonth.toISOString().slice(0, 16));
              }}
            >
              +30 Jours
            </Button>
          </div>

          <div className="pt-3 border-t border-app-border flex items-center justify-end space-x-2">
            <Button variant="outline" size="sm" onClick={() => setIsRescheduleModalOpen(false)}>
              Annuler
            </Button>
            <Button variant="primary" size="sm" onClick={handleConfirmReschedule}>
              Confirmer le report
            </Button>
          </div>
        </div>
      </Modal>

      {/* =================================================================== */}
      {/* MODAL 3: RULES CONFIGURATION MODAL                                  */}
      {/* =================================================================== */}
      <Modal
        isOpen={isRulesModalOpen}
        onClose={() => setIsRulesModalOpen(false)}
        title="Configuration des Règles de Synchronisation ERP"
        subtitle="Personnalisez la génération automatique des événements et délais de relance"
        maxWidth="4xl"
      >
        <div className="space-y-4 max-h-[70vh] overflow-y-auto pr-1">
          <p className="text-xs text-app-text-muted">
            Ces règles définissent comment les documents des modules Commercial, Achats, SAV, Flotte et Stock sont traduits en événements dans le planning.
          </p>

          <div className="divide-y divide-app-border border border-app-border rounded-xl overflow-hidden">
            {rules.map((rule) => {
              const catMeta = CATEGORY_LABELS[rule.category];
              return (
                <div key={rule.id} className="p-3.5 bg-app-surface space-y-2">
                  <div className="flex items-center justify-between gap-3">
                    <div className="flex items-center space-x-2">
                      <span className={`text-[10px] px-2 py-0.5 rounded-md font-semibold border ${catMeta.bg} ${catMeta.color}`}>
                        {catMeta.label}
                      </span>
                      <h4 className="text-xs font-bold text-app-text">{rule.label}</h4>
                    </div>

                    {/* Toggle switch */}
                    <label className="relative inline-flex items-center cursor-pointer">
                      <input
                        type="checkbox"
                        checked={rule.is_enabled}
                        onChange={(e) => handleSaveRule(rule.id, { is_enabled: e.target.checked })}
                        className="sr-only peer"
                      />
                      <div className="w-9 h-5 bg-slate-200 peer-focus:outline-hidden rounded-full peer dark:bg-slate-700 peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-4 after:w-4 after:transition-all dark:border-slate-600 peer-checked:bg-pesage-blue"></div>
                    </label>
                  </div>

                  {rule.description && (
                    <p className="text-[11px] text-app-text-secondary">{rule.description}</p>
                  )}

                  <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5 pt-1 text-xs">
                    <div>
                      <label className="text-[10px] text-app-text-muted font-medium block mb-1">
                        Délai / Avance (Jours)
                      </label>
                      <input
                        type="number"
                        min="0"
                        max="365"
                        value={rule.lead_days}
                        onChange={(e) => handleSaveRule(rule.id, { lead_days: Number(e.target.value) })}
                        className="w-full px-2 py-1 text-xs rounded-md border border-app-border bg-app-bg text-app-text"
                      />
                    </div>

                    <div>
                      <label className="text-[10px] text-app-text-muted font-medium block mb-1">
                        Priorité par défaut
                      </label>
                      <select
                        value={rule.default_priority}
                        onChange={(e) => handleSaveRule(rule.id, { default_priority: e.target.value as PlanningPriority })}
                        className="w-full px-2 py-1 text-xs rounded-md border border-app-border bg-app-bg text-app-text"
                      >
                        <option value="LOW">Basse</option>
                        <option value="NORMAL">Normale</option>
                        <option value="HIGH">Haute</option>
                        <option value="URGENT">Urgente</option>
                      </select>
                    </div>

                    <div>
                      <label className="text-[10px] text-app-text-muted font-medium block mb-1">
                        Rappel par défaut
                      </label>
                      <select
                        value={rule.default_reminder_minutes}
                        onChange={(e) => handleSaveRule(rule.id, { default_reminder_minutes: Number(e.target.value) })}
                        className="w-full px-2 py-1 text-xs rounded-md border border-app-border bg-app-bg text-app-text"
                      >
                        {REMINDER_OPTIONS.map((opt) => (
                          <option key={opt.value} value={opt.value}>
                            {opt.label}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>

          <div className="pt-3 border-t border-app-border flex items-center justify-end">
            <Button variant="primary" size="sm" onClick={() => setIsRulesModalOpen(false)}>
              Fermer
            </Button>
          </div>
        </div>
      </Modal>

      {/* =================================================================== */}
      {/* CONFIRM DELETE DIALOG                                               */}
      {/* =================================================================== */}
      <ConfirmDialog
        isOpen={!!eventToDelete}
        onClose={() => setEventToDelete(null)}
        onConfirm={handleDeleteEvent}
        title="Supprimer l’événement"
        message={`Êtes-vous certain de vouloir supprimer l’événement "${eventToDelete?.title}" ? Cette action est irréversible.`}
        confirmText="Supprimer"
        cancelText="Annuler"
        variant="danger"
      />
    </div>
  );
};
