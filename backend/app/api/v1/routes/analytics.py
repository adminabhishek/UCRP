"""
app/api/v1/routes/analytics.py
--------------------------------
Analytics and dashboard statistics endpoints.

Routes:
  GET /analytics/overview       High-level stats (role-scoped)
  GET /analytics/by-category    Complaint counts grouped by category
  GET /analytics/by-status      Complaint counts grouped by status
  GET /analytics/by-city        Complaint counts grouped by city (super_admin)
  GET /analytics/trends         Weekly complaint submission trends (last 12 weeks)
"""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from bson import ObjectId
from fastapi import APIRouter, Depends, Query
from motor.motor_asyncio import AsyncIOMotorDatabase
from pydantic import BaseModel

from app.api.v1.deps import require_active_user
from app.core.enums import UserRole
from app.core.exceptions import PermissionDeniedException
from app.db.database import get_db
from app.models.user import UserInDB

router = APIRouter(prefix="/analytics", tags=["Analytics"])


# ── Response schemas ──────────────────────────────────────────────────────────

class OverviewStats(BaseModel):
    total_complaints: int
    submitted: int
    routed: int
    assigned: int
    in_progress: int
    resolved: int
    closed: int
    rejected: int
    escalated: int
    critical_open: int


class CategoryBreakdown(BaseModel):
    category: str
    count: int
    resolved: int
    resolution_rate: float


class StatusBreakdown(BaseModel):
    status: str
    count: int


class CityBreakdown(BaseModel):
    city_id: str
    city_name: Optional[str] = None
    count: int


class TrendPoint(BaseModel):
    period: str
    submitted: int
    resolved: int


# ── Base query builder ────────────────────────────────────────────────────────

def _base_match(
    user: UserInDB,
    state_id: Optional[str] = None,
    city_id: Optional[str] = None,
) -> dict:
    match: dict = {}
    if user.role == UserRole.CITIZEN:
        match["citizen_id"] = ObjectId(user.id)
    elif user.role in (UserRole.DEPARTMENT_OFFICER, UserRole.DEPARTMENT_ADMIN):
        match["department_id"] = ObjectId(user.department_id)
    else:
        if state_id and ObjectId.is_valid(state_id):
            match["state_id"] = ObjectId(state_id)
        if city_id and ObjectId.is_valid(city_id):
            match["city_id"] = ObjectId(city_id)
    return match


# ── Overview ──────────────────────────────────────────────────────────────────

@router.get("/overview", response_model=OverviewStats, summary="High-level complaint stats (role-scoped)")
async def get_overview(
    state_id: Optional[str] = Query(default=None),
    city_id: Optional[str] = Query(default=None),
    current_user: UserInDB = Depends(require_active_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> OverviewStats:
    base = _base_match(current_user, state_id, city_id)
    pipeline = [
        {"$match": base},
        {
            "$facet": {
                "total": [{"$count": "n"}],
                "by_status": [{"$group": {"_id": "$status", "count": {"$sum": 1}}}],
                "critical_open": [
                    {"$match": {"priority": "critical", "status": {"$nin": ["resolved", "closed", "rejected"]}}},
                    {"$count": "n"},
                ],
            }
        },
    ]
    result = await db.complaints.aggregate(pipeline).to_list(1)
    if not result:
        return OverviewStats(**{k: 0 for k in OverviewStats.model_fields})

    facet = result[0]
    status_map: Dict[str, int] = {item["_id"]: item["count"] for item in facet.get("by_status", [])}
    total = facet["total"][0]["n"] if facet.get("total") else 0
    critical_open = facet["critical_open"][0]["n"] if facet.get("critical_open") else 0

    return OverviewStats(
        total_complaints=total,
        submitted=status_map.get("submitted", 0),
        routed=status_map.get("routed", 0),
        assigned=status_map.get("assigned", 0),
        in_progress=status_map.get("in_progress", 0),
        resolved=status_map.get("resolved", 0),
        closed=status_map.get("closed", 0),
        rejected=status_map.get("rejected", 0),
        escalated=status_map.get("escalated", 0),
        critical_open=critical_open,
    )


# ── By Category ───────────────────────────────────────────────────────────────

@router.get("/by-category", response_model=List[CategoryBreakdown], summary="Counts by category")
async def by_category(
    state_id: Optional[str] = Query(default=None),
    city_id: Optional[str] = Query(default=None),
    current_user: UserInDB = Depends(require_active_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> List[CategoryBreakdown]:
    base = _base_match(current_user, state_id, city_id)
    pipeline = [
        {"$match": base},
        {
            "$group": {
                "_id": "$category",
                "count": {"$sum": 1},
                "resolved": {"$sum": {"$cond": [{"$in": ["$status", ["resolved", "closed"]]}, 1, 0]}},
            }
        },
        {"$sort": {"count": -1}},
    ]
    docs = await db.complaints.aggregate(pipeline).to_list(length=20)
    return [
        CategoryBreakdown(
            category=d["_id"],
            count=d["count"],
            resolved=d["resolved"],
            resolution_rate=round(d["resolved"] / d["count"], 3) if d["count"] else 0,
        )
        for d in docs
    ]


# ── By Status ─────────────────────────────────────────────────────────────────

@router.get("/by-status", response_model=List[StatusBreakdown], summary="Counts by status")
async def by_status(
    state_id: Optional[str] = Query(default=None),
    city_id: Optional[str] = Query(default=None),
    current_user: UserInDB = Depends(require_active_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> List[StatusBreakdown]:
    base = _base_match(current_user, state_id, city_id)
    pipeline = [
        {"$match": base},
        {"$group": {"_id": "$status", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
    ]
    docs = await db.complaints.aggregate(pipeline).to_list(length=20)
    return [StatusBreakdown(status=d["_id"], count=d["count"]) for d in docs]


# ── By City ───────────────────────────────────────────────────────────────────

@router.get("/by-city", response_model=List[CityBreakdown], summary="Counts by city (admin only)")
async def by_city(
    state_id: Optional[str] = Query(default=None),
    current_user: UserInDB = Depends(require_active_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> List[CityBreakdown]:
    if current_user.role not in (UserRole.SUPER_ADMIN, UserRole.DEPARTMENT_ADMIN):
        raise PermissionDeniedException("Only admins can view city breakdown.")

    match: dict = {}
    if state_id and ObjectId.is_valid(state_id):
        match["state_id"] = ObjectId(state_id)

    pipeline = [
        {"$match": match},
        {"$group": {"_id": "$city_id", "count": {"$sum": 1}}},
        {"$lookup": {"from": "cities", "localField": "_id", "foreignField": "_id", "as": "city_doc"}},
        {"$sort": {"count": -1}},
        {"$limit": 50},
    ]
    docs = await db.complaints.aggregate(pipeline).to_list(length=50)
    result = []
    for d in docs:
        city_name = d["city_doc"][0].get("name") if d.get("city_doc") else None
        result.append(CityBreakdown(
            city_id=str(d["_id"]) if d["_id"] else "unknown",
            city_name=city_name,
            count=d["count"],
        ))
    return result


# ── Trends ────────────────────────────────────────────────────────────────────

@router.get("/trends", response_model=List[TrendPoint], summary="Weekly trends (last 12 weeks)")
async def trends(
    state_id: Optional[str] = Query(default=None),
    city_id: Optional[str] = Query(default=None),
    current_user: UserInDB = Depends(require_active_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> List[TrendPoint]:
    base = _base_match(current_user, state_id, city_id)
    twelve_weeks_ago = datetime.now(timezone.utc) - timedelta(weeks=12)
    base["created_at"] = {"$gte": twelve_weeks_ago}

    pipeline = [
        {"$match": base},
        {
            "$group": {
                "_id": {"week": {"$dateToString": {"format": "%G-W%V", "date": "$created_at"}}},
                "submitted": {"$sum": 1},
                "resolved": {"$sum": {"$cond": [{"$in": ["$status", ["resolved", "closed"]]}, 1, 0]}},
            }
        },
        {"$sort": {"_id.week": 1}},
    ]
    docs = await db.complaints.aggregate(pipeline).to_list(length=52)
    return [TrendPoint(period=d["_id"]["week"], submitted=d["submitted"], resolved=d["resolved"]) for d in docs]
