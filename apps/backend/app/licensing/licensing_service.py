"""
ERP licensing runtime (one instance per worker process).

Wires the vendored PESAGE SDK to the ERP:
  identity    InstallationIdentity(SqlLicenseStateStore, data/installation.id)
  trust       TrustedKeyRing.from_directory(pinned public keys) -> TokenVerifier
  state       CachedStateReader (60 s TTL) -> evaluate_state  (FULL | READ_ONLY | UNLICENSED)
  authority   LicensingClient (HTTPS; http only for loopback) + HeartbeatProcessor

Rules kept from the SDK / R2 design:
  * only an authority-signed token verified against a pinned key changes the state;
  * network errors, 5xx and unsigned errors never revoke (lease runs to lease_until);
  * no private key, no license key and no token is ever logged or persisted by the ERP
    (the token is persisted in erp_licensing_state because it is the verified proof).
"""
import asyncio
import hashlib
import logging
import select
import socket
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import sqlalchemy as sa

from app.licensing.licensing_config import LicensingConfig, load_config
from app.licensing.pg_store import SqlLicenseStateStore
from app.licensing.sdk.pesage_license_client import (
    CachedStateReader,
    HeartbeatAction,
    HeartbeatProcessor,
    InstallationIdentity,
    LicenseMode,
    LicenseState,
    TokenVerifier,
    TrustedKeyRing,
    evaluate_state,
)
from app.licensing.sdk.pesage_license_client import errors as sdk_errors
from app.licensing.sdk.pesage_license_client.client import AuthorityUnreachable, LicensingClient, validate_base_url

logger = logging.getLogger("erp.licensing")

ADVISORY_LOCK_KEY = 0x50455341  # "PESA": one worker runs the periodic validation at a time

# French messages for SDK / authority / integration reason codes shown to administrators.
REASON_MESSAGES_FR: Dict[str, str] = {
    "OK": "Licence valide.",
    "NOT_ACTIVATED": "Cette installation n'est pas encore activée.",
    "LICENSING_DISABLED": "Le contrôle de licence est désactivé (environnement de développement).",
    "LEASE_EXPIRED": "La période hors ligne autorisée (7 jours) est dépassée : validation en ligne requise.",
    "OFFLINE_BUNDLE_EXPIRED": "Le fichier de licence hors ligne a expiré.",
    "CONTRACT_EXPIRED": "Le contrat de licence a expiré.",
    "LICENSE_SUSPENDED": "La licence est suspendue par l'éditeur.",
    "LICENSE_REVOKED": "La licence a été révoquée par l'éditeur.",
    "LICENSE_EXPIRED": "La licence est expirée.",
    "LICENSE_DEACTIVATED": "Cette installation a été désactivée par l'éditeur (transfert ou remplacement).",
    "CLOCK_ROLLBACK_SUSPECTED": "L'horloge du serveur semble avoir été reculée. Une validation en ligne est requise.",
    "TOKEN_MALFORMED": "Le jeton de licence enregistré est illisible.",
    "UNTRUSTED_SIGNING_KEY": "Le jeton est signé par une clé non reconnue par cette version de l'ERP.",
    "INVALID_SIGNATURE": "La signature du jeton de licence est invalide.",
    "INVALID_ISSUER": "Le jeton ne provient pas de l'autorité de licence PESAGE.",
    "INVALID_AUDIENCE": "Le jeton n'est pas destiné à l'ERP PESAGE.",
    "INSTALLATION_MISMATCH": "Le jeton a été émis pour une autre installation.",
    "COMPANY_IDENTITY_MISMATCH": "Le jeton a été émis pour une autre société que celle configurée dans l'ERP.",
    "TOKEN_REPLAYED": "Un jeton plus ancien que celui déjà accepté a été refusé.",
    "TOKEN_ISSUED_IN_FUTURE": "Jeton émis dans le futur : vérifiez l'horloge du serveur.",
    "WRONG_TOKEN_KIND": "Type de jeton inattendu.",
    "TOKEN_NOT_NEWER": "Une licence plus récente est déjà installée.",
    "COMPANY_IDENTITY_NOT_CONFIGURED": "Le code société (LICENSING_COMPANY_CODE) ou l'ICE n'est pas configuré.",
    "LICENSING_API_URL_INVALID": "L'adresse du serveur de licences est invalide (HTTPS obligatoire hors localhost).",
    "NO_TRUSTED_KEYS": "Aucune clé publique de l'autorité de licence n'est installée.",
    "TRUSTED_KEYS_INVALID": "Les clés publiques installées sont invalides (une clé privée a peut-être été déposée).",
    "STORAGE_UNAVAILABLE": "La table de licence est absente : appliquez la migration (alembic upgrade head).",
    "INSTALLATION_IDENTITY_CONFLICT": "Conflit d'identité d'installation (base de données ≠ disque). Intervention administrateur requise.",
    "INSTALLATION_IDENTITY_CORRUPT": "Identité d'installation corrompue. Intervention administrateur requise.",
    "INSTALLATION_IDENTITY_STORAGE_ERROR": "Le fichier d'identité d'installation est inaccessible.",
    "AUTHORITY_UNREACHABLE": "Le serveur de licences est injoignable. Vérifiez la connexion Internet.",
    "AUTHORITY_ERROR": "Le serveur de licences a répondu avec une erreur temporaire.",
    "INITIALIZATION_FAILED": "Le module de licence n'a pas pu démarrer.",
}


def reason_message(code: Optional[str]) -> str:
    return REASON_MESSAGES_FR.get(code or "", code or "")


class LicensingOperationError(Exception):
    def __init__(self, http_status: int, reason: str, message: Optional[str] = None) -> None:
        super().__init__(reason)
        self.http_status = http_status
        self.reason = reason
        self.message = message or reason_message(reason) or reason


@dataclass
class _Components:
    store: SqlLicenseStateStore
    installation_id: str
    identity_action: str
    ring: TrustedKeyRing
    verifier: TokenVerifier
    reader: CachedStateReader
    heartbeat: HeartbeatProcessor
    client: LicensingClient


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class LicensingRuntime:
    def __init__(self, engine=None, config: Optional[LicensingConfig] = None) -> None:
        self._engine = engine
        self._config = config
        self._lock = threading.Lock()
        self._initialized = False
        self.config: Optional[LicensingConfig] = None
        self.components: Optional[_Components] = None
        self.store: Optional[SqlLicenseStateStore] = None
        self.installation_id: Optional[str] = None
        self.identity_action: Optional[str] = None
        self.config_error: Optional[str] = None
        self._last_lkgt_tick = 0.0
        self._listener_started = False

    # ------------------------------------------------------------------ init
    def reset(self, config: Optional[LicensingConfig] = None, engine=None) -> None:
        """Re-read configuration and state (used by tests and after an administrator fixes the setup)."""
        with self._lock:
            self._config = config
            if engine is not None:
                self._engine = engine
            self._initialized = False
            self.config = None
            self.components = None
            self.store = None
            self.installation_id = None
            self.identity_action = None
            self.config_error = None
            self._last_lkgt_tick = 0.0

    def ensure_initialized(self) -> None:
        if self._initialized:
            return
        with self._lock:
            if self._initialized:
                return
            try:
                self._initialize()
            except Exception:  # never crash the ERP because of licensing initialization
                logger.exception("Licensing initialization failed")
                self.config_error = self.config_error or "INITIALIZATION_FAILED"
            self._initialized = True

    def _initialize(self) -> None:
        self.config = self._config or load_config()
        cfg = self.config
        if cfg.forced_on_in_production:
            logger.error("LICENSING_ENABLED=false is ignored in production: licensing stays enabled")
        if not cfg.enabled:
            logger.warning("Licensing is DISABLED (development only). All ERP routes are allowed.")
            return

        if self._engine is None:
            from app.db.database import engine as default_engine

            self._engine = default_engine

        # 1. Shared state store (requires the migration)
        try:
            self.store = SqlLicenseStateStore(self._engine)
        except sa.exc.SQLAlchemyError:
            logger.error("Licensing state table unavailable: run 'alembic upgrade head'")
            self.config_error = "STORAGE_UNAVAILABLE"
            return

        # 2. Installation identity (DB + disk). Conflicts/corruption are never auto-resolved.
        try:
            ident = InstallationIdentity(self.store, cfg.installation_id_file).load_or_initialize()
            self.installation_id, self.identity_action = ident.installation_id, ident.action
            logger.info("Installation identity %s (%s)", ident.installation_id, ident.action)
        except sdk_errors.IdentityConflictError:
            logger.critical("Installation identity CONFLICT: licensing halted until an administrator resolves it")
            self.config_error = "INSTALLATION_IDENTITY_CONFLICT"
            return
        except sdk_errors.IdentityCorruptError as exc:
            logger.critical("Installation identity CORRUPT (%s): licensing halted", exc.source)
            self.config_error = "INSTALLATION_IDENTITY_CORRUPT"
            return
        except sdk_errors.IdentityStorageError:
            logger.critical("Installation identity file not accessible: %s", cfg.installation_id_file)
            self.config_error = "INSTALLATION_IDENTITY_STORAGE_ERROR"
            return

        # 3. Trust anchors and company binding
        if not cfg.company_code and not cfg.ice_tax_id:
            self.config_error = "COMPANY_IDENTITY_NOT_CONFIGURED"
            return
        try:
            validate_base_url(cfg.api_url)
        except ValueError:
            self.config_error = "LICENSING_API_URL_INVALID"
            return
        try:
            ring = TrustedKeyRing.from_directory(cfg.trusted_keys_dir)
        except sdk_errors.KeyRingError as exc:
            self.config_error = "NO_TRUSTED_KEYS" if "No trusted public keys" in str(exc) else "TRUSTED_KEYS_INVALID"
            logger.error("Trusted key ring not loaded (%s)", self.config_error)
            return
        except OSError:
            self.config_error = "NO_TRUSTED_KEYS"
            return

        verifier = TokenVerifier(ring, self.installation_id, company_code=cfg.company_code, ice_tax_id=cfg.ice_tax_id)
        reader = CachedStateReader(self.store, ttl_seconds=60)
        self.components = _Components(
            store=self.store,
            installation_id=self.installation_id,
            identity_action=self.identity_action,
            ring=ring,
            verifier=verifier,
            reader=reader,
            heartbeat=HeartbeatProcessor(verifier, self.store, on_state_change=reader.invalidate),
            client=LicensingClient(cfg.api_url, timeout=cfg.http_timeout_seconds),
        )

    # ------------------------------------------------------------------ state
    @property
    def enabled(self) -> bool:
        self.ensure_initialized()
        return bool(self.config and self.config.enabled)

    def current_state(self, now: Optional[datetime] = None) -> LicenseState:
        self.ensure_initialized()
        if not self.enabled:
            return LicenseState(LicenseMode.FULL, "LICENSING_DISABLED")
        if self.config_error or self.components is None:
            return LicenseState(LicenseMode.UNLICENSED, self.config_error or "INITIALIZATION_FAILED")
        c = self.components
        try:
            return evaluate_state(c.reader.get(), c.verifier, now=now)
        except sa.exc.SQLAlchemyError:
            logger.error("Licensing state could not be read from the database")
            return LicenseState(LicenseMode.UNLICENSED, "STORAGE_UNAVAILABLE")

    def tick_clock_marker(self, now: Optional[datetime] = None, min_interval_s: float = 60.0) -> None:
        """Advance last_known_good_time (monotonic in SQL), at most once per minute per worker."""
        if self.components is None:
            return
        mono = time.monotonic()
        if mono - self._last_lkgt_tick < min_interval_s:
            return
        self._last_lkgt_tick = mono
        try:
            self.components.store.advance_last_known_good_time(now or _utcnow())
        except sa.exc.SQLAlchemyError:
            logger.warning("Could not advance the licensing clock marker")

    def invalidate_cache(self) -> None:
        if self.components is not None:
            self.components.reader.invalidate()

    # ------------------------------------------------------------------ authority calls
    def _require_ready(self) -> _Components:
        self.ensure_initialized()
        if not self.enabled:
            raise LicensingOperationError(409, "LICENSING_DISABLED")
        if self.config_error or self.components is None:
            raise LicensingOperationError(409, self.config_error or "INITIALIZATION_FAILED")
        return self.components

    def _telemetry(self) -> Dict[str, Any]:
        hostname = ""
        try:
            hostname = socket.gethostname()[:255]
        except OSError:
            pass
        return {"erp_version": self.config.erp_version[:50], **({"hostname_hint": hostname} if hostname else {})}

    @staticmethod
    def _authority_rejection(status_code: int, body: Optional[Dict[str, Any]]) -> LicensingOperationError:
        """Relay the authority's reason code/message (never the request content)."""
        reason, message = f"AUTHORITY_HTTP_{status_code}", None
        if isinstance(body, dict):
            err = body.get("error") if isinstance(body.get("error"), dict) else {}
            details = err.get("details") if isinstance(err.get("details"), dict) else {}
            reason = str(details.get("reason") or reason)[:64]
            message = details.get("message") or err.get("message")
            if status_code == 422:
                reason, message = "INVALID_REQUEST", "Clé de licence ou données invalides."
        if status_code >= 500:
            return LicensingOperationError(502, "AUTHORITY_ERROR")
        # 400 for every authority refusal (keeps 401/403 semantics for the ERP's own auth)
        return LicensingOperationError(400, reason, str(message)[:500] if message else None)

    def _apply_signed_response(self, c: _Components, status_code: int, body, operation: str) -> Dict[str, Any]:
        if status_code != 200:
            c.store.record_attempt(f"{operation}_REJECTED")
            raise self._authority_rejection(status_code, body)
        result = c.heartbeat.handle_response(status_code, body)
        c.store.record_attempt(f"{operation}_{result.action.value}")
        if result.action == HeartbeatAction.REJECTED_UNTRUSTED_RESPONSE:
            logger.error("SECURITY: %s response rejected by local verification (%s)", operation, result.reason)
            raise LicensingOperationError(400, result.reason)
        if result.action == HeartbeatAction.IGNORED_STALE_RESPONSE:
            # The response was authentic but not newer than the stored token (iat has 1 s resolution).
            # Same license already installed -> idempotent success; another license -> refuse.
            from app.licensing.sdk.pesage_license_client.store import _token_claims

            incoming = str(_token_claims(body.get("signed_entitlement_token")).get("lic_id") or "")
            if not incoming or incoming != (c.store.load().license_id or ""):
                raise LicensingOperationError(409, "TOKEN_NOT_NEWER")
            logger.info("%s: license already installed and up to date", operation)
        if result.action == HeartbeatAction.KEPT_EXISTING_LEASE:
            raise LicensingOperationError(502, "AUTHORITY_ERROR")
        c.reader.invalidate()
        logger.info("%s accepted (%s)", operation, result.action.value)
        return self.details()

    def activate(self, license_key: str) -> Dict[str, Any]:
        c = self._require_ready()
        key = (license_key or "").strip().upper()
        if not (10 <= len(key) <= 64):
            raise LicensingOperationError(400, "INVALID_KEY_FORMAT", "Format de clé de licence invalide.")
        try:
            status_code, body = c.client.activate(key, c.installation_id, **self._telemetry())
        except AuthorityUnreachable as exc:
            c.store.record_attempt("ACTIVATION_UNREACHABLE")
            logger.warning("Licensing authority unreachable during activation (%s)", exc)
            raise LicensingOperationError(503, "AUTHORITY_UNREACHABLE")
        return self._apply_signed_response(c, status_code, body, "ACTIVATION")

    def activate_trial(self, company_name: str, contact_email: Optional[str] = None) -> Dict[str, Any]:
        c = self._require_ready()
        extra = {"contact_email": contact_email} if contact_email else {}
        try:
            status_code, body = c.client.activate_trial(c.installation_id, company_name.strip(), **extra, **self._telemetry())
        except AuthorityUnreachable:
            c.store.record_attempt("TRIAL_UNREACHABLE")
            raise LicensingOperationError(503, "AUTHORITY_UNREACHABLE")
        return self._apply_signed_response(c, status_code, body, "TRIAL")

    def validate_now(self) -> Dict[str, Any]:
        """One validation exchange (24 h heartbeat or manual). Never revokes on network errors."""
        c = self._require_ready()
        stored = c.store.load()
        if not stored.signed_token:
            raise LicensingOperationError(409, "NOT_ACTIVATED")
        try:
            status_code, body = c.client.validate(c.installation_id, stored.signed_token, **self._telemetry())
        except AuthorityUnreachable as exc:
            result = c.heartbeat.handle_network_failure(str(exc))
            c.store.record_attempt("NETWORK_UNREACHABLE")
            return {"action": result.action.value, "reason": "AUTHORITY_UNREACHABLE", "message": reason_message("AUTHORITY_UNREACHABLE")}
        result = c.heartbeat.handle_response(status_code, body)
        label = result.action.value if status_code == 200 else f"HTTP_{status_code}_{result.action.value}"
        c.store.record_attempt(label)
        c.reader.invalidate()
        if result.action == HeartbeatAction.REJECTED_UNTRUSTED_RESPONSE:
            logger.error("SECURITY: validation response rejected (%s)", result.reason)
        return {"action": result.action.value, "reason": result.reason, "message": reason_message(result.reason)}

    def import_offline_bundle(self, bundle_token: str) -> Dict[str, Any]:
        c = self._require_ready()
        try:
            c.heartbeat.import_offline_bundle(bundle_token.strip())
        except sdk_errors.LicenseVerificationError as exc:
            c.store.record_attempt("OFFLINE_BUNDLE_REJECTED")
            raise LicensingOperationError(400, exc.code)
        c.store.record_attempt("OFFLINE_BUNDLE_IMPORTED")
        c.reader.invalidate()
        return self.details()

    # ------------------------------------------------------------------ views (never the token)
    def public_status(self) -> Dict[str, Any]:
        state = self.current_state()
        ent = state.entitlement
        last_at, last_result = (None, None)
        if self.components is not None:
            try:
                last_at, last_result = self.components.store.load_attempt()
            except sa.exc.SQLAlchemyError:
                pass
        now = _utcnow()
        return {
            "licensing_enabled": self.enabled,
            "mode": state.mode.value,
            "reason": state.reason,
            "message": reason_message(state.reason),
            "can_read": state.can_read,
            "can_write": state.can_write,
            "activated": ent is not None,
            "license_status": ent.status if ent else None,
            "license_type": (ent.claims.get("type") if ent else None),
            "expires_at": state.expires_at,
            "lease_until": state.lease_until,
            "lease_seconds_left": int(state.time_left(now).total_seconds()) if state.lease_until else None,
            "offline_bundle": state.offline_bundle,
            "last_attempt_at": last_at,
            "last_attempt_result": last_result,
            "authority_unreachable": bool(last_result and last_result.endswith("UNREACHABLE")),
            "support_contact": self.config.support_contact if self.config else "",
        }

    def details(self) -> Dict[str, Any]:
        status = self.public_status()
        state = self.current_state()
        ent = state.entitlement
        stored = None
        if self.components is not None:
            try:
                stored = self.components.store.load()
            except sa.exc.SQLAlchemyError:
                stored = None
        claims = ent.claims if ent else {}
        trusted = {}
        if self.components is not None:
            trusted = self.components.ring.fingerprints()
        status.update(
            {
                "installation_id": self.installation_id,
                "installation_identity": self.identity_action,
                "license_id": claims.get("lic_id"),
                "customer": claims.get("company"),
                "company_code": claims.get("company_code"),
                "ice_tax_id": claims.get("ice_tax_id"),
                "issued_at": ent.issued_at if ent else None,
                "token_version": ent.version if ent else None,
                "token_kid": ent.kid if ent else None,
                "max_installations": claims.get("max_inst"),
                "features": claims.get("features") or {},
                "last_validated_at": stored.last_validated_at if stored else None,
                "last_known_good_time": stored.last_known_good_time if stored else None,
                "configured_company_code": self.config.company_code if self.config else None,
                "configured_ice_tax_id": self.config.ice_tax_id if self.config else None,
                "authority_url": self.config.api_url if self.config else None,
                "trusted_keys": [{"kid": k, "fingerprint_sha256": v} for k, v in trusted.items()],
                "token_sha256_prefix": (
                    hashlib.sha256(stored.signed_token.encode()).hexdigest()[:12] if stored and stored.signed_token else None
                ),
            }
        )
        return status

    # ------------------------------------------------------------------ background work
    def _validation_due(self, now: datetime) -> bool:
        c = self.components
        if c is None:
            return False
        stored = c.store.load()
        if not stored.signed_token:
            return False
        last_at, last_result = c.store.load_attempt()
        if last_at is None:
            return True
        ok = bool(last_result) and any(s in last_result for s in ("LEASE_EXTENDED", "STATUS_CHANGE_APPLIED", "IGNORED_STALE"))
        wait = timedelta(hours=self.config.validation_interval_hours) if ok else timedelta(minutes=self.config.retry_interval_minutes)
        return now - last_at >= wait

    def run_periodic_validation_once(self, now: Optional[datetime] = None) -> Optional[Dict[str, Any]]:
        """Called by the background loop; one worker at a time on PostgreSQL (advisory lock)."""
        if self.components is None or self.config_error:
            return None
        now = now or _utcnow()
        if not self._validation_due(now):
            return None
        engine = self.components.store.engine
        if engine.dialect.name == "postgresql":
            with engine.connect() as conn:
                if not conn.execute(sa.text("SELECT pg_try_advisory_lock(:k)"), {"k": ADVISORY_LOCK_KEY}).scalar():
                    return None
                try:
                    return self.validate_now() if self._validation_due(now) else None
                finally:
                    conn.execute(sa.text("SELECT pg_advisory_unlock(:k)"), {"k": ADVISORY_LOCK_KEY})
        return self.validate_now()

    async def background_loop(self, tick_seconds: float = 60.0) -> None:
        await asyncio.sleep(5)
        while True:
            try:
                self.ensure_initialized()
                self.tick_clock_marker(min_interval_s=0)
                await asyncio.to_thread(self.run_periodic_validation_once)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Licensing background tick failed")
            await asyncio.sleep(tick_seconds)

    def start_listener(self) -> None:
        """PostgreSQL LISTEN pesage_license_state on a dedicated autocommit connection (ERP_LISTEN_NOTIFY.md §3)."""
        if self._listener_started or self.components is None:
            return
        engine = self.components.store.engine
        if engine.dialect.name != "postgresql":
            return
        self._listener_started = True
        threading.Thread(target=self._listen_forever, name="licensing-listen", daemon=True).start()

    def _listen_forever(self) -> None:
        try:
            import psycopg2  # driver already used by the ERP for PostgreSQL
        except ImportError:
            logger.warning("psycopg2 not available: relying on the 60 s cache TTL only")
            return
        url = self.components.store.engine.url.set(drivername="postgresql")
        dsn = url.render_as_string(hide_password=False)
        while True:
            conn = None
            try:
                conn = psycopg2.connect(dsn)
                conn.set_session(autocommit=True)
                with conn.cursor() as cur:
                    cur.execute("LISTEN pesage_license_state;")
                self.invalidate_cache()  # notifications may have been missed while disconnected
                while True:
                    if select.select([conn], [], [], 30) == ([], [], []):
                        continue
                    conn.poll()
                    if conn.notifies:
                        conn.notifies.clear()
                        self.invalidate_cache()
            except Exception as exc:  # reconnect after any failure
                logger.warning("Licensing LISTEN connection lost (%s); reconnecting", exc.__class__.__name__)
                time.sleep(5)
            finally:
                if conn is not None:
                    try:
                        conn.close()
                    except Exception:
                        pass


runtime = LicensingRuntime()
