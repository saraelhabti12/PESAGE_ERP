import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { api, getApiErrorMessage } from '@/lib/api';
import {
  PurchaseReceipt,
  PurchaseOrder,
  PurchaseReceiptStatus,
  ReceiptFormData,
} from '@/types/purchase';
import { Warehouse } from '@/types/warehouse';
import { BusinessPartner } from '@/types/partner';
import { PageHeader } from '@/components/ui/PageHeader';
import { SearchBar } from '@/components/ui/SearchBar';
import { DataTable, Column } from '@/components/ui/DataTable';
import { Modal } from '@/components/ui/Modal';
import { FormField } from '@/components/ui/FormField';
import { Button } from '@/components/ui/Button';
import { DatePeriodFilter, DatePeriodValue } from '@/components/ui/DatePeriodFilter';
import { useNotification } from '@/context/NotificationContext';
import { formatDate, formatCurrency } from '@/lib/formatters';
import {
  PurchaseReceiptDocument,
} from '@/components/common/DocumentPrintTemplate';
import { DocumentPreviewModal } from '@/components/common/DocumentPreviewModal';

import {
  PackageCheck,
  Plus,
  Eye,
  CheckCircle,
  Clock,
  AlertCircle,
  Building,
  Warehouse as WarehouseIcon,
  Calendar,
  Printer,
  X,
  ClipboardList,
  Layers,
  ArrowRight,
  RotateCcw,
  RefreshCw,
  Info,
} from 'lucide-react';

export const SupplierReceiptsPage: React.FC = () => {
  const { showSuccess, showError } = useNotification();

  const [receipts, setReceipts] = useState<PurchaseReceipt[]>([]);
  const [suppliers, setSuppliers] = useState<BusinessPartner[]>([]);
  const [warehouses, setWarehouses] = useState<Warehouse[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  // Filters
  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [supplierFilter, setSupplierFilter] = useState<string>('ALL');
  const [warehouseFilter, setWarehouseFilter] = useState<string>('ALL');
  const [periodFilter, setPeriodFilter] = useState<DatePeriodValue>({
    preset: 'ALL',
    label: 'Toutes les dates',
  });

  // Modal states
  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [isPreviewModalOpen, setIsPreviewModalOpen] = useState(false);
  const [selectedReceipt, setSelectedReceipt] = useState<PurchaseReceipt | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Receivable orders state (loaded dynamically with dedicated loading & error states)
  const [receivableOrders, setReceivableOrders] = useState<PurchaseOrder[]>([]);
  const [isOrdersLoading, setIsOrdersLoading] = useState(false);
  const [ordersError, setOrdersError] = useState<string | null>(null);
  const [modalSupplierFilter, setModalSupplierFilter] = useState<string>('ALL');
  const [selectedOrder, setSelectedOrder] = useState<PurchaseOrder | null>(null);
  const [selectedOrderId, setSelectedOrderId] = useState<number | null>(null);

  // Form creation state
  const [receiptForm, setReceiptForm] = useState<ReceiptFormData>({
    reference: '',
    purchase_order_id: 0,
    warehouse_id: '',
    receipt_date: new Date().toISOString().split('T')[0],
    notes: '',
    items: [],
  });

  // Load orders eligible for receiving (status: APPROVED or PARTIALLY_RECEIVED)
  const loadReceivableOrders = useCallback(
    async (supplierId?: string) => {
      setIsOrdersLoading(true);
      setOrdersError(null);
      try {
        const params = new URLSearchParams();
        params.append('status', 'RECEIVABLE');
        params.append('size', '100');
        if (supplierId && supplierId !== 'ALL') {
          params.append('supplier_id', supplierId);
        }

        const res = await api.get<PurchaseOrder[]>(`/api/v1/purchases?${params.toString()}`);
        const raw = Array.isArray(res.data) ? res.data : (res.data as any)?.items || [];

        // Retain orders that are eligible for receipt (APPROVED or PARTIALLY_RECEIVED, with remaining quantity)
        const eligible = raw.filter((po: PurchaseOrder) => {
          if (po.status !== 'APPROVED' && po.status !== 'PARTIALLY_RECEIVED') return false;
          if (!po.items || po.items.length === 0) return true;
          return po.items.some((it) => (it.quantity_remaining ?? it.quantity_ordered) > 0);
        });

        setReceivableOrders(eligible);
      } catch (err) {
        const msg = getApiErrorMessage(err, "Impossible de charger les commandes d'achat éligibles.");
        setOrdersError(msg);
        showError(msg);
      } finally {
        setIsOrdersLoading(false);
      }
    },
    [showError]
  );

  const fetchData = useCallback(async () => {
    setIsLoading(true);
    try {
      const params = new URLSearchParams();
      if (periodFilter.dateFrom) params.append('start_date', periodFilter.dateFrom);
      if (periodFilter.dateTo) params.append('end_date', periodFilter.dateTo);
      if (statusFilter !== 'ALL') params.append('status', statusFilter);
      if (supplierFilter !== 'ALL') params.append('supplier_id', supplierFilter);
      if (warehouseFilter !== 'ALL') params.append('warehouse_id', warehouseFilter);
      if (searchTerm.trim()) params.append('search', searchTerm.trim());

      const [rcpRes, poRes, suppRes, whRes] = await Promise.all([
        api.get<PurchaseReceipt[]>(`/api/v1/purchase-receipts?${params.toString()}`),
        api.get<PurchaseOrder[]>('/api/v1/purchases?status=RECEIVABLE&size=100'),
        api.get<BusinessPartner[]>('/api/v1/partners?partner_type=SUPPLIER'),
        api.get<Warehouse[]>('/api/v1/warehouses'),
      ]);

      setReceipts(rcpRes.data);
      const rawPos = Array.isArray(poRes.data) ? poRes.data : (poRes.data as any)?.items || [];
      const eligiblePos = rawPos.filter((po: PurchaseOrder) => {
        if (po.status !== 'APPROVED' && po.status !== 'PARTIALLY_RECEIVED') return false;
        if (!po.items || po.items.length === 0) return true;
        return po.items.some((it) => (it.quantity_remaining ?? it.quantity_ordered) > 0);
      });
      setReceivableOrders(eligiblePos);
      const rawSupps = Array.isArray(suppRes.data) ? suppRes.data : (suppRes.data as any)?.items || [];
      setSuppliers(rawSupps);
      setWarehouses(whRes.data.filter((w) => w.is_active));
    } catch (err) {
      showError(getApiErrorMessage(err, 'Impossible de charger les réceptions fournisseurs.'));
    } finally {
      setIsLoading(false);
    }
  }, [periodFilter, statusFilter, supplierFilter, warehouseFilter, searchTerm, showError]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  // Handle supplier change inside the creation modal
  const handleModalSupplierChange = (newSuppId: string) => {
    setModalSupplierFilter(newSuppId);
    if (selectedOrder && newSuppId !== 'ALL' && String(selectedOrder.supplier_id) !== newSuppId) {
      setSelectedOrderId(null);
      setSelectedOrder(null);
      setReceiptForm((prev) => ({ ...prev, purchase_order_id: 0, items: [] }));
    }
    loadReceivableOrders(newSuppId);
  };

  // Handle order selection in creation form
  const handleSelectOrder = async (orderId: number) => {
    setSelectedOrderId(orderId);
    if (!orderId) {
      setSelectedOrder(null);
      setReceiptForm((prev) => ({ ...prev, purchase_order_id: 0, items: [] }));
      return;
    }

    try {
      const res = await api.get<PurchaseOrder>(`/api/v1/purchases/${orderId}`);
      const order = res.data;
      setSelectedOrder(order);

      const defaultWh = warehouses.length > 0 ? warehouses[0].id : '';
      const eligibleItems = (order.items || []).filter(
        (it) => (it.quantity_remaining ?? it.quantity_ordered) > 0
      );

      if (eligibleItems.length === 0) {
        showError("Cette commande d'achat est déjà entièrement réceptionnée (reste à recevoir = 0).");
        setSelectedOrderId(null);
        setSelectedOrder(null);
        setReceiptForm((prev) => ({ ...prev, purchase_order_id: 0, items: [] }));
        return;
      }

      setReceiptForm({
        reference: '',
        purchase_order_id: order.id,
        warehouse_id: defaultWh,
        receipt_date: new Date().toISOString().split('T')[0],
        notes: '',
        items: eligibleItems.map((it) => ({
          purchase_order_item_id: it.id,
          product_id: it.product_id,
          quantity_received: it.quantity_remaining ?? it.quantity_ordered,
          warehouse_id: defaultWh,
          notes: '',
        })),
      });
    } catch (err) {
      showError(getApiErrorMessage(err, 'Impossible de charger les détails de la commande.'));
    }
  };

  const handleUpdateItemQty = (index: number, qty: number) => {
    setReceiptForm((prev) => {
      const items = [...prev.items];
      items[index] = { ...items[index], quantity_received: Math.max(0, qty) };
      return { ...prev, items };
    });
  };

  const handleCreateReceipt = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!receiptForm.purchase_order_id) {
      showError("Veuillez sélectionner la commande d'achat.");
      return;
    }

    const validItems = receiptForm.items.filter((it) => Number(it.quantity_received) > 0);
    if (validItems.length === 0) {
      showError('Veuillez saisir une quantité supérieure à 0 pour au moins un produit.');
      return;
    }

    if (!receiptForm.warehouse_id) {
      showError('Veuillez sélectionner le dépôt de réception.');
      return;
    }

    // Verify each line does not exceed remaining quantity
    if (selectedOrder) {
      for (const line of validItems) {
        const orderItem = selectedOrder.items?.find((i) => i.id === line.purchase_order_item_id);
        const remaining = orderItem?.quantity_remaining ?? (orderItem ? orderItem.quantity_ordered - (orderItem.quantity_received || 0) : 0);
        if (Number(line.quantity_received) > Number(remaining)) {
          showError(
            `La quantité reçue pour '${orderItem?.product?.designation || 'produit'}' (${line.quantity_received}) dépasse le reste à recevoir (${remaining}).`
          );
          return;
        }
      }
    }

    setIsSubmitting(true);
    try {
      const payload = {
        reference: receiptForm.reference?.trim() || undefined,
        purchase_order_id: receiptForm.purchase_order_id,
        warehouse_id: Number(receiptForm.warehouse_id),
        receipt_date: receiptForm.receipt_date
          ? new Date(receiptForm.receipt_date).toISOString()
          : undefined,
        notes: receiptForm.notes?.trim() || null,
        items: validItems.map((it) => ({
          purchase_order_item_id: it.purchase_order_item_id,
          product_id: it.product_id,
          quantity_received: Number(it.quantity_received),
          warehouse_id: Number(it.warehouse_id || receiptForm.warehouse_id),
          notes: it.notes || null,
        })),
      };

      const res = await api.post<PurchaseReceipt>('/api/v1/purchase-receipts', payload);
      showSuccess(`Bon de réception ${res.data.reference} enregistré et stock mis à jour.`);
      setIsCreateModalOpen(false);
      setSelectedOrderId(null);
      setSelectedOrder(null);
      fetchData();
      loadReceivableOrders(modalSupplierFilter);
    } catch (err) {
      showError(getApiErrorMessage(err, 'Erreur lors de la création du bon de réception.'));
    } finally {
      setIsSubmitting(false);
    }
  };

  // Table columns
  const columns: Column<PurchaseReceipt>[] = [
    {
      header: 'Réf. Réception',
      accessor: (rcp) => (
        <span className="font-mono font-bold text-pesage-blue dark:text-blue-400 bg-blue-50 dark:bg-blue-950/60 px-2.5 py-1 rounded text-xs border border-blue-200 dark:border-blue-800">
          {rcp.reference}
        </span>
      ),
    },
    {
      header: 'Fournisseur',
      accessor: (rcp) => (
        <div className="flex items-center gap-1.5 font-semibold text-app-text-primary">
          <Building className="w-3.5 h-3.5 text-pesage-orange shrink-0" />
          <span>{rcp.purchase_order?.supplier?.legal_name || 'Fournisseur'}</span>
        </div>
      ),
    },
    {
      header: "Commande d'Achat",
      accessor: (rcp) => (
        <span className="font-mono text-xs text-app-text-secondary bg-slate-100 dark:bg-slate-800 px-2 py-0.5 rounded">
          {rcp.purchase_order?.reference || `Commande #${rcp.purchase_order_id}`}
        </span>
      ),
    },
    {
      header: 'Date Réception',
      accessor: (rcp) => formatDate(rcp.receipt_date),
    },
    {
      header: 'Dépôt Magasin',
      accessor: (rcp) => (
        <div className="flex items-center gap-1 text-xs text-app-text-secondary">
          <WarehouseIcon className="w-3.5 h-3.5 text-slate-500 shrink-0" />
          <span>{rcp.warehouse?.name || 'Magasin'}</span>
        </div>
      ),
    },
    {
      header: 'Articles Reçus',
      accessor: (rcp) => (
        <span className="font-mono text-xs font-semibold text-app-text-primary">
          {rcp.items ? rcp.items.reduce((sum, it) => sum + Number(it.quantity_received || 0), 0) : 0} unités
        </span>
      ),
      align: 'center',
    },
    {
      header: 'Statut',
      accessor: (rcp) => (
        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300">
          <CheckCircle className="w-3 h-3" /> Reçu / En Stock
        </span>
      ),
      align: 'center',
    },
    {
      header: 'Actions',
      accessor: (rcp) => (
        <div className="flex items-center justify-end gap-1.5">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setSelectedReceipt(rcp);
              setIsPreviewModalOpen(true);
            }}
            title="Consulter et Imprimer le Bon de Réception"
            className="text-app-text-secondary hover:text-pesage-blue"
          >
            <Printer className="w-4 h-4" />
          </Button>
        </div>
      ),
      align: 'right',
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Bons de Réception / BL Fournisseurs"
        subtitle="Suivi des entrées de marchandises et réceptions physiques des commandes fournisseurs"
        icon={PackageCheck}
        actions={
          <div className="flex items-center gap-2">
            <Button
              variant="primary"
              size="md"
              onClick={() => {
                const initialSupp = supplierFilter !== 'ALL' ? supplierFilter : 'ALL';
                setModalSupplierFilter(initialSupp);
                setSelectedOrderId(null);
                setSelectedOrder(null);
                setOrdersError(null);
                setReceiptForm({
                  reference: '',
                  purchase_order_id: 0,
                  warehouse_id: warehouses.length > 0 ? warehouses[0].id : '',
                  receipt_date: new Date().toISOString().split('T')[0],
                  notes: '',
                  items: [],
                });
                setIsCreateModalOpen(true);
                loadReceivableOrders(initialSupp);
              }}
              icon={Plus}
            >
              Nouvelle Réception
            </Button>
          </div>
        }
      />

      {/* KPI Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-app-card border border-app-border rounded-xl p-4 flex items-center justify-between shadow-xs">
          <div>
            <p className="text-xs font-medium text-app-text-secondary uppercase tracking-wider">
              Total Bons de Réception
            </p>
            <p className="text-xl font-bold font-mono text-app-text-primary mt-1">
              {receipts.length}
            </p>
          </div>
          <div className="p-3 bg-blue-50 dark:bg-blue-950/50 rounded-xl text-pesage-blue">
            <PackageCheck className="w-6 h-6" />
          </div>
        </div>

        <div className="bg-app-card border border-app-border rounded-xl p-4 flex items-center justify-between shadow-xs">
          <div>
            <p className="text-xs font-medium text-app-text-secondary uppercase tracking-wider">
              Unités Physiques Reçues
            </p>
            <p className="text-xl font-bold font-mono text-emerald-600 mt-1">
              {receipts.reduce(
                (sum, rcp) =>
                  sum + (rcp.items ? rcp.items.reduce((s, it) => s + Number(it.quantity_received || 0), 0) : 0),
                0
              )}
            </p>
          </div>
          <div className="p-3 bg-emerald-50 dark:bg-emerald-950/50 rounded-xl text-emerald-600">
            <CheckCircle className="w-6 h-6" />
          </div>
        </div>

        <div className="bg-app-card border border-app-border rounded-xl p-4 flex items-center justify-between shadow-xs">
          <div>
            <p className="text-xs font-medium text-app-text-secondary uppercase tracking-wider">
              Commandes en Attente de Réception
            </p>
            <p className="text-xl font-bold font-mono text-amber-600 mt-1">
              {receivableOrders.length}
            </p>
          </div>
          <div className="p-3 bg-amber-50 dark:bg-amber-950/50 rounded-xl text-amber-600">
            <Clock className="w-6 h-6" />
          </div>
        </div>
      </div>

      {/* Filters */}
      <div className="bg-app-card border border-app-border rounded-xl p-4 space-y-3 shadow-xs">
        <div className="flex flex-col lg:flex-row gap-3 items-center justify-between">
          <div className="w-full lg:w-72">
            <SearchBar
              value={searchTerm}
              onChange={setSearchTerm}
              placeholder="Rechercher réf, commande, fournisseur..."
            />
          </div>

          <div className="flex flex-wrap items-center gap-2.5 w-full lg:w-auto">
            {/* Supplier Filter */}
            <select
              value={supplierFilter}
              onChange={(e) => setSupplierFilter(e.target.value)}
              className="text-xs border border-app-border bg-app-card text-app-text-primary rounded-lg px-3 py-2 outline-hidden focus:ring-1 focus:ring-pesage-blue"
            >
              <option value="ALL">Tous les fournisseurs</option>
              {suppliers.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.legal_name}
                </option>
              ))}
            </select>

            {/* Warehouse Filter */}
            <select
              value={warehouseFilter}
              onChange={(e) => setWarehouseFilter(e.target.value)}
              className="text-xs border border-app-border bg-app-card text-app-text-primary rounded-lg px-3 py-2 outline-hidden focus:ring-1 focus:ring-pesage-blue"
            >
              <option value="ALL">Tous les dépôts</option>
              {warehouses.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.name}
                </option>
              ))}
            </select>

            {/* Date Period */}
            <DatePeriodFilter value={periodFilter} onChange={setPeriodFilter} />
          </div>
        </div>
      </div>

      {/* Table */}
      <DataTable
        columns={columns}
        data={receipts}
        keyExtractor={(rcp) => rcp.id}
        isLoading={isLoading}
        emptyTitle="Aucun bon de réception trouvé"
        emptyDescription="Aucun bon de réception ne correspond aux critères sélectionnés."
      />

      {/* Create Modal */}
      <Modal
        isOpen={isCreateModalOpen}
        onClose={() => setIsCreateModalOpen(false)}
        title="Création d'un Bon de Réception Fournisseur"
        maxWidth="xl"
      >
        <form onSubmit={handleCreateReceipt} className="space-y-5">
          {/* Status Feedback Banners */}
          {ordersError && (
            <div className="p-3 rounded-lg bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-900 text-rose-800 dark:text-rose-300 text-xs flex items-center justify-between">
              <div className="flex items-center gap-2">
                <AlertCircle className="w-4 h-4 shrink-0 text-rose-600" />
                <span>{ordersError}</span>
              </div>
              <Button
                size="sm"
                variant="outline"
                type="button"
                onClick={() => loadReceivableOrders(modalSupplierFilter)}
                className="text-xs border-rose-300 text-rose-700 hover:bg-rose-100"
              >
                <RefreshCw className="w-3 h-3 mr-1" /> Réessayer
              </Button>
            </div>
          )}

          {!isOrdersLoading && !ordersError && receivableOrders.length === 0 && (
            <div className="p-3.5 rounded-lg bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-900 text-amber-800 dark:text-amber-300 text-xs flex items-start gap-2.5">
              <Clock className="w-4 h-4 shrink-0 text-amber-600 mt-0.5" />
              <div className="space-y-1">
                <p className="font-semibold">Aucune commande d'achat approuvée en attente de réception</p>
                <p className="text-[11px] text-amber-700 dark:text-amber-400">
                  Pour pouvoir être réceptionnée, une commande d'achat doit être au statut <strong>« Approuvée »</strong> ou <strong>« Partiellement reçue »</strong> et comporter des articles avec un solde à recevoir supérieur à 0. Les commandes au statut <em>Brouillon</em> ou <em>En attente</em> doivent d'abord être validées dans le module <strong>Achats</strong>.
                  {modalSupplierFilter !== 'ALL' && " Vous pouvez basculer sur « Tous les fournisseurs » pour vérifier d'autres commandes."}
                </p>
                <div className="pt-1">
                  <a
                    href="/achats"
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 font-medium text-pesage-blue hover:underline"
                  >
                    Ouvrir les Commandes d'Achat pour approuver une commande &rarr;
                  </a>
                </div>
              </div>
            </div>
          )}

          {/* Supplier and Order Selectors */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <FormField label="Filtrer par Fournisseur">
              <select
                value={modalSupplierFilter}
                onChange={(e) => handleModalSupplierChange(e.target.value)}
                className="w-full text-sm border border-app-border bg-app-card text-app-text-primary rounded-lg p-2.5 outline-hidden focus:ring-1 focus:ring-pesage-blue"
              >
                <option value="ALL">Tous les fournisseurs</option>
                {suppliers.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.legal_name}
                  </option>
                ))}
              </select>
            </FormField>

            <div className="md:col-span-2">
              <FormField label="Commande d'Achat Fournisseur" required>
                <select
                  value={selectedOrderId || ''}
                  onChange={(e) => handleSelectOrder(Number(e.target.value))}
                  required
                  disabled={isOrdersLoading}
                  className="w-full text-sm border border-app-border bg-app-card text-app-text-primary rounded-lg p-2.5 outline-hidden focus:ring-1 focus:ring-pesage-blue disabled:opacity-60"
                >
                  {isOrdersLoading ? (
                    <option value="" disabled>
                      Chargement des commandes éligibles en cours...
                    </option>
                  ) : ordersError ? (
                    <option value="" disabled>
                      Erreur de chargement des commandes
                    </option>
                  ) : receivableOrders.length === 0 ? (
                    <option value="" disabled>
                      Aucune commande éligible (0 commande trouvée)
                    </option>
                  ) : (
                    <>
                      <option value="">
                        Sélectionner une commande ({receivableOrders.length} disponible{receivableOrders.length > 1 ? 's' : ''})...
                      </option>
                      {receivableOrders.map((po) => (
                        <option key={po.id} value={po.id}>
                          {po.reference} — {po.supplier?.legal_name || `Fournisseur #${po.supplier_id}`} ({po.status === 'APPROVED' ? 'Approuvée' : 'Partiellement reçue'})
                        </option>
                      ))}
                    </>
                  )}
                </select>
              </FormField>
            </div>
          </div>

          {/* Selected Order Summary Banner */}
          {selectedOrder && (
            <div className="p-3 bg-blue-50/70 dark:bg-blue-950/40 border border-blue-200 dark:border-blue-900 rounded-xl flex flex-wrap items-center justify-between gap-2 text-xs">
              <div className="flex items-center gap-2">
                <Building className="w-4 h-4 text-pesage-blue shrink-0" />
                <span className="font-semibold text-app-text-primary">
                  {selectedOrder.supplier?.legal_name || `Fournisseur #${selectedOrder.supplier_id}`}
                </span>
                {selectedOrder.supplier?.code && (
                  <span className="text-[11px] font-mono text-app-text-muted">({selectedOrder.supplier.code})</span>
                )}
              </div>
              <div className="flex items-center gap-3">
                <span className="text-app-text-muted">
                  Date commande: <strong>{formatDate(selectedOrder.order_date)}</strong>
                </span>
                <span className="text-app-text-muted">
                  Total TTC: <strong>{formatCurrency(selectedOrder.total_ttc)}</strong>
                </span>
                <span className="px-2 py-0.5 rounded-full font-bold text-[11px] bg-blue-100 text-pesage-blue dark:bg-blue-900/60 dark:text-blue-300">
                  {selectedOrder.status === 'APPROVED' ? 'Approuvée' : 'Partiellement reçue'}
                </span>
              </div>
            </div>
          )}

          {/* Warehouse and Receipt Header Fields */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <FormField label="Dépôt de Réception Principal" required>
              <select
                value={receiptForm.warehouse_id}
                onChange={(e) =>
                  setReceiptForm((prev) => ({
                    ...prev,
                    warehouse_id: Number(e.target.value),
                    items: prev.items.map((it) => ({ ...it, warehouse_id: Number(e.target.value) })),
                  }))
                }
                required
                className="w-full text-sm border border-app-border bg-app-card text-app-text-primary rounded-lg p-2.5 outline-hidden focus:ring-1 focus:ring-pesage-blue"
              >
                <option value="">Sélectionner un dépôt...</option>
                {warehouses.map((w) => (
                  <option key={w.id} value={w.id}>
                    {w.name} ({w.code})
                  </option>
                ))}
              </select>
            </FormField>

            <FormField label="Réf. BL Fournisseur (Optionnel)">
              <input
                type="text"
                value={receiptForm.reference || ''}
                onChange={(e) => setReceiptForm((prev) => ({ ...prev, reference: e.target.value }))}
                placeholder="Ex: BL-FOURN-98412 (généré si vide)"
                className="w-full text-sm border border-app-border bg-app-card text-app-text-primary rounded-lg p-2.5 outline-hidden focus:ring-1 focus:ring-pesage-blue font-mono"
              />
            </FormField>

            <FormField label="Date de Réception" required>
              <input
                type="date"
                value={receiptForm.receipt_date}
                onChange={(e) => setReceiptForm((prev) => ({ ...prev, receipt_date: e.target.value }))}
                required
                className="w-full text-sm border border-app-border bg-app-card text-app-text-primary rounded-lg p-2.5 outline-hidden focus:ring-1 focus:ring-pesage-blue"
              />
            </FormField>
          </div>

          {/* Lines Table */}
          {selectedOrder && receiptForm.items.length > 0 && (
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <h4 className="text-xs font-bold text-app-text-secondary uppercase tracking-wider">
                  Articles à Réceptionner ({receiptForm.items.length})
                </h4>
                <span className="text-xs text-app-text-muted">
                  Ajustez les quantités reçues pour chaque ligne
                </span>
              </div>

              <div className="border border-app-border rounded-xl overflow-hidden max-h-72 overflow-y-auto">
                <table className="w-full text-xs text-left">
                  <thead className="bg-slate-50 dark:bg-slate-900 border-b border-app-border text-app-text-secondary sticky top-0">
                    <tr>
                      <th className="p-2.5">Produit / Désignation</th>
                      <th className="p-2.5 text-center">Commandé</th>
                      <th className="p-2.5 text-center">Déjà reçu</th>
                      <th className="p-2.5 text-center text-amber-600">Reste à livrer</th>
                      <th className="p-2.5 text-center w-28 text-pesage-blue font-bold">Qté à Réceptionner</th>
                      <th className="p-2.5">Dépôt d'entrée</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-app-border">
                    {receiptForm.items.map((it, idx) => {
                      const orderItem = selectedOrder.items?.find((i) => i.id === it.purchase_order_item_id);
                      const ordered = orderItem?.quantity_ordered || 0;
                      const alreadyReceived = orderItem?.quantity_received || 0;
                      const remaining = orderItem?.quantity_remaining ?? (ordered - alreadyReceived);
                      const isExceeded = Number(it.quantity_received) > Number(remaining);

                      return (
                        <tr key={it.purchase_order_item_id} className="hover:bg-slate-50/50 dark:hover:bg-slate-800/50">
                          <td className="p-2.5">
                            <p className="font-semibold text-app-text-primary">
                              {orderItem?.product?.designation || `Produit #${it.product_id}`}
                            </p>
                            {orderItem?.product?.sku && (
                              <p className="text-[11px] text-app-text-muted font-mono">{orderItem.product.sku}</p>
                            )}
                          </td>
                          <td className="p-2.5 text-center font-mono">{ordered}</td>
                          <td className="p-2.5 text-center font-mono text-app-text-muted">{alreadyReceived}</td>
                          <td className="p-2.5 text-center font-mono font-bold text-amber-600">{remaining}</td>
                          <td className="p-2.5 text-center">
                            <input
                              type="number"
                              min="0"
                              max={remaining}
                              step="0.01"
                              value={it.quantity_received}
                              onChange={(e) => handleUpdateItemQty(idx, parseFloat(e.target.value) || 0)}
                              className={`w-24 text-center border rounded p-1 font-bold font-mono text-sm focus:ring-1 ${
                                isExceeded
                                  ? 'border-rose-500 bg-rose-50 dark:bg-rose-950/40 text-rose-700'
                                  : 'border-app-border bg-app-card text-app-text-primary focus:ring-pesage-blue'
                              }`}
                            />
                            {isExceeded && (
                              <p className="text-[10px] text-rose-600 font-semibold mt-0.5">Dépasse le solde ({remaining})</p>
                            )}
                          </td>
                          <td className="p-2.5">
                            <select
                              value={it.warehouse_id || receiptForm.warehouse_id}
                              onChange={(e) => {
                                const whId = Number(e.target.value);
                                setReceiptForm((prev) => {
                                  const items = [...prev.items];
                                  items[idx] = { ...items[idx], warehouse_id: whId };
                                  return { ...prev, items };
                                });
                              }}
                              className="text-xs border border-app-border bg-app-card rounded p-1 w-full"
                            >
                              {warehouses.map((w) => (
                                <option key={w.id} value={w.id}>
                                  {w.name}
                                </option>
                              ))}
                            </select>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          <FormField label="Remarques / Observations sur la réception">
            <textarea
              rows={2}
              value={receiptForm.notes || ''}
              onChange={(e) => setReceiptForm((prev) => ({ ...prev, notes: e.target.value }))}
              placeholder="État des colis, anomalies, référence transporteur..."
              className="w-full text-xs border border-app-border bg-app-card text-app-text-primary rounded-lg p-2.5 outline-hidden focus:ring-1 focus:ring-pesage-blue"
            />
          </FormField>

          <div className="flex justify-end gap-2 pt-3 border-t border-app-border">
            <Button
              type="button"
              variant="outline"
              onClick={() => setIsCreateModalOpen(false)}
              disabled={isSubmitting}
            >
              Annuler
            </Button>
            <Button
              type="submit"
              variant="primary"
              disabled={
                isSubmitting ||
                !selectedOrderId ||
                receiptForm.items.length === 0 ||
                receiptForm.items.some(
                  (it) => {
                    const orderItem = selectedOrder?.items?.find((i) => i.id === it.purchase_order_item_id);
                    const remaining = orderItem?.quantity_remaining ?? (orderItem ? orderItem.quantity_ordered - (orderItem.quantity_received || 0) : 0);
                    return Number(it.quantity_received) > Number(remaining) || Number(it.quantity_received) <= 0;
                  }
                )
              }
            >
              {isSubmitting ? 'Validation...' : 'Confirmer la Réception & Entrée en Stock'}
            </Button>
          </div>
        </form>
      </Modal>

      {/* Preview / Print Modal */}
      {selectedReceipt && (
        <DocumentPreviewModal
          isOpen={isPreviewModalOpen}
          onClose={() => {
            setIsPreviewModalOpen(false);
            setSelectedReceipt(null);
          }}
          title={`Bon de Réception Fournisseur — ${selectedReceipt.reference}`}
          documentRef={selectedReceipt.reference}
        >
          <PurchaseReceiptDocument receipt={selectedReceipt} />
        </DocumentPreviewModal>
      )}
    </div>
  );
};
