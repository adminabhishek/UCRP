from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.ai.schemas import AIDecisionLog
from app.core.logging import get_logger

logger = get_logger(__name__)


class AILoggingService:
    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.collection = db.ai_decision_logs

    async def log_decision(self, payload: AIDecisionLog) -> str:
        doc: Dict[str, Any] = payload.model_dump()
        doc["created_at"] = datetime.now(timezone.utc)
        result = await self.collection.insert_one(doc)
        log_id = str(result.inserted_id)
        logger.info("AI decision log stored", extra={"log_id": log_id, "request_id": payload.request_id})
        return log_id

