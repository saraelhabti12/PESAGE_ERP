# LICENSING_INTEGRATION_REPORT — PESAGE ERP × Licensing Platform R2

Inputs: `PESAGE-ERP-UI-IMPROVEMENTS.zip` (modified copy) and `PESAGE-Licensing-Platform-R2-WITH-FRONTEND.zip`
(reference, **not modified**, not merged). Plan: `LICENSING_INTEGRATION_PLAN.md`. Tests: `LICENSING_INTEGRATION_TEST_REPORT.md`.
Setup: `LICENSING_SETUP_GUIDE.md`.

## 1. Result

The ERP now requires a valid R2 license. It accepts a license key (or a one-time trial), activates it through the
R2 public API, receives the Ed25519-signed token, verifies it locally with the pinned public key using the **R2 SDK
unmodified**, stores it in its own PostgreSQL table, revalidates every 24 h, applies signed suspension/revocation/
expiry, keeps working offline for the signed lease (≤ 7 days), refuses second installations (server-side seats),
and shows the license state in the UI. Restrictions are enforced by the **ERP backend** middleware.

Verified end to end against a **real R2 server** (disposable SQLite DB, generated dev key): 10/10 integration tests,
2 browser E2E passes. See §6 for what was not verifiable here.

## 2. Architecture (kept separate)

```
Browser ──> ERP backend (FastAPI) ──HTTPS──> R2 Licensing API  (own app, own DB, owns the private key)
              │ vendored SDK: verification · policy · heartbeat · identity
              └─ ERP PostgreSQL: erp_licensing_state (1 row)  +  apps/backend/data/installation.id
```
- The browser never calls R2; the frontend only calls `/api/v1/license/*` on the ERP backend.
- No access to R2's database; only its documented endpoints `/v1/licensing/activate`, `/trial/activate`, `/validate`.
- No private key anywhere in the ERP. `TrustedKeyRing` refuses any file containing `PRIVATE KEY` (tested).

## 3. SDK reuse
`apps/backend/app/licensing/sdk/pesage_license_client/` is a **byte-identical** copy of R2 `client_sdk` 1.1.1
(`SDK_CHECKSUMS.sha256`; the SDK's own 188-test suite passes on the vendored copy). Used as-is:
`TrustedKeyRing`, `TokenVerifier` (signature, iss/aud/sub, company, anti-replay, ±5 min on iat only, 7-day cap),
`evaluate_state`, `HeartbeatProcessor`, `InstallationIdentity`, `RoutePolicy`/`decide`, `CachedStateReader`,
`LicensingClient` (HTTPS only except loopback, no redirects). No cryptography was re-implemented.

ERP-specific thin layer (`apps/backend/app/licensing/`):
| File | Purpose |
|---|---|
| `pg_store.py` | SDK `LicenseStateStore` on the ERP DB; exact compare-and-set predicate of `ERP_LISTEN_NOTIFY.md` (identical outcomes to the SDK reference store in 60/60 steps on real PostgreSQL 16 and 750 random steps on SQLite) |
| `licensing_service.py` | runtime: identity, key ring, verifier, cache, activate / trial / validate / offline bundle, 24 h heartbeat (PostgreSQL advisory lock), clock marker, LISTEN listener |
| `route_policy.py` | explicit route classification (audit results inside) |
| `middleware.py` | SDK `decide()` with ERP error format (402/403 + French message + reason code) |
| `licensing_config.py`, `licensing_schemas.py`, `cli.py` | settings, request schemas, identity admin CLI |
| `trusted_keys/` | pinned public keys (README only in the archive; add the authority's `*_public.pem`) |

## 4. Behaviour

| Situation | ERP behaviour (backend-enforced) |
|---|---|
| Never activated / token invalid or tampered / identity conflict / config error | `UNLICENSED`: only health, login/refresh/logout/me/change-password and `/api/v1/license/*` work; everything else 403 `LICENSE_REQUIRED`; UI redirects to `/activation` |
| Valid token | `FULL`: ERP unchanged (whole legacy suite passes with enforcement on) |
| R2 unreachable / 5xx / unsigned 401-403 | state unchanged; lease runs to `lease_until`; "offline" banner with days left |
| Lease ended (> 7 days without validation) | `READ_ONLY` (`LEASE_EXPIRED`): reads and in-memory exports allowed, every write 402 |
| Contract or trial ended | `READ_ONLY` (`CONTRACT_EXPIRED`) |
| Signed SUSPENDED / REVOKED / EXPIRED / DEACTIVATED | `READ_ONLY` (`LICENSE_<STATUS>`) |
| Clock set back | `READ_ONLY` (`CLOCK_ROLLBACK_SUSPECTED`) until an online validation |
| Older token replayed | rejected (`TOKEN_REPLAYED`); out-of-order same-version response ignored |
| Second server with a 1-seat key | refused by R2 (`MAX_INSTALLATIONS_EXCEEDED`), shown on the activation page |
| Trial → commercial | commercial token (other license, ACTIVE, newer iat) replaces the trial; late trial DEACTIVATED token ignored |

Statuses shown are exactly R2's (`ACTIVE/SUSPENDED/REVOKED/EXPIRED/DEACTIVATED`, types `TRIAL/COMMERCIAL/ENTERPRISE`)
and the SDK's modes/reasons. The only added codes are configuration diagnostics (§9 of the setup guide).

## 5. Security decisions
- Source of truth = signed token re-verified on every evaluation; frontend state, unsigned responses, stored columns
  (status, dates) are never trusted for decisions.
- License key: sent once to R2, never stored, never logged, never returned (test `test_license_key_and_token_never_logged`).
  Token: stored (it is the proof), never logged, never sent to the browser (only a 12-char SHA-256 prefix).
- Activation, trial, validation, offline bundle, details: ERP administrators only (`settings.manage` / ADMIN).
  `/license/status` is public but contains no customer identity, license id or installation id.
- Licensing cannot be switched off with `APP_ENV=production` (`LICENSING_ENABLED=false` ignored and logged).
- Company binding: `LICENSING_COMPANY_CODE` (and/or ICE) is mandatory; a token for another company is rejected.
- Middleware is registered inside CORS, so 402/403 refusals keep CORS headers (frontend can read the message).

## 6. Database
One migration `a7b8c9d0e1f2_add_erp_licensing_state` (after `f4a5b6c7d8e9`): table `erp_licensing_state`
(`ERP_LISTEN_NOTIFY.md` §1 + `last_attempt_at`, `last_attempt_result` for diagnostics), singleton row, and on
PostgreSQL the `pesage_license_state` NOTIFY function + trigger. No existing table altered. Downgrade drops the trigger,
function and table only. Verified upgrade → downgrade → upgrade on PostgreSQL 16 via `psql`.
Not run against any real or customer database.

## 7. Files
**Modified (14):** `.env.example`, `.gitignore`, `apps/backend/.env.example`, `apps/backend/app/core/config.py`
(settings), `apps/backend/app/main.py` (startup hook + middleware), `apps/backend/app/api/v1/router.py` (router),
`apps/backend/app/models/__init__.py` (table import), `apps/backend/tests/conftest.py` (legacy suite runs with
licensing off unless `ERP_TESTS_WITH_LICENSING=1`), `apps/frontend/src/main.tsx` (provider),
`routes/AppRoutes.tsx` (`/activation`, `/licence`), `components/layout/AppLayout.tsx` (redirect + banner),
`components/layout/Sidebar.tsx` (menu "Licence"), `lib/permissions.ts` (`/licence` → `settings.manage`),
`lib/api.ts` (licensing error messages).

**Added:** `apps/backend/app/licensing/` (service, store, policy, middleware, config, schemas, CLI, vendored SDK,
trusted_keys README), `apps/backend/app/api/v1/licensing_router.py`, `apps/backend/app/models/licensing_state_model.py`,
the migration, `apps/backend/tests/{licensing_testkit.py, test_licensing_unit.py, test_licensing_r2_integration.py}`,
`apps/frontend/src/{types/license.ts, context/LicenseContext.tsx, components/licensing/LicenseBanner.tsx,
pages/LicenseActivationPage.tsx, pages/LicensePage.tsx}`, `docs/qa/licensing-screenshots/`, the four reports.

**Removed:** none. **Business logic changed:** none. **Docker/PostgreSQL config changed:** none.

**Not included in the archive (as required):** `node_modules`, `.venv`, `apps/backend/.env` (credentials),
`apps/frontend/dist` (build output), caches, `apps/backend/uploads/*` (218 uploaded vehicle
photos/videos and 4 PDF attachments, possibly customer data; `.gitkeep` kept), any database, any key, any real token.

## 8. Decisions to review
1. **Invoices GET writes.** `GET /invoices` and `GET /invoices/{id}` recompute overdue status and commit (existing
   behaviour). They are classified READ_ONLY so invoices stay consultable in read-only mode. Strict alternative:
   classify them MUTATION (invoices unreadable when read-only) or skip the recomputation when not FULL (business change).
2. **Change password allowed when unlicensed/read-only** (account security). Notification "mark as read" is blocked in
   read-only (it is a write).
3. **Identity conflict does not stop the process**: business routes are blocked and activation refused instead, so the
   activation/diagnostic page stays reachable. Resolution via `python -m app.licensing.cli`.
4. **No deactivation button**: R2 has no public deactivation endpoint; transfers are publisher actions.
5. `LICENSING_PRODUCT_ID` from the brief does not exist in R2 (no product claim; audience fixed) → not added.
   `LICENSING_PUBLIC_KEY` is implemented as a pinned-keys directory (supports key rotation).
6. Docker development: the SDK forbids plain `http://` to non-loopback hosts, so the Dockerised ERP backend can only
   reach R2 over HTTPS; local development runs the ERP backend on the host (setup guide §5).

## 9. Known limitations (not verified here)
- ERP application on **PostgreSQL** at runtime (no Python PostgreSQL driver in this sandbox): the SQL of the store,
  the migration, constraints and NOTIFY were verified on PostgreSQL 16 via `psql`; the ORM path ran on SQLite.
- **LISTEN listener thread** (psycopg2) and the **advisory lock** were not executed (PostgreSQL-only code paths);
  the 60 s cache TTL bounds staleness if they fail.
- Multi-worker uvicorn not run; Docker not run; Vite build replaced by tsc + esbuild + Tailwind (same as previous work).
- R2 itself ran on SQLite (its tests and the integration tests); R2 on PostgreSQL is covered by R2's own reports.
- Real time passage (7-day lease end, contract end) was simulated with signed tokens carrying past dates, not by waiting.
- Seat limit with `SEAT_ENFORCEMENT_MODE=ENFORCE` not exercised (R2 ran in AUDIT).
- Offline bundle import tested with test-authority bundles, not with an R2-generated `.peslic`.
- The `.git` folder is included unchanged (no commit was made; no secret found in its 5 commits). Its working tree
  shows many uncommitted changes, as in the original archive; review and commit them yourself.
