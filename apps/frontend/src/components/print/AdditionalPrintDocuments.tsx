/**
 * Nouveaux modèles imprimables PESAGE 2000 (format A4).
 *
 * - purchase_order   : PurchaseOrderDocument
 * - payment_receipt  : PaymentReceiptDocument (variantes client / fournisseur)
 * - stock_documents  : StockMovementDocument, StockTransferDocument, InventorySheetDocument
 * - account_statement: AccountStatementDocument
 *
 * Tous réutilisent les composants communs (DocumentHeader, PartnerInfoBlock,
 * TotalsBlock, SignaturesBlock, DocumentFooter) : l'identité de la société,
 * le capital, la banque et le RIB proviennent exclusivement de COMPANY_PROFILE.
 * Ces composants n'affichent que des données existantes : aucune valeur
 * manquante n'est inventée et aucun montant/quantité n'est recalculé.
 */
import React from 'react';
import { formatCurrency, formatDateShort } from '@/lib/formatters';
import { BusinessPartner } from '@/types/partner';
import { PurchaseOrder } from '@/types/purchase';
import { StockMovement } from '@/types/stock';
import { InventorySession } from '@/types/inventory';
import { Product } from '@/types/catalog';
import { Warehouse } from '@/types/warehouse';
import { PAYMENT_METHODS } from '@/constants/purchases';
import { MOVEMENT_TYPE_CONFIG } from '@/constants/stock';
import { signatoryLabel } from '@/config/companyProfile';
import {
  DocumentHeader,
  DocumentFooter,
  PartnerInfoBlock,
  SignaturesBlock,
  TotalsBlock,
} from '@/components/common/DocumentPrintTemplate';
import { StatementLine, sumColumn } from './accountStatement';

// -------------------------------------------------------------------------
// Helpers
// -------------------------------------------------------------------------
interface PersonLike {
  first_name?: string | null;
  last_name?: string | null;
  email?: string | null;
}

export const personName = (p?: PersonLike | null): string | null => {
  if (!p) return null;
  const full = `${p.first_name || ''} ${p.last_name || ''}`.trim();
  return full || p.email || null;
};

export const paymentMethodLabel = (code?: string | null): string => {
  if (!code) return '';
  return PAYMENT_METHODS.find((m) => m.value === code)?.label || code;
};

const unitLabel = (product?: Product | null): string =>
  product?.unit?.abbreviation || product?.unit?.name || '';

const InfoGrid: React.FC<{ items: { label: string; value?: React.ReactNode }[] }> = ({ items }) => {
  const visible = items.filter((it) => it.value !== undefined && it.value !== null && it.value !== '');
  if (visible.length === 0) return null;
  return (
    <div className="grid grid-cols-2 gap-x-6 gap-y-1.5 bg-slate-50/90 p-4 rounded-xl border border-slate-200 text-xs avoid-page-break">
      {visible.map((it) => (
        <p key={it.label} className="text-slate-800">
          <span className="text-slate-500 font-medium">{it.label} :</span>{' '}
          <span className="font-semibold">{it.value}</span>
        </p>
      ))}
    </div>
  );
};

const thClass = 'p-2.5';

// =========================================================================
// 1. BON DE COMMANDE FOURNISSEUR (purchase_order)
// =========================================================================
export const PurchaseOrderDocument: React.FC<{ order: PurchaseOrder }> = ({ order }) => {
  const items = order.items || [];
  const hasDiscount = items.some((it) => Number(it.discount_rate) > 0);
  const paymentMethod = paymentMethodLabel(order.payment_method);
  const terms = [order.payment_terms, paymentMethod].filter(Boolean).join(' • ');

  return (
    <div className="space-y-6" data-document="purchase_order">
      <DocumentHeader
        title="BON DE COMMANDE FOURNISSEUR"
        reference={order.reference}
        date={order.order_date}
        dateLabel="Date de commande"
        sourceReference={order.expected_date ? formatDateShort(order.expected_date) : undefined}
        sourceLabel="Livraison prévue"
      />

      <PartnerInfoBlock
        label="Fournisseur"
        partner={order.supplier}
        fallbackName={`Fournisseur #${order.supplier_id}`}
        paymentTerms={terms || undefined}
        notes={order.notes}
      />

      <div className="border border-slate-200 rounded-xl overflow-hidden">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-100 text-slate-800 font-bold border-b-2 border-slate-300">
            <tr>
              <th className={`${thClass} w-[42%]`}>Désignation</th>
              <th className={`${thClass} text-center`}>Qté</th>
              <th className={`${thClass} text-right`}>Prix Unit. HT</th>
              {hasDiscount && <th className={`${thClass} text-center`}>Remise</th>}
              <th className={`${thClass} text-center`}>TVA</th>
              <th className={`${thClass} text-right`}>Total TTC</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {items.map((it) => (
              <tr key={it.id} className="avoid-page-break">
                <td className={thClass}>
                  <p className="font-semibold text-slate-900 leading-tight">
                    {it.product?.designation || `Produit #${it.product_id}`}
                  </p>
                  {it.product?.sku && (
                    <p className="text-[11px] text-slate-500 font-mono mt-0.5">Réf : {it.product.sku}</p>
                  )}
                </td>
                <td className={`${thClass} text-center font-medium text-slate-800`}>
                  {it.quantity_ordered} {unitLabel(it.product)}
                </td>
                <td className={`${thClass} text-right font-mono text-slate-800`}>{formatCurrency(it.unit_price_ht)}</td>
                {hasDiscount && (
                  <td className={`${thClass} text-center text-amber-700 font-semibold font-mono`}>
                    {Number(it.discount_rate) > 0 ? `${it.discount_rate}%` : ''}
                  </td>
                )}
                <td className={`${thClass} text-center text-slate-600 font-mono`}>{it.tax_rate}%</td>
                <td className={`${thClass} text-right font-bold font-mono text-slate-900`}>
                  {formatCurrency(it.line_total_ttc)}
                </td>
              </tr>
            ))}
            {items.length === 0 && (
              <tr>
                <td colSpan={hasDiscount ? 6 : 5} className="p-4 text-center text-slate-400 italic">
                  Aucune ligne de commande.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <TotalsBlock subtotalHt={order.subtotal_ht} taxAmount={order.tax_amount} totalTtc={order.total_ttc} />

      <SignaturesBlock
        leftTitle={signatoryLabel()}
        leftSubtitle="Service Achats — Cachet & Signature autorisée"
        rightTitle="Accusé de réception Fournisseur"
        rightSubtitle="Nom, Cachet & Signature"
      />

      <DocumentFooter />
    </div>
  );
};

// =========================================================================
// 2. REÇU DE PAIEMENT / ENCAISSEMENT (payment_receipt)
// =========================================================================
export type PaymentReceiptVariant = 'customer' | 'supplier';

export interface PaymentReceiptPayment {
  id: number;
  reference: string;
  payment_date: string;
  amount: number;
  payment_method?: string | null;
  transaction_reference?: string | null;
  notes?: string | null;
  invoice_id?: number | null;
  invoice?: { reference?: string | null } | null;
  customer?: Partial<BusinessPartner> | null;
}

export interface PaymentReceiptDocumentProps {
  payment: PaymentReceiptPayment;
  variant: PaymentReceiptVariant;
  /** Partenaire complet si disponible (sinon payment.customer). */
  partner?: Partial<BusinessPartner> | null;
  /** Référence de la facture si connue par la page appelante. */
  invoiceReference?: string | null;
}

export const PaymentReceiptDocument: React.FC<PaymentReceiptDocumentProps> = ({
  payment,
  variant,
  partner,
  invoiceReference,
}) => {
  const isCustomer = variant === 'customer';
  const partnerData = partner || payment.customer || null;
  const invoiceRef = invoiceReference || payment.invoice?.reference || null;

  return (
    <div className="space-y-6" data-document="payment_receipt" data-variant={variant}>
      <DocumentHeader
        title={isCustomer ? "REÇU D'ENCAISSEMENT CLIENT" : 'REÇU DE PAIEMENT FOURNISSEUR'}
        reference={payment.reference}
        date={payment.payment_date}
        dateLabel="Date de l'opération"
        sourceReference={invoiceRef}
        sourceLabel={isCustomer ? 'Facture client' : 'Facture fournisseur'}
      />

      <PartnerInfoBlock label={isCustomer ? 'Client' : 'Fournisseur'} partner={partnerData} />

      <div className="rounded-xl border-2 border-slate-900 p-5 avoid-page-break">
        <p className="text-xs text-slate-600">
          {isCustomer
            ? 'Nous accusons réception du règlement suivant :'
            : 'Le règlement suivant a été effectué au profit du fournisseur :'}
        </p>
        <div className="mt-3 flex items-end justify-between gap-4">
          <div className="space-y-1.5 text-xs text-slate-800">
            <p>
              <span className="text-slate-500 font-medium">N° du reçu :</span>{' '}
              <span className="font-mono font-bold">{payment.reference}</span>
            </p>
            {payment.payment_method && (
              <p>
                <span className="text-slate-500 font-medium">Mode de paiement :</span>{' '}
                <span className="font-semibold">{paymentMethodLabel(payment.payment_method)}</span>
              </p>
            )}
            {payment.transaction_reference && (
              <p>
                <span className="text-slate-500 font-medium">Référence du paiement :</span>{' '}
                <span className="font-mono font-semibold">{payment.transaction_reference}</span>
              </p>
            )}
            {invoiceRef && (
              <p>
                <span className="text-slate-500 font-medium">Facture concernée :</span>{' '}
                <span className="font-mono font-semibold">{invoiceRef}</span>
              </p>
            )}
            {payment.notes && (
              <p className="italic text-slate-700">
                <span className="text-slate-500 not-italic font-medium">Observations :</span> {payment.notes}
              </p>
            )}
          </div>
          <div className="text-right">
            <p className="text-[11px] uppercase tracking-wider text-slate-500 font-bold">Montant</p>
            <p className="text-2xl font-black font-mono text-[#001BB7]" data-testid="receipt-amount">
              {formatCurrency(payment.amount)}
            </p>
          </div>
        </div>
      </div>

      <SignaturesBlock
        leftTitle={signatoryLabel()}
        leftSubtitle={isCustomer ? 'Reçu par — Caisse / Comptabilité' : 'Payé par — Comptabilité'}
        rightTitle={isCustomer ? 'Le Client' : 'Le Fournisseur'}
        rightSubtitle={isCustomer ? 'Remis par — Nom & Signature' : 'Pour acquit — Nom, Cachet & Signature'}
      />

      <DocumentFooter />
    </div>
  );
};

// =========================================================================
// 3a. BON DE MOUVEMENT DE STOCK (stock_documents)
// =========================================================================
export type PrintableStockMovement = StockMovement & { creator?: PersonLike | null };

export const StockMovementDocument: React.FC<{ movement: PrintableStockMovement }> = ({ movement }) => {
  const config = MOVEMENT_TYPE_CONFIG[movement.movement_type];
  const typeLabel = config?.label || movement.movement_type;
  const sign = config?.direction === '-' ? '-' : '+';
  const responsible = personName(movement.creator);
  // L'API des mouvements ne renvoie pas toujours le stock avant/après : colonnes affichées seulement si fournies.
  const hasLevels =
    movement.quantity_before !== undefined && movement.quantity_before !== null &&
    movement.quantity_after !== undefined && movement.quantity_after !== null;

  return (
    <div className="space-y-6" data-document="stock_movement">
      <DocumentHeader
        title="BON DE MOUVEMENT DE STOCK"
        reference={`N° ${movement.id}`}
        date={movement.created_at}
        dateLabel="Date du mouvement"
        sourceReference={movement.reference_type ? `${movement.reference_type}${movement.reference_id ? ` #${movement.reference_id}` : ''}` : undefined}
        sourceLabel="Origine"
      />

      <InfoGrid
        items={[
          { label: 'Type de mouvement', value: typeLabel },
          {
            label: 'Dépôt',
            value: movement.warehouse ? `${movement.warehouse.code} — ${movement.warehouse.name}` : `Dépôt #${movement.warehouse_id}`,
          },
          { label: 'Responsable', value: responsible },
        ]}
      />

      <div className="border border-slate-200 rounded-xl overflow-hidden">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-100 text-slate-800 font-bold border-b-2 border-slate-300">
            <tr>
              <th className={`${thClass} w-[45%]`}>Article</th>
              <th className={`${thClass} text-center`}>Unité</th>
              <th className={`${thClass} text-center`}>Quantité</th>
              {hasLevels && <th className={`${thClass} text-center`}>Stock avant</th>}
              {hasLevels && <th className={`${thClass} text-center`}>Stock après</th>}
            </tr>
          </thead>
          <tbody>
            <tr>
              <td className={thClass}>
                <p className="font-semibold text-slate-900">{movement.product?.designation || `Produit #${movement.product_id}`}</p>
                {movement.product?.sku && <p className="text-[11px] text-slate-500 font-mono">Réf : {movement.product.sku}</p>}
              </td>
              <td className={`${thClass} text-center`}>{unitLabel(movement.product)}</td>
              <td className={`${thClass} text-center font-bold font-mono`}>
                {sign}
                {movement.quantity}
              </td>
              {hasLevels && <td className={`${thClass} text-center font-mono`}>{movement.quantity_before}</td>}
              {hasLevels && <td className={`${thClass} text-center font-mono font-bold`}>{movement.quantity_after}</td>}
            </tr>
          </tbody>
        </table>
      </div>

      <div className="p-4 rounded-xl border border-slate-200 text-xs min-h-[60px] avoid-page-break">
        <p className="font-bold text-slate-900 mb-1">Observations / Motif :</p>
        <p className="text-slate-700">{movement.reason || ''}</p>
      </div>

      <SignaturesBlock
        leftTitle={signatoryLabel()}
        leftSubtitle="Magasinier / Responsable de stock"
        rightTitle="Visa Contrôle"
        rightSubtitle="Nom & Signature"
      />

      <DocumentFooter />
    </div>
  );
};

// =========================================================================
// 3b. BON DE TRANSFERT INTER-DÉPÔTS (stock_documents)
// =========================================================================
export interface StockTransferPrintData {
  date: string;
  product?: Product | null;
  productId: number;
  sourceWarehouse?: Warehouse | null;
  sourceWarehouseId: number;
  destWarehouse?: Warehouse | null;
  destWarehouseId: number;
  quantity: number;
  reason?: string | null;
  /** Identifiants des mouvements créés, si retrouvés (sinon null). */
  transferOutMovementId: number | null;
  transferInMovementId: number | null;
  sourceQuantityAfter: number;
  destQuantityAfter: number;
}

const whLabel = (wh: Warehouse | null | undefined, id: number) => (wh ? `${wh.code} — ${wh.name}` : `Dépôt #${id}`);

export const StockTransferDocument: React.FC<{ transfer: StockTransferPrintData }> = ({ transfer }) => (
  <div className="space-y-6" data-document="stock_transfer">
    <DocumentHeader
      title="BON DE TRANSFERT INTER-DÉPÔTS"
      reference={transfer.transferOutMovementId ? `N° ${transfer.transferOutMovementId}` : 'Transfert'}
      date={transfer.date}
      dateLabel="Date du transfert"
      sourceReference={
        transfer.transferOutMovementId && transfer.transferInMovementId
          ? `#${transfer.transferOutMovementId} (sortie) / #${transfer.transferInMovementId} (entrée)`
          : undefined
      }
      sourceLabel="Mouvements"
    />

    <div className="grid grid-cols-2 gap-6 text-xs avoid-page-break">
      <div className="bg-slate-50/90 p-4 rounded-xl border border-slate-200">
        <p className="font-extrabold text-slate-900 uppercase tracking-wider text-[11px] mb-1">Dépôt source :</p>
        <p className="text-sm font-bold text-slate-900">{whLabel(transfer.sourceWarehouse, transfer.sourceWarehouseId)}</p>
        {transfer.sourceWarehouse?.address && <p className="text-slate-600">{transfer.sourceWarehouse.address}</p>}
      </div>
      <div className="bg-slate-50/90 p-4 rounded-xl border border-slate-200">
        <p className="font-extrabold text-slate-900 uppercase tracking-wider text-[11px] mb-1">Dépôt destination :</p>
        <p className="text-sm font-bold text-slate-900">{whLabel(transfer.destWarehouse, transfer.destWarehouseId)}</p>
        {transfer.destWarehouse?.address && <p className="text-slate-600">{transfer.destWarehouse.address}</p>}
      </div>
    </div>

    <div className="border border-slate-200 rounded-xl overflow-hidden">
      <table className="w-full text-xs text-left">
        <thead className="bg-slate-100 text-slate-800 font-bold border-b-2 border-slate-300">
          <tr>
            <th className={`${thClass} w-[45%]`}>Article</th>
            <th className={`${thClass} text-center`}>Unité</th>
            <th className={`${thClass} text-center`}>Quantité transférée</th>
            <th className={`${thClass} text-center`}>Stock source après</th>
            <th className={`${thClass} text-center`}>Stock destination après</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td className={thClass}>
              <p className="font-semibold text-slate-900">{transfer.product?.designation || `Produit #${transfer.productId}`}</p>
              {transfer.product?.sku && <p className="text-[11px] text-slate-500 font-mono">Réf : {transfer.product.sku}</p>}
            </td>
            <td className={`${thClass} text-center`}>{unitLabel(transfer.product)}</td>
            <td className={`${thClass} text-center font-bold font-mono`}>{transfer.quantity}</td>
            <td className={`${thClass} text-center font-mono`}>{transfer.sourceQuantityAfter}</td>
            <td className={`${thClass} text-center font-mono`}>{transfer.destQuantityAfter}</td>
          </tr>
        </tbody>
      </table>
    </div>

    <div className="p-4 rounded-xl border border-slate-200 text-xs min-h-[60px] avoid-page-break">
      <p className="font-bold text-slate-900 mb-1">Observations / Motif :</p>
      <p className="text-slate-700">{transfer.reason || ''}</p>
    </div>

    <SignaturesBlock
      leftTitle={signatoryLabel()}
      leftSubtitle="Expédié par — Magasinier dépôt source"
      rightTitle="Réceptionné par"
      rightSubtitle="Magasinier dépôt destination — Nom & Signature"
    />

    <DocumentFooter />
  </div>
);

// =========================================================================
// 3c. FICHE D'INVENTAIRE (stock_documents)
// =========================================================================
export type PrintableInventorySession = InventorySession & {
  creator?: PersonLike | null;
  validator?: PersonLike | null;
};

const INVENTORY_STATUS_TEXT: Record<string, string> = {
  DRAFT: 'Brouillon',
  IN_PROGRESS: 'Comptage en cours',
  COMPLETED: 'Clôturé',
  CANCELLED: 'Annulé',
};

export const InventorySheetDocument: React.FC<{ session: PrintableInventorySession }> = ({ session }) => {
  const isCounted = (v: number | null | undefined) => v !== null && v !== undefined;
  return (
    <div className="space-y-6" data-document="inventory_sheet">
      <DocumentHeader
        title="FICHE D'INVENTAIRE"
        reference={session.reference}
        date={session.created_at}
        dateLabel="Date d'ouverture"
        sourceReference={session.validated_at ? formatDateShort(session.validated_at) : undefined}
        sourceLabel="Clôturé le"
      />

      <InfoGrid
        items={[
          {
            label: 'Dépôt',
            value: session.warehouse ? `${session.warehouse.code} — ${session.warehouse.name}` : `Dépôt #${session.warehouse_id}`,
          },
          { label: 'Statut', value: INVENTORY_STATUS_TEXT[session.status] || session.status },
          { label: 'Responsable', value: personName(session.creator) },
          { label: 'Validé par', value: personName(session.validator) },
          { label: 'Articles', value: String(session.items.length) },
        ]}
      />

      <div className="border border-slate-200 rounded-xl overflow-hidden">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-100 text-slate-800 font-bold border-b-2 border-slate-300">
            <tr>
              <th className={`${thClass} w-[36%]`}>Article</th>
              <th className={`${thClass} text-center`}>Unité</th>
              <th className={`${thClass} text-center`}>Qté système</th>
              <th className={`${thClass} text-center`}>Qté comptée</th>
              <th className={`${thClass} text-center`}>Écart</th>
              <th className={thClass}>Observations</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {session.items.map((it) => (
              <tr key={it.id} className="avoid-page-break">
                <td className={thClass}>
                  <p className="font-semibold text-slate-900 leading-tight">{it.product?.designation || `Produit #${it.product_id}`}</p>
                  {it.product?.sku && <p className="text-[11px] text-slate-500 font-mono">Réf : {it.product.sku}</p>}
                </td>
                <td className={`${thClass} text-center`}>{unitLabel(it.product)}</td>
                <td className={`${thClass} text-center font-mono`}>{it.system_quantity}</td>
                <td className={`${thClass} text-center font-mono font-bold`}>
                  {session.status === 'COMPLETED' && isCounted(it.counted_quantity) ? it.counted_quantity : (
                    <span className="inline-block w-14 border-b border-slate-400">&nbsp;</span>
                  )}
                </td>
                <td className={`${thClass} text-center font-mono`}>
                  {session.status === 'COMPLETED' && isCounted(it.difference) ? it.difference : ''}
                </td>
                <td className={`${thClass} text-slate-700`}>{session.status === 'COMPLETED' ? it.reason || '' : ''}</td>
              </tr>
            ))}
            {session.items.length === 0 && (
              <tr>
                <td colSpan={6} className="p-4 text-center text-slate-400 italic">
                  Aucun article dans cette session d'inventaire.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {session.notes && (
        <div className="p-4 rounded-xl border border-slate-200 text-xs avoid-page-break">
          <p className="font-bold text-slate-900 mb-1">Observations :</p>
          <p className="text-slate-700">{session.notes}</p>
        </div>
      )}

      <SignaturesBlock
        leftTitle={signatoryLabel()}
        leftSubtitle="Responsable de l'inventaire"
        rightTitle="Compté par"
        rightSubtitle="Nom & Signature du compteur"
      />

      <DocumentFooter />
    </div>
  );
};

// =========================================================================
// 4. RELEVÉ / ÉTAT DE COMPTE CLIENT (account_statement)
// =========================================================================
export interface AccountStatementDocumentProps {
  customer: Partial<BusinessPartner>;
  periodStart: string;
  periodEnd: string;
  generatedAt: string;
  lines: StatementLine[];
  /** Solde restant dû calculé par l'ERP (toutes périodes), si disponible. */
  balanceDueToDate?: number | null;
  /** Vrai si une liste source a atteint sa limite et peut être incomplète. */
  incomplete?: boolean;
}

export const AccountStatementDocument: React.FC<AccountStatementDocumentProps> = ({
  customer,
  periodStart,
  periodEnd,
  generatedAt,
  lines,
  balanceDueToDate,
  incomplete,
}) => {
  const totalDebit = sumColumn(lines, 'debit');
  const totalCredit = sumColumn(lines, 'credit');
  const periodLabel = `Du ${periodStart ? formatDateShort(periodStart) : '—'} au ${periodEnd ? formatDateShort(periodEnd) : '—'}`;

  return (
    <div className="space-y-6" data-document="account_statement">
      <DocumentHeader
        title="RELEVÉ DE COMPTE CLIENT"
        reference={customer.code || customer.legal_name || 'Client'}
        date={generatedAt}
        dateLabel="Édité le"
        sourceReference={periodLabel}
        sourceLabel="Période"
      />

      <PartnerInfoBlock label="Client" partner={customer} />

      {incomplete && (
        <div className="p-3 rounded-lg border border-amber-300 bg-amber-50 text-[11px] text-amber-900 font-semibold avoid-page-break">
          Attention : le volume de documents dépasse la limite de chargement. Ce relevé peut être incomplet ;
          réduisez la période pour obtenir un relevé exhaustif.
        </div>
      )}

      <div className="border border-slate-200 rounded-xl overflow-hidden">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-100 text-slate-800 font-bold border-b-2 border-slate-300">
            <tr>
              <th className={thClass}>Date</th>
              <th className={thClass}>Référence</th>
              <th className={`${thClass} w-[38%]`}>Libellé</th>
              <th className={`${thClass} text-right`}>Débit</th>
              <th className={`${thClass} text-right`}>Crédit</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {lines.map((l) => (
              <tr key={`${l.kind}-${l.reference}`} className="avoid-page-break">
                <td className={`${thClass} font-mono`}>{formatDateShort(l.date)}</td>
                <td className={`${thClass} font-mono font-semibold`}>{l.reference}</td>
                <td className={thClass}>{l.label}</td>
                <td className={`${thClass} text-right font-mono`}>{l.debit ? formatCurrency(l.debit) : ''}</td>
                <td className={`${thClass} text-right font-mono`}>{l.credit ? formatCurrency(l.credit) : ''}</td>
              </tr>
            ))}
            {lines.length === 0 && (
              <tr>
                <td colSpan={5} className="p-4 text-center text-slate-400 italic">
                  Aucune opération sur la période.
                </td>
              </tr>
            )}
          </tbody>
          <tfoot className="bg-slate-50 border-t-2 border-slate-300 font-bold text-slate-900">
            <tr>
              <td className={thClass} colSpan={3}>
                Totaux de la période
              </td>
              <td className={`${thClass} text-right font-mono`}>{formatCurrency(totalDebit)}</td>
              <td className={`${thClass} text-right font-mono`}>{formatCurrency(totalCredit)}</td>
            </tr>
          </tfoot>
        </table>
      </div>

      <div className="flex justify-end avoid-page-break">
        <div className="w-96 space-y-2 text-xs text-slate-800 bg-slate-50/90 p-4 rounded-xl border border-slate-200">
          <div className="flex justify-between">
            <span className="text-slate-600">Solde initial :</span>
            <span className="italic text-slate-500">Non disponible</span>
          </div>
          {balanceDueToDate !== null && balanceDueToDate !== undefined && (
            <div className="flex justify-between text-sm font-black border-t border-slate-300 pt-2">
              <span>Solde restant dû à ce jour :</span>
              <span className="font-mono text-[#001BB7]">{formatCurrency(balanceDueToDate)}</span>
            </div>
          )}
          <p className="text-[10px] text-slate-500 leading-snug">
            Débit : factures émises (TTC). Crédit : avoirs validés et règlements. Le solde restant dû est celui
            calculé par l'ERP sur l'ensemble des factures non annulées (total TTC − montants réglés), toutes périodes confondues.
          </p>
        </div>
      </div>

      <SignaturesBlock
        leftTitle={signatoryLabel()}
        leftSubtitle="Service Comptabilité"
        rightTitle="Bon pour accord Client"
        rightSubtitle="Date, Cachet & Signature"
      />

      <DocumentFooter />
    </div>
  );
};
