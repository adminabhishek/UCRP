"""
app/services/routing_engine.py
--------------------------------
The complaint routing engine for UCRP. (Phase 2)

Given (state_id, city_id, category) → finds the correct department.
Two-level fallback: city-level match → state-level fallback → RoutingException.
"""

from typing import Optional
from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.enums import ComplaintCategory
from app.core.exceptions import BadRequestException


class RoutingException(BadRequestException):
    """Raised when no department can be found for the given routing key."""
    def __init__(self, city_id: str, category: str):
        super().__init__(
            detail=(
                f"No active department found for category '{category}' "
                f"in city '{city_id}'. "
                "Please contact the platform administrator."
            )
        )


class RoutingEngine:
    """Stateless routing engine — receives DB on construction."""

    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db

    async def route(
        self,
        state_id: str,
        city_id: str,
        category: ComplaintCategory,
    ) -> dict:
        """
        Resolve the target department for a complaint.

        Returns:
            The department MongoDB document dict.

        Raises:
            RoutingException if no department matches.
        """
        # Level 1: Exact city-level match
        department = await self._find_department(
            state_id=state_id,
            city_id=city_id,
            category=category,
        )
        if department:
            return department

        # Level 2: State-level fallback (city_id=None)
        department = await self._find_department(
            state_id=state_id,
            city_id=None,
            category=category,
        )
        if department:
            return department

        # Level 3: City-level fallback to any active department
        department = await self._find_any_department(
            state_id=state_id,
            city_id=city_id,
        )
        if department:
            return department

        # Level 4: State-level fallback to any active department
        department = await self._find_any_department(
            state_id=state_id,
            city_id=None,
        )
        if department:
            return department

        raise RoutingException(city_id=city_id, category=category.value)

    async def _find_department(
        self,
        state_id: str,
        city_id: Optional[str],
        category: ComplaintCategory,
    ) -> Optional[dict]:
        """Internal lookup: find one active department matching the given key."""
        query: dict = {
            "state_id": ObjectId(state_id),
            "category": category.value,
            "status": "active",
        }
        if city_id is not None:
            query["city_id"] = ObjectId(city_id)
        else:
            query["city_id"] = None

        return await self.db.departments.find_one(query)

    async def _find_any_department(
        self,
        state_id: str,
        city_id: Optional[str],
    ) -> Optional[dict]:
        """Fallback lookup when no category-specific department exists."""
        query: dict = {
            "state_id": ObjectId(state_id),
            "status": "active",
        }
        if city_id is not None:
            query["city_id"] = ObjectId(city_id)
        else:
            query["city_id"] = None

        return await self.db.departments.find_one(query, sort=[("sla_hours", 1), ("name", 1)])

    async def get_routing_map(self, state_id: str) -> list:
        """Returns all active departments for a state, grouped by city."""
        cursor = self.db.departments.find(
            {"state_id": ObjectId(state_id), "status": "active"},
            {"_id": 1, "name": 1, "category": 1, "city_id": 1, "sla_hours": 1, "contact_email": 1},
        ).sort("category", 1)
        return await cursor.to_list(length=200)
