# UI_CHANGES_REPORT — PESAGE ERP UI/UX improvements

Scope: the controlled UI/UX modifications requested (branding, favicon, sidebar, welcome text, notifications,
role-based dashboard/planning, light/dark readability). No business workflow, calculation, database schema,
authentication, password handling, licensing, Docker or PostgreSQL configuration was modified.
See `BASELINE_REPORT.md` for the state before the changes.

## 1. Logo and branding

| Before | After |
|---|---|
| Flattened JPEG (`pesage-2000-logo.png`, white background) shown inside a **white box** | Transparent PNG derived **from the original asset** (same artwork, proportions, typography and symbol — nothing redrawn) |
| Same dark-blue wordmark on dark background (contrast ≈ 1.3:1) | Dark theme uses the same artwork with the blue wordmark rendered in `#EEF2FF` (the existing `--pesage-blue-subtle` token); orange elements unchanged |

How the background was removed: two-colour alpha matte. Each pixel is treated as a mix of white and its brand colour
(orange `#FD6D4A`, blue `#100F99`, sampled from the logo itself), so solid areas stay fully opaque and anti-aliased edges
stay smooth on any background. The scale symbol area is forced to the orange brand colour.

New assets (`apps/frontend/public/branding/`):
- `pesage-2000-logo-light.png` (876×170, transparent, original colours)
- `pesage-2000-logo-dark.png` (876×170, transparent, light wordmark for dark mode)
- `pesage-2000-symbol.png` (174×174, transparent, scale symbol only)
- The original `pesage-2000-logo.png` is **kept** (still used by the print template `DocumentPrintTemplate.tsx`, which prints on white paper).

New component `BrandLogo.tsx` (`variant="full" | "symbol"`) switches light/dark artwork with Tailwind `dark:` classes on the
existing `html.dark` class (no new theme logic). Used in the sidebar and on the login page (white box removed there too).

## 2. Favicon

- `index.html` referenced `/favicon.svg`, **which did not exist** (browsers showed a default icon).
- New set generated from the PESAGE scale symbol: `favicon.ico` (16/32/48), `favicon-16x16.png`, `favicon-32x32.png`,
  `apple-touch-icon.png` (180, white tile because iOS ignores transparency), `android-chrome-192x192.png`,
  `android-chrome-512x512.png`, `site.webmanifest`.
- 16/32 px versions have a slightly reinforced alpha so the thin beam stays visible at tab size (same shape).
- `index.html`: new `<link rel="icon">`, `apple-touch-icon`, `manifest`, `theme-color`; `lang="en"` → `lang="fr"` (French UI).
- Production build: Docker runs `pnpm build`, which copies `public/` into `dist/`. Verified in the built bundle that every icon
  URL returns `200` with the correct content type.
- Google Search: the favicon shown in search results depends on deployment, crawling/indexing and Google's own refresh
  cycle; it will **not** appear immediately and this cannot be forced from the application.

## 3. Sidebar

- Toggle unchanged (same button, same `localStorage` key, same expand-by-clicking-the-logo behaviour when collapsed).
- **Expanded:** transparent full logo (links to the dashboard), no white box, header height aligned with the top bar (64 px).
- **Collapsed:** only the scale symbol (36×36, `object-contain` — no cropping or distortion); labels hidden, icons and `title`
  tooltips kept, all actions unchanged.
- **"Gestion Commerciale":** inspection showed there is **no route, page, module or DB record** with that name. It was a static,
  truncated subtitle under the logo that looked like a menu entry. It was removed from the sidebar header (the logo already
  carries the PESAGE 2000 identity). The commercial cycle itself is still the "CYCLE COMMERCIAL" section; the login page tagline
  "Gestion Commerciale ERP" is unchanged. Nothing was deleted from the code base, routes or database.
- Navigation is now **permission-aware** (see `PERMISSIONS_VALIDATION_REPORT.md`): entries the account may not open are hidden,
  empty sections disappear, and collapsed-section shortcuts jump to the first allowed page. For non-admin accounts with only
  "Mon Profil" left, the section is titled "MON COMPTE". The planning entry reads "Mon Planning" for accounts that only have
  `planning.view`.

## 4. Dashboard welcome section

- Before: "Données opérationnelles en temps réel connectées à la base PostgreSQL de l'ERP Pesage 2000."
- After: **"Retrouvez ici votre espace de travail : les indicateurs et les modules auxquels votre compte donne accès."**
  (no technical detail, no real-time claim).
- Greeting uses the authenticated user's name (`Prénom Nom`, else the e-mail user name) — never a hard-coded "Admin".
- Page description: "Vue d’ensemble des indicateurs et des modules accessibles à votre compte." (it previously listed
  Ventes/Achats/Catalogue/Stocks to everyone and said "en direct").
- Activity log label "En direct" → "Récent" (data is loaded on page open / "Actualiser", not streamed).
- Statistics and calculations: **unchanged** (same service, same fields).

## 5. Notifications

Root causes found in `TopBar.tsx`:
1. `animate-pulse` on the badge → removed (no animation).
2. Display capped at `9+` → now shows the actual count (`99+` only above 99).
3. Opening the panel recomputed the badge from the 20 loaded items, then the 30 s poll restored the server count
   (e.g. 25 → 20 → 25). The badge now **always** comes from `GET /notifications/unread-count`.

Behaviour (existing persistent API reused, no backend change):
- Opening a notification → `POST /notifications/{id}/read` (persisted in `notifications.is_read`), then re-sync of the count.
- Opening the panel marks nothing as read; "Tout marquer comme lu" remains an explicit button.
- History preserved — nothing is deleted.
- Clear read/unread distinction: unread = orange left border + tinted background + bold title + orange dot;
  read = muted, regular weight, "Lue" label. Badge has an accessible label ("Notifications, 11 non lues").

## 6. Role-based dashboard, planning and navigation
Summary here; details and test evidence in `PERMISSIONS_VALIDATION_REPORT.md`.
- `lib/permissions.ts`: effective permissions from `/auth/me` (ADMIN bypass identical to backend), route rules mirroring the
  backend guards, dashboard section rules (kept identical to the backend).
- `AuthContext` exposes `permissions`, `can(codes)`, `canAccess(path)` (additive; existing fields unchanged).
- `PermissionRoute` guard: manually typed URLs to unauthorized pages render "Accès non autorisé" **before** the page mounts,
  so no request for that page's data is sent.
- Dashboard built dynamically from the user's permissions: "Mes modules" shortcuts, only the authorized statistic sections,
  a planning summary (when allowed), and an empty state "Aucun module attribué" for accounts without permissions
  (in that case the statistics endpoint is not even called).
- Planning page: read-only for `planning.view` (create/sync/rules/edit/complete/reschedule/delete hidden and blocked);
  `/users` is only requested when the account has `users.view`.
- Top bar: "Paramètres" hidden without `settings.manage`; avatar initial no longer defaults to "A".

## 7. Light / dark mode

Checked with screenshots in both themes: logo, collapsed symbol, sidebar, notification badge and panel, dashboard cards,
module tiles, planning widget, product table, login page, empty states.
- Fixed: `text-pesage-blue` (#001BB7) **text** was unreadable on dark surfaces (contrast 1.28:1 on `#1E293B`).
  One scoped rule in `index.css` renders that text colour as `#8DA2FF` in dark mode only (6.1:1 on `#1E293B`, 7.4:1 on `#0F172A`).
  Backgrounds, borders and light mode are unchanged. This affected links such as "Factures Vente", "Tout marquer comme lu",
  amounts like "0,00 DH TTC" and role badges.
- Badge ring now uses the top-bar colour token, so it matches both themes.

## 8. Responsive

Verified at 1440×900 (desktop), 1280×800 (laptop), 1024×768 and 768×1024 (tablet): no horizontal overflow; module tiles
reflow 6 → 4 → 3 → 2 columns; the welcome banner stacks its actions; the mobile/tablet drawer is unchanged.

## 9. Files

### Modified (15)
| File | Change |
|---|---|
| `apps/frontend/index.html` | Favicon/manifest/theme-color links, `lang="fr"` |
| `apps/frontend/src/components/layout/Sidebar.tsx` | Logo header, symbol when collapsed, permission-filtered navigation |
| `apps/frontend/src/components/layout/TopBar.tsx` | Stable notification badge, read/unread styling, settings visibility, display name |
| `apps/frontend/src/context/AuthContext.tsx` | Adds `permissions`, `can`, `canAccess` |
| `apps/frontend/src/routes/AppRoutes.tsx` | Wraps app routes in `PermissionRoute` (routes themselves unchanged) |
| `apps/frontend/src/pages/DashboardPage.tsx` | Welcome text, permission-driven sections, modules, planning summary, empty state |
| `apps/frontend/src/pages/PlanningPage.tsx` | Read-only mode without `planning.manage`; conditional `/users` call |
| `apps/frontend/src/pages/LoginPage.tsx` | Transparent theme-aware logo |
| `apps/frontend/src/types/dashboard.ts` | `catalog/partners/purchases` may be `null` |
| `apps/frontend/src/index.css` | Dark-mode readability rule for brand-blue text |
| `apps/backend/app/security/deps.py` | Adds non-raising helpers `is_admin_user`, `user_has_any_permission` (existing functions untouched) |
| `apps/backend/app/api/v1/dashboard_router.py` | Removes unauthorized sections / activity items from the response |
| `apps/backend/app/schemas/dashboard_schemas.py` | `catalog/partners/purchases` → `Optional` |
| `apps/backend/app/api/v1/planning_router.py` | Scopes events / event detail / stats for `planning.view`-only accounts |
| `apps/backend/app/services/planning_services.py` | Optional `scope_filters` argument on `get_events` and `get_stats` (default = original behaviour) |

### Added (16)
`apps/frontend/src/components/layout/BrandLogo.tsx`, `apps/frontend/src/lib/permissions.ts`,
`apps/frontend/src/routes/PermissionRoute.tsx`,
`apps/frontend/public/{favicon.ico, favicon-16x16.png, favicon-32x32.png, apple-touch-icon.png, android-chrome-192x192.png, android-chrome-512x512.png, site.webmanifest}`,
`apps/frontend/public/branding/{pesage-2000-logo-light.png, pesage-2000-logo-dark.png, pesage-2000-symbol.png}`,
`apps/backend/tests/test_ui_permissions_dashboard_planning.py`,
`scripts/qa/ui_permissions/{README.md, seed_qa_accounts.py, e2e_ui_permissions.py}`,
plus the reports `BASELINE_REPORT.md`, `UI_CHANGES_REPORT.md`, `PERMISSIONS_VALIDATION_REPORT.md`, `REGRESSION_TEST_REPORT.md`
and 20 before/after screenshots in `docs/qa/ui-improvements-screenshots/`.

### Removed
None.

### Not changed on purpose
`apps/frontend/dist/` (committed build output from the original archive) was **not** regenerated: Docker rebuilds it with
`pnpm build`, and the Linux toolchain in the archive could not run here (see `REGRESSION_TEST_REPORT.md`). Run `pnpm build`
before serving `dist/` directly.
