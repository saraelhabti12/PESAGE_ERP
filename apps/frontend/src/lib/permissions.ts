import { User } from '@/types/auth';

/**
 * Frontend permission helpers.
 *
 * Source of truth: `GET /api/v1/auth/me` (user → roles → permissions[].code).
 * The rules below MIRROR the guards already enforced by the backend routers
 * (`require_permission` / `require_any_permission`). They only decide what the
 * interface shows; the backend remains responsible for authorization.
 *
 * Role `ADMIN` bypasses permission checks, exactly like `app/security/deps.py`.
 */

export const ADMIN_ROLE = 'ADMIN';

export interface PermissionSnapshot {
  isAdmin: boolean;
  codes: Set<string>;
}

export const getPermissionSnapshot = (user: User | null | undefined): PermissionSnapshot => {
  const codes = new Set<string>();
  let isAdmin = false;
  for (const role of user?.roles ?? []) {
    if (role.name === ADMIN_ROLE) isAdmin = true;
    for (const perm of role.permissions ?? []) {
      if (perm?.code) codes.add(perm.code);
    }
  }
  return { isAdmin, codes };
};

/** True when the user holds at least one of the codes (ADMIN always true, empty list always true). */
export const hasAnyPermission = (snapshot: PermissionSnapshot, required: readonly string[]): boolean => {
  if (snapshot.isAdmin) return true;
  if (required.length === 0) return true;
  return required.some((code) => snapshot.codes.has(code));
};

/**
 * Route → required permission (any-of). Mirrors the backend guard of the
 * endpoint each page loads. More specific prefixes are listed first.
 * Paths not listed here (dashboard, profile) are available to every
 * authenticated account.
 */
export const ROUTE_PERMISSION_RULES: ReadonlyArray<{ prefixes: string[]; anyOf: string[] }> = [
  // Commercial cycle
  { prefixes: ['/clients'], anyOf: ['customers.view', 'partners.view'] },
  { prefixes: ['/partners'], anyOf: ['partners.view', 'customers.view', 'suppliers.view'] },
  { prefixes: ['/fournisseurs', '/suppliers'], anyOf: ['suppliers.view', 'partners.view'] },
  { prefixes: ['/devis', '/quotes'], anyOf: ['quotes.view'] },
  { prefixes: ['/ventes', '/sales'], anyOf: ['sales.view'] },
  { prefixes: ['/livraisons', '/delivery-notes'], anyOf: ['delivery_notes.view'] },
  {
    prefixes: ['/factures-vente', '/factures-achat', '/factures-fournisseurs', '/factures', '/invoices'],
    anyOf: ['invoices.view'],
  },
  {
    prefixes: ['/avoirs-fournisseurs', '/supplier-credit-notes', '/avoirs-clients', '/avoirs', '/credit-notes'],
    anyOf: ['invoices.view', 'customers.view', 'partners.view', 'purchases.view'],
  },
  { prefixes: ['/achats', '/purchases'], anyOf: ['purchases.view'] },
  { prefixes: ['/receptions-fournisseurs', '/receptions', '/supplier-receipts'], anyOf: ['purchase_receipts.view'] },

  // Management & operations
  { prefixes: ['/planning', '/agenda', '/calendrier'], anyOf: ['planning.view', 'planning.manage'] },
  { prefixes: ['/maintenance', '/interventions'], anyOf: ['interventions.view'] },
  { prefixes: ['/personnel', '/employees'], anyOf: ['users.view'] },
  { prefixes: ['/vehicules', '/vehicles', '/flotte'], anyOf: ['vehicles.view', 'stock.view'] },
  // Expenses endpoints are guarded by `invoices.view` in expense_router.py
  { prefixes: ['/depenses', '/expenses'], anyOf: ['invoices.view'] },
  { prefixes: ['/rapports', '/reports'], anyOf: ['dashboard.view'] },

  // Catalogue
  { prefixes: ['/products'], anyOf: ['products.view'] },
  { prefixes: ['/categories'], anyOf: ['categories.view'] },
  { prefixes: ['/product-types'], anyOf: ['product_types.view'] },
  { prefixes: ['/brands'], anyOf: ['brands.view'] },
  { prefixes: ['/units'], anyOf: ['units.view'] },

  // Stock (specific sub-routes before `/stock`)
  { prefixes: ['/stock/mouvements', '/stock-movements'], anyOf: ['stock_movements.view'] },
  { prefixes: ['/stock/transferts', '/stock-transfers'], anyOf: ['stock_transfers.view'] },
  { prefixes: ['/stock/inventaires', '/inventory'], anyOf: ['inventory.view'] },
  { prefixes: ['/stock'], anyOf: ['stock.view'] },
  { prefixes: ['/depots', '/warehouses'], anyOf: ['warehouses.view'] },

  // Administration
  { prefixes: ['/users'], anyOf: ['users.view'] },
  { prefixes: ['/roles'], anyOf: ['roles.view'] },
  { prefixes: ['/permissions'], anyOf: ['roles.view'] },
  { prefixes: ['/parametres', '/settings'], anyOf: ['settings.manage'] },
  { prefixes: ['/licence'], anyOf: ['settings.manage'] },
];

const matchesPrefix = (pathname: string, prefix: string) =>
  pathname === prefix || pathname.startsWith(`${prefix}/`);

/** Returns the permission codes (any-of) required to open `pathname`, or null when no permission is required. */
export const getRequiredPermissionsForPath = (pathname: string): string[] | null => {
  for (const rule of ROUTE_PERMISSION_RULES) {
    if (rule.prefixes.some((p) => matchesPrefix(pathname, p))) return rule.anyOf;
  }
  return null;
};

export const canAccessPath = (snapshot: PermissionSnapshot, pathname: string): boolean => {
  const required = getRequiredPermissionsForPath(pathname);
  return required === null ? true : hasAnyPermission(snapshot, required);
};

/** Display name for greetings: "Prénom Nom", else the e-mail username. Never a hard-coded role name. */
export const getUserDisplayName = (user: User | null | undefined): string => {
  if (!user) return '';
  const full = `${user.first_name ?? ''} ${user.last_name ?? ''}`.trim();
  if (full) return full;
  return user.email?.split('@')[0] ?? '';
};

/**
 * Dashboard sections → required permission (any-of).
 * MUST stay identical to `DASHBOARD_SECTION_PERMISSIONS` in
 * `apps/backend/app/api/v1/dashboard_router.py`, which removes unauthorized
 * sections from the API response itself.
 */
export const DASHBOARD_SECTION_PERMISSIONS = {
  catalog: ['products.view'],
  customers: ['customers.view', 'partners.view'],
  suppliers: ['suppliers.view', 'partners.view'],
  purchases: ['purchases.view'],
  sales: ['sales.view'],
  quotes: ['quotes.view'],
  invoices: ['invoices.view'],
  payments: ['payments.view'],
  stock: ['stock.view'],
  expenses: ['invoices.view'],
  vehicles: ['vehicles.view', 'stock.view'],
  maintenance: ['interventions.view'],
  recent_activity: ['payments.view', 'invoices.view', 'delivery_notes.view', 'sales.view', 'purchases.view'],
} as const;
