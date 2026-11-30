/**
 * Boutons d'impression réutilisables pour les nouveaux modèles A4.
 * Ils ne font que des lectures (GET) sur des endpoints existants, déjà
 * protégés côté backend par les permissions : aucune donnée n'est écrite.
 */
import React, { useState } from 'react';
import { Printer, FileSpreadsheet, Loader2, AlertCircle } from 'lucide-react';
import { api, getApiErrorMessage } from '@/lib/api';
import { BusinessPartner } from '@/types/partner';
import { DocumentPreviewModal } from '@/components/common/DocumentPreviewModal';
import { Modal } from '@/components/ui/Modal';
import { MOVEMENT_TYPE_CONFIG } from '@/constants/stock';
import { formatDateShort } from '@/lib/formatters';
import {
  AccountStatementDocument,
  PaymentReceiptDocument,
  PaymentReceiptPayment,
  PaymentReceiptVariant,
  PrintableStockMovement,
  StockMovementDocument,
  paymentMethodLabel,
} from './AdditionalPrintDocuments';
import {
  StatementCreditNoteInput,
  StatementInvoiceInput,
  StatementLine,
  StatementPaymentInput,
  buildStatementLines,
} from './accountStatement';

const asList = <T,>(data: unknown): T[] =>
  Array.isArray(data) ? (data as T[]) : ((data as { items?: T[] } | null)?.items || []);

// -------------------------------------------------------------------------
// Reçu de paiement (client / fournisseur)
// -------------------------------------------------------------------------
export const PaymentReceiptPrintButton: React.FC<{
  payment: PaymentReceiptPayment;
  variant: PaymentReceiptVariant;
  partner?: Partial<BusinessPartner> | null;
  invoiceReference?: string | null;
}> = ({ payment, variant, partner, invoiceReference }) => {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="p-1 rounded text-slate-500 hover:text-[#001BB7] hover:bg-blue-50 transition"
        title={variant === 'customer' ? "Imprimer le reçu d'encaissement" : 'Imprimer le reçu de paiement'}
      >
        <Printer className="w-3.5 h-3.5" />
      </button>
      <DocumentPreviewModal
        isOpen={open}
        onClose={() => setOpen(false)}
        title={variant === 'customer' ? "Aperçu Reçu d'Encaissement Client" : 'Aperçu Reçu de Paiement Fournisseur'}
        documentRef={payment.reference}
      >
        <PaymentReceiptDocument
          payment={payment}
          variant={variant}
          partner={partner}
          invoiceReference={invoiceReference}
        />
      </DocumentPreviewModal>
    </>
  );
};

// -------------------------------------------------------------------------
// Relevé de compte client
// -------------------------------------------------------------------------
const LIST_LIMIT = 500;

const todayKey = () => new Date().toISOString().slice(0, 10);
const startOfYearKey = () => `${new Date().getFullYear()}-01-01`;

interface StatementState {
  lines: StatementLine[];
  balanceDueToDate: number | null;
  incomplete: boolean;
  generatedAt: string;
  periodStart: string;
  periodEnd: string;
}

export const AccountStatementPrintButton: React.FC<{ customer: BusinessPartner }> = ({ customer }) => {
  const [isPeriodOpen, setIsPeriodOpen] = useState(false);
  const [periodStart, setPeriodStart] = useState(startOfYearKey());
  const [periodEnd, setPeriodEnd] = useState(todayKey());
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [statement, setStatement] = useState<StatementState | null>(null);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (periodStart && periodEnd && periodStart > periodEnd) {
      setError('La date de début doit précéder la date de fin.');
      return;
    }
    setIsLoading(true);
    setError(null);
    try {
      const [invRes, cnRes, payRes, sumRes] = await Promise.all([
        api.get(`/api/v1/invoices`, {
          params: { customer_id: customer.id, invoice_type: 'CUSTOMER', size: LIST_LIMIT },
        }),
        api.get(`/api/v1/credit-notes`, {
          params: { customer_id: customer.id, credit_note_type: 'CUSTOMER', size: LIST_LIMIT },
        }),
        api.get(`/api/v1/payments`, { params: { customer_id: customer.id, size: LIST_LIMIT } }),
        api.get(`/api/v1/partners/${customer.id}/summary`).catch(() => ({ data: null })),
      ]);
      const invoices = asList<StatementInvoiceInput>(invRes.data);
      const creditNotes = asList<StatementCreditNoteInput>(cnRes.data);
      const payments = asList<StatementPaymentInput>(payRes.data);
      const incomplete = [invoices, creditNotes, payments].some((l) => l.length >= LIST_LIMIT);
      const summary = sumRes.data as { amount_due?: number } | null;

      setStatement({
        lines: buildStatementLines(invoices, creditNotes, payments, periodStart, periodEnd, paymentMethodLabel),
        balanceDueToDate: typeof summary?.amount_due === 'number' ? summary.amount_due : null,
        incomplete,
        generatedAt: new Date().toISOString(),
        periodStart,
        periodEnd,
      });
      setIsPeriodOpen(false);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Impossible de charger les opérations du client.'));
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <>
      <button
        type="button"
        onClick={() => {
          setError(null);
          setIsPeriodOpen(true);
        }}
        className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-app-surface border border-app-border hover:bg-slate-50 text-app-text text-xs font-semibold shadow-2xs transition-colors"
        title="Imprimer le relevé de compte client"
      >
        <FileSpreadsheet className="w-3.5 h-3.5" />
        Relevé de compte
      </button>

      <Modal
        isOpen={isPeriodOpen}
        onClose={() => setIsPeriodOpen(false)}
        title="Relevé de compte client"
        subtitle={customer.legal_name}
        maxWidth="md"
      >
        <form onSubmit={handleGenerate} className="space-y-4 text-sm">
          <div className="grid grid-cols-2 gap-3">
            <label className="space-y-1">
              <span className="text-xs font-semibold text-app-text-muted">Du</span>
              <input
                type="date"
                value={periodStart}
                onChange={(e) => setPeriodStart(e.target.value)}
                className="w-full rounded-lg border border-app-border bg-app-surface px-3 py-2 text-sm"
                required
              />
            </label>
            <label className="space-y-1">
              <span className="text-xs font-semibold text-app-text-muted">Au</span>
              <input
                type="date"
                value={periodEnd}
                onChange={(e) => setPeriodEnd(e.target.value)}
                className="w-full rounded-lg border border-app-border bg-app-surface px-3 py-2 text-sm"
                required
              />
            </label>
          </div>
          <p className="text-[11px] text-app-text-muted">
            Le relevé reprend les factures émises, les avoirs validés et les règlements enregistrés sur la période,
            sans recalcul. Le solde initial n'est pas disponible dans l'ERP.
          </p>
          {error && (
            <div className="p-2.5 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" />
              {error}
            </div>
          )}
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setIsPeriodOpen(false)}
              className="px-3.5 py-2 rounded-xl border border-app-border text-xs font-semibold"
            >
              Annuler
            </button>
            <button
              type="submit"
              disabled={isLoading}
              className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-[#001BB7] text-white text-xs font-semibold disabled:opacity-60"
            >
              {isLoading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Printer className="w-3.5 h-3.5" />}
              Générer l'aperçu
            </button>
          </div>
        </form>
      </Modal>

      {statement && (
        <DocumentPreviewModal
          isOpen={true}
          onClose={() => setStatement(null)}
          title="Aperçu Relevé de Compte Client"
          documentRef={`Releve-${customer.code || customer.id}`}
        >
          <AccountStatementDocument customer={customer} {...statement} />
        </DocumentPreviewModal>
      )}
    </>
  );
};

// -------------------------------------------------------------------------
// Bon de mouvement de stock — sélection d'un mouvement (StockPage)
// -------------------------------------------------------------------------
export const StockMovementPickerButton: React.FC<{
  productId: number;
  warehouseId: number;
  productLabel?: string;
}> = ({ productId, warehouseId, productLabel }) => {
  const [isListOpen, setIsListOpen] = useState(false);
  const [movements, setMovements] = useState<PrintableStockMovement[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<PrintableStockMovement | null>(null);

  const open = async () => {
    setIsListOpen(true);
    setIsLoading(true);
    setError(null);
    try {
      const res = await api.get('/api/v1/stock/movements', {
        params: { product_id: productId, warehouse_id: warehouseId, size: 20 },
      });
      setMovements(asList<PrintableStockMovement>(res.data));
    } catch (err) {
      setError(getApiErrorMessage(err, 'Impossible de charger les mouvements.'));
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <>
      <button
        type="button"
        onClick={open}
        className="p-1.5 rounded-lg text-slate-500 hover:text-[#001BB7] hover:bg-blue-50 transition"
        title="Imprimer un bon de mouvement"
      >
        <Printer className="w-4 h-4" />
      </button>

      <Modal
        isOpen={isListOpen}
        onClose={() => setIsListOpen(false)}
        title="Bon de mouvement de stock"
        subtitle={productLabel}
        maxWidth="2xl"
      >
        {isLoading ? (
          <div className="p-6 text-center text-xs text-app-text-muted">
            <Loader2 className="w-5 h-5 animate-spin mx-auto mb-2" />
            Chargement...
          </div>
        ) : error ? (
          <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-xs">{error}</div>
        ) : movements.length === 0 ? (
          <p className="p-6 text-center text-xs text-app-text-muted">Aucun mouvement enregistré pour cet article dans ce dépôt.</p>
        ) : (
          <table className="w-full text-xs">
            <thead className="text-app-text-muted">
              <tr>
                <th className="p-2 text-left">Date</th>
                <th className="p-2 text-left">Type</th>
                <th className="p-2 text-center">Quantité</th>
                <th className="p-2 text-left">Motif</th>
                <th className="p-2" />
              </tr>
            </thead>
            <tbody className="divide-y divide-app-border">
              {movements.map((m) => (
                <tr key={m.id}>
                  <td className="p-2 font-mono">{formatDateShort(m.created_at)}</td>
                  <td className="p-2">{MOVEMENT_TYPE_CONFIG[m.movement_type]?.label || m.movement_type}</td>
                  <td className="p-2 text-center font-mono">
                    {MOVEMENT_TYPE_CONFIG[m.movement_type]?.direction === '-' ? '-' : '+'}
                    {m.quantity}
                  </td>
                  <td className="p-2 truncate max-w-[200px]">{m.reason || '—'}</td>
                  <td className="p-2 text-right">
                    <button
                      type="button"
                      onClick={() => {
                        setSelected(m);
                        setIsListOpen(false);
                      }}
                      className="inline-flex items-center gap-1 px-2 py-1 rounded-lg border border-app-border text-[11px] font-semibold hover:bg-slate-50"
                    >
                      <Printer className="w-3 h-3" /> Imprimer
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Modal>

      {selected && (
        <DocumentPreviewModal
          isOpen={true}
          onClose={() => setSelected(null)}
          title="Aperçu Bon de Mouvement de Stock"
          documentRef={`Mouvement-${selected.id}`}
        >
          <StockMovementDocument movement={selected} />
        </DocumentPreviewModal>
      )}
    </>
  );
};

// -------------------------------------------------------------------------
// Bon de mouvement de stock — mouvement déjà chargé (StockMovementsPage)
// -------------------------------------------------------------------------
export const StockMovementPrintButton: React.FC<{ movement: PrintableStockMovement }> = ({ movement }) => {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="p-1.5 rounded-lg text-slate-500 hover:text-[#001BB7] hover:bg-blue-50 transition"
        title="Imprimer le bon de mouvement"
      >
        <Printer className="w-4 h-4" />
      </button>
      <DocumentPreviewModal
        isOpen={open}
        onClose={() => setOpen(false)}
        title="Aperçu Bon de Mouvement de Stock"
        documentRef={`Mouvement-${movement.id}`}
      >
        <StockMovementDocument movement={movement} />
      </DocumentPreviewModal>
    </>
  );
};
