"""Licensing configuration, read from the ERP settings (apps/backend/.env)."""
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from app.core.config import settings

BACKEND_DIR = Path(__file__).resolve().parents[2]  # apps/backend


def _resolve(path_value: str) -> Path:
    path = Path(path_value)
    return path if path.is_absolute() else (BACKEND_DIR / path)


@dataclass(frozen=True)
class LicensingConfig:
    enabled: bool
    forced_on_in_production: bool
    api_url: str
    trusted_keys_dir: Path
    company_code: Optional[str]
    ice_tax_id: Optional[str]
    installation_id_file: Path
    validation_interval_hours: int
    retry_interval_minutes: int
    http_timeout_seconds: float
    support_contact: str
    erp_version: str


def load_config() -> LicensingConfig:
    production = str(settings.ENVIRONMENT).lower() == "production"
    requested = bool(settings.LICENSING_ENABLED)
    return LicensingConfig(
        # Licensing can never be switched off in production.
        enabled=requested or production,
        forced_on_in_production=production and not requested,
        api_url=(settings.LICENSING_API_URL or "").strip(),
        trusted_keys_dir=_resolve(settings.LICENSING_TRUSTED_KEYS_DIR),
        company_code=(settings.LICENSING_COMPANY_CODE or "").strip() or None,
        ice_tax_id=(settings.LICENSING_ICE_TAX_ID or "").strip() or None,
        installation_id_file=_resolve(settings.LICENSING_INSTALLATION_ID_FILE),
        validation_interval_hours=max(1, int(settings.LICENSING_VALIDATION_INTERVAL_HOURS)),
        retry_interval_minutes=max(5, int(settings.LICENSING_RETRY_INTERVAL_MINUTES)),
        http_timeout_seconds=max(3.0, float(settings.LICENSING_HTTP_TIMEOUT_SECONDS)),
        support_contact=(settings.LICENSING_SUPPORT_CONTACT or "").strip(),
        erp_version=str(settings.APP_VERSION),
    )
