import hashlib
from datetime import datetime, timezone

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.config import settings
from app.core.enums import UserRole
from app.core.exceptions import (
    AlreadyExistsException,
    BadRequestException,
    CredentialsException,
    NotFoundException,
)
from app.core.logging import get_logger
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models.auth import LoginRequest, RefreshRequest, TokenResponse
from app.models.user import UserCreate, UserResponse


logger = get_logger(__name__)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AuthService:
    """All authentication and user-registration operations."""

    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.users = db.users
        self.refresh_token_collection = db.refresh_tokens

    @staticmethod
    def _token_hash(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    async def _store_refresh_token(
        self,
        user_id: str,
        token: str,
        jti: str,
        expires_at: datetime,
    ) -> None:
        await self.refresh_token_collection.insert_one(
            {
                "_id": ObjectId(),
                "user_id": ObjectId(user_id),
                "jti": jti,
                "token_hash": self._token_hash(token),
                "expires_at": expires_at,
                "revoked": False,
                "created_at": _utcnow(),
                "revoked_at": None,
            }
        )

    async def _revoke_refresh_token(self, token: str) -> None:
        await self.refresh_token_collection.update_one(
            {
                "token_hash": self._token_hash(token),
                "revoked": False,
            },
            {
                "$set": {
                    "revoked": True,
                    "revoked_at": _utcnow(),
                }
            },
        )

    async def _issue_token_pair(self, user_doc: dict) -> TokenResponse:
        user_id = str(user_doc["_id"])
        role = user_doc["role"]

        extra_claims = {
            "role": role,
            "dept": str(user_doc["department_id"]) if user_doc.get("department_id") else None,
        }

        access_token = create_access_token(subject=user_id, extra_claims=extra_claims)
        refresh_token, jti, refresh_expires_at = create_refresh_token(subject=user_id)

        await self._store_refresh_token(
            user_id=user_id,
            token=refresh_token,
            jti=jti,
            expires_at=refresh_expires_at,
        )

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )

    async def register_user(self, payload: UserCreate) -> UserResponse:
        existing = await self.users.find_one({"email": payload.email})
        if existing:
            raise AlreadyExistsException("Email address")

        if payload.department_id:
            dept = await self.db.departments.find_one(
                {"_id": ObjectId(payload.department_id)}
            )
            if not dept:
                raise BadRequestException(
                    f"Department '{payload.department_id}' does not exist."
                )
            state_id = str(dept["state_id"])
            city_id = str(dept["city_id"])
        else:
            state_id = str(payload.state_id) if payload.state_id else None
            city_id = str(payload.city_id) if payload.city_id else None

        now = _utcnow()
        user_doc = {
            "_id": ObjectId(),
            "email": payload.email,
            "full_name": payload.full_name,
            "phone": payload.phone,
            "hashed_password": hash_password(payload.password),
            "role": payload.role.value,
            "is_active": True,
            "is_verified": False,
            "state_id": ObjectId(state_id) if state_id else None,
            "city_id": ObjectId(city_id) if city_id else None,
            "department_id": ObjectId(payload.department_id) if payload.department_id else None,
            "address": payload.address.model_dump() if payload.address else None,
            "created_at": now,
            "updated_at": now,
            "last_login": None,
        }

        await self.users.insert_one(user_doc)

        user_doc["_id"] = str(user_doc["_id"])
        if user_doc.get("state_id"):
            user_doc["state_id"] = str(user_doc["state_id"])
        if user_doc.get("city_id"):
            user_doc["city_id"] = str(user_doc["city_id"])
        if user_doc.get("department_id"):
            user_doc["department_id"] = str(user_doc["department_id"])

        return UserResponse(**user_doc)

    async def login_user(self, payload: LoginRequest) -> TokenResponse:
        user_doc = await self.users.find_one({"email": payload.email})
        invalid_credentials = CredentialsException("Incorrect email or password.")

        if not user_doc:
            raise invalid_credentials
        if not verify_password(payload.password, user_doc["hashed_password"]):
            raise invalid_credentials
        if not user_doc.get("is_active", True):
            raise CredentialsException("This account has been deactivated.")

        return await self._issue_token_pair(user_doc)

    async def refresh_tokens(self, payload: RefreshRequest) -> TokenResponse:
        token_data = decode_token(payload.refresh_token)

        if not token_data or token_data.get("type") != "refresh":
            raise CredentialsException("Invalid or expired refresh token.")

        user_id = token_data.get("sub")
        jti = token_data.get("jti")
        if not user_id or not ObjectId.is_valid(user_id) or not jti:
            raise CredentialsException("Invalid refresh token claims.")

        now = _utcnow()
        token_hash = self._token_hash(payload.refresh_token)
        session = await self.refresh_token_collection.find_one(
            {
                "user_id": ObjectId(user_id),
                "jti": jti,
                "token_hash": token_hash,
                "revoked": False,
                "expires_at": {"$gt": now},
            }
        )

        if not session:
            raise CredentialsException("Refresh token has been revoked or expired.")

        user_doc = await self.users.find_one({"_id": ObjectId(user_id)})
        if not user_doc or not user_doc.get("is_active"):
            raise CredentialsException("User not found or account deactivated.")

        await self._revoke_refresh_token(payload.refresh_token)
        return await self._issue_token_pair(user_doc)

    async def logout(self, refresh_token: str) -> None:
        token_data = decode_token(refresh_token)
        if not token_data or token_data.get("type") != "refresh":
            raise CredentialsException("Invalid refresh token.")

        await self._revoke_refresh_token(refresh_token)

    async def get_user_by_id(self, user_id: str) -> UserResponse:
        if not ObjectId.is_valid(user_id):
            raise NotFoundException("User")
        doc = await self.users.find_one({"_id": ObjectId(user_id)})
        if not doc:
            raise NotFoundException("User")
        doc["_id"] = str(doc["_id"])
        for field in ["state_id", "city_id", "department_id"]:
            if doc.get(field):
                doc[field] = str(doc[field])
        return UserResponse(**doc)
