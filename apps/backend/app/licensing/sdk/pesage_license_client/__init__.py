"""
PESAGE licensing client SDK (reference implementation for the ERP backend).

Only depends on `cryptography` and the Python standard library. Contains NO
private key material and never needs any: verification uses public keys pinned
in the ERP release.
"""
from .errors import *  # noqa: F401,F403
from .heartbeat import HeartbeatAction, HeartbeatProcessor, HeartbeatResult
from .identity import IdentityResult, InstallationIdentity, parse_installation_id
from .keyring import TrustedKeyRing, fingerprint
from .policy import ActionClass, Decision, LicensingMiddleware, RoutePolicy, background_job_allowed, decide
from .state import LicenseMode, LicenseState, evaluate_state
from .store import CachedStateReader, LicenseStateStore, SqliteLicenseStateStore, StoredLicenseState
from .verifier import AUDIENCE, ISSUER, MAX_ONLINE_LEASE, TokenVerifier, VerifiedEntitlement

__version__ = "1.1.1"
