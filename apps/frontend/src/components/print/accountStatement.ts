/**
 * Relevé de compte client — préparation des lignes à partir des données
 * EXISTANTES de l'ERP (factures, avoirs, règlements). Aucune nouvelle règle
 * comptable : chaque ligne reprend le montant TTC ou le montant réglé déjà
 * enregistré. Aucun solde n'est recalculé ici ; seuls des totaux de colonnes
 * (somme des montants affichés) sont produits.
 */

export type StatementLineKind = 'INVOICE' | 'CREDIT_NOTE' | 'PAYMENT';

export interface StatementLine {
  date: string;
  kind: StatementLineKind;
  reference: string;
  label: string;
  debit: number;
  credit: number;
}

export interface StatementInvoiceInput {
  id: number;
  reference: string;
  invoice_date: string;
  status: string;
  total_ttc: number | string;
  invoice_type?: string;
}

export interface StatementCreditNoteInput {
  id: number;
  reference: string;
  credit_note_date: string;
  status: string;
  total_ttc: number | string;
  credit_note_type?: string;
  invoice?: { reference?: string } | null;
}

export interface StatementPaymentInput {
  id: number;
  reference: string;
  payment_date: string;
  amount: number | string;
  invoice_id: number;
  payment_method?: string | null;
  invoice?: { reference?: string } | null;
}

/** Ne garde que la partie AAAA-MM-JJ d'une date ISO. */
export const toDayKey = (value: string | null | undefined): string => (value ? String(value).slice(0, 10) : '');

export const isInPeriod = (date: string, start: string, end: string): boolean => {
  const d = toDayKey(date);
  if (!d) return false;
  if (start && d < start) return false;
  if (end && d > end) return false;
  return true;
};

const KIND_ORDER: Record<StatementLineKind, number> = { INVOICE: 0, CREDIT_NOTE: 1, PAYMENT: 2 };

/**
 * Construit les lignes chronologiques du relevé.
 * - Factures client émises (hors brouillon et annulées) → débit = total TTC enregistré.
 * - Avoirs client validés → crédit = total TTC enregistré.
 * - Règlements rattachés aux factures CLIENT de ce partenaire → crédit = montant enregistré.
 */
export const buildStatementLines = (
  invoices: StatementInvoiceInput[],
  creditNotes: StatementCreditNoteInput[],
  payments: StatementPaymentInput[],
  periodStart: string,
  periodEnd: string,
  paymentMethodLabel: (code?: string | null) => string = (c) => c || '',
): StatementLine[] => {
  const customerInvoices = invoices.filter((inv) => !inv.invoice_type || inv.invoice_type === 'CUSTOMER');
  const customerInvoiceIds = new Set(customerInvoices.map((inv) => inv.id));

  const lines: StatementLine[] = [];

  customerInvoices
    .filter((inv) => inv.status !== 'CANCELLED' && inv.status !== 'DRAFT')
    .filter((inv) => isInPeriod(inv.invoice_date, periodStart, periodEnd))
    .forEach((inv) => {
      lines.push({
        date: inv.invoice_date,
        kind: 'INVOICE',
        reference: inv.reference,
        label: 'Facture',
        debit: Number(inv.total_ttc) || 0,
        credit: 0,
      });
    });

  creditNotes
    .filter((cn) => !cn.credit_note_type || cn.credit_note_type === 'CUSTOMER')
    .filter((cn) => cn.status === 'VALIDATED')
    .filter((cn) => isInPeriod(cn.credit_note_date, periodStart, periodEnd))
    .forEach((cn) => {
      lines.push({
        date: cn.credit_note_date,
        kind: 'CREDIT_NOTE',
        reference: cn.reference,
        label: cn.invoice?.reference ? `Avoir sur facture ${cn.invoice.reference}` : 'Avoir',
        debit: 0,
        credit: Number(cn.total_ttc) || 0,
      });
    });

  payments
    .filter((p) => customerInvoiceIds.has(p.invoice_id))
    .filter((p) => isInPeriod(p.payment_date, periodStart, periodEnd))
    .forEach((p) => {
      const method = paymentMethodLabel(p.payment_method);
      const invRef = p.invoice?.reference ? ` — facture ${p.invoice.reference}` : '';
      lines.push({
        date: p.payment_date,
        kind: 'PAYMENT',
        reference: p.reference,
        label: `Règlement${method ? ` (${method})` : ''}${invRef}`,
        debit: 0,
        credit: Number(p.amount) || 0,
      });
    });

  return lines.sort((a, b) => {
    const da = toDayKey(a.date);
    const db = toDayKey(b.date);
    if (da !== db) return da < db ? -1 : 1;
    if (a.kind !== b.kind) return KIND_ORDER[a.kind] - KIND_ORDER[b.kind];
    return a.reference.localeCompare(b.reference);
  });
};

/** Somme simple des colonnes affichées (arrondie au centime). */
export const sumColumn = (lines: StatementLine[], column: 'debit' | 'credit'): number =>
  Math.round(lines.reduce((acc, l) => acc + l[column], 0) * 100) / 100;
