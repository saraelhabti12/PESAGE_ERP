"""Request schemas of the ERP licensing endpoints. Responses never contain the token or the license key."""
from typing import Optional

from pydantic import BaseModel, Field


class LicenseActivateRequest(BaseModel):
    license_key: str = Field(..., min_length=10, max_length=64)


class TrialActivateRequest(BaseModel):
    company_name: str = Field(..., min_length=2, max_length=255)
    contact_email: Optional[str] = Field(None, max_length=255)


class OfflineBundleRequest(BaseModel):
    # Content of the .peslic file produced by the publisher (signed JWS)
    bundle: str = Field(..., min_length=20, max_length=16384)
