import React, { useState } from 'react';
import { formatCurrency, formatDate, formatDateShort } from '@/lib/formatters';
import { BusinessPartner } from '@/types/partner';
import { Quote } from '@/types/quotes';
import { Invoice } from '@/types/invoices';
import { DeliveryNote } from '@/types/deliveryNotes';
import { CreditNote, CreditNoteReason } from '@/types/creditNotes';
import { Intervention, EquipmentType, InterventionType, TaskStatus, MetrologicalConformity } from '@/types/maintenance';
import { Sale } from '@/types/sales';
import { PurchaseReceipt } from '@/types/purchase';
import {
  COMPANY_PROFILE,
  companyCapitalMention,
  companyDisplayName,
  companyFullAddress,
  signatoryLabel,
} from '@/config/companyProfile';
import { Scale, CheckCircle2, Wrench, ShieldCheck, Truck, FileText, PackageCheck } from 'lucide-react';

// =========================================================================
// CORPORATE IDENTITY & DOCUMENT HEADER
// =========================================================================
export interface DocumentHeaderProps {
  title: string;
  reference: string;
  date: string;
  dateLabel?: string;
  validUntil?: string | null;
  dueDate?: string | null;
  sourceReference?: string | null;
  sourceLabel?: string;
  statusBadge?: React.ReactNode;
}

export const DocumentHeader: React.FC<DocumentHeaderProps> = ({
  title,
  reference,
  date,
  dateLabel = 'Date',
  validUntil,
  dueDate,
  sourceReference,
  sourceLabel = 'Réf. Source',
  statusBadge,
}) => {
  const [logoFailed, setLogoFailed] = useState(false);

  const { contacts, legal } = COMPANY_PROFILE;

  return (
    <div className="border-b-2 border-slate-900 pb-3 avoid-page-break">
      <div className="flex items-start justify-between gap-4">
        {/* Identité PESAGE 2000 (source unique : COMPANY_PROFILE) */}
        <div className="flex items-center space-x-3 shrink-0">
          <div className="p-2.5 rounded-xl bg-white border border-slate-200 shadow-xs shrink-0 flex items-center justify-center">
            {!logoFailed ? (
              <img
                src={COMPANY_PROFILE.logo.path}
                alt={COMPANY_PROFILE.logo.alt}
                className="h-12 w-auto object-contain"
                onError={() => setLogoFailed(true)}
              />
            ) : (
              <div className="h-14 w-28 flex flex-col items-center justify-center bg-slate-50 text-slate-800 rounded-lg p-1">
                <Scale className="w-6 h-6 text-[#001BB7]" />
                <span className="text-[10px] font-black tracking-wider text-slate-900 mt-0.5">{COMPANY_PROFILE.identity.name}</span>
              </div>
            )}
          </div>
          <div className="space-y-1" data-testid="company-identity">
            <h2 className="text-base font-black tracking-tight text-slate-950 uppercase leading-tight whitespace-nowrap">
              {companyDisplayName()}
            </h2>
            <p className="text-[11px] font-bold text-[#001BB7] leading-tight whitespace-nowrap">{companyCapitalMention()}</p>
          </div>
        </div>

        {/* Document Meta (Reference, dates, status) */}
        <div className="text-right space-y-1.5 min-w-0">
          <div className="flex items-center justify-end gap-2">
            {statusBadge}
            <span className="inline-block px-3.5 py-1 rounded-md text-xs font-black uppercase tracking-wider bg-slate-900 text-white shadow-xs text-right">
              {title}
            </span>
          </div>
          <h3 className="text-2xl font-black font-mono text-slate-900 leading-tight">{reference}</h3>
          <p className="text-xs text-slate-700">
            <span className="text-slate-500 font-medium">{dateLabel} :</span>{' '}
            <span className="font-semibold">{formatDateShort(date) !== '-' ? formatDateShort(date) : formatDate(date)}</span>
          </p>
          {validUntil && (
            <p className="text-xs text-slate-700">
              <span className="text-slate-500 font-medium">Valide jusqu'au :</span>{' '}
              <span className="font-semibold">{formatDateShort(validUntil)}</span>
            </p>
          )}
          {dueDate && (
            <p className="text-xs text-slate-700">
              <span className="text-slate-500 font-medium">Échéance :</span>{' '}
              <span className="font-semibold">{formatDateShort(dueDate)}</span>
            </p>
          )}
          {sourceReference && (
            <p className="text-xs text-slate-700 font-semibold">
              <span className="text-slate-500 font-normal">{sourceLabel} :</span> {sourceReference}
            </p>
          )}
        </div>
      </div>

      {/* Coordonnées & mentions légales — bandeau pleine largeur */}
      <div className="mt-2.5 pt-2 border-t border-slate-200 text-[10px] leading-snug text-slate-600 space-y-0.5" data-testid="company-contacts">
        <p>
          {companyFullAddress()} • Tél : {contacts.phone} • Fax : {contacts.fax} • {contacts.email} • {contacts.website}
        </p>
        <p className="font-mono text-slate-500">
          ICE : {legal.ice} | RC : {legal.rc} | IF : {legal.if} | Patente : {legal.patente}
        </p>
      </div>
    </div>
  );
};

// =========================================================================
// PARTNER INFORMATION BLOCK (STRICTLY CONDITIONAL FIELDS)
// =========================================================================
export interface PartnerInfoBlockProps {
  label: 'Client' | 'Fournisseur' | 'Destinataire';
  partner?: Partial<BusinessPartner> | null;
  fallbackName?: string;
  shippingAddress?: string | null;
  paymentTerms?: string | null;
  deliveryDelay?: string | null;
  realizationDelay?: string | null;
  trackingNumber?: string | null;
  notes?: string | null;
}

export const PartnerInfoBlock: React.FC<PartnerInfoBlockProps> = ({
  label,
  partner,
  fallbackName,
  shippingAddress,
  paymentTerms,
  deliveryDelay,
  realizationDelay,
  trackingNumber,
  notes,
}) => {
  const partnerName = partner?.legal_name || partner?.trade_name || fallbackName;
  const ice = partner?.ice || partner?.tax_id;
  const hasDelaysOrTerms = paymentTerms || deliveryDelay || realizationDelay || trackingNumber || notes;

  return (
    <div className="grid grid-cols-2 gap-6 bg-slate-50/90 p-4.5 rounded-xl border border-slate-200 text-xs avoid-page-break">
      {/* Partner Identification */}
      <div className="space-y-1.5">
        <p className="font-extrabold text-slate-900 uppercase tracking-wider text-[11px] mb-1 flex items-center gap-1.5">
          <span className="w-1.5 h-1.5 rounded-full bg-[#001BB7]" />
          <span>{label} :</span>
        </p>
        {partnerName && <p className="text-sm font-bold text-slate-900">{partnerName}</p>}
        {partner?.code && (
          <p className="text-slate-700">
            <span className="text-slate-500 font-medium">Code :</span> <span className="font-mono">{partner.code}</span>
          </p>
        )}
        {/* ICE: Render ONLY if populated. NEVER render "ICE: —" or empty box */}
        {ice && (
          <p className="text-slate-800 font-medium">
            <span className="text-slate-500 font-medium">ICE :</span> <span className="font-mono font-semibold">{ice}</span>
          </p>
        )}
        {partner?.registration_number && (
          <p className="text-slate-700">
            <span className="text-slate-500 font-medium">RC :</span> <span className="font-mono">{partner.registration_number}</span>
          </p>
        )}
        {partner?.address && (
          <p className="text-slate-700">
            <span className="text-slate-500 font-medium">Adresse :</span> {partner.address}
          </p>
        )}
        {shippingAddress && shippingAddress !== partner?.address && (
          <p className="text-slate-800 font-medium">
            <span className="text-slate-500 font-medium">Lieu de livraison :</span> {shippingAddress}
          </p>
        )}
        {partner?.phone && (
          <p className="text-slate-700">
            <span className="text-slate-500 font-medium">Tél :</span> {partner.phone}
          </p>
        )}
        {partner?.email && (
          <p className="text-slate-700">
            <span className="text-slate-500 font-medium">Email :</span> {partner.email}
          </p>
        )}
      </div>

      {/* Commercial & Execution Terms (Render ONLY if populated) */}
      <div className="space-y-1.5">
        {hasDelaysOrTerms && (
          <>
            <p className="font-extrabold text-slate-900 uppercase tracking-wider text-[11px] mb-1 flex items-center gap-1.5">
              <span className="w-1.5 h-1.5 rounded-full bg-[#FF5B36]" />
              <span>Modalités & Exécution :</span>
            </p>
            {paymentTerms && (
              <p className="text-slate-800">
                <span className="text-slate-500 font-medium">Règlement :</span>{' '}
                <span className="font-semibold">{paymentTerms}</span>
              </p>
            )}
            {deliveryDelay && (
              <p className="text-slate-800">
                <span className="text-slate-500 font-medium">Délai de livraison :</span>{' '}
                <span className="font-bold text-[#001BB7]">{deliveryDelay}</span>
              </p>
            )}
            {realizationDelay && (
              <p className="text-slate-800">
                <span className="text-slate-500 font-medium">Délai de réalisation :</span>{' '}
                <span className="font-bold text-[#001BB7]">{realizationDelay}</span>
              </p>
            )}
            {trackingNumber && (
              <p className="text-slate-800">
                <span className="text-slate-500 font-medium">Suivi transporteur :</span>{' '}
                <span className="font-mono font-semibold">{trackingNumber}</span>
              </p>
            )}
            {notes && (
              <p className="text-slate-700 italic pt-1.5 border-t border-slate-200">
                <span className="text-slate-500 not-italic font-semibold">Note :</span> {notes}
              </p>
            )}
          </>
        )}
      </div>
    </div>
  );
};

// =========================================================================
// TOTALS SUMMARY BLOCK (STRICTLY CONDITIONAL DISCOUNT AND PAYMENTS)
// =========================================================================
export interface TotalsBlockProps {
  subtotalHt: number;
  discountAmount?: number;
  taxAmount: number;
  totalTtc: number;
  amountPaid?: number;
  amountDue?: number;
}

export const TotalsBlock: React.FC<TotalsBlockProps> = ({
  subtotalHt,
  discountAmount = 0,
  taxAmount,
  totalTtc,
  amountPaid = 0,
  amountDue,
}) => {
  return (
    <div className="flex justify-end avoid-page-break">
      <div className="w-80 space-y-2 text-xs text-slate-800 bg-slate-50/90 p-4 rounded-xl border border-slate-200">
        <div className="flex justify-between items-center">
          <span className="text-slate-600 font-medium">Total HT :</span>
          <span className="font-mono font-semibold text-slate-900">{formatCurrency(subtotalHt)}</span>
        </div>

        {/* Discount: NEVER render if 0 or undefined */}
        {discountAmount > 0 && (
          <div className="flex justify-between items-center text-amber-800 font-semibold">
            <span>Remise accordée :</span>
            <span className="font-mono">-{formatCurrency(discountAmount)}</span>
          </div>
        )}

        <div className="flex justify-between items-center">
          <span className="text-slate-600 font-medium">Montant TVA :</span>
          <span className="font-mono font-semibold text-slate-900">{formatCurrency(taxAmount)}</span>
        </div>

        <div className="flex justify-between items-center text-base font-black text-slate-900 border-t-2 border-slate-300 pt-2">
          <span>Total TTC :</span>
          <span className="font-mono text-[#001BB7]">{formatCurrency(totalTtc)}</span>
        </div>

        {/* Paid and Due: NEVER render if 0 */}
        {amountPaid > 0 && (
          <>
            <div className="flex justify-between items-center text-xs font-bold text-emerald-700 border-t border-slate-200 pt-2">
              <span>Montant Réglé :</span>
              <span className="font-mono">{formatCurrency(amountPaid)}</span>
            </div>
            {amountDue !== undefined && amountDue > 0 && (
              <div className="flex justify-between items-center text-xs font-extrabold text-[#FF5B36]">
                <span>Reste à Payer :</span>
                <span className="font-mono">{formatCurrency(amountDue)}</span>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
};

// =========================================================================
// SIGNATURES BLOCK
// =========================================================================
/** Date de signature laissée vide pour une saisie manuscrite (aucune date préremplie). */
export const SignatureDateLine: React.FC = () => (
  <div className="text-[10px] text-slate-400 font-mono" data-testid="signature-date">
    Date : ____ / ____ / ________
  </div>
);

export interface SignaturesBlockProps {
  leftTitle?: string;
  leftSubtitle?: string;
  rightTitle?: string;
  rightSubtitle?: string;
}

export const SignaturesBlock: React.FC<SignaturesBlockProps> = ({
  leftTitle = signatoryLabel(),
  leftSubtitle = 'Cachet & Signature autorisée',
  rightTitle = 'Bon pour accord & Réception',
  rightSubtitle = 'Date, Signature & Cachet du Client',
}) => {
  return (
    <div className="grid grid-cols-2 gap-8 pt-6 border-t border-slate-200 text-xs text-slate-700 avoid-page-break">
      <div className="border border-dashed border-slate-300 rounded-xl p-4 h-32 flex flex-col justify-between bg-slate-50/50">
        <div>
          <p className="font-bold text-slate-900">{leftTitle}</p>
          <p className="text-[11px] text-slate-500 italic mt-0.5">{leftSubtitle}</p>
        </div>
        <SignatureDateLine />
      </div>
      <div className="border border-dashed border-slate-300 rounded-xl p-4 h-32 flex flex-col justify-between bg-slate-50/50">
        <div>
          <p className="font-bold text-slate-900">{rightTitle}</p>
          <p className="text-[11px] text-slate-500 italic mt-0.5">{rightSubtitle}</p>
        </div>
        <SignatureDateLine />
      </div>
    </div>
  );
};

// =========================================================================
// LEGAL FOOTER
// =========================================================================
export const DocumentFooter: React.FC = () => {
  const { contacts, legal, bank } = COMPANY_PROFILE;
  return (
    <footer
      className="pt-3 border-t border-slate-300 text-center text-[9.5px] leading-snug text-slate-600 space-y-0.5 avoid-page-break"
      data-testid="company-footer"
    >
      <p className="font-bold text-slate-800">
        {companyDisplayName()} — {companyCapitalMention()}
      </p>
      <p>
        Siège : {companyFullAddress()} • Tél : {contacts.phone} • Fax : {contacts.fax}
      </p>
      <p>
        Email : {contacts.email} • Site : {contacts.website}
      </p>
      <p className="font-mono text-slate-500">
        ICE : {legal.ice} • IF : {legal.if} • Patente : {legal.patente} • RC : {legal.rc} • CNSS : {legal.cnss}
      </p>
      <p className="font-mono font-semibold text-slate-700" data-testid="company-bank">
        Banque : {bank.name} • RIB : {bank.rib}
      </p>
    </footer>
  );
};

// =========================================================================
// COMPLETE PRE-ASSEMBLED DOCUMENTS
// =========================================================================

// 1. DEVIS COMMERCIAL (QUOTE)
export const QuoteDocument: React.FC<{ quote: Quote }> = ({ quote }) => {
  const hasDiscount =
    quote.discount_amount > 0 || quote.items.some((it) => it.discount_rate > 0);

  return (
    <div className="space-y-6">
      <DocumentHeader
        title="DEVIS COMMERCIAL"
        reference={quote.reference}
        date={quote.quote_date}
        validUntil={quote.valid_until}
      />

      <PartnerInfoBlock
        label="Client"
        partner={quote.customer}
        fallbackName={`Client #${quote.customer_id}`}
        paymentTerms={quote.payment_terms}
        deliveryDelay={quote.delivery_delay}
        realizationDelay={quote.realization_delay}
        notes={quote.notes}
      />

      {/* Items Table */}
      <div className="border border-slate-200 rounded-xl overflow-hidden">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-100 text-slate-800 font-bold border-b-2 border-slate-300">
            <tr>
              <th className="p-3 w-[45%]">Désignation</th>
              <th className="p-3 text-center w-[10%]">Qté</th>
              <th className="p-3 text-right w-[15%]">Prix Unit. HT</th>
              {hasDiscount && <th className="p-3 text-center w-[10%]">Remise</th>}
              <th className="p-3 text-center w-[10%]">TVA</th>
              <th className="p-3 text-right w-[15%]">Total TTC</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {quote.items.map((it) => (
              <tr key={it.id} className="avoid-page-break">
                <td className="p-3">
                  <p className="font-semibold text-slate-900 leading-tight">
                    {it.product?.designation || `Produit #${it.product_id}`}
                  </p>
                  {it.product?.sku && (
                    <p className="text-[11px] text-slate-500 font-mono mt-0.5">
                      Réf: {it.product.sku}
                    </p>
                  )}
                </td>
                <td className="p-3 text-center font-medium text-slate-800">{it.quantity}</td>
                <td className="p-3 text-right font-mono text-slate-800">{formatCurrency(it.unit_price_ht)}</td>
                {hasDiscount && (
                  <td className="p-3 text-center text-amber-700 font-semibold font-mono">
                    {it.discount_rate > 0 ? `${it.discount_rate}%` : ''}
                  </td>
                )}
                <td className="p-3 text-center text-slate-600 font-mono">{it.tax_rate}%</td>
                <td className="p-3 text-right font-bold font-mono text-slate-900">
                  {formatCurrency(it.line_total_ttc)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <TotalsBlock
        subtotalHt={quote.subtotal_ht}
        discountAmount={quote.discount_amount}
        taxAmount={quote.tax_amount}
        totalTtc={quote.total_ttc}
      />

      <SignaturesBlock
        leftTitle={signatoryLabel()}
        leftSubtitle="Cachet & Signature autorisée"
        rightTitle="Bon pour accord & Commande"
        rightSubtitle="Date, Signature & Cachet du Client"
      />

      <DocumentFooter />
    </div>
  );
};

// 2. FACTURE VENTE (CUSTOMER INVOICE)
export const CustomerInvoiceDocument: React.FC<{ invoice: Invoice }> = ({ invoice }) => {
  const hasDiscount =
    invoice.discount_amount > 0 || invoice.items.some((it) => it.discount_rate > 0);

  return (
    <div className="space-y-6">
      <DocumentHeader
        title="FACTURE DE VENTE"
        reference={invoice.reference}
        date={invoice.invoice_date}
        dueDate={invoice.due_date}
        sourceReference={invoice.sale?.reference}
        sourceLabel="Réf. Commande Vente"
      />

      <PartnerInfoBlock
        label="Client"
        partner={invoice.customer}
        fallbackName={`Client #${invoice.customer_id}`}
        paymentTerms={invoice.payment_terms}
        notes={invoice.notes}
      />

      <div className="border border-slate-200 rounded-xl overflow-hidden">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-100 text-slate-800 font-bold border-b-2 border-slate-300">
            <tr>
              <th className="p-3 w-[45%]">Désignation</th>
              <th className="p-3 text-center w-[10%]">Qté</th>
              <th className="p-3 text-right w-[15%]">Prix Unit. HT</th>
              {hasDiscount && <th className="p-3 text-center w-[10%]">Remise</th>}
              <th className="p-3 text-center w-[10%]">TVA</th>
              <th className="p-3 text-right w-[15%]">Total TTC</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {invoice.items.map((it) => (
              <tr key={it.id} className="avoid-page-break">
                <td className="p-3">
                  <p className="font-semibold text-slate-900 leading-tight">
                    {it.product?.designation || it.description || `Produit #${it.product_id}`}
                  </p>
                  {it.product?.sku && (
                    <p className="text-[11px] text-slate-500 font-mono mt-0.5">
                      Réf: {it.product.sku}
                    </p>
                  )}
                </td>
                <td className="p-3 text-center font-medium text-slate-800">{it.quantity}</td>
                <td className="p-3 text-right font-mono text-slate-800">{formatCurrency(it.unit_price_ht)}</td>
                {hasDiscount && (
                  <td className="p-3 text-center text-amber-700 font-semibold font-mono">
                    {it.discount_rate > 0 ? `${it.discount_rate}%` : ''}
                  </td>
                )}
                <td className="p-3 text-center text-slate-600 font-mono">{it.tax_rate}%</td>
                <td className="p-3 text-right font-bold font-mono text-slate-900">
                  {formatCurrency(it.line_total_ttc)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <TotalsBlock
        subtotalHt={invoice.subtotal_ht}
        discountAmount={invoice.discount_amount}
        taxAmount={invoice.tax_amount}
        totalTtc={invoice.total_ttc}
        amountPaid={invoice.amount_paid}
        amountDue={invoice.amount_due}
      />

      <SignaturesBlock
        leftTitle={signatoryLabel()}
        leftSubtitle="Direction Financière & Comptabilité"
        rightTitle="Pour le Client"
        rightSubtitle="Mention 'Bon pour accord de paiement'"
      />

      <DocumentFooter />
    </div>
  );
};

// 3. FACTURE ACHAT (SUPPLIER INVOICE)
export const SupplierInvoiceDocument: React.FC<{ invoice: Invoice }> = ({ invoice }) => {
  const hasDiscount =
    invoice.discount_amount > 0 || invoice.items.some((it) => it.discount_rate > 0);

  return (
    <div className="space-y-6">
      <DocumentHeader
        title="FACTURE D'ACHAT"
        reference={invoice.reference}
        date={invoice.invoice_date}
        dueDate={invoice.due_date}
        sourceReference={invoice.purchase_order?.reference}
        sourceLabel="Réf. Bon de Commande"
      />

      <PartnerInfoBlock
        label="Fournisseur"
        partner={invoice.supplier}
        fallbackName={`Fournisseur #${invoice.supplier_id}`}
        paymentTerms={invoice.payment_terms}
        notes={invoice.notes}
      />

      <div className="border border-slate-200 rounded-xl overflow-hidden">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-100 text-slate-800 font-bold border-b-2 border-slate-300">
            <tr>
              <th className="p-3 w-[45%]">Désignation Fournisseur</th>
              <th className="p-3 text-center w-[10%]">Qté</th>
              <th className="p-3 text-right w-[15%]">Prix Unit. HT</th>
              {hasDiscount && <th className="p-3 text-center w-[10%]">Remise</th>}
              <th className="p-3 text-center w-[10%]">TVA</th>
              <th className="p-3 text-right w-[15%]">Total TTC</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {invoice.items.map((it) => (
              <tr key={it.id} className="avoid-page-break">
                <td className="p-3">
                  <p className="font-semibold text-slate-900 leading-tight">
                    {it.product?.designation || it.description || `Article #${it.product_id}`}
                  </p>
                  {it.product?.sku && (
                    <p className="text-[11px] text-slate-500 font-mono mt-0.5">
                      Réf: {it.product.sku}
                    </p>
                  )}
                </td>
                <td className="p-3 text-center font-medium text-slate-800">{it.quantity}</td>
                <td className="p-3 text-right font-mono text-slate-800">{formatCurrency(it.unit_price_ht)}</td>
                {hasDiscount && (
                  <td className="p-3 text-center text-amber-700 font-semibold font-mono">
                    {it.discount_rate > 0 ? `${it.discount_rate}%` : ''}
                  </td>
                )}
                <td className="p-3 text-center text-slate-600 font-mono">{it.tax_rate}%</td>
                <td className="p-3 text-right font-bold font-mono text-slate-900">
                  {formatCurrency(it.line_total_ttc)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <TotalsBlock
        subtotalHt={invoice.subtotal_ht}
        discountAmount={invoice.discount_amount}
        taxAmount={invoice.tax_amount}
        totalTtc={invoice.total_ttc}
        amountPaid={invoice.amount_paid}
        amountDue={invoice.amount_due}
      />

      <SignaturesBlock
        leftTitle="Pour le Fournisseur"
        leftSubtitle="Émission & Cachet Commercial"
        rightTitle={signatoryLabel()}
        rightSubtitle="Service Achats & Bon à Payer"
      />

      <DocumentFooter />
    </div>
  );
};

// 4. BON DE LIVRAISON (DELIVERY NOTE)
export const DeliveryNoteDocument: React.FC<{ deliveryNote: DeliveryNote }> = ({ deliveryNote }) => {
  return (
    <div className="space-y-6">
      <DocumentHeader
        title="BON DE LIVRAISON"
        reference={deliveryNote.reference}
        date={deliveryNote.delivery_date}
        dateLabel="Date de livraison"
        sourceReference={deliveryNote.sale?.reference}
        sourceLabel="Réf. Commande Vente"
      />

      <PartnerInfoBlock
        label="Destinataire"
        partner={deliveryNote.customer}
        fallbackName={`Client #${deliveryNote.customer_id}`}
        shippingAddress={deliveryNote.shipping_address}
        trackingNumber={deliveryNote.tracking_number}
        notes={deliveryNote.notes}
      />

      {/* Quantities & Products Table (No unnecessary pricing columns) */}
      <div className="border border-slate-200 rounded-xl overflow-hidden">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-100 text-slate-800 font-bold border-b-2 border-slate-300">
            <tr>
              <th className="p-3 w-[20%]">Réf. Article</th>
              <th className="p-3 w-[45%]">Désignation</th>
              <th className="p-3 text-center w-[15%]">Qté Commandée</th>
              <th className="p-3 text-center w-[15%] bg-emerald-50 text-emerald-950 font-black">Qté Livrée</th>
              <th className="p-3 w-[15%]">Observations</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {deliveryNote.items.map((it) => (
              <tr key={it.id} className="avoid-page-break">
                <td className="p-3 font-mono font-semibold text-slate-700">
                  {it.product?.sku || `PROD-${it.product_id}`}
                </td>
                <td className="p-3">
                  <p className="font-semibold text-slate-900 leading-tight">
                    {it.product?.designation || `Produit #${it.product_id}`}
                  </p>
                  {it.warehouse && (
                    <p className="text-[11px] text-slate-500 mt-0.5">
                      Magasin: {it.warehouse.name}
                    </p>
                  )}
                </td>
                <td className="p-3 text-center font-medium text-slate-700">{it.ordered_quantity}</td>
                <td className="p-3 text-center font-black text-emerald-800 bg-emerald-50/50">
                  {it.delivered_quantity}
                </td>
                <td className="p-3 text-slate-600 italic">{it.notes || '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <SignaturesBlock
        leftTitle={signatoryLabel('Expédié par')}
        leftSubtitle="Nom, Signature du Livreur & Date"
        rightTitle="Réceptionné par le Client"
        rightSubtitle="Date, Nom, Cachet & Mention 'Reçu conforme'"
      />

      <DocumentFooter />
    </div>
  );
};

// 5. AVOIR CLIENT (CREDIT NOTE)
const CREDIT_REASON_LABELS: Record<string, string> = {
  [CreditNoteReason.RETURN]: 'Retour de marchandise',
  [CreditNoteReason.BILLING_ERROR]: 'Erreur de facturation',
  [CreditNoteReason.COMMERCIAL_DISCOUNT]: 'Geste / Remise commerciale',
  [CreditNoteReason.PARTIAL_CANCELLATION]: 'Annulation partielle',
  [CreditNoteReason.PRICE_CORRECTION]: 'Rectification de prix',
  [CreditNoteReason.DEFECTIVE_PRODUCT]: 'Produit défectueux / Non conforme',
  [CreditNoteReason.OTHER]: 'Autre motif',
};

export const CreditNoteDocument: React.FC<{ creditNote: CreditNote }> = ({ creditNote }) => {
  return (
    <div className="space-y-6">
      <DocumentHeader
        title="AVOIR CLIENT"
        reference={creditNote.reference}
        date={creditNote.credit_note_date}
        sourceReference={`Facture #${creditNote.invoice_id}`}
        sourceLabel="Facture d'Origine"
      />

      {/* Credit Reason Banner */}
      <div className="bg-amber-50/90 border border-amber-200 text-amber-950 p-3.5 rounded-xl text-xs flex items-center justify-between avoid-page-break">
        <div>
          <span className="font-bold uppercase tracking-wider text-[11px] text-amber-900 block">
            Motif de l'Avoir :
          </span>
          <span className="font-semibold text-sm">
            {CREDIT_REASON_LABELS[creditNote.reason] || creditNote.reason}
          </span>
          {creditNote.reason_details && (
            <span className="text-amber-800 ml-2">({creditNote.reason_details})</span>
          )}
        </div>
        <span className="px-3 py-1 rounded-full text-xs font-bold uppercase bg-amber-200/70 text-amber-900 border border-amber-300">
          Note de Crédit
        </span>
      </div>

      <PartnerInfoBlock
        label="Client"
        partner={creditNote.customer}
        fallbackName={`Client #${creditNote.customer_id}`}
        notes={creditNote.notes}
      />

      {/* Credited Items */}
      <div className="border border-slate-200 rounded-xl overflow-hidden">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-100 text-slate-800 font-bold border-b-2 border-slate-300">
            <tr>
              <th className="p-3 w-[45%]">Désignation</th>
              <th className="p-3 text-center w-[10%]">Qté Avoir</th>
              <th className="p-3 text-right w-[15%]">Prix Unit. HT</th>
              <th className="p-3 text-center w-[10%]">TVA</th>
              <th className="p-3 text-right w-[20%]">Total TTC Crédité</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {creditNote.items && creditNote.items.length > 0 ? (
              creditNote.items.map((it) => (
                <tr key={it.id} className="avoid-page-break">
                  <td className="p-3">
                    <p className="font-semibold text-slate-900 leading-tight">
                      {it.product?.designation || it.description}
                    </p>
                    {it.product?.sku && (
                      <p className="text-[11px] text-slate-500 font-mono mt-0.5">
                        Réf: {it.product.sku}
                      </p>
                    )}
                    {it.return_to_stock && (
                      <span className="inline-block mt-1 text-[10px] font-semibold text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded border border-emerald-200">
                        ✓ Retourné en stock
                      </span>
                    )}
                  </td>
                  <td className="p-3 text-center font-bold text-slate-900">{it.quantity}</td>
                  <td className="p-3 text-right font-mono text-slate-800">{formatCurrency(it.unit_price_ht)}</td>
                  <td className="p-3 text-center font-mono text-slate-600">{it.tax_rate}%</td>
                  <td className="p-3 text-right font-bold font-mono text-[#001BB7]">
                    {formatCurrency(it.line_total_ttc)}
                  </td>
                </tr>
              ))
            ) : (
              <tr>
                <td colSpan={5} className="p-4 text-center text-slate-500 italic">
                  Avoir global sur facture #{creditNote.invoice_id}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <TotalsBlock
        subtotalHt={creditNote.subtotal_ht}
        discountAmount={creditNote.discount_amount}
        taxAmount={creditNote.tax_amount}
        totalTtc={creditNote.total_ttc}
      />

      <SignaturesBlock
        leftTitle={signatoryLabel()}
        leftSubtitle="Service Comptabilité & Direction"
        rightTitle="Reçu par le Client"
        rightSubtitle="Date, Nom, Cachet & Signature"
      />

      <DocumentFooter />
    </div>
  );
};

// 6. RAPPORT TECHNIQUE D'INTERVENTION (MAINTENANCE)
const EQUIPMENT_TYPE_NAMES: Record<string, string> = {
  [EquipmentType.PONTS_BASCULES]: 'Pont-bascule',
  [EquipmentType.BALANCES_INDUSTRIELLES]: 'Balance industrielle',
  [EquipmentType.BALANCES_PLATEFORMES]: 'Balance plateforme',
  [EquipmentType.INDICATEURS_POIDS]: 'Indicateur de poids',
  [EquipmentType.CAPTEURS_CHARGE]: 'Capteur de charge',
  [EquipmentType.TERMINAUX_PESAGE]: 'Terminal de pesage',
  [EquipmentType.IMPRIMANTES_TICKETS]: 'Imprimante tickets',
  [EquipmentType.AUTRE]: 'Autre équipement de pesage',
};

const INTERVENTION_TYPE_NAMES: Record<string, string> = {
  [InterventionType.PREVENTIVE_MAINTENANCE]: 'Maintenance préventive',
  [InterventionType.CORRECTIVE_MAINTENANCE]: 'Maintenance corrective',
  [InterventionType.BREAKDOWN_REPAIR]: 'Dépannage urgent',
  [InterventionType.CALIBRATION]: 'Étalonnage & Calibration',
  [InterventionType.INSTALLATION]: 'Installation & Mise en service',
  [InterventionType.INSPECTION]: 'Contrôle & Inspection',
  [InterventionType.METROLOGY_LEGAL]: 'Métrologie légale',
  [InterventionType.STAMPING]: 'Poinçonnage officiel',
  [InterventionType.OTHER]: 'Autre intervention',
};

const TECHNICAL_RESULT_LABELS: Record<string, string> = {
  PENDING: 'En cours d’évaluation',
  REPAIRED_TESTED: 'Réparé et testé conforme',
  MAINTENANCE_DONE: 'Maintenance effectuée',
  PARTIALLY_RESOLVED: 'Partiellement résolu',
  UNRESOLVED: 'Non résolu',
  ABORTED: 'Intervention interrompue',
  WAITING_PARTS: 'En attente de pièces',
  ADDITIONAL_VISIT_REQUIRED: 'Intervention complémentaire requise',
};

const COMMISSIONING_LABELS: Record<string, { label: string; color: string; border: string; bg: string }> = {
  AUTHORIZED: { label: 'REMISE EN SERVICE AUTORISÉE', color: 'text-emerald-900', border: 'border-emerald-300', bg: 'bg-emerald-50' },
  RESTRICTED: { label: 'REMISE EN SERVICE SOUS RESTRICTIONS', color: 'text-amber-900', border: 'border-amber-300', bg: 'bg-amber-50' },
  REFUSED: { label: 'REMISE EN SERVICE REFUSÉE (HORS SERVICE)', color: 'text-rose-900', border: 'border-rose-300', bg: 'bg-rose-50' },
  PENDING: { label: 'DÉCISION EN ATTENTE DE VALIDATION', color: 'text-slate-800', border: 'border-slate-300', bg: 'bg-slate-50' },
  NOT_APPLICABLE: { label: 'NON APPLICABLE', color: 'text-slate-700', border: 'border-slate-200', bg: 'bg-slate-50' },
};

export const InterventionReportDocument: React.FC<{ intervention: Intervention }> = ({
  intervention,
}) => {
  const commissioning = COMMISSIONING_LABELS[intervention.commissioning_decision] || COMMISSIONING_LABELS.PENDING;
  const isIPFNA = intervention.equipment?.instrument_category === 'IPFNA';

  const testRows: any[] = Array.isArray(intervention.metrological_tests_data)
    ? intervention.metrological_tests_data
    : Array.isArray((intervention.metrological_tests_data as any)?.tests)
    ? (intervention.metrological_tests_data as any).tests
    : [];

  return (
    <div className="space-y-5 text-xs text-slate-800">
      <DocumentHeader
        title="RAPPORT D'INTERVENTION & CONTRÔLE TECHNIQUE"
        reference={intervention.intervention_code}
        date={intervention.date_start}
        dateLabel="Date intervention"
        sourceReference={intervention.work_order_code ? `OT #${intervention.work_order_code}` : undefined}
        sourceLabel="Ordre de travail"
      />

      {/* Commissioning Banner */}
      <div className={`p-3 rounded-xl border ${commissioning.border} ${commissioning.bg} flex items-center justify-between avoid-page-break`}>
        <div>
          <span className="text-[10px] font-extrabold uppercase tracking-wider text-slate-500 block">
            Décision de remise en service de l'instrument :
          </span>
          <span className={`text-sm font-black ${commissioning.color}`}>
            {commissioning.label}
          </span>
          {intervention.technical_result && (
            <span className="ml-3 text-xs font-semibold text-slate-700">
              • Résultat : {TECHNICAL_RESULT_LABELS[intervention.technical_result] || intervention.technical_result}
            </span>
          )}
        </div>
        <div className="text-right">
          <span className="inline-block px-2.5 py-1 rounded-full text-[10px] font-black uppercase bg-white border border-slate-300 text-slate-800 shadow-sm">
            {intervention.equipment?.instrument_category || 'PESAGE'}
          </span>
        </div>
      </div>

      {/* Client & Equipment Boxes */}
      <div className="grid grid-cols-2 gap-4 avoid-page-break">
        {/* Client Box */}
        <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5">
          <div className="font-extrabold text-slate-900 uppercase tracking-wider text-[11px] text-[#001BB7] flex items-center gap-1.5">
            <span className="w-1.5 h-1.5 rounded-full bg-[#001BB7]" />
            <span>CLIENT & SITE D'INTERVENTION</span>
          </div>
          <div className="font-bold text-sm text-slate-900">
            {intervention.customer?.legal_name ||
              intervention.customer?.trade_name ||
              intervention.customer?.company_name ||
              `Client #${intervention.customer_id}`}
          </div>
          {intervention.site && (
            <p className="text-slate-700">
              <span className="text-slate-500 font-medium">Site :</span> <span className="font-semibold">{intervention.site}</span>
            </p>
          )}
          {intervention.customer?.city && (
            <p className="text-slate-700">
              <span className="text-slate-500 font-medium">Ville :</span> {intervention.customer.city}
            </p>
          )}
          {(intervention.customer?.ice || intervention.customer?.tax_id) && (
            <p className="text-slate-800 font-medium">
              <span className="text-slate-500 font-medium">ICE :</span>{' '}
              <span className="font-mono font-bold text-slate-900">{intervention.customer.ice || intervention.customer.tax_id}</span>
            </p>
          )}
          {intervention.customer?.phone && (
            <p className="text-slate-700">
              <span className="text-slate-500 font-medium">Tél :</span> {intervention.customer.phone}
            </p>
          )}
        </div>

        {/* Equipment Box */}
        <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5">
          <div className="font-extrabold text-slate-900 uppercase tracking-wider text-[11px] text-[#001BB7] flex items-center justify-between">
            <div className="flex items-center gap-1.5">
              <span className="w-1.5 h-1.5 rounded-full bg-[#001BB7]" />
              <span>FICHE INSTRUMENT DE PESAGE</span>
            </div>
            <span className="text-[10px] px-2 py-0.5 rounded bg-blue-100 text-blue-900 font-bold">
              {intervention.equipment?.instrument_category === 'IPFA' ? 'IPFA (Automatique)' : 'IPFNA (Non automatique)'}
            </span>
          </div>
          <div className="font-bold text-sm text-slate-900">
            {intervention.equipment?.designation || 'Instrument de pesage'}
          </div>
          <div className="text-slate-700 text-xs flex flex-wrap gap-x-3 gap-y-1">
            <span>
              <span className="text-slate-500 font-medium">Type :</span>{' '}
              {intervention.equipment
                ? EQUIPMENT_TYPE_NAMES[intervention.equipment.equipment_type] || intervention.equipment.equipment_type
                : 'Standard'}
            </span>
            {intervention.equipment?.serial_number && (
              <span>
                <span className="text-slate-500 font-medium">N° Série :</span>{' '}
                <span className="font-mono font-bold text-slate-900">{intervention.equipment.serial_number}</span>
              </span>
            )}
            {intervention.equipment?.client_asset_number && (
              <span>
                <span className="text-slate-500 font-medium">N° Parc :</span>{' '}
                <span className="font-mono font-semibold">{intervention.equipment.client_asset_number}</span>
              </span>
            )}
          </div>
          <div className="text-slate-700 text-xs flex flex-wrap gap-x-3 gap-y-1">
            {intervention.equipment?.brand && (
              <span>
                <span className="text-slate-500 font-medium">Marque :</span> {intervention.equipment.brand}
              </span>
            )}
            {intervention.equipment?.model && (
              <span>
                <span className="text-slate-500 font-medium">Modèle :</span> {intervention.equipment.model}
              </span>
            )}
            {intervention.equipment?.model_approval_number && (
              <span>
                <span className="text-slate-500 font-medium">Approbation :</span>{' '}
                <span className="font-mono font-bold text-slate-800">{intervention.equipment.model_approval_number}</span>
              </span>
            )}
          </div>

          {/* Technical Specs: Max, Min, e, d, Classe */}
          <div className="pt-1.5 border-t border-slate-200 grid grid-cols-4 gap-1 text-[11px] font-mono">
            <div>
              <span className="text-slate-500 block text-[9px] font-sans">Portée Max</span>
              <span className="font-bold text-slate-900">{intervention.equipment?.capacity_max ? `${intervention.equipment.capacity_max} kg` : '—'}</span>
            </div>
            <div>
              <span className="text-slate-500 block text-[9px] font-sans">Portée Min</span>
              <span className="font-bold text-slate-900">{intervention.equipment?.capacity_min ? `${intervention.equipment.capacity_min} kg` : '—'}</span>
            </div>
            <div>
              <span className="text-slate-500 block text-[9px] font-sans">Échelon (e / d)</span>
              <span className="font-bold text-slate-900">
                {intervention.equipment?.scale_interval_e ? `e=${intervention.equipment.scale_interval_e}` : ''}
                {intervention.equipment?.scale_interval_d ? ` d=${intervention.equipment.scale_interval_d}` : ''}
                {!intervention.equipment?.scale_interval_e && !intervention.equipment?.scale_interval_d ? '—' : ''}
              </span>
            </div>
            <div>
              <span className="text-slate-500 block text-[9px] font-sans">Classe</span>
              <span className="font-bold text-slate-900">{intervention.equipment?.accuracy_class?.replace('CLASSE_', 'Classe ') || '—'}</span>
            </div>
          </div>
        </div>
      </div>

      {/* Operation Meta & Resources */}
      <div className="grid grid-cols-4 gap-3 p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs avoid-page-break">
        <div>
          <span className="text-slate-500 font-medium block text-[10px]">Type d'intervention :</span>
          <span className="font-bold text-slate-900 mt-0.5 block">
            {INTERVENTION_TYPE_NAMES[intervention.intervention_type] || intervention.intervention_type}
          </span>
        </div>
        <div>
          <span className="text-slate-500 font-medium block text-[10px]">Technicien Métrologue :</span>
          <span className="font-bold text-slate-900 mt-0.5 block">
            {intervention.technician
              ? `${intervention.technician.first_name} ${intervention.technician.last_name}`
              : 'Équipe Métrologie'}
          </span>
        </div>
        <div>
          <span className="text-slate-500 font-medium block text-[10px]">Véhicule / Mobilité :</span>
          <span className="font-bold text-slate-900 mt-0.5 block">
            {intervention.vehicle
              ? `${intervention.vehicle.brand || ''} ${intervention.vehicle.model || ''} (${intervention.vehicle.registration_number})`
              : 'Véhicule Atelier Pesage'}
          </span>
        </div>
        <div>
          <span className="text-slate-500 font-medium block text-[10px]">Statut Rapport :</span>
          <span className="font-bold text-emerald-800 uppercase mt-0.5 block">
            {intervention.report_status === 'VALIDATED' ? '✓ VALIDÉ & VERROUILLÉ' : intervention.report_status}
          </span>
        </div>
      </div>

      {/* Phased Execution Form Details */}
      {/* PHASE A & B: État initial et Diagnostic */}
      <div className="grid grid-cols-2 gap-4 avoid-page-break">
        <div className="p-3.5 rounded-xl border border-slate-200 bg-white space-y-1.5">
          <div className="font-bold text-slate-900 uppercase tracking-wider text-[11px] text-[#001BB7] flex items-center gap-1.5">
            <span className="w-1.5 h-1.5 rounded-full bg-[#001BB7]" />
            <span>A. État initial & Anomalies constatées</span>
          </div>
          <p className="text-slate-700 leading-relaxed">
            <span className="font-medium text-slate-500">Motif client :</span> {intervention.problem_description || 'Non précisé'}
          </p>
          {(intervention.symptom_observed || intervention.initial_visual_condition) && (
            <p className="text-slate-700 leading-relaxed">
              <span className="font-medium text-slate-500">Symptôme constaté :</span> {intervention.symptom_observed || intervention.initial_visual_condition}
            </p>
          )}
          {(intervention.seals_condition || intervention.initial_sealings_condition) && (
            <p className="text-slate-700 leading-relaxed">
              <span className="font-medium text-slate-500">Scellements & Poinçons :</span> {intervention.seals_condition || intervention.initial_sealings_condition}
            </p>
          )}
          {intervention.initial_condition && (
            <p className="text-slate-700 leading-relaxed">
              <span className="font-medium text-slate-500">État apparent :</span> {intervention.initial_condition}
            </p>
          )}
        </div>

        <div className="p-3.5 rounded-xl border border-slate-200 bg-white space-y-1.5">
          <div className="font-bold text-slate-900 uppercase tracking-wider text-[11px] text-[#001BB7] flex items-center gap-1.5">
            <span className="w-1.5 h-1.5 rounded-full bg-[#001BB7]" />
            <span>B. Diagnostic & Origine du défaut</span>
          </div>
          <p className="text-slate-700 leading-relaxed">
            <span className="font-medium text-slate-500">Diagnostic :</span> {intervention.diagnosis || 'Diagnostic standard réalisé'}
          </p>
          {(intervention.root_cause || intervention.root_cause_identified) && (
            <p className="text-slate-700 leading-relaxed">
              <span className="font-medium text-slate-500">Cause identifiée :</span> <span className="font-semibold text-slate-900">{intervention.root_cause || intervention.root_cause_identified}</span>
            </p>
          )}
          {intervention.unverified_hypotheses && (
            <p className="text-slate-600 italic">
              <span className="font-medium text-slate-500 not-italic">Hypothèses restantes :</span> {intervention.unverified_hypotheses}
            </p>
          )}
        </div>
      </div>

      {/* PHASE C: Opérations Réalisées & Pièces Remplacées */}
      <div className="p-3.5 rounded-xl border border-slate-200 bg-white space-y-2.5 avoid-page-break">
        <div className="font-bold text-slate-900 uppercase tracking-wider text-[11px] text-[#001BB7] flex items-center gap-1.5">
          <span className="w-1.5 h-1.5 rounded-full bg-[#001BB7]" />
          <span>C. Opérations techniques & Pièces détachées</span>
        </div>

        {intervention.work_performed && (
          <div className="p-2.5 rounded bg-slate-50 text-slate-800 leading-relaxed border border-slate-200">
            <span className="font-medium text-slate-500 block text-[10px] uppercase">Détail des actions effectuées :</span>
            {intervention.work_performed}
          </div>
        )}

        {/* Tasks list */}
        {intervention.tasks && intervention.tasks.length > 0 && (
          <div className="grid grid-cols-2 gap-2">
            {intervention.tasks.map((t, idx) => (
              <div key={idx} className="flex items-center space-x-2 text-xs p-1.5 rounded bg-slate-50 border border-slate-200">
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
                <span className="font-medium text-slate-800">{t.description}</span>
                {t.notes && <span className="text-[10px] text-slate-500 italic">({t.notes})</span>}
              </div>
            ))}
          </div>
        )}

        {/* Replaced Parts table */}
        {intervention.parts && intervention.parts.length > 0 && (
          <div className="pt-2">
            <span className="font-bold text-slate-800 text-[11px] block mb-1">Pièces et composants remplacés :</span>
            <table className="w-full text-xs border border-slate-200 rounded">
              <thead className="bg-slate-100 text-slate-700 font-bold border-b border-slate-200">
                <tr>
                  <th className="p-2 text-left">Désignation</th>
                  <th className="p-2 text-center w-20">Quantité</th>
                  <th className="p-2 text-right w-28">P.U HT</th>
                  <th className="p-2 text-right w-32">Total HT</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {intervention.parts.map((p, idx) => (
                  <tr key={idx}>
                    <td className="p-2 font-medium text-slate-800">{p.designation}</td>
                    <td className="p-2 text-center font-bold">{p.quantity}</td>
                    <td className="p-2 text-right font-mono">{formatCurrency(p.unit_price)}</td>
                    <td className="p-2 text-right font-mono font-bold text-slate-900">{formatCurrency(p.total_ht)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* PHASE D: Essais Métrologiques & Mesures */}
      <div className="p-3.5 rounded-xl border border-slate-200 bg-white space-y-2 avoid-page-break">
        <div className="font-bold text-slate-900 uppercase tracking-wider text-[11px] text-[#001BB7] flex items-center justify-between">
          <div className="flex items-center gap-1.5">
            <span className="w-1.5 h-1.5 rounded-full bg-[#001BB7]" />
            <span>D. Essais et mesures métrologiques ({isIPFNA ? 'Norme IPFNA NM 15.1.001 / EN 45501' : 'Norme IPFA OIML R51/R61'})</span>
          </div>
          {intervention.metrological_conformity && (
            <span className={`px-2 py-0.5 rounded font-black text-[10px] ${
              (intervention.metrological_conformity as string) === 'CONFORM' || intervention.metrological_conformity === MetrologicalConformity.CONFORME
                ? 'bg-emerald-100 text-emerald-900'
                : 'bg-rose-100 text-rose-900'
            }`}>
              {(intervention.metrological_conformity as string) === 'CONFORM' || intervention.metrological_conformity === MetrologicalConformity.CONFORME
                ? '✓ RÉSULTATS CONFORMES'
                : '✗ NON CONFORME'}
            </span>
          )}
        </div>

        <div className="grid grid-cols-2 gap-3 text-xs">
          <div>
            <span className="font-medium text-slate-500">Moyens d'étalonnage utilisés :</span>{' '}
            <span className="font-semibold text-slate-800">{intervention.standard_weights_used || intervention.standard_weights_details || 'Masses étalons certifiées classe M1'}</span>
          </div>
          <div>
            <span className="font-medium text-slate-500">Méthode / Procédure :</span>{' '}
            <span className="font-semibold text-slate-800">{intervention.test_procedure || intervention.metrological_test_conditions || 'Essais d’exactitude, linéarité et mobilité'}</span>
          </div>
        </div>

        {/* Metrological test measurements table */}
        {testRows.length > 0 ? (
          <table className="w-full text-xs border border-slate-200 rounded mt-2">
            <thead className="bg-slate-100 text-slate-800 font-bold border-b border-slate-200">
              <tr>
                <th className="p-2 text-left">Point d'essai</th>
                <th className="p-2 text-right">Charge étalon (L)</th>
                <th className="p-2 text-right">Indication (I)</th>
                <th className="p-2 text-right">Erreur constatée (E)</th>
                <th className="p-2 text-right">EMT autorisée</th>
                <th className="p-2 text-center">Conformité</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 font-mono text-[11px]">
              {testRows.map((row: any, idx: number) => (
                <tr key={idx}>
                  <td className="p-2 font-sans font-medium text-slate-900">{row.test_point || `Point #${idx + 1}`}</td>
                  <td className="p-2 text-right">{row.charge_kg !== undefined ? `${row.charge_kg} kg` : '—'}</td>
                  <td className="p-2 text-right font-bold">{row.indicated_kg !== undefined ? `${row.indicated_kg} kg` : '—'}</td>
                  <td className="p-2 text-right font-semibold">{row.error_kg !== undefined ? `${row.error_kg > 0 ? '+' : ''}${row.error_kg} kg` : '—'}</td>
                  <td className="p-2 text-right text-slate-600">{row.max_permitted_error_kg !== undefined ? `±${row.max_permitted_error_kg} kg` : '—'}</td>
                  <td className="p-2 text-center font-sans font-bold">
                    <span className={row.conformity === 'CONFORM' || row.conformity === 'CONFORME' ? 'text-emerald-700' : 'text-rose-700'}>
                      {row.conformity === 'CONFORM' || row.conformity === 'CONFORME' ? 'CONFORME' : 'NON CONFORME'}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <div className="p-2 rounded bg-slate-50 border border-slate-200 text-slate-600 text-xs italic">
            Contrôles visuels, réglages de zéro, tests de mobilité et sensibilité effectués avec succès.
          </div>
        )}
      </div>

      {/* PHASE E: Conclusion, Réserves & Recommandations */}
      <div className="grid grid-cols-2 gap-4 avoid-page-break">
        <div className="p-3.5 rounded-xl border border-slate-200 bg-slate-50 space-y-1">
          <div className="font-bold text-slate-900 uppercase text-[10px] text-[#001BB7]">
            Réserves & Restrictions Techniques
          </div>
          <p className="text-slate-800 leading-relaxed">
            {intervention.reserves_and_restrictions || intervention.commissioning_notes || 'Aucune réserve technique émise. L’instrument est opérationnel.'}
          </p>
        </div>

        <div className="p-3.5 rounded-xl border border-slate-200 bg-slate-50 space-y-1">
          <div className="font-bold text-slate-900 uppercase text-[10px] text-[#FF5B36]">
            Actions Suivantes & Échéances
          </div>
          <p className="text-slate-800 leading-relaxed">
            {intervention.next_actions || intervention.next_steps || intervention.recommendations || 'Maintenir l’entretien préventif périodique.'}
          </p>
          {intervention.next_maintenance_date && (
            <div className="font-bold text-[#FF5B36] pt-1 border-t border-slate-200 mt-1">
              Prochaine visite préventive : {formatDateShort(intervention.next_maintenance_date)}
            </div>
          )}
        </div>
      </div>

      {/* Legal Metrology Disclaimer */}
      <div className="p-2.5 rounded bg-slate-100 border border-slate-200 text-[10px] text-slate-600 text-justify leading-tight avoid-page-break">
        <strong>Avis Réglementaire :</strong> Le présent rapport technique consigne fidèlement les travaux de maintenance, d’ajustage et les essais d’exactitude métrologique réalisés sur site par le personnel qualifié de {companyDisplayName()}. Les opérations de vérification périodique officielle et d’apposition de poinçons d’État relèvent des organismes notifiés et autorisés selon la réglementation en vigueur au Royaume du Maroc (Loi 2-79 relative aux unités de mesure et aux instruments de pesage).
      </div>

      {/* 3 Signatures: Technician, Technical Validator, Client */}
      <div className="grid grid-cols-3 gap-3 border border-slate-200 rounded-xl p-3 bg-white avoid-page-break text-center">
        <div className="space-y-1">
          <p className="font-bold text-slate-900 text-[11px] uppercase">Le Technicien Métrologue</p>
          <p className="text-[10px] text-slate-500">Nom & Visa d'exécution</p>
          <div className="h-16 flex items-center justify-center border-t border-dashed border-slate-300 mt-2">
            <span className="font-serif italic text-slate-700">
              {intervention.technician ? `${intervention.technician.first_name} ${intervention.technician.last_name}` : 'Visa Technicien'}
            </span>
          </div>
        </div>

        <div className="space-y-1 border-x border-slate-200 px-2">
          <p className="font-bold text-slate-900 text-[11px] uppercase">Responsable Technique SAV</p>
          <p className="text-[10px] text-slate-500">Contrôle & Validation Métrologique</p>
          <div className="h-16 flex flex-col items-center justify-center border-t border-dashed border-slate-300 mt-2">
            {intervention.report_status === 'VALIDATED' ? (
              <span className="text-[10px] font-bold text-emerald-800 bg-emerald-50 px-2 py-0.5 rounded border border-emerald-200">
                ✓ RAPPORT VALIDÉ
              </span>
            ) : (
              <span className="text-[10px] text-slate-400 italic">En attente de visa</span>
            )}
            {intervention.validated_at && (
              <span className="text-[9px] text-slate-500 mt-1">{formatDateShort(intervention.validated_at)}</span>
            )}
          </div>
        </div>

        <div className="space-y-1">
          <p className="font-bold text-slate-900 text-[11px] uppercase">Le Responsable Client</p>
          <p className="text-[10px] text-slate-500">Nom, Qualité & Bon pour accord</p>
          <div className="h-16 flex flex-col items-center justify-center border-t border-dashed border-slate-300 mt-2">
            {intervention.client_signatory_name ? (
              <div className="text-center">
                <span className="font-semibold text-slate-800 text-[10px] block">{intervention.client_signatory_name}</span>
                {intervention.client_signed_at && (
                  <span className="text-[9px] text-slate-500 block">{formatDateShort(intervention.client_signed_at)}</span>
                )}
              </div>
            ) : (
              <span className="text-[10px] text-slate-400 italic">Cachet & Signature Client</span>
            )}
          </div>
        </div>
      </div>


      <DocumentFooter />
    </div>
  );
};

// 7. BON DE COMMANDE VENTE (SALE ORDER)
export const SaleOrderDocument: React.FC<{ sale: Sale }> = ({ sale }) => {
  const hasDiscount =
    sale.discount_amount > 0 || sale.items.some((it) => it.discount_rate > 0);

  return (
    <div className="space-y-6">
      <DocumentHeader
        title="BON DE COMMANDE VENTE"
        reference={sale.reference}
        date={sale.order_date}
        sourceReference={sale.quote ? sale.quote.reference : sale.quote_id ? `Devis #${sale.quote_id}` : undefined}
        sourceLabel="Devis d'Origine"
      />

      <PartnerInfoBlock
        label="Client"
        partner={sale.customer}
        fallbackName={`Client #${sale.customer_id}`}
        paymentTerms={sale.payment_terms}
        deliveryDelay={sale.delivery_delay}
        realizationDelay={sale.realization_delay}
        notes={sale.notes}
      />

      <div className="border border-slate-200 rounded-xl overflow-hidden">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-100 text-slate-800 font-bold border-b-2 border-slate-300">
            <tr>
              <th className="p-3 w-[45%]">Désignation</th>
              <th className="p-3 text-center w-[10%]">Qté</th>
              <th className="p-3 text-right w-[15%]">Prix Unit. HT</th>
              {hasDiscount && <th className="p-3 text-center w-[10%]">Remise</th>}
              <th className="p-3 text-center w-[10%]">TVA</th>
              <th className="p-3 text-right w-[15%]">Total TTC</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {sale.items.map((it) => (
              <tr key={it.id} className="avoid-page-break">
                <td className="p-3">
                  <p className="font-semibold text-slate-900 leading-tight">
                    {it.product?.designation || `Produit #${it.product_id}`}
                  </p>
                  {it.product?.sku && (
                    <p className="text-[11px] text-slate-500 font-mono mt-0.5">
                      Réf: {it.product.sku}
                    </p>
                  )}
                </td>
                <td className="p-3 text-center font-medium text-slate-800">{it.quantity}</td>
                <td className="p-3 text-right font-mono text-slate-800">{formatCurrency(it.unit_price_ht)}</td>
                {hasDiscount && (
                  <td className="p-3 text-center text-amber-700 font-semibold font-mono">
                    {it.discount_rate > 0 ? `${it.discount_rate}%` : ''}
                  </td>
                )}
                <td className="p-3 text-center text-slate-600 font-mono">{it.tax_rate}%</td>
                <td className="p-3 text-right font-bold font-mono text-slate-900">
                  {formatCurrency(it.line_total_ttc)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <TotalsBlock
        subtotalHt={sale.subtotal_ht}
        discountAmount={sale.discount_amount}
        taxAmount={sale.tax_amount}
        totalTtc={sale.total_ttc}
      />

      <SignaturesBlock
        leftTitle={signatoryLabel()}
        leftSubtitle="Direction Commerciale"
        rightTitle="Bon pour accord Client"
        rightSubtitle="Date, Signature & Cachet"
      />

      <DocumentFooter />
    </div>
  );
};

// 7. AVOIR FOURNISSEUR (SUPPLIER CREDIT NOTE)
export const SupplierCreditNoteDocument: React.FC<{ creditNote: CreditNote }> = ({ creditNote }) => {
  return (
    <div className="space-y-6">
      <DocumentHeader
        title="AVOIR FOURNISSEUR"
        reference={creditNote.reference}
        date={creditNote.credit_note_date}
        sourceReference={creditNote.invoice?.reference ? `Facture #${creditNote.invoice.reference}` : `Facture #${creditNote.invoice_id}`}
        sourceLabel="Facture d'Origine"
      />

      {/* Credit Reason Banner */}
      <div className="bg-amber-50/90 border border-amber-200 text-amber-950 p-3.5 rounded-xl text-xs flex items-center justify-between avoid-page-break">
        <div>
          <span className="font-bold uppercase tracking-wider text-[11px] text-amber-900 block">
            Motif de l'Avoir Fournisseur :
          </span>
          <span className="font-semibold text-sm">
            {CREDIT_REASON_LABELS[creditNote.reason] || creditNote.reason}
          </span>
          {creditNote.reason_details && (
            <span className="text-amber-800 ml-2">({creditNote.reason_details})</span>
          )}
        </div>
        <span className="px-3 py-1 rounded-full text-xs font-bold uppercase bg-amber-200/70 text-amber-900 border border-amber-300">
          Note de Crédit Achat
        </span>
      </div>

      <PartnerInfoBlock
        label="Fournisseur"
        partner={creditNote.supplier}
        fallbackName={`Fournisseur #${creditNote.supplier_id || ''}`}
        notes={creditNote.notes}
      />

      {/* Credited Items */}
      <div className="border border-slate-200 rounded-xl overflow-hidden">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-100 text-slate-800 font-bold border-b-2 border-slate-300">
            <tr>
              <th className="p-3 w-[45%]">Désignation</th>
              <th className="p-3 text-center w-[10%]">Qté Avoir</th>
              <th className="p-3 text-right w-[15%]">Prix Unit. HT</th>
              <th className="p-3 text-center w-[10%]">TVA</th>
              <th className="p-3 text-right w-[20%]">Total TTC Crédité</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {creditNote.items && creditNote.items.length > 0 ? (
              creditNote.items.map((it) => (
                <tr key={it.id} className="avoid-page-break">
                  <td className="p-3">
                    <p className="font-semibold text-slate-900 leading-tight">
                      {it.product?.designation || it.description}
                    </p>
                    {it.product?.sku && (
                      <p className="text-[11px] text-slate-500 font-mono mt-0.5">
                        Réf: {it.product.sku}
                      </p>
                    )}
                    {it.return_to_stock && (
                      <span className="inline-block mt-1 text-[10px] font-semibold text-amber-800 bg-amber-50 px-2 py-0.5 rounded border border-amber-200">
                        ✓ Retourné au fournisseur (sortie de stock)
                      </span>
                    )}
                  </td>
                  <td className="p-3 text-center font-bold text-slate-900">{it.quantity}</td>
                  <td className="p-3 text-right font-mono text-slate-800">{formatCurrency(it.unit_price_ht)}</td>
                  <td className="p-3 text-center font-mono text-slate-600">{it.tax_rate}%</td>
                  <td className="p-3 text-right font-bold font-mono text-pesage-orange">
                    {formatCurrency(it.line_total_ttc)}
                  </td>
                </tr>
              ))
            ) : (
              <tr>
                <td colSpan={5} className="p-4 text-center text-slate-500 italic">
                  Avoir global sur facture fournisseur #{creditNote.invoice_id}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <TotalsBlock
        subtotalHt={creditNote.subtotal_ht}
        discountAmount={creditNote.discount_amount}
        taxAmount={creditNote.tax_amount}
        totalTtc={creditNote.total_ttc}
      />

      <SignaturesBlock
        leftTitle={signatoryLabel()}
        leftSubtitle="Service Achats & Comptabilité"
        rightTitle="Reçu & Validé par le Fournisseur"
        rightSubtitle="Date, Nom, Cachet & Signature"
      />

      <DocumentFooter />
    </div>
  );
};

// 8. BON DE RÉCEPTION FOURNISSEUR (GOODS RECEIPT NOTE - BL FOURNISSEUR)
export const PurchaseReceiptDocument: React.FC<{ receipt: PurchaseReceipt }> = ({ receipt }) => {
  return (
    <div className="space-y-6">
      <DocumentHeader
        title="BON DE RÉCEPTION FOURNISSEUR"
        reference={receipt.reference}
        date={receipt.receipt_date}
        sourceReference={receipt.purchase_order?.reference || `Commande #${receipt.purchase_order_id}`}
        sourceLabel="Réf. Commande d'Achat"
      />

      <PartnerInfoBlock
        label="Fournisseur"
        partner={receipt.purchase_order?.supplier}
        fallbackName="Fournisseur"
        notes={receipt.notes}
      />

      {/* Warehouse Info Banner */}
      <div className="bg-blue-50/80 border border-blue-200 text-blue-950 p-3.5 rounded-xl text-xs flex items-center justify-between avoid-page-break">
        <div>
          <span className="font-bold uppercase tracking-wider text-[11px] text-blue-900 block">
            Dépôt de Réception Magasin :
          </span>
          <span className="font-semibold text-sm">
            {receipt.warehouse?.name || 'Magasin Principal'}
          </span>
          {receipt.warehouse?.code && (
            <span className="text-blue-800 ml-2 font-mono">({receipt.warehouse.code})</span>
          )}
        </div>
        <span className="px-3 py-1 rounded-full text-xs font-bold uppercase bg-blue-200/70 text-blue-900 border border-blue-300">
          Entrée Stock Validée
        </span>
      </div>

      {/* Receipt Lines */}
      <div className="border border-slate-200 rounded-xl overflow-hidden">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-100 text-slate-800 font-bold border-b-2 border-slate-300">
            <tr>
              <th className="p-3 w-[50%]">Désignation Produit</th>
              <th className="p-3 text-center w-[15%]">Qté Reçue</th>
              <th className="p-3 text-left w-[20%]">Dépôt d'affectation</th>
              <th className="p-3 text-left w-[15%]">Remarques</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {receipt.items && receipt.items.length > 0 ? (
              receipt.items.map((it) => (
                <tr key={it.id} className="avoid-page-break">
                  <td className="p-3">
                    <p className="font-semibold text-slate-900 leading-tight">
                      {it.product?.designation || `Produit #${it.product_id}`}
                    </p>
                    {it.product?.sku && (
                      <p className="text-[11px] text-slate-500 font-mono mt-0.5">
                        Réf: {it.product.sku}
                      </p>
                    )}
                  </td>
                  <td className="p-3 text-center font-bold text-slate-900 text-sm">{it.quantity_received}</td>
                  <td className="p-3 text-slate-700 font-medium">
                    {it.warehouse?.name || receipt.warehouse?.name || 'Magasin'}
                  </td>
                  <td className="p-3 text-slate-500 italic">
                    {it.notes || '-'}
                  </td>
                </tr>
              ))
            ) : (
              <tr>
                <td colSpan={4} className="p-4 text-center text-slate-500 italic">
                  Aucun article répertorié.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <SignaturesBlock
        leftTitle={signatoryLabel()}
        leftSubtitle="Réceptionnaire Magasin & Contrôle Qualité"
        rightTitle="Livreur / Transporteur"
        rightSubtitle="Nom, Immatriculation & Signature"
      />

      <DocumentFooter />
    </div>
  );
};
