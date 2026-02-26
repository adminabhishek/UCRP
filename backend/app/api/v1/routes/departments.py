"""
app/api/v1/routes/departments.py
----------------------------------
Department management endpoints.

Routes:
  GET    /departments               List all departments (filtered)
  GET    /departments/{id}          Get single department
  POST   /departments               Create department (super_admin only)
  PATCH  /departments/{id}          Update department (super_admin only)
  GET    /departments/{id}/officers List officers in a department
"""

from datetime import datetime, timezone
from typing import List, Optional

from bson import ObjectId
from fastapi import APIRouter, Depends, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pydantic import BaseModel, EmailStr, Field

from app.api.v1.deps import get_current_dept_admin, get_current_super_admin, require_active_user
from app.core.enums import ComplaintCategory, DepartmentStatus, UserRole
from app.core.exceptions import (
    AlreadyExistsException, BadRequestException, NotFoundException, PermissionDeniedException,
)
from app.db.database import get_db
from app.models.user import PyObjectId, UserInDB, UserResponse

router = APIRouter(prefix="/departments", tags=["Departments"])


# ── Local schemas ─────────────────────────────────────────────────────────────

class DepartmentResponse(BaseModel):
    id: Optional[PyObjectId] = Field(default=None, alias="_id")
    name: str
    category: ComplaintCategory
    state_id: PyObjectId
    city_id: Optional[PyObjectId] = None
    description: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    sla_hours: int
    status: DepartmentStatus

    model_config = {"populate_by_name": True, "from_attributes": True}


class DepartmentCreate(BaseModel):
    name: str = Field(..., min_length=5, max_length=200)
    category: ComplaintCategory
    state_id: PyObjectId
    city_id: Optional[PyObjectId] = None
    description: Optional[str] = None
    contact_email: Optional[EmailStr] = None
    contact_phone: Optional[str] = None
    sla_hours: int = Field(default=72, ge=1, le=720)


class DepartmentUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    contact_email: Optional[EmailStr] = None
    contact_phone: Optional[str] = None
    sla_hours: Optional[int] = Field(default=None, ge=1, le=720)
    status: Optional[DepartmentStatus] = None


def _stringify_dept(doc: dict) -> dict:
    result = dict(doc)
    for field in ["_id", "state_id", "city_id"]:
        if result.get(field) is not None:
            result[field] = str(result[field])
    return result


# ── List Departments ──────────────────────────────────────────────────────────

@router.get("", response_model=List[DepartmentResponse], summary="List departments")
async def list_departments(
    state_id: Optional[str] = Query(default=None),
    city_id: Optional[str] = Query(default=None),
    category: Optional[ComplaintCategory] = Query(default=None),
    dept_status: Optional[DepartmentStatus] = Query(default=None, alias="status"),
    current_user: UserInDB = Depends(require_active_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> List[DepartmentResponse]:
    query: dict = {}
    if current_user.role in (UserRole.DEPARTMENT_OFFICER, UserRole.DEPARTMENT_ADMIN):
        query["_id"] = ObjectId(current_user.department_id)
    else:
        if state_id and ObjectId.is_valid(state_id):
            query["state_id"] = ObjectId(state_id)
        if city_id and ObjectId.is_valid(city_id):
            query["city_id"] = ObjectId(city_id)
        if category:
            query["category"] = category.value
    if dept_status:
        query["status"] = dept_status.value

    cursor = db.departments.find(query).sort("name", 1)
    docs = await cursor.to_list(length=500)
    return [DepartmentResponse(**_stringify_dept(doc)) for doc in docs]


# ── Get Single Department ─────────────────────────────────────────────────────

@router.get("/{department_id}", response_model=DepartmentResponse, summary="Get department by ID")
async def get_department(
    department_id: str,
    current_user: UserInDB = Depends(require_active_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> DepartmentResponse:
    if not ObjectId.is_valid(department_id):
        raise NotFoundException("Department")
    if current_user.role in (UserRole.DEPARTMENT_OFFICER, UserRole.DEPARTMENT_ADMIN):
        if str(current_user.department_id) != department_id:
            raise PermissionDeniedException("You can only view your own department.")
    doc = await db.departments.find_one({"_id": ObjectId(department_id)})
    if not doc:
        raise NotFoundException("Department")
    return DepartmentResponse(**_stringify_dept(doc))


# ── Create Department ─────────────────────────────────────────────────────────

@router.post(
    "", response_model=DepartmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new department (super_admin only)",
)
async def create_department(
    payload: DepartmentCreate,
    _: UserInDB = Depends(get_current_super_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> DepartmentResponse:
    if not await db.states.find_one({"_id": ObjectId(payload.state_id)}):
        raise NotFoundException("State")
    if payload.city_id:
        if not await db.cities.find_one({"_id": ObjectId(payload.city_id)}):
            raise NotFoundException("City")
    existing = await db.departments.find_one({
        "city_id": ObjectId(payload.city_id) if payload.city_id else None,
        "category": payload.category.value,
    })
    if existing:
        raise AlreadyExistsException(f"Department for category '{payload.category.value}' in this city")

    now = datetime.now(timezone.utc)
    doc = {
        "_id": ObjectId(),
        "name": payload.name,
        "category": payload.category.value,
        "state_id": ObjectId(payload.state_id),
        "city_id": ObjectId(payload.city_id) if payload.city_id else None,
        "description": payload.description,
        "contact_email": str(payload.contact_email) if payload.contact_email else None,
        "contact_phone": payload.contact_phone,
        "sla_hours": payload.sla_hours,
        "status": DepartmentStatus.ACTIVE.value,
        "created_at": now,
        "updated_at": now,
    }
    await db.departments.insert_one(doc)
    return DepartmentResponse(**_stringify_dept(doc))


# ── Update Department ─────────────────────────────────────────────────────────

@router.patch("/{department_id}", response_model=DepartmentResponse, summary="Update department (super_admin only)")
async def update_department(
    department_id: str,
    payload: DepartmentUpdate,
    _: UserInDB = Depends(get_current_super_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> DepartmentResponse:
    if not ObjectId.is_valid(department_id):
        raise NotFoundException("Department")
    update_data = payload.model_dump(exclude_unset=True)
    if not update_data:
        raise BadRequestException("No update fields provided.")
    if "status" in update_data and isinstance(update_data["status"], DepartmentStatus):
        update_data["status"] = update_data["status"].value
    update_data["updated_at"] = datetime.now(timezone.utc)
    result = await db.departments.find_one_and_update(
        {"_id": ObjectId(department_id)},
        {"$set": update_data},
        return_document=True,
    )
    if not result:
        raise NotFoundException("Department")
    return DepartmentResponse(**_stringify_dept(result))


# ── List Officers in Department ───────────────────────────────────────────────

@router.get("/{department_id}/officers", response_model=List[UserResponse], summary="List officers in a department")
async def list_officers(
    department_id: str,
    current_user: UserInDB = Depends(get_current_dept_admin),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> List[UserResponse]:
    if not ObjectId.is_valid(department_id):
        raise NotFoundException("Department")
    if current_user.role == UserRole.DEPARTMENT_ADMIN:
        if str(current_user.department_id) != department_id:
            raise PermissionDeniedException("You can only view your own department's officers.")

    cursor = db.users.find(
        {"department_id": ObjectId(department_id), "is_active": True},
        {"hashed_password": 0},
    ).sort("full_name", 1)
    docs = await cursor.to_list(length=200)
    result = []
    for doc in docs:
        for field in ["_id", "state_id", "city_id", "department_id"]:
            if doc.get(field) is not None:
                doc[field] = str(doc[field])
        result.append(UserResponse(**doc))
    return result
