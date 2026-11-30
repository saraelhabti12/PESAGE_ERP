"""
ERP licensing endpoints used by the ERP frontend (never by the Licensing Authority).

All routes are EXEMPT_LIFECYCLE in the licensing middleware, so they stay reachable
when the ERP is unlicensed or read-only. Activation, validation and details require
an administrator (ADMIN role or `settings.manage`).
"""
from fastapi import APIRouter, Depends, HTTPException

from app.licensing.licensing_schemas import LicenseActivateRequest, OfflineBundleRequest, TrialActivateRequest
from app.licensing.licensing_service import LicensingOperationError, runtime
from app.models.user_model import User
from app.security.deps import require_permission

router = APIRouter(prefix="/license", tags=["Licence"])

admin_only = require_permission("settings.manage")


def _raise(exc: LicensingOperationError):
    raise HTTPException(status_code=exc.http_status, detail={"message": exc.message, "reason": exc.reason})


@router.get("/status")
def license_status():
    """Public summary (no customer identity, no installation id, no token): drives the activation redirect and banners."""
    return runtime.public_status()


@router.get("/details")
def license_details(current_user: User = Depends(admin_only)):
    return runtime.details()


@router.post("/activate")
def activate_license(data: LicenseActivateRequest, current_user: User = Depends(admin_only)):
    try:
        return runtime.activate(data.license_key)
    except LicensingOperationError as exc:
        _raise(exc)


@router.post("/trial")
def activate_trial(data: TrialActivateRequest, current_user: User = Depends(admin_only)):
    try:
        return runtime.activate_trial(data.company_name, data.contact_email)
    except LicensingOperationError as exc:
        _raise(exc)


@router.post("/validate")
def validate_license(current_user: User = Depends(admin_only)):
    try:
        result = runtime.validate_now()
    except LicensingOperationError as exc:
        _raise(exc)
    return {"result": result, "status": runtime.details()}


@router.post("/offline-bundle")
def import_offline_bundle(data: OfflineBundleRequest, current_user: User = Depends(admin_only)):
    try:
        return runtime.import_offline_bundle(data.bundle)
    except LicensingOperationError as exc:
        _raise(exc)
