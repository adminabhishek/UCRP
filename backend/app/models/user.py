"""
app/models/user.py
-------------------
Pydantic models for the User entity.
"""

from datetime import datetime
from typing import Any, Optional

from bson import ObjectId
from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.core.enums import UserRole


# ── ObjectId serialisation helper ────────────────────────────────────────────

class PyObjectId(str):
    """Custom Pydantic type for MongoDB ObjectId. Always serialises to a plain string."""

    @classmethod
    def __get_validators__(cls):
        yield cls.validate

    @classmethod
    def validate(cls, v: Any) -> str:
        if isinstance(v, ObjectId):
            return str(v)
        if isinstance(v, str) and ObjectId.is_valid(v):
            return v
        raise ValueError(f"Invalid ObjectId: {v!r}")

    @classmethod
    def __get_pydantic_core_schema__(cls, source_type, handler):
        from pydantic_core import core_schema
        return core_schema.no_info_after_validator_function(
            cls.validate,
            core_schema.union_schema(
                [
                    core_schema.str_schema(),
                    core_schema.is_instance_schema(ObjectId),
                ]
            ),
            serialization=core_schema.to_string_ser_schema(),
        )

    @classmethod
    def __get_pydantic_json_schema__(cls, _core_schema, handler):
        from pydantic_core import core_schema

        schema = handler(core_schema.str_schema())
        schema.update(
            {
                "type": "string",
                "pattern": "^[0-9a-fA-F]{24}$",
                "examples": ["507f1f77bcf86cd799439011"],
            }
        )
        return schema


# ── Address sub-model ─────────────────────────────────────────────────────────

class AddressSchema(BaseModel):
    street: Optional[str] = None
    city_name: Optional[str] = None
    pincode: Optional[str] = None

    model_config = {"from_attributes": True}


# ── Base ──────────────────────────────────────────────────────────────────────

class UserBase(BaseModel):
    """Fields shared across all User schemas. No passwords here."""
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=100)
    phone: Optional[str] = Field(
        default=None,
        pattern=r"^\+?[1-9]\d{9,14}$",
        description="Phone number with country code, e.g. +919876543210",
    )
    role: UserRole = UserRole.CITIZEN
    is_active: bool = True
    is_verified: bool = False

    # Tenant bindings
    state_id: Optional[PyObjectId] = None
    city_id: Optional[PyObjectId] = None
    department_id: Optional[PyObjectId] = None

    address: Optional[AddressSchema] = None


# ── Create (Registration Input) ───────────────────────────────────────────────

class UserCreate(UserBase):
    """Schema for creating a new user (POST /auth/register)."""
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if not any(c.isupper() for c in v):
            raise ValueError("Password must contain at least one uppercase letter.")
        if not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one digit.")
        return v

    @model_validator(mode="after")
    def validate_officer_has_department(self) -> "UserCreate":
        officer_roles = {UserRole.DEPARTMENT_OFFICER, UserRole.DEPARTMENT_ADMIN}
        if self.role in officer_roles and not self.department_id:
            raise ValueError(
                f"Users with role '{self.role}' must have a department_id."
            )
        return self


# ── Update (PATCH payload) ────────────────────────────────────────────────────

class UserUpdate(BaseModel):
    """All fields optional — only provided fields are updated."""
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    phone: Optional[str] = Field(default=None, pattern=r"^\+?[1-9]\d{9,14}$")
    address: Optional[AddressSchema] = None
    is_active: Optional[bool] = None
    department_id: Optional[PyObjectId] = None


# ── Password change ───────────────────────────────────────────────────────────

class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if not any(c.isupper() for c in v):
            raise ValueError("Password must contain at least one uppercase letter.")
        if not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one digit.")
        return v


# ── Internal (DB) representation ─────────────────────────────────────────────

class UserInDB(UserBase):
    """Full user object as stored in MongoDB. Contains hashed_password."""
    id: Optional[PyObjectId] = Field(default=None, alias="_id")
    hashed_password: str
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    last_login: Optional[datetime] = None

    model_config = {
        "populate_by_name": True,
        "from_attributes": True,
    }


# ── API Response ─────────────────────────────────────────────────────────────

class UserResponse(UserBase):
    """Safe user representation returned by the API. Excludes hashed_password."""
    id: Optional[PyObjectId] = Field(default=None, alias="_id")
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    last_login: Optional[datetime] = None

    model_config = {
        "populate_by_name": True,
        "from_attributes": True,
    }


# ── Public (minimal) ─────────────────────────────────────────────────────────

class UserPublic(BaseModel):
    """Minimal user info embedded in other resources."""
    id: Optional[PyObjectId] = Field(default=None, alias="_id")
    full_name: str
    email: EmailStr
    role: UserRole

    model_config = {
        "populate_by_name": True,
        "from_attributes": True,
    }
