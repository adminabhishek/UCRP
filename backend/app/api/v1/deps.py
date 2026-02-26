from datetime import datetime, timezone
from typing import Optional

from bson import ObjectId
from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.enums import UserRole
from app.core.exceptions import (
    CredentialsException,
    InactiveUserException,
    PermissionDeniedException,
)
from app.core.logging import get_logger
from app.core.security import decode_token
from app.db.database import get_db
from app.models.user import UserInDB

logger = get_logger(__name__)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> UserInDB:
    payload = decode_token(token)

    if payload is None:
        raise CredentialsException("Token is invalid or has expired.")

    if payload.get("type") != "access":
        raise CredentialsException("Invalid token type.")

    user_id: Optional[str] = payload.get("sub")
    if not user_id:
        raise CredentialsException("Token missing subject claim.")

    if not ObjectId.is_valid(user_id):
        raise CredentialsException("Invalid user ID in token.")

    user_doc = await db.users.find_one({"_id": ObjectId(user_id)})
    if user_doc is None:
        raise CredentialsException("User not found.")

    try:
        await db.users.update_one(
            {"_id": ObjectId(user_id)},
            {"$set": {"last_login": datetime.now(timezone.utc)}},
        )
    except Exception:
        logger.exception("Failed to update last_login", extra={"user_id": user_id})

    return UserInDB(**user_doc)


async def require_active_user(
    current_user: UserInDB = Depends(get_current_user),
) -> UserInDB:
    if not current_user.is_active:
        raise InactiveUserException()
    return current_user


def require_roles(*roles: UserRole):
    allowed = set(roles)

    async def role_checker(
        current_user: UserInDB = Depends(require_active_user),
    ) -> UserInDB:
        if current_user.role not in allowed:
            raise PermissionDeniedException(
                f"Required role(s): {', '.join(r.value for r in allowed)}. "
                f"Your role: {current_user.role.value}"
            )
        return current_user

    return role_checker


get_active_user = require_active_user

get_current_citizen = require_roles(
    UserRole.CITIZEN,
    UserRole.DEPARTMENT_OFFICER,
    UserRole.DEPARTMENT_ADMIN,
    UserRole.SUPER_ADMIN,
)

get_current_officer = require_roles(
    UserRole.DEPARTMENT_OFFICER,
    UserRole.DEPARTMENT_ADMIN,
    UserRole.SUPER_ADMIN,
)

get_current_dept_admin = require_roles(
    UserRole.DEPARTMENT_ADMIN,
    UserRole.SUPER_ADMIN,
)

get_current_super_admin = require_roles(UserRole.SUPER_ADMIN)


def check_department_access(user: UserInDB, department_id: str) -> None:
    if user.role == UserRole.SUPER_ADMIN:
        return
    if user.role in (UserRole.DEPARTMENT_OFFICER, UserRole.DEPARTMENT_ADMIN):
        if str(user.department_id) != department_id:
            raise PermissionDeniedException(
                "You can only access complaints in your own department."
            )
