import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { api, getApiErrorMessage } from '@/lib/api';
import {
  CreditNote,
  CreditNoteCreate,
  CreditNoteItemCreate,
  CreditNoteReason,
  CreditNoteStatus,
  CreditNoteType,
} from '@/types/creditNotes';
import { Invoice } from '@/types/invoices';
import { Warehouse } from '@/types/warehouse';
import { BusinessPartner } from '@/types/partner';
import { PageHeader } from '@/components/ui/PageHeader';
import { SearchBar } from '@/components/ui/SearchBar';
import { DataTable, Column } from '@/components/ui/DataTable';
import { Modal } from '@/components/ui/Modal';
import { FormField } from '@/components/ui/FormField';
import { Button } from '@/components/ui/Button';
import { DatePeriodFilter, DatePeriodValue } from '@/components/ui/DatePeriodFilter';
import { ConfirmDialog } from '@/components/ui/ConfirmDialog';
import { useNotification } from '@/context/NotificationContext';
import { formatCurrency, formatDate } from '@/lib/formatters';
import {
  SupplierCreditNoteDocument,
} from '@/components/common/DocumentPrintTemplate';
import { DocumentPreviewModal } from '@/components/common/DocumentPreviewModal';

import {
  FileText,
  RotateCcw,
  Plus,
  Download,
  Eye,
  Trash2,
  CheckCircle,
  Clock,
  AlertCircle,
  Building,
  Package,
  Calendar,
  Printer,
  X,
  ShoppingBag,
  ArrowDownLeft,
} from 'lucide-react';

const REASON_LABELS: Record<string, string> = {
  RETURN: 'Retour marchandise fournisseur',
  BILLING_ERROR: 'Erreur de facturation',
  COMMERCIAL_DISCOUNT: 'Remise commerciale',
  PARTIAL_CANCELLATION: 'Annulation partielle',
  PRICE_CORRECTION: 'Correction tarifaire',
  DEFECTIVE_PRODUCT: 'Produit défectueux / non conforme',
  OTHER: 'Autre motif',
};

export const SupplierCreditNotesPage: React.FC = () => {
  const { showSuccess, showError } = useNotification();

  const [creditNotes, setCreditNotes] = useState<CreditNote[]>([]);
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [suppliers, setSuppliers] = useState<BusinessPartner[]>([]);
  const [warehouses, setWarehouses] = useState<Warehouse[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  // Filters
  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [supplierFilter, setSupplierFilter] = useState<string>('ALL');
  const [reasonFilter, setReasonFilter] = useState<string>('ALL');
  const [periodFilter, setPeriodFilter] = useState<DatePeriodValue>({
    preset: 'ALL',
    label: 'Toutes les dates',
  });

  // Modal states
  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [isPreviewModalOpen, setIsPreviewModalOpen] = useState(false);
  const [selectedCreditNote, setSelectedCreditNote] = useState<CreditNote | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Form creation state
  const [selectedInvoiceId, setSelectedInvoiceId] = useState<number | null>(null);
  const [creditReason, setCreditReason] = useState<CreditNoteReason>(CreditNoteReason.RETURN);
  const [reasonDetails, setReasonDetails] = useState('');
  const [formNotes, setFormNotes] = useState('');
  const [itemsToCredit, setItemsToCredit] = useState<
    Array<{
      invoice_item_id: number;
      product_id?: number | null;
      description: string;
      unit_price_ht: number;
      tax_rate: number;
      discount_rate: number;
      max_quantity: number;
      quantity: number;
      return_to_stock: boolean;
      warehouse_id?: number | null;
    }>
  >([]);

  // Cancel dialog
  const [cancelDialogOpen, setCancelDialogOpen] = useState(false);
  const [cnToCancel, setCnToCancel] = useState<CreditNote | null>(null);

  const fetchData = useCallback(async () => {
    setIsLoading(true);
    try {
      const params = new URLSearchParams();
      params.append('credit_note_type', 'SUPPLIER');
      if (periodFilter.dateFrom) params.append('date_from', periodFilter.dateFrom);
      if (periodFilter.dateTo) params.append('date_to', periodFilter.dateTo);
      if (statusFilter !== 'ALL') params.append('status', statusFilter);
      if (supplierFilter !== 'ALL') params.append('supplier_id', supplierFilter);
      if (reasonFilter !== 'ALL') params.append('reason', reasonFilter);
      if (searchTerm.trim()) params.append('search', searchTerm.trim());

      const [cnRes, invRes, suppRes, whRes] = await Promise.all([
        api.get<CreditNote[]>(`/api/v1/credit-notes?${params.toString()}`),
        api.get<Invoice[]>('/api/v1/invoices?invoice_type=SUPPLIER'),
        api.get<BusinessPartner[]>('/api/v1/partners?partner_type=SUPPLIER'),
        api.get<Warehouse[]>('/api/v1/warehouses'),
      ]);

      setCreditNotes(cnRes.data);
      setInvoices(invRes.data);
      const rawSupps = Array.isArray(suppRes.data) ? suppRes.data : (suppRes.data as any)?.items || [];
      setSuppliers(rawSupps);
      setWarehouses(whRes.data.filter((w) => w.is_active));
    } catch (err) {
      showError(getApiErrorMessage(err, 'Impossible de charger les avoirs fournisseurs.'));
    } finally {
      setIsLoading(false);
    }
  }, [periodFilter, statusFilter, supplierFilter, reasonFilter, searchTerm, showError]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  // Handle invoice selection in create modal
  const handleSelectInvoice = (invoiceId: number) => {
    setSelectedInvoiceId(invoiceId);
    const invoice = invoices.find((inv) => inv.id === invoiceId);
    if (invoice && invoice.items) {
      const defaultWh = warehouses.length > 0 ? warehouses[0].id : null;
      setItemsToCredit(
        invoice.items.map((item) => ({
          invoice_item_id: item.id,
          product_id: item.product_id,
          description: item.description || `Article #${item.id}`,
          unit_price_ht: item.unit_price_ht,
          tax_rate: item.tax_rate,
          discount_rate: item.discount_rate || 0,
          max_quantity: item.quantity,
          quantity: item.quantity,
          return_to_stock: false,
          warehouse_id: defaultWh,
        }))
      );
    } else {
      setItemsToCredit([]);
    }
  };

  const handleUpdateItemQty = (index: number, qty: number) => {
    setItemsToCredit((prev) => {
      const updated = [...prev];
      const max = updated[index].max_quantity;
      updated[index].quantity = Math.max(0, Math.min(qty, max));
      return updated;
    });
  };

  const handleToggleReturnStock = (index: number, returnStock: boolean) => {
    setItemsToCredit((prev) => {
      const updated = [...prev];
      updated[index].return_to_stock = returnStock;
      return updated;
    });
  };

  const handleUpdateItemWarehouse = (index: number, warehouseId: number) => {
    setItemsToCredit((prev) => {
      const updated = [...prev];
      updated[index].warehouse_id = warehouseId;
      return updated;
    });
  };

  // Live calculation of totals for creation modal
  const formCalculations = useMemo(() => {
    let subtotalHt = 0;
    let totalTax = 0;
    let totalTtc = 0;

    itemsToCredit.forEach((it) => {
      if (it.quantity > 0) {
        const gross = it.quantity * it.unit_price_ht;
        const discount = gross * ((it.discount_rate || 0) / 100);
        const lineHt = gross - discount;
        const lineTax = lineHt * ((it.tax_rate || 20) / 100);
        subtotalHt += lineHt;
        totalTax += lineTax;
        totalTtc += lineHt + lineTax;
      }
    });

    return {
      subtotalHt: Math.round(subtotalHt * 100) / 100,
      totalTax: Math.round(totalTax * 100) / 100,
      totalTtc: Math.round(totalTtc * 100) / 100,
    };
  }, [itemsToCredit]);

  const handleCreateCreditNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedInvoiceId) {
      showError("Veuillez sélectionner la facture d'achat fournisseur.");
      return;
    }

    const validLines = itemsToCredit.filter((it) => it.quantity > 0);
    if (validLines.length === 0) {
      showError('Veuillez créditer au moins une ligne avec une quantité supérieure à 0.');
      return;
    }

    for (const line of validLines) {
      if (line.return_to_stock && !line.warehouse_id) {
        showError(`Veuillez sélectionner le dépôt pour la sortie de stock de '${line.description}'.`);
        return;
      }
    }

    setIsSubmitting(true);
    try {
      const payload: CreditNoteCreate = {
        invoice_id: selectedInvoiceId,
        credit_note_type: CreditNoteType.SUPPLIER,
        reason: creditReason,
        reason_details: reasonDetails.trim() || undefined,
        notes: formNotes.trim() || undefined,
        items: validLines.map(
          (line): CreditNoteItemCreate => ({
            invoice_item_id: line.invoice_item_id,
            product_id: line.product_id,
            warehouse_id: line.return_to_stock ? line.warehouse_id : null,
            description: line.description,
            quantity: line.quantity,
            unit_price_ht: line.unit_price_ht,
            tax_rate: line.tax_rate,
            discount_rate: line.discount_rate,
            return_to_stock: line.return_to_stock,
          })
        ),
      };

      const res = await api.post<CreditNote>('/api/v1/credit-notes', payload);
      showSuccess(`Avoir fournisseur ${res.data.reference} généré avec succès.`);
      setIsCreateModalOpen(false);
      setSelectedInvoiceId(null);
      setItemsToCredit([]);
      setReasonDetails('');
      setFormNotes('');
      fetchData();
    } catch (err) {
      showError(getApiErrorMessage(err, "Erreur lors de l'émission de l'avoir fournisseur."));
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleCancelCreditNote = async () => {
    if (!cnToCancel) return;
    setIsSubmitting(true);
    try {
      await api.post(`/api/v1/credit-notes/${cnToCancel.id}/cancel`);
      showSuccess(`Avoir fournisseur ${cnToCancel.reference} annulé avec succès.`);
      setCancelDialogOpen(false);
      setCnToCancel(null);
      fetchData();
    } catch (err) {
      showError(getApiErrorMessage(err, "Erreur lors de l'annulation de l'avoir fournisseur."));
    } finally {
      setIsSubmitting(false);
    }
  };

  // Table columns
  const columns: Column<CreditNote>[] = [
    {
      header: 'Référence Avoir',
      accessor: (cn) => (
        <span className="font-mono font-bold text-amber-700 dark:text-amber-400 bg-amber-50 dark:bg-amber-950/60 px-2.5 py-1 rounded text-xs border border-amber-200 dark:border-amber-800">
          {cn.reference}
        </span>
      ),
    },
    {
      header: 'Fournisseur',
      accessor: (cn) => (
        <div className="flex items-center gap-1.5 font-semibold text-app-text-primary">
          <Building className="w-3.5 h-3.5 text-pesage-orange shrink-0" />
          <span>{cn.supplier?.legal_name || `Fournisseur #${cn.supplier_id || ''}`}</span>
        </div>
      ),
    },
    {
      header: "Facture d'Origine",
      accessor: (cn) => (
        <span className="font-mono text-xs text-app-text-secondary bg-slate-100 dark:bg-slate-800 px-2 py-0.5 rounded">
          {cn.invoice?.reference || `Facture #${cn.invoice_id}`}
        </span>
      ),
    },
    {
      header: 'Date Avoir',
      accessor: (cn) => formatDate(cn.credit_note_date),
    },
    {
      header: 'Motif',
      accessor: (cn) => (
        <span className="text-xs font-medium text-slate-700 dark:text-slate-300">
          {REASON_LABELS[cn.reason] || cn.reason}
        </span>
      ),
    },
    {
      header: 'Montant HT',
      accessor: (cn) => (
        <span className="font-mono text-xs">{formatCurrency(cn.subtotal_ht)}</span>
      ),
      align: 'right',
    },
    {
      header: 'TVA',
      accessor: (cn) => (
        <span className="font-mono text-xs text-app-text-muted">{formatCurrency(cn.tax_amount)}</span>
      ),
      align: 'right',
    },
    {
      header: 'Total TTC Crédité',
      accessor: (cn) => (
        <span className="font-mono font-bold text-sm text-amber-700 dark:text-amber-400">
          {formatCurrency(cn.total_ttc)}
        </span>
      ),
      align: 'right',
    },
    {
      header: 'Statut',
      accessor: (cn) => {
        if (cn.status === CreditNoteStatus.CANCELLED) {
          return (
            <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-rose-100 text-rose-800 dark:bg-rose-950/60 dark:text-rose-300">
              <AlertCircle className="w-3 h-3" /> Annulé
            </span>
          );
        }
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300">
            <CheckCircle className="w-3 h-3" /> Validé
          </span>
        );
      },
      align: 'center',
    },
    {
      header: 'Actions',
      accessor: (cn) => (
        <div className="flex items-center justify-end gap-1.5">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setSelectedCreditNote(cn);
              setIsPreviewModalOpen(true);
            }}
            title="Consulter et Imprimer l'Avoir"
            className="text-app-text-secondary hover:text-pesage-orange"
          >
            <Printer className="w-4 h-4" />
          </Button>

          {cn.status !== CreditNoteStatus.CANCELLED && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                setCnToCancel(cn);
                setCancelDialogOpen(true);
              }}
              title="Annuler l'Avoir"
              className="text-app-text-secondary hover:text-rose-600"
            >
              <RotateCcw className="w-4 h-4" />
            </Button>
          )}
        </div>
      ),
      align: 'right',
    },
  ];

  // Eligible invoices for credit note creation
  const eligibleInvoices = useMemo(() => {
    return invoices.filter((inv) => inv.status !== 'CANCELLED');
  }, [invoices]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Avoirs Fournisseurs"
        subtitle="Gestion des notes de crédit et retours marchandises aux fournisseurs"
        icon={RotateCcw}
        actions={
          <div className="flex items-center gap-2">
            <Button
              variant="primary"
              size="md"
              onClick={() => {
                setSelectedInvoiceId(null);
                setItemsToCredit([]);
                setReasonDetails('');
                setFormNotes('');
                setIsCreateModalOpen(true);
              }}
              icon={Plus}
            >
              Nouvel Avoir Fournisseur
            </Button>
          </div>
        }
      />

      {/* KPI Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-app-card border border-app-border rounded-xl p-4 flex items-center justify-between shadow-xs">
          <div>
            <p className="text-xs font-medium text-app-text-secondary uppercase tracking-wider">
              Total Avoirs Fournisseurs
            </p>
            <p className="text-xl font-bold font-mono text-app-text-primary mt-1">
              {formatCurrency(
                creditNotes
                  .filter((cn) => cn.status !== CreditNoteStatus.CANCELLED)
                  .reduce((sum, cn) => sum + Number(cn.total_ttc || 0), 0)
              )}
            </p>
          </div>
          <div className="p-3 bg-amber-50 dark:bg-amber-950/50 rounded-xl text-amber-600">
            <RotateCcw className="w-6 h-6" />
          </div>
        </div>

        <div className="bg-app-card border border-app-border rounded-xl p-4 flex items-center justify-between shadow-xs">
          <div>
            <p className="text-xs font-medium text-app-text-secondary uppercase tracking-wider">
              Avoirs Actifs
            </p>
            <p className="text-xl font-bold font-mono text-emerald-600 mt-1">
              {creditNotes.filter((cn) => cn.status !== CreditNoteStatus.CANCELLED).length}
            </p>
          </div>
          <div className="p-3 bg-emerald-50 dark:bg-emerald-950/50 rounded-xl text-emerald-600">
            <CheckCircle className="w-6 h-6" />
          </div>
        </div>

        <div className="bg-app-card border border-app-border rounded-xl p-4 flex items-center justify-between shadow-xs">
          <div>
            <p className="text-xs font-medium text-app-text-secondary uppercase tracking-wider">
              Avoirs Annulés
            </p>
            <p className="text-xl font-bold font-mono text-rose-600 mt-1">
              {creditNotes.filter((cn) => cn.status === CreditNoteStatus.CANCELLED).length}
            </p>
          </div>
          <div className="p-3 bg-rose-50 dark:bg-rose-950/50 rounded-xl text-rose-600">
            <AlertCircle className="w-6 h-6" />
          </div>
        </div>
      </div>

      {/* Filter Bar */}
      <div className="bg-app-card border border-app-border rounded-xl p-4 space-y-3 shadow-xs">
        <div className="flex flex-col lg:flex-row gap-3 items-center justify-between">
          <div className="w-full lg:w-72">
            <SearchBar
              value={searchTerm}
              onChange={setSearchTerm}
              placeholder="Rechercher réf, facture, fournisseur..."
            />
          </div>

          <div className="flex flex-wrap items-center gap-2.5 w-full lg:w-auto">
            {/* Supplier Filter */}
            <select
              value={supplierFilter}
              onChange={(e) => setSupplierFilter(e.target.value)}
              className="text-xs border border-app-border bg-app-card text-app-text-primary rounded-lg px-3 py-2 outline-hidden focus:ring-1 focus:ring-pesage-orange"
            >
              <option value="ALL">Tous les fournisseurs</option>
              {suppliers.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.legal_name}
                </option>
              ))}
            </select>

            {/* Status Filter */}
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="text-xs border border-app-border bg-app-card text-app-text-primary rounded-lg px-3 py-2 outline-hidden focus:ring-1 focus:ring-pesage-orange"
            >
              <option value="ALL">Tous les statuts</option>
              <option value="ISSUED">Validé</option>
              <option value="CANCELLED">Annulé</option>
            </select>

            {/* Reason Filter */}
            <select
              value={reasonFilter}
              onChange={(e) => setReasonFilter(e.target.value)}
              className="text-xs border border-app-border bg-app-card text-app-text-primary rounded-lg px-3 py-2 outline-hidden focus:ring-1 focus:ring-pesage-orange"
            >
              <option value="ALL">Tous les motifs</option>
              {Object.entries(REASON_LABELS).map(([k, label]) => (
                <option key={k} value={k}>
                  {label}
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
        data={creditNotes}
        keyExtractor={(cn) => cn.id}
        isLoading={isLoading}
        emptyTitle="Aucun avoir fournisseur trouvé"
        emptyDescription="Aucun avoir fournisseur ne correspond aux critères sélectionnés."
      />

      {/* Modal Création Avoir Fournisseur */}
      <Modal
        isOpen={isCreateModalOpen}
        onClose={() => setIsCreateModalOpen(false)}
        title="Création d'un Avoir Fournisseur"
        maxWidth="xl"
      >
        <form onSubmit={handleCreateCreditNote} className="space-y-5">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <FormField label="Facture Fournisseur d'Origine" required>
              <select
                value={selectedInvoiceId || ''}
                onChange={(e) => handleSelectInvoice(Number(e.target.value))}
                required
                className="w-full text-sm border border-app-border bg-app-card text-app-text-primary rounded-lg p-2.5 outline-hidden focus:ring-1 focus:ring-pesage-orange"
              >
                <option value="">Sélectionner une facture d'achat...</option>
                {eligibleInvoices.map((inv) => (
                  <option key={inv.id} value={inv.id}>
                    {inv.reference} — {inv.supplier?.legal_name || `Fournisseur #${inv.supplier_id}`} ({formatCurrency(inv.total_ttc)})
                  </option>
                ))}
              </select>
            </FormField>

            <FormField label="Motif de l'Avoir" required>
              <select
                value={creditReason}
                onChange={(e) => setCreditReason(e.target.value as CreditNoteReason)}
                className="w-full text-sm border border-app-border bg-app-card text-app-text-primary rounded-lg p-2.5 outline-hidden focus:ring-1 focus:ring-pesage-orange"
              >
                {Object.entries(REASON_LABELS).map(([k, label]) => (
                  <option key={k} value={k}>
                    {label}
                  </option>
                ))}
              </select>
            </FormField>
          </div>

          {selectedInvoiceId && (
            <>
              {/* Items Table */}
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <h4 className="text-xs font-bold text-app-text-secondary uppercase tracking-wider">
                    Articles de la Facture à Créditer
                  </h4>
                  <span className="text-xs text-app-text-muted">
                    Saisissez la quantité à créditer pour chaque ligne
                  </span>
                </div>

                <div className="border border-app-border rounded-xl overflow-hidden max-h-72 overflow-y-auto">
                  <table className="w-full text-xs text-left">
                    <thead className="bg-slate-50 dark:bg-slate-900 border-b border-app-border text-app-text-secondary sticky top-0">
                      <tr>
                        <th className="p-2.5">Désignation</th>
                        <th className="p-2.5 text-right">P.U. HT</th>
                        <th className="p-2.5 text-center">TVA</th>
                        <th className="p-2.5 text-center">Qté Facturée</th>
                        <th className="p-2.5 text-center w-24">Qté Avoir</th>
                        <th className="p-2.5 text-center">Retour Stock</th>
                        <th className="p-2.5">Dépôt Sortie</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-app-border">
                      {itemsToCredit.map((it, idx) => (
                        <tr key={it.invoice_item_id} className="hover:bg-slate-50/50 dark:hover:bg-slate-800/50">
                          <td className="p-2.5 font-medium text-app-text-primary">{it.description}</td>
                          <td className="p-2.5 text-right font-mono">{formatCurrency(it.unit_price_ht)}</td>
                          <td className="p-2.5 text-center font-mono">{it.tax_rate}%</td>
                          <td className="p-2.5 text-center font-bold text-slate-600">{it.max_quantity}</td>
                          <td className="p-2.5 text-center">
                            <input
                              type="number"
                              min="0"
                              max={it.max_quantity}
                              step="0.01"
                              value={it.quantity}
                              onChange={(e) => handleUpdateItemQty(idx, parseFloat(e.target.value) || 0)}
                              className="w-20 text-center border border-app-border rounded p-1 font-bold font-mono text-xs focus:ring-1 focus:ring-pesage-orange"
                            />
                          </td>
                          <td className="p-2.5 text-center">
                            <input
                              type="checkbox"
                              checked={it.return_to_stock}
                              onChange={(e) => handleToggleReturnStock(idx, e.target.checked)}
                              className="w-4 h-4 text-pesage-orange rounded border-app-border"
                              title="Déduire physiquement du stock pour retour au fournisseur"
                            />
                          </td>
                          <td className="p-2.5">
                            {it.return_to_stock ? (
                              <select
                                value={it.warehouse_id || ''}
                                onChange={(e) => handleUpdateItemWarehouse(idx, Number(e.target.value))}
                                className="text-xs border border-app-border bg-app-card rounded p-1 w-full"
                              >
                                {warehouses.map((w) => (
                                  <option key={w.id} value={w.id}>
                                    {w.name}
                                  </option>
                                ))}
                              </select>
                            ) : (
                              <span className="text-xs text-app-text-muted italic">Sans impact stock</span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Totals Preview */}
              <div className="bg-amber-50/50 dark:bg-amber-950/30 border border-amber-200/60 dark:border-amber-800/60 rounded-xl p-3 flex justify-between items-center text-xs">
                <span className="text-amber-900 dark:text-amber-300 font-semibold">
                  Totaux de l'avoir fournisseur calculés :
                </span>
                <div className="flex items-center gap-4 font-mono">
                  <span>Total HT : <strong>{formatCurrency(formCalculations.subtotalHt)}</strong></span>
                  <span>TVA : <strong>{formatCurrency(formCalculations.totalTax)}</strong></span>
                  <span className="text-sm font-bold text-amber-700 dark:text-amber-400">
                    Total TTC : {formatCurrency(formCalculations.totalTtc)}
                  </span>
                </div>
              </div>

              {/* Notes */}
              <FormField label="Remarques / Précisions">
                <textarea
                  rows={2}
                  value={formNotes}
                  onChange={(e) => setFormNotes(e.target.value)}
                  placeholder="Remarques éventuelles sur la note de crédit ou le retour..."
                  className="w-full text-xs border border-app-border bg-app-card text-app-text-primary rounded-lg p-2.5 outline-hidden focus:ring-1 focus:ring-pesage-orange"
                />
              </FormField>
            </>
          )}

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
              disabled={isSubmitting || !selectedInvoiceId || formCalculations.totalTtc <= 0}
            >
              {isSubmitting ? 'Enregistrement...' : 'Émettre l’Avoir Fournisseur'}
            </Button>
          </div>
        </form>
      </Modal>

      {/* Preview / Print Modal */}
      {selectedCreditNote && (
        <DocumentPreviewModal
          isOpen={isPreviewModalOpen}
          onClose={() => {
            setIsPreviewModalOpen(false);
            setSelectedCreditNote(null);
          }}
          title={`Avoir Fournisseur — ${selectedCreditNote.reference}`}
          documentRef={selectedCreditNote.reference}
        >
          <SupplierCreditNoteDocument creditNote={selectedCreditNote} />
        </DocumentPreviewModal>
      )}

      {/* Confirm Cancel Dialog */}
      <ConfirmDialog
        isOpen={cancelDialogOpen}
        title="Annulation de l'Avoir Fournisseur"
        message={`Êtes-vous sûr de vouloir annuler l'avoir fournisseur ${cnToCancel?.reference} ? Cette action réajustera le solde de la facture d'achat et réintégrera le stock si des articles avaient été retournés.`}
        confirmLabel="Confirmer l'annulation"
        variant="danger"
        onConfirm={handleCancelCreditNote}
        onClose={() => {
          setCancelDialogOpen(false);
          setCnToCancel(null);
        }}
        isLoading={isSubmitting}
      />
    </div>
  );
};
