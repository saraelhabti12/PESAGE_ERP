# PERMISSIONS_VALIDATION_REPORT — PESAGE ERP

## 1. Existing authorization architecture (unchanged)

- Users → roles → permissions (`module.action` codes). The administrator assigns permissions to roles (Rôles & Accès) and
  roles to users (Utilisateurs). **No new role system, no schema change.**
- Backend guards: `require_permission` / `require_any_permission`; role `ADMIN` bypasses checks.
- `GET /auth/me` already returns roles with their permission codes → the frontend derives everything from it.

Interpretation used for the brief's example:
- **"Produits"** = `products.view`.
- **"Gestion Commerciale"** is not a permission or module in this ERP; it is mapped to the commercial-cycle read
  permissions: `customers.view, quotes.view, sales.view, delivery_notes.view, invoices.view, payments.view`.

## 2. Problems found in the existing backend (before)

| Endpoint | Problem | Action |
|---|---|---|
| `GET /api/v1/dashboard/stats` and `/statistics` | Guard `get_current_user` only → **every account, even without permissions, received global company statistics** (sales, invoices, payments, purchases, stock value, expenses, fleet, maintenance) and the recent-activity log with employees' names. | **Fixed** (minimal): the router removes sections and activity items the account is not allowed to see. ADMIN response unchanged. Calculations untouched. |
| `GET /api/v1/planning/events`, `/events/{id}`, `/stats` | Anyone with `planning.view` received **all** events, including the administrator's own planning and every department's events. | **Fixed** (minimal): accounts without `planning.manage` only see events assigned to or created by them, limited to the categories of modules they may access. ADMIN / `planning.manage` unchanged. |
| Other `get_current_user`-only reads (maintenance lists/statistics, employees list, catalogue references, warehouses, partners/customers, permission catalogue) | Readable by any authenticated account. | **Reported, not changed.** Several are reference data used by forms of other modules; tightening them changes business authorization and needs your approval. |
| Broadcast notifications (`user_id NULL`: vehicle document expiry, unassigned planning reminders) | Delivered to every account; one shared `is_read` flag. | **Reported, not changed** (per-user read state needs a new table → schema change requires approval). |
| `stock.manage` used by vehicle routes | Permission not seeded → only ADMIN passes. | Reported. |

## 3. Rules applied

### Dashboard sections (backend `dashboard_router.py` ⇄ frontend `lib/permissions.ts`, kept identical)
| Section | Required (any of) |
|---|---|
| catalog | `products.view` |
| partners | `partners.view`, `customers.view`, `suppliers.view` (UI shows customer cards with customers/partners, supplier cards with suppliers/partners) |
| purchases | `purchases.view` |
| sales | `sales.view` |
| quotes | `quotes.view` |
| invoices | `invoices.view` |
| payments | `payments.view` |
| stock | `stock.view` |
| expenses | `invoices.view` (the expense endpoints themselves are guarded by `invoices.view`) |
| vehicles | `vehicles.view`, `stock.view` (same as the vehicle statistics endpoint) |
| maintenance | `interventions.view` |
| recent activity | per item: payment→`payments.view`, invoice/credit note→`invoices.view`, delivery note→`delivery_notes.view`, sale→`sales.view`, purchase order→`purchases.view` |

### Planning visibility (accounts without `planning.manage`)
`(assigned_to = me OR created_by = me)` AND category allowed:
COMMERCIAL ← quotes/sales/invoices/customers · ACHAT ← purchases/purchase_receipts/invoices · MAINTENANCE ← interventions ·
FLOTTE ← vehicles · STOCK ← stock · ADMINISTRATIF/AUTRE ← always (personal tasks).
An event outside this scope answers `404` on `GET /events/{id}`, the same as a missing event.

### Routes / navigation (frontend, mirrors the guard of each page's main endpoint)
Examples: `/users` `users.view`; `/roles` and `/permissions` `roles.view`; `/parametres` `settings.manage`;
`/stock` `stock.view`; `/planning` `planning.view|planning.manage`; `/products` `products.view`; `/devis` `quotes.view`;
`/ventes` `sales.view`; `/factures-*` `invoices.view`; `/depenses` `invoices.view`; `/maintenance` `interventions.view`;
`/personnel` `users.view`; `/rapports` `dashboard.view`. Full list in `apps/frontend/src/lib/permissions.ts`.
Always available: `/dashboard`, `/profil`.

## 4. Security properties

| Requirement | How it is met | Evidence |
|---|---|---|
| Frontend must not request global data and hide it | Backend omits unauthorized sections; accounts with no dashboard permission do not call the endpoint at all | API tests + E2E network log |
| No unauthorized info in browser state | Response only contains authorized sections; planning events scoped server-side | E2E inspects API responses per account |
| No data of other employees/departments | Recent activity filtered by type; planning scoped to own events + allowed categories | `test_planning_view_user_only_sees_own_authorized_events` |
| Manually typed URLs | `PermissionRoute` renders "Accès non autorisé" before the page mounts → **zero** page API calls (E2E records network) | E2E `url_checks` |
| Account without permissions gets no unrestricted access | Empty dashboard + "Aucun module attribué"; every module URL denied; all backend sections `null` | E2E + `test_user_without_permissions_gets_no_company_data` |
| Hiding a menu is not authorization | All of the above is enforced by the backend; the UI only reflects it | Backend tests fail on the original code, pass after |

## 5. Validation results (executed)

### Backend API tests — `tests/test_ui_permissions_dashboard_planning.py` (10 tests)
| Test | Original code | After |
|---|---|---|
| admin dashboard keeps every section | PASS | PASS |
| comptable (Produits + Gestion Commerciale) only receives authorized sections | **FAIL** (received stock, purchases, fleet, maintenance) | PASS |
| limited user (products only) | **FAIL** | PASS |
| user without permissions gets no company data | **FAIL** | PASS |
| recent activity filtered by document type | **FAIL** | PASS |
| planning requires planning permission (403) | PASS | PASS |
| `planning.view` user only sees own authorized events; admin event → 404; stats scoped; admin keeps global planning | **FAIL** | PASS |
| `planning.view` user without events → empty planning | **FAIL** | PASS |
| `planning.manage` keeps global planning | PASS | PASS |
| notification read state persistent, history kept, other users cannot mark | PASS | PASS |

### Browser E2E (Chromium, real backend, accounts created through the admin API)
| Account | Sidebar entries | Dashboard sections received from API | Allowed URLs among `/users /parametres /stock /planning /products /ventes` |
|---|---|---|---|
| Admin | 35 → 35 | 11 → 11 | all 6 → all 6 |
| Comptable "Karim Benali" (Produits + Gestion Commerciale) | 35 → **16** | 11 → **7** (catalog, partners, sales, quotes, invoices, payments, expenses) | all 6 → **`/products`, `/ventes`** |
| Limited "Sara Magasin" (stock, warehouses, planning.view) | 35 → **10** | 11 → **2** (stock, vehicles) | all 6 → **`/stock`, `/planning`** |
| No permission "Nadia Idrissi" | 35 → **3** (Tableau de bord, Mon compte, Déconnexion) | 11 → **0** | all 6 → **none** |
(before → after)

- Comptable welcome: "Bienvenue, Karim Benali" (not "Admin"); no stock, purchases, fleet, maintenance, users or settings anywhere.
- Limited user planning: before, the API returned all 5 seeded events (including "Réunion de direction (admin)" and
  "Révision budget annuel (admin)"); after: only "Contrôle inventaire dépôt central" (assigned to her, STOCK category).
  "Vidange camion (flotte)" is excluded because she lacks `vehicles.view`. Page title "Mon Planning", no create/edit buttons.
- Denied URLs triggered **no** page API request (network log).
- No browser console errors for any account after the change (before: 5–8 × "403 Forbidden" per restricted account).

## 6. Points to decide (not changed without approval)
1. A comptable holding `invoices.view` also sees **Factures Achat, Avoirs Fournisseurs and Dépenses**, because the existing
   backend guards those endpoints with `invoices.view`. To separate them, the backend guards would need `expenses.view` /
   `purchases.view` (business authorization change).
2. `stock.view` also opens **Véhicules & Flotte** (existing `require_any_permission("vehicles.view", "stock.view")`).
3. The `get_current_user`-only read endpoints listed in section 2.
4. Per-user read state for broadcast notifications (requires a `notification_reads` table).
