from __future__ import annotations

from dataclasses import dataclass

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.ai.schemas import RoutingValidationResult
from app.core.enums import ComplaintCategory
from app.core.logging import get_logger
from app.services.routing_engine import RoutingEngine

logger = get_logger(__name__)


@dataclass
class RoutingValidator:
    db: AsyncIOMotorDatabase

    async def validate_department(
        self,
        *,
        category: ComplaintCategory,
        state_id: str,
        city_id: str,
        suggested_department: str,
    ) -> RoutingValidationResult:
        """
        Deterministically validate AI department suggestions.
        """
        engine = RoutingEngine(self.db)
        department = await engine.route(state_id=state_id, city_id=city_id, category=category)
        final_id = str(department["_id"])
        final_name = str(department.get("name", ""))

        normalized_suggestion = suggested_department.strip().lower()
        suggestion_is_match = normalized_suggestion in {
            final_name.lower(),
            final_id.lower(),
        }

        result = RoutingValidationResult(
            suggested_department_raw=suggested_department,
            final_department_id=final_id,
            final_department_name=final_name,
            was_overridden=not suggestion_is_match,
            reason=(
                "Department matches deterministic jurisdiction mapping."
                if suggestion_is_match
                else "AI suggestion overridden by deterministic jurisdiction-category routing."
            ),
        )
        logger.info(
            "Routing validation complete",
            extra={"was_overridden": result.was_overridden, "department_id": final_id},
        )
        return result
