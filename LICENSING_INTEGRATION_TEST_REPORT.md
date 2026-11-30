# LICENSING_INTEGRATION_TEST_REPORT — PESAGE ERP × Licensing Platform R2

Only executed results are reported. Environment limits are listed in §5.

## 1. Environment
| Component | How it ran |
|---|---|
| Licensing Authority R2 | **real R2 backend** (from the R2 archive, unmodified), uvicorn `127.0.0.1:8100`, disposable SQLite DB, freshly generated dev Ed25519 key `pesage-dev-2026-v2`, owner created with `bootstrap_owner.py` |
| ERP backend | FastAPI app of this archive, disposable SQLite DBs (`/tmp/*.db`), licensing enabled with the R2 public key pinned |
| ERP frontend | `tsc --noEmit` + esbuild + Tailwind production bundle (Vite cannot run: Windows-only binaries in `node_modules`) served on `:5173` |
| Browser | Chromium (Playwright) |
| PostgreSQL | disposable PostgreSQL 16 cluster, driven with `psql` (no Python PostgreSQL driver available) |
No customer database, no production authority, no real license was used.

## 2. Suites
| Suite | Result |
|---|---|
| R2 SDK suite on the **vendored** copy (`client_sdk/tests`) | **188 passed, 1 skipped** (same as on R2's own copy); 11/11 file checksums identical |
| R2 backend suite (reference sanity check) | 203 passed, 1 failed — `test_legacy_bcrypt_hash_is_upgraded_when_bcrypt_available`, caused by this sandbox's bcrypt test shim |
| `tests/test_licensing_unit.py` (ERP app + signed test tokens, no server) | **37 passed** |
| `tests/test_licensing_r2_integration.py` (ERP + **real R2**) | **10 passed** |
| Existing ERP suite, original archive (baseline) | 211 passed, 4 failed |
| Existing ERP suite after integration (licensing off, default for this suite) | **211 passed, same 4 failed** — identical test by test; +37 licensing passed; 10 R2 tests skipped (no authority configured in that run) |
| Existing ERP suite after integration **with licensing enforced** and a real R2 license installed (`ERP_TESTS_WITH_LICENSING=1`) | **211 passed, same 4 failed** — identical to baseline |
| Frontend typecheck / production bundle | 0 errors / builds |
| Browser E2E pass 1 and pass 2 | all checks as expected (§4) |
| PostgreSQL SQL checks | all as expected (§3) |

The 4 pre-existing failures (`test_crud_10_units`, `test_crud_10_vehicles`, `test_partial_and_full_receipt_workflow`,
`test_sales_rbac_comptable_and_unauthorized`) fail identically on the untouched original archive in this harness.

## 3. PostgreSQL 16 (via psql)
- Migration SQL (Alembic offline, PostgreSQL dialect): applied; `\d` shows UUID/TIMESTAMPTZ columns, check constraint, trigger.
- Downgrade → table, function and trigger removed, `alembic_version` back to `f4a5b6c7d8e9`; re-upgrade OK.
- Store compare-and-set statements compiled for PostgreSQL vs SDK reference store: **60/60 random steps identical**.
- `last_known_good_time` never moves backwards; installation id first writer wins; `'not-a-uuid'` rejected; second row rejected.
- `UPDATE` of token columns → `Asynchronous notification "pesage_license_state"` received; diagnostic-only update → no notification.

## 4. Required scenarios
| # | Scenario | Result | Evidence |
|---|---|---|---|
| 1 | ERP starts without a license and displays activation | ✅ | unit `test_starts_unlicensed…`; E2E: login → `/activation`, `/ventes` → `/activation` (screenshot 01) |
| 2 | Invalid key rejected | ✅ | R2 `test_invalid_and_revoked_keys…` (`INVALID_KEY_FORMAT`, `LICENSE_REVOKED`); E2E error shown with code (02) |
| 3 | Valid key activates | ✅ | R2 `test_activation_with_the_real_authority`; E2E success screen: customer, type, expiry, seats (03) |
| 4 | Signed token verified locally | ✅ | stored token re-verified with pinned key (R2 test); verification on every evaluation |
| 5 | Tampered token rejected | ✅ | unit: forged response `INVALID_SIGNATURE`; token edited in DB → UNLICENSED |
| 6 | Expired token rejected | ✅ | unit: contract ended → READ_ONLY `CONTRACT_EXPIRED`, writes 402 (signed past dates; not by waiting) |
| 7 | Wrong public key rejected | ✅ | unit (`INVALID_SIGNATURE`, `UNTRUSTED_SIGNING_KEY`); R2 test with wrong pinned key → activation refused |
| 8 | Revoked license handled | ✅ | R2 test: suspend → READ_ONLY → reactivate → FULL → revoke → READ_ONLY; E2E banners (06, 08) |
| 9 | Network outage respects lease | ✅ | R2 test (real connection refused) and E2E (R2 stopped): `KEPT_EXISTING_LEASE`, writes still 201, offline banner (07) |
| 10 | Lease expiration restricts | ✅ | unit: `LEASE_EXPIRED`, 7-day cap enforced even if the token claims longer |
| 11 | Second installation vs seats | ✅ | R2 test: second server → `MAX_INSTALLATIONS_EXCEEDED`; same server re-activation idempotent |
| 12 | Trial → commercial | ✅ | R2 test (real trial, then commercial key); unit: late trial DEACTIVATED token ignored |
| 13 | Older token replay rejected | ✅ | R2 test (ver 1 replayed after ver 2 → `TOKEN_REPLAYED`); unit (same-version older iat ignored) |
| 14 | Restart preserves state | ✅ | unit + R2 tests (runtime re-init); E2E: real backend process restarted → still FULL, identity `VERIFIED` |
| 15 | Existing login works | ✅ | login while unlicensed, read-only and licensed (unit, R2, E2E) |
| 16 | Roles and permissions intact | ✅ | R2 test: role + user created, RBAC 403s unchanged; E2E non-admin: `/licence` denied, admin APIs 403 |
| 17 | Modules accessible with valid license | ✅ | full legacy suite with enforcement ON identical to baseline; E2E crawl |
| 18 | Restrictions enforced in backend | ✅ | direct API calls: 403 unlicensed, 402 read-only (unit, R2, E2E `backend_write_while_unlicensed`) |
| 19 | Activation page reachable when invalid | ✅ | `/api/v1/license/*` exempt; E2E unlicensed admin and non-admin (01, 09) |
| 20 | Business workflows keep working | ✅ | legacy suite (sales, purchases, invoices, stock, maintenance, fleet, notifications…) identical with licensing ON; read-only crawl of 17 pages: 0 failed API calls |

Additional: no license key or token in logs or API responses (`test_license_key_and_token_never_logged`);
private key in the trusted-keys folder refused; `http://` to a remote host refused; licensing cannot be disabled in
production; identity conflict blocks business routes and activation but keeps diagnostics; offline bundle import
(online token refused as `WRONG_TOKEN_KIND`, bundle accepted); route classification table (15 cases).

## 5. Not executed / limitations
- ERP backend on PostgreSQL through SQLAlchemy (SQL verified separately with `psql`), LISTEN thread, advisory lock,
  multi-worker uvicorn, Docker, Vite build, browsers other than Chromium.
- R2 on PostgreSQL and `SEAT_ENFORCEMENT_MODE=ENFORCE`.
- Time-based expiries simulated with signed tokens dated in the past.
- R2-generated `.peslic` offline bundle (bundles were signed by the test authority in R2's exact format).
- The 4 pre-existing ERP test failures were not investigated (out of scope; unchanged).

The integration is **verified end to end in this environment** with the limits above; it is not claimed 100 %
complete until it has run on PostgreSQL with the real deployment (setup guide §6).
