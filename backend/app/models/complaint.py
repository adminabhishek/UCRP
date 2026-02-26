"""
app/models/complaint.py
------------------------
Pydantic models for the Complaint entity.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.core.enums import (
    ComplaintCategory,
    ComplaintPriority,
    ComplaintStatus,
    UserRole,
)
from app.models.user import PyObjectId


# ── Location sub-model ────────────────────────────────────────────────────────

class GeoPoint(BaseModel):
    """GeoJSON Point — required for MongoDB 2dsphere index."""
    type: str = Field(default="Point", frozen=True)
    coordinates: List[float] = Field(
        ...,
        min_length=2,
        max_length=2,
        description="[longitude, latitude]",
    )
    address_text: Optional[str] = None
    state: Optional[str] = None
    city: Optional[str] = None
    ward: Optional[str] = None
    pincode: Optional[str] = None


# ── Timeline entry sub-model ──────────────────────────────────────────────────

class TimelineEntry(BaseModel):
    """Embedded status-change record. Appended every time a complaint status changes."""
    status: ComplaintStatus
    note: Optional[str] = Field(default=None, max_length=500)
    actor_id: PyObjectId
    actor_role: UserRole
    timestamp: datetime

    model_config = {"from_attributes": True}


# ── Create (Citizen Input) ────────────────────────────────────────────────────

class ComplaintCreate(BaseModel):
    """
    Submitted by a citizen via POST /complaints.
    Category can be omitted — AI will detect it.
    """
    title: str = Field(..., min_length=10, max_length=200)
    description: str = Field(..., min_length=20, max_length=2000)
    category: Optional[ComplaintCategory] = None   # AI-filled if omitted

    state_id: PyObjectId
    city_id: PyObjectId

    location: Optional[GeoPoint] = None
    ai_meta: Optional[Dict[str, Any]] = None


# ── Update (Officer / Admin PATCH) ───────────────────────────────────────────

class ComplaintUpdate(BaseModel):
    """Used by officers and admins to update complaint state."""
    status: Optional[ComplaintStatus] = None
    priority: Optional[ComplaintPriority] = None
    assigned_officer_id: Optional[PyObjectId] = None
    resolution_note: Optional[str] = Field(default=None, max_length=2000)
    note: Optional[str] = Field(default=None, max_length=500)


# ── Internal (DB) representation ─────────────────────────────────────────────

class ComplaintInDB(BaseModel):
    """Complete complaint document as stored in MongoDB."""
    id: Optional[PyObjectId] = Field(default=None, alias="_id")
    ticket_number: str

    citizen_id: PyObjectId

    state_id: PyObjectId
    city_id: PyObjectId

    title: str
    description: str
    category: ComplaintCategory
    category_confidence: Optional[float] = None
    is_ai_categorized: bool = False

    images: List[str] = Field(default_factory=list)
    videos: List[str] = Field(default_factory=list)
    location: Optional[GeoPoint] = None
    ai_meta: Optional[Dict[str, Any]] = None

    department_id: Optional[PyObjectId] = None
    assigned_officer_id: Optional[PyObjectId] = None
    routed_at: Optional[datetime] = None
    assigned_at: Optional[datetime] = None

    status: ComplaintStatus = ComplaintStatus.SUBMITTED
    priority: ComplaintPriority = ComplaintPriority.MEDIUM
    priority_score: Optional[float] = None

    resolution_note: Optional[str] = None
    resolved_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None

    escalated: bool = False
    escalation_reason: Optional[str] = None

    timeline: List[TimelineEntry] = Field(default_factory=list)

    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {
        "populate_by_name": True,
        "from_attributes": True,
    }


# ── API Response ──────────────────────────────────────────────────────────────

class ComplaintResponse(ComplaintInDB):
    """Returned by the API. Inherits all fields from ComplaintInDB."""
    pass


# ── Summary (list view) ───────────────────────────────────────────────────────

class ComplaintSummary(BaseModel):
    """Lightweight representation used in paginated list responses."""
    id: Optional[PyObjectId] = Field(default=None, alias="_id")
    ticket_number: str
    title: str
    category: ComplaintCategory
    status: ComplaintStatus
    priority: ComplaintPriority
    city_id: PyObjectId
    state_id: PyObjectId
    department_id: Optional[PyObjectId] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = {
        "populate_by_name": True,
        "from_attributes": True,
    }


# ── Pagination wrapper ────────────────────────────────────────────────────────

class PaginatedComplaints(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[ComplaintSummary]
