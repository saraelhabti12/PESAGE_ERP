# LICENSING_INTEGRATION_PLAN — PESAGE ERP × Licensing Platform R2

Status: plan written after inspecting both archives, before implementation.
Sources read: `client_sdk/pesage_license_client/*` (SDK 1.1.1, all modules), `client_sdk/README.md`,
`docs/ERP_LISTEN_NOTIFY.md`, `LICENSING_INTEGRATION_DESIGN.md` v1.4.0 (§5, §7, §10–§14),
`backend/app/api/v1/public_licensing_router.py`, `backend/app/schemas/licensing_schemas.py`,
`backend/app/services/licensing_service.py`, `backend/app/services/token_service.py`, `KNOWN_LIMITATIONS.md`.

## 1. What R2 actually provides (no guessing)

### 1.1 Public API (the only endpoints the ERP may call), prefix `/v1/licensing`
| Call | Request | Success | Errors (body `{"error":{...,"details":{"message","reason"}}}`) |
|---|---|---|---|
| `POST /activate` | `license_key` (10–64), `installation_id` (UUID), optional `erp_version`, `hostname_hint`, `env_fingerprint_hash` | 200 `EntitlementTokenResponse` | 400 `INVALID_KEY_FORMAT`, 404 `KEY_NOT_FOUND`, 403 `LICENSE_EXPIRED` / `LICENSE_REVOKED` / `LICENSE_SUSPENDED` / `CUSTOMER_INACTIVE` / `TRIAL_KEY_NOT_ACTIVATABLE` / `INSTALLATION_SUSPENDED`, 409 `MAX_INSTALLATIONS_EXCEEDED` / `INSTALLATION_TRANSFERRED_OUT` / `SEAT_ALLOCATION_FAILED` |
| `POST /trial/activate` | `installation_id`, `company_name` (2–255), optional `contact_email` | 200 token (company code `TRIAL-…`) | trial already used / rate limit |
| `POST /validate` | `installation_id` + `current_token` (preferred) or `license_key` | 200 token with status `ACTIVE | SUSPENDED | REVOKED | EXPIRED | DEACTIVATED` | 401 `INVALID_PROOF_TOKEN`, 404 `INSTALLATION_NOT_FOUND`, 409 `SEAT_ALLOCATION_INVALID` (ENFORCE mode) |
| `GET /public-keys` | — | informational list (must not be trusted unless fingerprint pinned) | — |

**There is no public deactivation endpoint.** Deactivation/transfer is an owner action in the R2 admin
dashboard. The ERP will not offer "deactivate"; it will show how to request a transfer.

### 1.2 Token (compact JWS, `alg=EdDSA`, `typ=PESAGE-LIC`, `kid`)
Claims: `iss=pesage-licensing-authority`, `aud=pesage-erp`, `sub`=installation_id, `jti`, `lic_id`, `company`,
`company_code`, `ice_tax_id`, `type` (`TRIAL | COMMERCIAL | ENTERPRISE`), `status`, `iat`, `exp`, `lease_until`,
`ver`, `offline`, `use` (`online_lease | offline_bundle`), `bundle_exp` (bundles), `max_inst`, `features`, `schema=2`.

### 1.3 SDK (reused as-is, vendored unmodified)
`TrustedKeyRing` (pinned public keys, refuses private keys), `TokenVerifier` (checklist §12.2, anti-replay, ±5 min on
`iat` only, 7-day cap), `evaluate_state` → `FULL | READ_ONLY | UNLICENSED` + reason, `HeartbeatProcessor`
(network/5xx/unsigned errors never revoke; only signed tokens change state; stale responses ignored; offline bundle
import), `InstallationIdentity` (DB + disk dual persistence, halts on conflict/corruption), `RoutePolicy` + `decide()`
(explicit route classes, unknown = MUTATION, 402 read-only lockout, 403 unlicensed), `CachedStateReader`
(60 s TTL + `invalidate()`), `LicensingClient` (HTTPS only except loopback, no redirects, 1 MB cap),
`LicenseStateStore` protocol (the ERP must implement it on PostgreSQL per `ERP_LISTEN_NOTIFY.md`).

## 2. Architecture

```
Browser (React) ──HTTPS──> ERP backend (FastAPI)  ──HTTPS──> R2 Licensing API (separate app + DB)
                              │  vendored SDK (verification, policy, heartbeat)
                              └─ ERP PostgreSQL: erp_licensing_state (1 row) + /app/data/installation.id
```
- The browser never talks to R2. The ERP backend is the only integration point.
- The ERP never reads R2's database, never holds a private key. It pins R2 **public** keys in
  `apps/backend/app/licensing/trusted_keys/`.
- Projects stay separate: R2 is not copied into the ERP; only the client SDK package is vendored
  (`apps/backend/app/licensing/sdk/pesage_license_client/`, byte-identical, version noted).

## 3. Backend changes (`apps/backend/app/licensing/` — new, isolated)
| File | Role |
|---|---|
| `sdk/pesage_license_client/` | Vendored SDK 1.1.1, unmodified |
| `licensing_config.py` | Reads settings, validates them (URL via SDK rule, keys dir, company identity) |
| `pg_store.py` | `SqlLicenseStateStore`: SDK `LicenseStateStore` on the ERP DB with the exact compare-and-set predicate of `ERP_LISTEN_NOTIFY.md` (SQLAlchemy Core, PostgreSQL in production; SQLite only for tests) |
| `route_policy.py` | Explicit classification of every ERP route family (EXEMPT_LIFECYCLE / READ_ONLY / MUTATION) |
| `middleware.py` | Thin ASGI wrapper around SDK `RoutePolicy` + `decide()`; returns errors in the ERP's JSON format (French message + SDK error code) |
| `licensing_service.py` | Startup (identity, key ring, verifier, cache), status, activate, trial, manual validate, offline bundle import, heartbeat + clock-marker loop, PostgreSQL LISTEN listener, advisory lock |
| `licensing_schemas.py` | API schemas (never return the token or the key) |
| `cli.py` | `python -m app.licensing.cli show-identity | resolve-identity --use db|disk --yes` (design §5.2) |
| `api/v1/licensing_router.py` | `/api/v1/license/status` (public summary), `/details`, `/activate`, `/trial`, `/validate`, `/offline-bundle` |

Modified ERP files (minimal): `core/config.py` (new settings), `main.py` (startup hook + middleware placed **inside**
CORS so 402/403 keep CORS headers), `api/v1/router.py` (include router), `models/__init__.py` (table), `tests/conftest.py`
(licensing disabled for the legacy suite only; a separate suite runs with licensing enabled).

### 3.1 Enforcement (backend, not frontend)
- `UNLICENSED` (never activated, invalid/tampered token, identity conflict): only lifecycle routes work
  (health, auth, `/api/v1/license/*`); everything else → 403 `LICENSE_REQUIRED`.
- `READ_ONLY` (lease ended > 7 days offline, contract/trial ended, signed SUSPENDED/REVOKED/EXPIRED/DEACTIVATED,
  clock rollback suspected): reads/exports allowed, every mutation → 402 `LICENSE_READ_ONLY_LOCKOUT`.
- `FULL`: unchanged ERP.
- Classification is explicit (HTTP verb fallacy, design §11.1). Audit of the ERP found: exports build files in memory
  (READ_ONLY); `GET /invoices` and `GET /invoices/{id}` recompute overdue status and commit (derived-state write,
  classified READ_ONLY so invoices stay consultable — flagged for review); `/planning/check-reminders` (POST) is a
  MUTATION; unknown routes default to MUTATION. `OPTIONS` (CORS preflight) is exempt.

### 3.2 Activation / validation
- Activation: SDK `LicensingClient.activate` → `HeartbeatProcessor.handle_response` (verifies signature, `sub`,
  company, anti-replay, ordering incl. trial → commercial) → state stored. Server error `reason` codes are relayed.
- Periodic validation: every 24 h (retry hourly after a network failure), one worker at a time (PostgreSQL advisory
  lock), blocking HTTP in a thread. Network/5xx/unsigned errors never change state (SDK).
- Clock marker `advance_last_known_good_time` once per minute per worker.
- Cross-worker invalidation: PostgreSQL trigger + `LISTEN pesage_license_state` on a dedicated autocommit connection
  per worker; 60 s TTL safety net.

### 3.3 Identity
`InstallationIdentity(store, LICENSING_INSTALLATION_ID_FILE)` at startup. On conflict/corruption the process **keeps
running** (so the activation page and diagnostics stay reachable) but licensing is UNLICENSED with reason
`INSTALLATION_IDENTITY_CONFLICT`/`_CORRUPT`, activation and validation are refused, and the admin CLI is required
(SDK and design rule "never auto-resolve" preserved; deviation: process not killed, business routes blocked instead).

## 4. Database changes
One Alembic revision `a1b2c3d4e5f6_add_erp_licensing_state` (after `f4a5b6c7d8e9`):
table `erp_licensing_state` exactly as `ERP_LISTEN_NOTIFY.md` §1 (+ `last_attempt_at`, `last_attempt_result` for the
"offline / validation unavailable" display), singleton row, and on PostgreSQL the NOTIFY function + trigger.
Downgrade drops trigger, function and table (licensing state only; no business data). No existing table is altered.
Not stored: license keys (never persisted), private keys. The token is stored (it is the proof the SDK verifies).

## 5. Configuration (`apps/backend/.env`, documented in `.env.example`)
`LICENSING_ENABLED`, `LICENSING_API_URL`, `LICENSING_TRUSTED_KEYS_DIR`, `LICENSING_COMPANY_CODE`,
`LICENSING_ICE_TAX_ID`, `LICENSING_INSTALLATION_ID_FILE`, `LICENSING_VALIDATION_INTERVAL_HOURS`,
`LICENSING_RETRY_INTERVAL_MINUTES`, `LICENSING_HTTP_TIMEOUT_SECONDS`, `LICENSING_SUPPORT_CONTACT`.
- The brief's `LICENSING_PRODUCT_ID` has no counterpart in R2 (tokens carry no product id; audience is fixed
  `pesage-erp`) → not added. `LICENSING_PUBLIC_KEY` becomes a pinned-key **directory** (supports key rotation with
  two keys, design §12.1).
- `LICENSING_ENABLED=false` is refused when `APP_ENV=production` (licensing cannot be switched off in production).
- A company code (or ICE) is mandatory: the SDK verifier binds commercial tokens to the company.

## 6. Frontend
- `LicenseContext` (status from `/api/v1/license/status`, refreshed on login and every 5 min).
- `/activation` standalone branded page (outside the app shell): key input, trial option, loading, server errors,
  installation status, support contact; success screen (customer, type, expiry, seats, "Accéder au tableau de bord").
  Non-admin users see a "contact your administrator" message instead of the form.
- `/licence` management page (permission `settings.manage`): status, license ID, customer, type, expiry, last
  validation, lease/offline window, installation ID, seats, key fingerprint; manual validation; offline bundle import.
  The token and key are never shown.
- App shell: redirect to `/activation` when UNLICENSED; read-only/offline banners; API helper shows licensing
  messages for 402/403 licensing responses.

## 7. Test strategy
1. SDK's own suite (unchanged) on the vendored copy.
2. ERP unit/integration tests with a **real R2 server** started on a disposable SQLite DB with a generated dev
   keypair: activation, invalid key, tampered/expired/wrong-key/replayed tokens, revocation (owner API), outage,
   lease expiry (time injection), seat limit (second installation), trial → commercial, restart persistence,
   enforcement on real ERP endpoints, login/roles intact.
3. Existing ERP suite: licensing disabled (identical to baseline) **and** licensing enabled with a valid license.
4. Browser E2E (Chromium): activation page, success, management page, read-only banner, blocked mutation message.
5. PostgreSQL: migration DDL, trigger/NOTIFY and the compare-and-set statements executed on real PostgreSQL 16 via
   `psql` (no Python PostgreSQL driver available here).
Limits stated upfront: no Docker, no ERP-on-PostgreSQL runtime, no multi-worker LISTEN test in a live process.
