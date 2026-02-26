from datetime import datetime, timezone

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError

from app.core.config import settings
from app.core.logging import get_logger


logger = get_logger(__name__)


class DatabaseManager:
    client: AsyncIOMotorClient = None
    db: AsyncIOMotorDatabase = None

    async def connect(self) -> None:
        self.client = AsyncIOMotorClient(
            settings.MONGODB_URL,
            serverSelectionTimeoutMS=5000,
            maxPoolSize=50,
            minPoolSize=5,
        )
        self.db = self.client[settings.MONGODB_DB_NAME]

        try:
            await self.client.admin.command("ping")
            logger.info("MongoDB connected", extra={"db": settings.MONGODB_DB_NAME})
        except (ConnectionFailure, ServerSelectionTimeoutError):
            logger.exception("MongoDB connection failed")
            raise

    async def disconnect(self) -> None:
        if self.client:
            self.client.close()
            logger.info("MongoDB connection closed")

    async def create_indexes(self) -> None:
        db = self.db

        await db.users.create_index("email", unique=True)
        await db.users.create_index("phone", sparse=True)
        await db.users.create_index([("role", ASCENDING), ("is_active", ASCENDING)])
        await db.users.create_index("department_id", sparse=True)

        await db.states.create_index("code", unique=True)

        await db.cities.create_index("code", unique=True)
        await db.cities.create_index("state_id")

        await db.departments.create_index(
            [("city_id", ASCENDING), ("category", ASCENDING)],
            unique=True,
        )

        await db.complaints.create_index("ticket_number", unique=True)
        await db.complaints.create_index("citizen_id")
        await db.complaints.create_index("department_id")
        await db.complaints.create_index("assigned_officer_id", sparse=True)
        await db.complaints.create_index(
            [("status", ASCENDING), ("created_at", DESCENDING)]
        )
        await db.complaints.create_index(
            [("state_id", ASCENDING), ("city_id", ASCENDING), ("category", ASCENDING)]
        )
        await db.complaints.create_index([("location", "2dsphere")], sparse=True)

        await db.notifications.create_index("user_id")
        await db.notifications.create_index(
            [("status", ASCENDING), ("created_at", DESCENDING)]
        )

        await db.ai_decision_logs.create_index([("request_id", ASCENDING)], unique=True)
        await db.ai_decision_logs.create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
        await db.ai_decision_logs.create_index([("created_at", DESCENDING)])
        await db.ai_analysis_jobs.create_index([("analysis_id", ASCENDING), ("user_id", ASCENDING)], unique=True)
        await db.ai_analysis_jobs.create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
        await db.ai_analysis_jobs.create_index([("created_at", DESCENDING)])

        await db.refresh_tokens.create_index([("user_id", ASCENDING), ("revoked", ASCENDING)])
        await db.refresh_tokens.create_index("jti", unique=True)
        await db.refresh_tokens.create_index("token_hash", unique=True)
        await db.refresh_tokens.create_index("expires_at", expireAfterSeconds=0)

        logger.info("MongoDB indexes created")


db_manager = DatabaseManager()


async def get_db() -> AsyncIOMotorDatabase:
    return db_manager.db
