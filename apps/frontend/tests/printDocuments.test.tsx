/**
 * Tests des documents imprimables PESAGE 2000.
 *
 * Exécution : `pnpm run test:print` (ou `npm run test:print`) depuis apps/frontend.
 * Le script scripts/run-print-tests.mjs compile ce fichier avec l'esbuild déjà
 * installé par Vite, rend chaque document en HTML statique (react-dom/server)
 * et vérifie l'identité société, les données partenaires et les montants.
 * Aucune API ni base de données n'est utilisée : données de test en mémoire.
 */
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { formatCurrency, formatDateShort } from '@/lib/formatters';
import { COMPANY_PROFILE } from '@/config/companyProfile';
import {
  QuoteDocument,
  CustomerInvoiceDocument,
  SupplierInvoiceDocument,
  DeliveryNoteDocument,
  CreditNoteDocument,
  InterventionReportDocument,
  SaleOrderDocument,
  SupplierCreditNoteDocument,
  PurchaseReceiptDocument,
} from '@/components/common/DocumentPrintTemplate';
import {
  PurchaseOrderDocument,
  PaymentReceiptDocument,
  StockMovementDocument,
  StockTransferDocument,
  InventorySheetDocument,
  AccountStatementDocument,
} from '@/components/print/AdditionalPrintDocuments';
import { buildStatementLines, sumColumn } from '@/components/print/accountStatement';

// -------------------------------------------------------------------------
// Mini-framework d'assertions
// -------------------------------------------------------------------------
export interface TestResult {
  name: string;
  ok: boolean;
  error?: string;
}

const results: TestResult[] = [];

const test = (name: string, fn: () => void) => {
  try {
    fn();
    results.push({ name, ok: true });
  } catch (e) {
    results.push({ name, ok: false, error: e instanceof Error ? e.message : String(e) });
  }
};

const assert = (cond: unknown, message: string) => {
  if (!cond) throw new Error(message);
};

const decode = (s: string) =>
  s
    .replace(/&amp;/g, '&')
    .replace(/&#x27;|&#39;/g, "'")
    .replace(/&quot;/g, '"')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&nbsp;/g, ' ');

const toText = (html: string) =>
  decode(html.replace(/<!-- -->/g, '').replace(/<[^>]+>/g, ' '))
    .replace(/[  ]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();

const norm = (s: string) => s.replace(/[  ]/g, ' ').replace(/\s+/g, ' ').trim();

const render = (el: React.ReactElement) => {
  const html = renderToStaticMarkup(el);
  return { html, text: toText(html) };
};

const segment = (html: string, testId: string): string[] => {
  const re = new RegExp(`data-testid="${testId}"[^>]*>([\\s\\S]*?)</(div|p|footer)>`, 'g');
  const out: string[] = [];
  let m: RegExpExecArray | null;
  while ((m = re.exec(html))) out.push(toText(m[1]));
  return out;
};

// -------------------------------------------------------------------------
// Identité attendue / interdite
// -------------------------------------------------------------------------
const P = COMPANY_PROFILE;
const REQUIRED_IDENTITY: string[] = [
  'PESAGE 2000',
  'Tanger',
  'SARL au Capital 1 000 000,00 MAD',
  'Ang Rue Abi Jarir Tabari & Avenue Driss 1er Résidence El Khair B - 90 000 Tanger',
  '05 39 342 542',
  '05 39 342 663',
  'info@pesage-2000.ma',
  'www.pesage-2000.ma',
  'ICE : 001535263000073',
  'IF : 045 204 95',
  'Patente : 50422063',
  'RC : Tanger 20857',
  'CNSS : 6987773',
  'BMCI Tanger',
  'RIB : 013 640 01063 001931 00151 92',
];

const FORBIDDEN: string[] = [
  'Casablanca',
  '001524389000084',
  '284910',
  '14456920',
  '37920140',
  '8472910',
  '22 00 00 00',
  'contact@pesage2000.ma',
  'pesage2000.ma',
  'Solutions de Pesage Industriel',
  'Matériel de Pesage Industriel',
  'PESAGE 2000 SARL',
  '1 000 000 DH',
];

const checkIdentity = (text: string, html: string) => {
  REQUIRED_IDENTITY.forEach((s) => assert(text.includes(s), `identité manquante : « ${s} »`));
  FORBIDDEN.forEach((s) => assert(!text.includes(s), `ancienne donnée présente : « ${s} »`));
  const bank = segment(html, 'company-bank');
  assert(bank.length === 1 && bank[0].includes(P.bank.rib), 'bloc banque/RIB absent du pied de page');
  const dates = segment(html, 'signature-date');
  dates.forEach((d) => assert(!/\d{4}/.test(d), `date de signature préremplie : « ${d} »`));
};

const checkPartner = (text: string, name: string, ice?: string) => {
  assert(text.includes(name), `nom du partenaire absent : ${name}`);
  if (ice) assert(text.includes(ice), `ICE du partenaire absent : ${ice}`);
};

const checkAmounts = (text: string, amounts: number[]) => {
  amounts.forEach((a) => assert(text.includes(norm(formatCurrency(a))), `montant absent : ${formatCurrency(a)}`));
};

const checkDate = (text: string, iso: string) =>
  assert(text.includes(formatDateShort(iso)), `date métier absente : ${formatDateShort(iso)}`);

// -------------------------------------------------------------------------
// Données de test représentatives (en mémoire)
// -------------------------------------------------------------------------
const customer = {
  id: 11,
  code: 'CLI-0042',
  legal_name: 'Cimenterie Atlas Test SA',
  ice: '002233445000066',
  address: '12 Zone Industrielle Gzenaya',
  phone: '05 39 00 11 22',
  email: 'achats@atlas-test.ma',
  city: 'Tanger',
  partner_type: 'CUSTOMER',
};
const supplier = {
  id: 21,
  code: 'FRS-0007',
  legal_name: 'Mettler Distribution Test SARL',
  ice: '009988776000055',
  address: '5 Rue des Industries',
  phone: '05 22 99 88 77',
  email: 'ventes@mettler-test.ma',
  partner_type: 'SUPPLIER',
};
const product = { id: 5, sku: 'PB-60T', designation: 'Pont-bascule 60 T', unit: { name: 'Unité', abbreviation: 'u' } };

const items = [
  {
    id: 1,
    product_id: 5,
    product,
    description: 'Pont-bascule 60 T',
    quantity: 2,
    ordered_quantity: 2,
    delivered_quantity: 2,
    quantity_received: 2,
    unit_price_ht: 1500,
    tax_rate: 20,
    discount_rate: 10,
    line_subtotal_ht: 2700,
    line_tax: 540,
    line_total_ttc: 3240,
  },
];

const amounts = { subtotal_ht: 2700, discount_amount: 300, tax_amount: 540, total_ttc: 3240 };

const any = (o: unknown) => o as any; // eslint-disable-line @typescript-eslint/no-explicit-any

const quote = any({
  id: 1, reference: 'DEV-2026-0101', quote_date: '2026-03-10T09:00:00Z', valid_until: '2026-04-10T00:00:00Z',
  customer_id: 11, customer, items, payment_terms: '30 jours', ...amounts,
});
const invoice = any({
  id: 2, reference: 'FAC-2026-0202', invoice_type: 'CUSTOMER', invoice_date: '2026-03-15T09:00:00Z',
  due_date: '2026-04-15T00:00:00Z', status: 'ISSUED', customer_id: 11, customer, items,
  amount_paid: 1000, amount_due: 2240, payments: [], ...amounts,
});
const supplierInvoice = any({
  ...invoice, id: 3, reference: 'FAF-2026-0303', invoice_type: 'SUPPLIER', customer: undefined,
  customer_id: null, supplier_id: 21, supplier,
});
const deliveryNote = any({
  id: 4, reference: 'BL-2026-0404', delivery_date: '2026-03-12T09:00:00Z', customer_id: 11, customer,
  items, shipping_address: 'Chantier Port Tanger Med', tracking_number: 'TRK-1',
});
const creditNote = any({
  id: 5, reference: 'AV-2026-0505', credit_note_date: '2026-03-20T09:00:00Z', customer_id: 11, customer,
  invoice_id: 2, invoice: { reference: 'FAC-2026-0202' }, reason: 'RETURN', items, ...amounts,
});
const supplierCreditNote = any({
  ...creditNote, id: 6, reference: 'AVF-2026-0606', customer: undefined, customer_id: null, supplier_id: 21, supplier,
});
const sale = any({
  id: 7, reference: 'BC-2026-0707', order_date: '2026-03-11T09:00:00Z', customer_id: 11, customer, items, ...amounts,
});
const receipt = any({
  id: 8, reference: 'BR-2026-0808', receipt_date: '2026-03-18T09:00:00Z', purchase_order_id: 9,
  purchase_order: { reference: 'BCF-2026-0909', supplier }, warehouse: { code: 'DEP1', name: 'Dépôt Central' },
  items: [{ ...items[0], warehouse: { name: 'Dépôt Central' } }],
});
const intervention = any({
  id: 10, intervention_code: 'INT-2026-1010', date_start: '2026-03-21T08:00:00Z', customer_id: 11, customer,
  equipment: { equipment_type: 'PONTS_BASCULES', brand: 'Mettler', model: 'PB60', serial_number: 'SN-1' },
  intervention_type: 'CALIBRATION', commissioning_decision: 'AUTHORIZED', report_status: 'VALIDATED',
  technician: { first_name: 'Karim', last_name: 'Technicien' }, tasks: [], parts: [],
  metrological_tests_data: [],
});
const purchaseOrder = any({
  id: 9, reference: 'BCF-2026-0909', supplier_id: 21, supplier, order_date: '2026-03-05T09:00:00Z',
  expected_date: '2026-03-25T00:00:00Z', status: 'APPROVED', payment_terms: '30 jours', payment_method: 'bank_transfer',
  subtotal_ht: 2700, tax_amount: 540, total_ttc: 3240,
  items: [{ ...items[0], quantity_ordered: 2 }],
});
const payment = {
  id: 12, reference: 'REG-2026-1212', payment_date: '2026-03-25T10:00:00Z', amount: 1000,
  payment_method: 'check', transaction_reference: 'CHQ-778899', invoice_id: 2, invoice: { reference: 'FAC-2026-0202' },
};
const movement = any({
  id: 345, product_id: 5, product, warehouse_id: 1, warehouse: { code: 'DEP1', name: 'Dépôt Central' },
  movement_type: 'ADJUSTMENT_OUT', quantity: 3, quantity_before: 10, quantity_after: 7,
  reason: 'Casse constatée', created_at: '2026-03-26T10:00:00Z',
  creator: { first_name: 'Sara', last_name: 'Magasin', email: 's@x.ma' },
});
const transfer = {
  date: '2026-03-27T10:00:00Z', product: any(product), productId: 5,
  sourceWarehouse: any({ id: 1, code: 'DEP1', name: 'Dépôt Central' }), sourceWarehouseId: 1,
  destWarehouse: any({ id: 2, code: 'DEP2', name: 'Atelier SAV' }), destWarehouseId: 2,
  quantity: 4, reason: 'Réapprovisionnement atelier', transferOutMovementId: 501, transferInMovementId: 502,
  sourceQuantityAfter: 6, destQuantityAfter: 9,
};
const inventory = any({
  id: 13, reference: 'INV-2026-1313', warehouse_id: 1, warehouse: { code: 'DEP1', name: 'Dépôt Central' },
  status: 'COMPLETED', created_at: '2026-03-28T08:00:00Z', validated_at: '2026-03-28T17:00:00Z',
  creator: { first_name: 'Sara', last_name: 'Magasin' },
  items: [{ id: 1, inventory_session_id: 13, product_id: 5, product, system_quantity: 10, counted_quantity: 9, difference: -1, reason: 'Écart comptage' }],
});

// -------------------------------------------------------------------------
// 1. Les neuf documents existants
// -------------------------------------------------------------------------
const existing: { name: string; el: React.ReactElement; partner: typeof customer | typeof supplier; ref: string; date: string; money: number[] }[] = [
  { name: 'Devis commercial', el: <QuoteDocument quote={quote} />, partner: customer, ref: quote.reference, date: quote.quote_date, money: [2700, 300, 540, 3240] },
  { name: 'Bon de commande vente', el: <SaleOrderDocument sale={sale} />, partner: customer, ref: sale.reference, date: sale.order_date, money: [2700, 540, 3240] },
  { name: 'Bon de livraison', el: <DeliveryNoteDocument deliveryNote={deliveryNote} />, partner: customer, ref: deliveryNote.reference, date: deliveryNote.delivery_date, money: [] },
  { name: 'Facture de vente', el: <CustomerInvoiceDocument invoice={invoice} />, partner: customer, ref: invoice.reference, date: invoice.invoice_date, money: [2700, 540, 3240, 1000, 2240] },
  { name: 'Avoir client', el: <CreditNoteDocument creditNote={creditNote} />, partner: customer, ref: creditNote.reference, date: creditNote.credit_note_date, money: [3240] },
  { name: "Facture d'achat", el: <SupplierInvoiceDocument invoice={supplierInvoice} />, partner: supplier, ref: supplierInvoice.reference, date: supplierInvoice.invoice_date, money: [2700, 540, 3240] },
  { name: 'Avoir fournisseur', el: <SupplierCreditNoteDocument creditNote={supplierCreditNote} />, partner: supplier, ref: supplierCreditNote.reference, date: supplierCreditNote.credit_note_date, money: [3240] },
  { name: 'Bon de réception fournisseur', el: <PurchaseReceiptDocument receipt={receipt} />, partner: supplier, ref: receipt.reference, date: receipt.receipt_date, money: [] },
  { name: "Rapport d'intervention", el: <InterventionReportDocument intervention={intervention} />, partner: customer, ref: intervention.intervention_code, date: intervention.date_start, money: [] },
];

existing.forEach((d) => {
  test(`[existant] ${d.name} — identité officielle, banque, aucune ancienne donnée`, () => {
    const { text, html } = render(d.el);
    checkIdentity(text, html);
  });
  test(`[existant] ${d.name} — partenaire, référence, date et montants inchangés`, () => {
    const { text } = render(d.el);
    checkPartner(text, d.partner.legal_name, d.name === 'Bon de réception fournisseur' ? undefined : d.partner.ice);
    assert(text.includes(d.ref), `référence absente : ${d.ref}`);
    checkDate(text, d.date);
    checkAmounts(text, d.money);
  });
});

test('[existant] Signatures « Pour PESAGE 2000, SARL » via le helper', () => {
  const { text } = render(<CustomerInvoiceDocument invoice={invoice} />);
  assert(text.includes('Pour PESAGE 2000, SARL'), 'libellé de signature absent');
  const bl = render(<DeliveryNoteDocument deliveryNote={deliveryNote} />).text;
  assert(bl.includes('Expédié par PESAGE 2000, SARL'), 'libellé « Expédié par » absent');
});

test("[existant] Rapport d'intervention — signatures technicien / SAV / client conservées", () => {
  const { text } = render(<InterventionReportDocument intervention={intervention} />);
  ['Le Technicien Métrologue', 'Responsable Technique SAV', 'Le Responsable Client', 'Karim Technicien'].forEach((s) =>
    assert(text.includes(s), `élément absent : ${s}`),
  );
  assert(text.includes('personnel qualifié de PESAGE 2000, SARL'), 'avis réglementaire non centralisé');
});

test('[existant] Les données du client ne sont jamais remplacées par celles de PESAGE 2000', () => {
  const { html } = render(<CustomerInvoiceDocument invoice={invoice} />);
  const partnerBlock = toText(html.split('data-testid="company-identity"')[1].split('Total HT')[0]);
  assert(partnerBlock.includes(customer.address), 'adresse client absente');
  assert(partnerBlock.includes(customer.phone), 'téléphone client absent');
  assert(partnerBlock.includes(customer.email), 'email client absent');
});

// -------------------------------------------------------------------------
// 2. Nouveaux modèles
// -------------------------------------------------------------------------
const created: { name: string; el: React.ReactElement; must: string[] }[] = [
  {
    name: 'Bon de commande fournisseur',
    el: <PurchaseOrderDocument order={purchaseOrder} />,
    must: ['BON DE COMMANDE FOURNISSEUR', 'BCF-2026-0909', supplier.legal_name, supplier.ice, 'Pont-bascule 60 T', 'Virement bancaire', formatDateShort(purchaseOrder.order_date), norm(formatCurrency(3240))],
  },
  {
    name: 'Reçu de paiement client',
    el: <PaymentReceiptDocument payment={payment} variant="customer" partner={customer} />,
    must: ["REÇU D'ENCAISSEMENT CLIENT", 'REG-2026-1212', customer.legal_name, 'Chèque', 'CHQ-778899', 'FAC-2026-0202', formatDateShort(payment.payment_date), norm(formatCurrency(1000))],
  },
  {
    name: 'Reçu de paiement fournisseur',
    el: <PaymentReceiptDocument payment={payment} variant="supplier" partner={supplier} />,
    must: ['REÇU DE PAIEMENT FOURNISSEUR', 'REG-2026-1212', supplier.legal_name, norm(formatCurrency(1000))],
  },
  {
    name: 'Bon de mouvement de stock',
    el: <StockMovementDocument movement={movement} />,
    must: ['BON DE MOUVEMENT DE STOCK', 'N° 345', 'DEP1 — Dépôt Central', 'Pont-bascule 60 T', '-3', 'Casse constatée', 'Sara Magasin', formatDateShort(movement.created_at)],
  },
  {
    name: 'Bon de transfert inter-dépôts',
    el: <StockTransferDocument transfer={transfer} />,
    must: ['BON DE TRANSFERT INTER-DÉPÔTS', 'DEP1 — Dépôt Central', 'DEP2 — Atelier SAV', 'Réapprovisionnement atelier', '#501', '#502'],
  },
  {
    name: "Fiche d'inventaire",
    el: <InventorySheetDocument session={inventory} />,
    must: ["FICHE D'INVENTAIRE", 'INV-2026-1313', 'DEP1 — Dépôt Central', 'Pont-bascule 60 T', 'Écart comptage', 'Sara Magasin'],
  },
];

created.forEach((d) => {
  test(`[nouveau] ${d.name} — identité officielle, capital, banque et RIB`, () => {
    const { text, html } = render(d.el);
    checkIdentity(text, html);
  });
  test(`[nouveau] ${d.name} — données métier affichées`, () => {
    const { text } = render(d.el);
    d.must.forEach((s) => assert(text.includes(s), `absent : ${s}`));
  });
});

test('[nouveau] Bon de transfert sans numéros de mouvement — aucune valeur « undefined »', () => {
  const { text, html } = render(
    <StockTransferDocument transfer={{ ...transfer, transferOutMovementId: null, transferInMovementId: null }} />,
  );
  checkIdentity(text, html);
  assert(!/undefined|NaN/.test(text), 'valeur indéfinie affichée');
  ['Pont-bascule 60 T', 'DEP1 — Dépôt Central', 'DEP2 — Atelier SAV'].forEach((s) => assert(text.includes(s), `absent : ${s}`));
});

test('[nouveau] Bon de mouvement tel que renvoyé par l\'API (sans stock avant/après)', () => {
  const { quantity_before, quantity_after, ...apiMovement } = movement;
  const { text, html } = render(<StockMovementDocument movement={any(apiMovement)} />);
  checkIdentity(text, html);
  assert(!/undefined|NaN/.test(text), 'valeur indéfinie affichée');
  assert(!text.includes('Stock avant'), 'colonne vide affichée');
  assert(text.includes('-3') && text.includes('Pont-bascule 60 T'), 'données du mouvement absentes');
});

// -------------------------------------------------------------------------
// 3. Relevé de compte client
// -------------------------------------------------------------------------
const stInvoices = [
  { id: 2, reference: 'FAC-A', invoice_date: '2026-02-01T10:00:00Z', status: 'PAID', total_ttc: 1200, invoice_type: 'CUSTOMER' },
  { id: 3, reference: 'FAC-B', invoice_date: '2026-03-01T10:00:00Z', status: 'ISSUED', total_ttc: 600, invoice_type: 'CUSTOMER' },
  { id: 4, reference: 'FAC-DRAFT', invoice_date: '2026-03-02T10:00:00Z', status: 'DRAFT', total_ttc: 999, invoice_type: 'CUSTOMER' },
  { id: 5, reference: 'FAC-CANCEL', invoice_date: '2026-03-03T10:00:00Z', status: 'CANCELLED', total_ttc: 888, invoice_type: 'CUSTOMER' },
  { id: 6, reference: 'FAC-OLD', invoice_date: '2025-12-01T10:00:00Z', status: 'PAID', total_ttc: 777, invoice_type: 'CUSTOMER' },
];
const stCreditNotes = [
  { id: 1, reference: 'AV-A', credit_note_date: '2026-02-10T10:00:00Z', status: 'VALIDATED', total_ttc: 200, credit_note_type: 'CUSTOMER', invoice: { reference: 'FAC-A' } },
  { id: 2, reference: 'AV-DRAFT', credit_note_date: '2026-02-11T10:00:00Z', status: 'DRAFT', total_ttc: 50, credit_note_type: 'CUSTOMER' },
];
const stPayments = [
  { id: 1, reference: 'REG-A', payment_date: '2026-02-15T10:00:00Z', amount: 1000, invoice_id: 2, payment_method: 'cash', invoice: { reference: 'FAC-A' } },
  { id: 2, reference: 'REG-SUPPLIER', payment_date: '2026-02-16T10:00:00Z', amount: 444, invoice_id: 99 },
];

test('[relevé] lignes chronologiques, exclusion brouillons/annulés/hors période/paiements fournisseur', () => {
  const lines = buildStatementLines(stInvoices, stCreditNotes, stPayments, '2026-01-01', '2026-03-31');
  const refs = lines.map((l) => l.reference);
  assert(JSON.stringify(refs) === JSON.stringify(['FAC-A', 'AV-A', 'REG-A', 'FAC-B']), `ordre inattendu : ${refs.join(', ')}`);
  assert(sumColumn(lines, 'debit') === 1800, 'total débit incorrect');
  assert(sumColumn(lines, 'credit') === 1200, 'total crédit incorrect');
});

test('[relevé] document — identité, client, période, totaux et solde ERP', () => {
  const lines = buildStatementLines(stInvoices, stCreditNotes, stPayments, '2026-01-01', '2026-03-31');
  const { text, html } = render(
    <AccountStatementDocument
      customer={any(customer)}
      periodStart="2026-01-01"
      periodEnd="2026-03-31"
      generatedAt="2026-04-01T10:00:00Z"
      lines={lines}
      balanceDueToDate={600}
    />,
  );
  checkIdentity(text, html);
  checkPartner(text, customer.legal_name, customer.ice);
  ['RELEVÉ DE COMPTE CLIENT', 'Du 01/01/2026 au 31/03/2026', 'FAC-A', 'AV-A', 'REG-A', 'FAC-B', 'Non disponible'].forEach((s) =>
    assert(text.includes(s), `absent : ${s}`),
  );
  checkAmounts(text, [1800, 1200, 600]);
  assert(!text.includes('FAC-DRAFT') && !text.includes('FAC-CANCEL') && !text.includes('REG-SUPPLIER'), 'ligne exclue présente');
});

test('[relevé] avertissement si les données peuvent être incomplètes', () => {
  const { text } = render(
    <AccountStatementDocument customer={any(customer)} periodStart="" periodEnd="" generatedAt="2026-04-01T10:00:00Z" lines={[]} incomplete />,
  );
  assert(text.includes('peut être incomplet'), 'avertissement absent');
});

export const runTests = (): TestResult[] => results;
