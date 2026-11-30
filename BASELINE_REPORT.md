# BASELINE REPORT — PESAGE ERP (before UI/UX modifications)

Date: 2026-11-26
Source: `ERP-Platform.zip` (extracted to a separate working copy; the original archive was not modified).

> The archive's embedded git repository has ~16,000 uncommitted changes (mostly line endings and `node_modules`).
> The extracted files are treated as the baseline; all before/after comparisons in the other reports are
> file-level diffs against this extracted copy, not git diffs.

## 1. Architecture

| Layer | Technology | Location |
|---|---|---|
| Frontend | React 18 + TypeScript + Vite 6 + Tailwind 3 (class-based dark mode), React Router 6, axios, lucide-react | `apps/frontend` |
| Backend | FastAPI + SQLAlchemy 2 + Pydantic 2, JWT (python-jose), bcrypt | `apps/backend` |
| Database | PostgreSQL (Alembic migrations) | `docker/postgres`, `apps/backend/alembic` |
| Deployment | Docker Compose + Nginx | `docker-compose.yml`, `docker/*` |

## 2. Authentication & authorization

- Login `POST /api/v1/auth/login` → access + refresh tokens stored in `localStorage`.
- `GET /api/v1/auth/me` returns the user **with roles and each role's permissions** (`roles[].permissions[].code`).
- Permission model: `permissions(module, action, code)` → `role_permissions` → `roles` → `user_roles` → `users`.
  The administrator assigns permissions to roles and roles to users (Users / Rôles & Accès pages).
- Backend guards: `require_permission(code)` / `require_any_permission(...)` in `app/security/deps.py`.
  Role name `ADMIN` bypasses all permission checks.
- **Frontend: no permission awareness at all.** `ProtectedRoute` only checks "is authenticated".
  Every sidebar entry, dashboard section, route and the "Paramètres" menu item are shown to every account.

## 3. Dashboard (`DashboardPage.tsx`, `GET /api/v1/dashboard/stats`)

- The endpoint is protected only by `get_current_user`: **every authenticated account (including accounts with no permission)
  receives global company statistics**: invoicing, payments, purchases, sales, stock value, expenses, fleet, maintenance and the
  recent activity log (with names of the employees who created documents).
- The page renders every section unconditionally (shows `0` when a section is missing).
- Welcome text: "Données opérationnelles en temps réel connectées à la base PostgreSQL de l'ERP Pesage 2000." (technical, claims real time).
- Activity log header says "En direct" although data is loaded once (plus manual refresh).

## 4. Planning (`PlanningPage.tsx`, `/api/v1/planning/*`)

- Endpoints require `planning.view` / `planning.manage`, but `GET /events`, `GET /events/{id}` and `GET /stats`
  return **all planning events of the company** (including the administrator's) to anyone holding `planning.view`.
- Sidebar always shows "PLANNING & ÉCHÉANCES" and the item "Planning Administrateur"; a user without `planning.view`
  who opens it receives 403 errors.

## 5. Notifications (TopBar)

- Persistent API already exists: `GET /notifications`, `GET /notifications/unread-count`,
  `POST /notifications/{id}/read`, `POST /notifications/read-all`; `is_read` is stored in the `notifications` table.
- Badge problems:
  - `animate-pulse` on the badge (continuous animation).
  - Shows `9+` above 9 (not the actual count).
  - Opening the panel recomputes the badge from the 20 loaded items only, then the 30-second poll restores the real server
    count, so the value jumps back and forth (e.g. 25 → 20 → 25).
- Clicking a notification already calls `POST /{id}/read` (persistent). Opening the panel does not mark anything as read. ✅
- Read state for **broadcast** notifications (`user_id IS NULL`) is a single shared flag (see limitations).

## 6. Sidebar

- Collapse/expand toggle (state persisted in `localStorage` `pesage_sidebar_collapsed`).
- Expanded header: the JPEG logo inside a **white box**, plus text "PESAGE 2000 / Gestion Commerciale" (truncated).
- Collapsed header: the full 889×170 wide logo squeezed into a 24×24 box → **unreadable / distorted**.
- Collapsed nav: icons with `title` tooltips.
- "Gestion Commerciale": there is **no route, page or module** named this way. It is a static subtitle in the sidebar header
  that is truncated and visually looks like an entry. The commercial cycle itself is the "CYCLE COMMERCIAL" section.

## 7. Branding & theme

- Logo: `public/branding/pesage-2000-logo.png` — actually a **JPEG** (889×170, opaque white background), orange scale icon +
  blue "P€SAGE" + orange "2000". Used in Sidebar, LoginPage, DocumentPrintTemplate (print).
- Favicon: `index.html` references `/favicon.svg`, which **does not exist** (404 → browser default icon).
- Theme: `ThemeContext` (light/dark, `localStorage pesage_theme`), CSS variables in `index.css` (`--app-*`), Tailwind `darkMode: 'class'`.
  On a dark background the dark-blue logo wordmark has poor contrast.

## 8. Build / test environment observations

- `node_modules` and `apps/backend/.venv` in the archive were installed on Windows (win32 native binaries for esbuild/rollup,
  `.pyd` modules). They cannot run on Linux, and this sandbox has no network to reinstall them.
- A test harness was set up **outside the project** (not shipped):
  - Frontend: `tsc --noEmit` with the project's TypeScript 5.7.3 + esbuild bundle + Tailwind CLI (replacement for `vite build`).
  - Backend: the project's pure-Python dependencies, a test-only bcrypt shim, SQLite (with `GREATEST/LEAST` and UTC timestamptz
    emulation) instead of PostgreSQL.
- Baseline results on the **unmodified** code:
  - Frontend typecheck: ✅ 0 errors. Harness production bundle: ✅ builds.
  - Backend test-suite (`tests/test_*.py`, 205 tests): **201 passed, 4 failed** (pre-existing on the original code in this harness):
    - `test_comprehensive_10_records_crud.py::test_crud_10_units`
    - `test_comprehensive_10_records_crud.py::test_crud_10_vehicles`
    - `test_purchases.py::test_partial_and_full_receipt_workflow`
    - `test_sales.py::test_sales_rbac_comptable_and_unauthorized`

## 9. Other pre-existing authorization gaps found (reported, not changed)

| Endpoint(s) | Current guard | Note |
|---|---|---|
| `GET /maintenance/*` (statistics, equipments, lists) | `get_current_user` | Readable by any account. |
| `GET /employees` (list) | `get_current_user` | Employee list readable by any account (detail requires `users.view`). |
| `GET /products`, `/categories`, `/brands`, `/units`, `/product-types`, `/warehouses`, `/partners`, `/customers` | `get_current_user` | Reference data also used by forms of other modules. |
| `GET /permissions` | `get_current_user` | Permission catalogue. |
| `require_permission("stock.manage")` (vehicles) | — | `stock.manage` is not seeded, so only ADMIN passes. |
| Broadcast notifications (`user_id NULL`: vehicle document expiry, unassigned planning reminders) | — | Delivered to every account regardless of permissions; read flag shared by all users. |
