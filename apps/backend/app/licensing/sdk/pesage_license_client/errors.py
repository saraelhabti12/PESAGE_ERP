"""Exception hierarchy of the PESAGE licensing client SDK."""


class LicenseError(Exception):
    """Base class for every licensing error raised by this SDK."""

    code = "LICENSE_ERROR"


class LicenseVerificationError(LicenseError):
    """A token failed verification and MUST NOT be trusted."""

    code = "TOKEN_INVALID"


class MalformedTokenError(LicenseVerificationError):
    code = "TOKEN_MALFORMED"


class UntrustedKeyError(LicenseVerificationError):
    code = "UNTRUSTED_SIGNING_KEY"


class SignatureError(LicenseVerificationError):
    code = "INVALID_SIGNATURE"


class IssuerMismatchError(LicenseVerificationError):
    code = "INVALID_ISSUER"


class AudienceMismatchError(LicenseVerificationError):
    code = "INVALID_AUDIENCE"


class InstallationMismatchError(LicenseVerificationError):
    code = "INSTALLATION_MISMATCH"


class CompanyIdentityMismatchError(LicenseVerificationError):
    code = "COMPANY_IDENTITY_MISMATCH"


class TokenReplayError(LicenseVerificationError):
    code = "TOKEN_REPLAYED"


class ClockSkewError(LicenseVerificationError):
    code = "TOKEN_ISSUED_IN_FUTURE"


class TokenKindError(LicenseVerificationError):
    code = "WRONG_TOKEN_KIND"


class LicenseInactiveError(LicenseVerificationError):
    """Valid signature, but the authority says the license is not ACTIVE."""

    code = "LICENSE_NOT_ACTIVE"


class LeaseExpiredError(LicenseVerificationError):
    code = "LEASE_EXPIRED"


class ContractExpiredError(LicenseVerificationError):
    code = "CONTRACT_EXPIRED"


class BundleExpiredError(LicenseVerificationError):
    code = "OFFLINE_BUNDLE_EXPIRED"


class ClockTamperingDetectedError(LicenseError):
    code = "CLOCK_TAMPERING_DETECTED"


class IdentityConflictError(LicenseError):
    """Database and disk hold DIFFERENT installation IDs. Startup must halt."""

    code = "INSTALLATION_IDENTITY_CONFLICT"


class IdentityCorruptError(LicenseError):
    """
    A stored installation ID exists but is not a valid canonical UUID
    (empty file, whitespace, junk, nil UUID...). `source` is "disk" or "database".
    Startup must halt; the value is never replaced automatically.
    """

    code = "INSTALLATION_IDENTITY_CORRUPT"

    def __init__(self, message: str, source: str = "disk") -> None:
        super().__init__(message)
        self.source = source


class IdentityStorageError(LicenseError):
    """The identity file location cannot be read or written (permissions, directory, I/O)."""

    code = "INSTALLATION_IDENTITY_STORAGE_ERROR"


class KeyRingError(LicenseError):
    code = "KEY_RING_ERROR"
