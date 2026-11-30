# REGRESSION_TEST_REPORT — PESAGE ERP UI/UX improvements

Every result below was **actually executed**. Anything not executed is listed under "Skipped".

## 0. Test environment (important)

The archive's `node_modules` and `apps/backend/.venv` were installed on **Windows** (win32 esbuild/rollup binaries, `.pyd`
modules) and this sandbox has no network access to reinstall them. Therefore, a harness **outside the project** (not shipped)
was used:

| Normally | Used here |
|---|---|
| `tsc --noEmit` | Same: project TypeScript 5.7.3 with the project's `tsconfig.json` and installed type packages |
| `vite build` | esbuild bundle + Tailwind CLI (project versions/config) — validates compilation and CSS generation, **not** Vite itself |
| PostgreSQL | SQLite with PostgreSQL emulation for `GREATEST/LEAST` and timezone-aware timestamps |
| bcrypt (native) | test-only shim (password hashing itself is not under test; no auth code changed) |
| Browsers | Chromium (Playwright), real backend (uvicorn) + built frontend |

The **same harness** was used for the original and the modified code, so before/after comparisons are like-for-like.
Please re-run the checks in section 4 on your normal environment (PostgreSQL + `pnpm build`).

## 1. Automated test results

### 1.1 Frontend
| Check | Before | After |
|---|---|---|
| `tsc --noEmit` (strict) | 0 errors | **0 errors** |
| Production bundle (esbuild + Tailwind) | builds | **builds** |

### 1.2 Backend — existing suite (`apps/backend/tests/test_*.py`, 205 tests)
| | Before (original code) | After |
|---|---|---|
| Passed | 201 | **201** |
| Failed | 4 | **4 (the same 4)** |
| Pass/fail set | — | **identical** (diffed test by test) |

Pre-existing failures (fail on the **original** code too, unrelated to this work):
`test_comprehensive_10_records_crud.py::test_crud_10_units`, `::test_crud_10_vehicles`,
`test_purchases.py::test_partial_and_full_receipt_workflow`, `test_sales.py::test_sales_rbac_comptable_and_unauthorized`.
They may be SQLite-harness related or real; they should be checked on PostgreSQL.

### 1.3 Backend — new regression tests (`tests/test_ui_permissions_dashboard_planning.py`)
**10/10 passed** after the change. On the original code, 6 of them fail (they detect the data exposure) and 4 pass (they
protect behaviour that had to be preserved). Details in `PERMISSIONS_VALIDATION_REPORT.md` §5.

Full suite after the change: **211 passed, 4 failed (the 4 pre-existing above)**.

### 1.4 Browser E2E (Chromium) — `scripts/qa/ui_permissions/e2e_ui_permissions.py`
Run on both the original and the modified build with identical seeded data.

## 2. Requested test checklist

| # | Test | Result | Evidence |
|---|---|---|---|
| 1 | Administrator login and dashboard | ✅ PASS | 11/11 sections, all modules, planning summary, 35 sidebar entries (unchanged), no console errors |
| 2 | Comptable with only Produits + Gestion Commerciale | ✅ PASS | "Bienvenue, Karim Benali"; 16 sidebar entries; 7 authorized sections; no stock/purchases/fleet/maintenance/users/settings; `/users`, `/parametres`, `/stock`, `/planning` denied |
| 3 | User with limited permissions | ✅ PASS | stock + planning account: 10 sidebar entries, 2 sections, own planning only ("Mon Planning", read-only) |
| 4 | User with no permissions | ✅ PASS | 3 sidebar entries, empty state "Aucun module attribué", statistics endpoint not called, every module URL denied, API returns no section |
| 5 | Sidebar expanded / collapsed | ✅ PASS | Expanded: transparent full logo; collapsed: symbol only, icons + tooltips, section shortcuts work, toggle unchanged |
| 6 | Logo in light and dark mode | ✅ PASS | light → `pesage-2000-logo-light.png`, dark → `pesage-2000-logo-dark.png`, collapsed → symbol (screenshots) |
| 7 | Favicon in the production build | ✅ PASS (harness build) | `favicon.ico`, 16/32 PNG, apple-touch, manifest all `200` with correct MIME types; `<link>` tags present. Before: `/favicon.svg` missing. Vite build not executed (see §3) |
| 8 | Notification unread/read and persistence | ✅ PASS | Badge "12", animation `none`, stable over time (12,12,12,12), opening panel → still 12, clicking one → 11, reload → 11, logout/login → 11, read item shown as "Lue". Before: "9+", `pulse` animation |
| 9 | Dashboard after refresh | ✅ PASS | Reload keeps the same authorized content and count (E2E reload step) |
| 10 | Direct URL access to unauthorized pages | ✅ PASS | "Accès non autorisé" rendered, **0** page API calls; backend still returns 403/scoped data when called directly |
| 11 | Existing modules and routes | ✅ PASS | Admin crawl of **39 routes** (incl. aliases `/quotes`, `/sales`, `/invoices`, `/expenses`, `/settings`, `/agenda`): same final URL, same API statuses, 0 console errors — **0 differences** before/after |
| 12 | Existing API integrations | ✅ PASS | 201 existing backend tests unchanged; crawl shows no new non-2xx API response |
| 13 | Authentication and logout | ✅ PASS | Login for 4 accounts, logout from sidebar, re-login (E2E); auth code untouched |
| — | Light/dark visual review | ✅ PASS after fix | brand-blue text contrast 1.28:1 → 6.1:1 in dark mode |
| — | Responsive (laptop 1280, tablet 1024 and 768) | ✅ PASS | no horizontal overflow; screenshots |

Screenshots (before/after): `docs/qa/ui-improvements-screenshots/`.

## 3. Skipped / not executed
- `vite build` / `pnpm build` and `pnpm dev` (Windows-only native binaries in `node_modules`, no network).
- Backend on **PostgreSQL** and Alembic (SQLite harness used instead). No migration was added or needed.
- Docker / docker-compose stack.
- Browsers other than Chromium (Firefox, Safari, Edge) and real mobile devices.
- `tests/verify_*.py` scripts (legacy phase-verification scripts collected by `pytest.ini`; not part of the regular suite run).
- Google Search favicon display (depends on deployment and Google indexing; cannot be tested or forced).

## 4. To run on your environment
```bash
# frontend
cd apps/frontend && pnpm install && pnpm typecheck && pnpm build
# backend (test database only)
cd apps/backend && TEST_DATABASE_URL=postgresql://erp_user:erp_password@localhost:5432/erp_test_db pytest tests -q
pytest tests/test_ui_permissions_dashboard_planning.py -q
# optional browser E2E: see scripts/qa/ui_permissions/README.md
```

## 5. Known limitations
1. Broadcast notifications (`user_id NULL`) still go to every account and share one read flag; per-user read state requires
   a new table (schema change → needs approval).
2. Some read endpoints remain protected only by authentication (see `PERMISSIONS_VALIDATION_REPORT.md` §2); the UI does not
   link to them for unauthorized accounts, but a crafted API call would still answer.
3. Expenses, supplier invoices and supplier credit notes follow the existing backend rule `invoices.view`; vehicles accept
   `stock.view`. The UI mirrors the backend rather than inventing stricter rules.
4. The frontend route rules (`lib/permissions.ts`) mirror backend guards by hand; if a backend guard changes, update this file
   (and `DASHBOARD_SECTION_PERMISSIONS` in both places).
5. `apps/frontend/dist/` in the archive is the previous build output and was not regenerated here.
6. Small favicons (16/32 px) use reinforced opacity for legibility; the shape is the original symbol.
