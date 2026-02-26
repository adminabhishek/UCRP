"""
app/api/v1/routes/users.py
----------------------------
User management endpoints (admin operations).

Routes:
  GET    /users              List users (admin only)
  GET    /users/{id}         Get user by ID
  PATCH  /users/{id}         Update user profile
  DELETE /users/{id}         Deactivate user (soft delete, super_admin)
  POST   /users/staff        Create staff account (dept_admin / super_admin)
  PATCH  /users/{id}/password Change own password
"""

from datetime import datetime, timezone
from typing import List, Optional

from bson import ObjectId
from fastapi import APIRouter, Depends, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.api.v1.deps import get_current_dept_admin, get_current_super_admin, require_active_user
from app.core.enums import UserRole
from app.core.exceptions import (
    AlreadyExistsException, BadRequestException, NotFoundException, PermissionDeniedException,
)
from app.core.security import hash_password, verify_password
from app.db.database import get_db
from app.models.user import PasswordChange, PyObjectId, UserCreate, UserInDB, UserResponse, UserUpdate

router = APIRouter(prefix="/users", tags=["Users"])


def _safe_user_doc(doc: dict) -> dict:
    doc.pop("hashed_password", None)
    for field in ["_id", "state_id", "city_id", "department_id"]:
        if doc.get(field) is not None:
            doc[field] = str(doc[field])
    return doc


# ── List Users ────────────────────────────────────────────────────────────────

@router.get("", response_model=List[UserResponse], summary="List users (admin only)")
async def list_users(
    role: Optional[UserRole] = Query(default=None),
    department_id: Optional[str] = Query(default=None),
    is_active: Optional[bool] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: UserInDB = Depends(get_current_dept_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> List[UserResponse]:
    query: dict = {}
    if current_user.role == UserRole.DEPARTMENT_ADMIN:
        query["department_id"] = ObjectId(current_user.department_id)
    else:
        if department_id and ObjectId.is_valid(department_id):
            query["department_id"] = ObjectId(department_id)
    if role:
        query["role"] = role.value
    if is_active is not None:
        query["is_active"] = is_active

    skip = (page - 1) * page_size
    cursor = (
        db.users
        .find(query, {"hashed_password": 0})
        .sort("full_name", 1)
        .skip(skip)
        .limit(page_size)
    )
    docs = await cursor.to_list(length=page_size)
    return [UserResponse(**_safe_user_doc(doc)) for doc in docs]


# ── Get User by ID ────────────────────────────────────────────────────────────

@router.get("/{user_id}", response_model=UserResponse, summary="Get user by ID")
async def get_user(
    user_id: str,
    current_user: UserInDB = Depends(require_active_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> UserResponse:
    if not ObjectId.is_valid(user_id):
        raise NotFoundException("User")
    if current_user.role == UserRole.CITIZEN and str(current_user.id) != user_id:
        raise PermissionDeniedException("You can only view your own profile.")
    doc = await db.users.find_one({"_id": ObjectId(user_id)}, {"hashed_password": 0})
    if not doc:
        raise NotFoundException("User")
    return UserResponse(**_safe_user_doc(doc))


# ── Update User Profile ───────────────────────────────────────────────────────

@router.patch("/{user_id}", response_model=UserResponse, summary="Update user profile")
async def update_user(
    user_id: str,
    payload: UserUpdate,
    current_user: UserInDB = Depends(require_active_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> UserResponse:
    if not ObjectId.is_valid(user_id):
        raise NotFoundException("User")

    is_self = str(current_user.id) == user_id
    is_admin = current_user.role in (UserRole.DEPARTMENT_ADMIN, UserRole.SUPER_ADMIN)
    if not is_self and not is_admin:
        raise PermissionDeniedException("You can only update your own profile.")

    update_data = payload.model_dump(exclude_unset=True)
    if "is_active" in update_data and current_user.role != UserRole.SUPER_ADMIN:
        raise PermissionDeniedException("Only super admins can activate/deactivate users.")
    if "department_id" in update_data and current_user.role != UserRole.SUPER_ADMIN:
        raise PermissionDeniedException("Only super admins can reassign department.")
    if not update_data:
        raise BadRequestException("No update fields provided.")
    if "address" in update_data and update_data["address"]:
        if hasattr(update_data["address"], "model_dump"):
            update_data["address"] = update_data["address"].model_dump()

    update_data["updated_at"] = datetime.now(timezone.utc)
    result = await db.users.find_one_and_update(
        {"_id": ObjectId(user_id)},
        {"$set": update_data},
        return_document=True,
        projection={"hashed_password": 0},
    )
    if not result:
        raise NotFoundException("User")
    return UserResponse(**_safe_user_doc(result))


# ── Deactivate User (Soft Delete) ─────────────────────────────────────────────

@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Deactivate a user account (soft delete, super_admin only)",
)
async def deactivate_user(
    user_id: str,
    _: UserInDB = Depends(get_current_super_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    if not ObjectId.is_valid(user_id):
        raise NotFoundException("User")
    result = await db.users.update_one(
        {"_id": ObjectId(user_id)},
        {"$set": {"is_active": False, "updated_at": datetime.now(timezone.utc)}},
    )
    if result.matched_count == 0:
        raise NotFoundException("User")


# ── Create Staff Account ──────────────────────────────────────────────────────

@router.post(
    "/staff",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a staff account (dept_admin / super_admin)",
)
async def create_staff(
    payload: UserCreate,
    current_user: UserInDB = Depends(get_current_dept_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> UserResponse:
    from app.services.auth_service import AuthService
    if payload.role not in (UserRole.DEPARTMENT_OFFICER, UserRole.DEPARTMENT_ADMIN):
        raise BadRequestException("This endpoint is for staff accounts only.")
    if current_user.role == UserRole.DEPARTMENT_ADMIN:
        if str(current_user.department_id) != str(payload.department_id):
            raise PermissionDeniedException("You can only create staff for your own department.")
    service = AuthService(db)
    return await service.register_user(payload)


# ── Change Password ───────────────────────────────────────────────────────────

@router.patch(
    "/{user_id}/password",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Change own password",
)
async def change_password(
    user_id: str,
    payload: PasswordChange,
    current_user: UserInDB = Depends(require_active_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> None:
    if str(current_user.id) != user_id:
        raise PermissionDeniedException("You can only change your own password.")
    user_doc = await db.users.find_one({"_id": ObjectId(user_id)})
    if not user_doc:
        raise NotFoundException("User")
    if not verify_password(payload.current_password, user_doc["hashed_password"]):
        raise BadRequestException("Current password is incorrect.")
    await db.users.update_one(
        {"_id": ObjectId(user_id)},
        {"$set": {
            "hashed_password": hash_password(payload.new_password),
            "updated_at": datetime.now(timezone.utc),
        }},
    )
