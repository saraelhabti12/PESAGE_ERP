from typing import Callable, Set
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session, joinedload

from app.db.database import get_db
from app.models.user_model import User
from app.models.role_model import Role
from app.models.permission_model import Permission
from app.security.jwt import decode_token

security = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
) -> User:
    """Dependency that verifies the JWT access token and returns the active User."""
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    token = credentials.credentials
    try:
        payload = decode_token(token)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    token_type = payload.get("type")
    if token_type != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    user_id_str = payload.get("sub")
    if not user_id_str:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token payload missing subject identifier",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    try:
        user_id = int(user_id_str)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid subject identifier format",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Query user with roles and permissions loaded
    user = (
        db.query(User)
        .options(
            joinedload(User.roles).joinedload(Role.permissions)
        )
        .filter(User.id == user_id)
        .first()
    )

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User specified in token does not exist",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


def require_permission(permission_code: str) -> Callable:
    """Dependency factory enforcing RBAC permission checks."""
    def permission_checker(current_user: User = Depends(get_current_user)) -> User:
        # ADMIN role automatically bypasses individual permission checks
        role_names = {role.name for role in current_user.roles}
        if "ADMIN" in role_names:
            return current_user

        # Collect all permissions associated with the user's assigned roles
        user_permissions: Set[str] = set()
        for role in current_user.roles:
            for perm in role.permissions:
                user_permissions.add(perm.code)

        if permission_code in user_permissions:
            return current_user

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission denied",
        )

    return permission_checker


def require_any_permission(*permission_codes: str) -> Callable:
    """Dependency factory enforcing that user has at least one of the specified permissions."""
    def permission_checker(current_user: User = Depends(get_current_user)) -> User:
        role_names = {role.name for role in current_user.roles}
        if "ADMIN" in role_names:
            return current_user

        user_permissions: Set[str] = set()
        for role in current_user.roles:
            for perm in role.permissions:
                user_permissions.add(perm.code)

        if any(code in user_permissions for code in permission_codes):
            return current_user

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission denied",
        )

    return permission_checker



# ---------------------------------------------------------------------------
# Non-raising helpers (same rules as require_permission / require_any_permission)
# Used to scope responses (dashboard sections, planning events) per account.
# ---------------------------------------------------------------------------
def is_admin_user(user: User) -> bool:
    """True when the user holds the ADMIN role (bypasses permission checks)."""
    return any(role.name == "ADMIN" for role in user.roles)


def user_has_any_permission(user: User, *permission_codes: str) -> bool:
    """Non-raising equivalent of `require_any_permission` (ADMIN always True)."""
    if is_admin_user(user):
        return True
    codes: Set[str] = {perm.code for role in user.roles for perm in role.permissions}
    return any(code in codes for code in permission_codes)
