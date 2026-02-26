"""
app/services/complaint_service.py
----------------------------------
AI-integrated complaint service for UCRP. (Phase 3)

Integrates:
  - AI category classification (ai_classifier)
  - Priority scoring (priority_engine)
  - Department routing (routing_engine)
  - Email notifications (notification_service)
  - Status machine transition enforcement
"""

from datetime import datetime, timezone
from typing import List, Optional

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.enums import ComplaintCategory, ComplaintPriority, ComplaintStatus, UserRole
from app.core.exceptions import BadRequestException, NotFoundException, PermissionDeniedException
from app.models.complaint import (
    ComplaintCreate, ComplaintResponse, ComplaintSummary,
    ComplaintUpdate, PaginatedComplaints,
)
from app.models.user import UserInDB
from app.services.ai_classifier import classify_complaint
from app.services.notification_service import NotificationService
from app.services.priority_engine import score_complaint
from app.services.routing_engine import RoutingEngine
from app.utils.ticket import generate_ticket_number


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ── Valid status transitions ──────────────────────────────────────────────────

VALID_TRANSITIONS: dict[ComplaintStatus, set[ComplaintStatus]] = {
    ComplaintStatus.SUBMITTED:   {ComplaintStatus.ROUTED, ComplaintStatus.REJECTED},
    ComplaintStatus.ROUTED:      {ComplaintStatus.ASSIGNED, ComplaintStatus.REJECTED},
    ComplaintStatus.ASSIGNED:    {ComplaintStatus.IN_PROGRESS, ComplaintStatus.REJECTED, ComplaintStatus.ESCALATED},
    ComplaintStatus.IN_PROGRESS: {ComplaintStatus.RESOLVED, ComplaintStatus.ESCALATED},
    ComplaintStatus.RESOLVED:    {ComplaintStatus.CLOSED, ComplaintStatus.IN_PROGRESS},
    ComplaintStatus.ESCALATED:   {ComplaintStatus.IN_PROGRESS, ComplaintStatus.RESOLVED},
    ComplaintStatus.CLOSED:      set(),
    ComplaintStatus.REJECTED:    set(),
}


def _assert_valid_transition(current: ComplaintStatus, new: ComplaintStatus) -> None:
    allowed = VALID_TRANSITIONS.get(current, set())
    if new not in allowed:
        raise BadRequestException(f"Cannot transition from '{current.value}' to '{new.value}'.")


class ComplaintService:
    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.complaints = db.complaints
        self.router = RoutingEngine(db)
        self.notifier = NotificationService(db)

    async def submit_complaint(
        self,
        payload: ComplaintCreate,
        images: List[str],
        videos: List[str],
        current_user: UserInDB,
    ) -> ComplaintResponse:
        """Submit a complaint — runs AI classification, priority scoring, and routing."""
        state_doc = await self.db.states.find_one({"_id": ObjectId(payload.state_id)})
        if not state_doc:
            raise NotFoundException("State")
        city_doc = await self.db.cities.find_one({
            "_id": ObjectId(payload.city_id),
            "state_id": ObjectId(payload.state_id),
        })
        if not city_doc:
            raise NotFoundException("City")

        # AI Classification
        is_ai_categorized = False
        category_confidence = None
        if payload.category is None:
            category, confidence = classify_complaint(payload.title, payload.description)
            is_ai_categorized = True
            category_confidence = confidence
        else:
            category = payload.category

        priority_score, priority = score_complaint(category, payload.title, payload.description)
        ticket_number = await generate_ticket_number(self.db)
        department = await self.router.route(str(payload.state_id), str(payload.city_id), category)
        department_id = department["_id"]

        now = _utcnow()
        timeline_entry = {
            "status": ComplaintStatus.ROUTED.value,
            "note": (
                f"Routed to: {department['name']}"
                + (f" (AI: {category.value} {category_confidence:.0%})" if is_ai_categorized else "")
            ),
            "actor_id": ObjectId(current_user.id),
            "actor_role": current_user.role.value,
            "timestamp": now,
        }

        complaint_doc = {
            "_id": ObjectId(),
            "ticket_number": ticket_number,
            "citizen_id": ObjectId(current_user.id),
            "state_id": ObjectId(payload.state_id),
            "city_id": ObjectId(payload.city_id),
            "title": payload.title,
            "description": payload.description,
            "category": category.value,
            "category_confidence": category_confidence,
            "is_ai_categorized": is_ai_categorized,
            "images": images,
            "videos": videos,
            "location": payload.location.model_dump() if payload.location else None,
            "ai_meta": payload.ai_meta if payload.ai_meta else None,
            "department_id": department_id,
            "assigned_officer_id": None,
            "routed_at": now,
            "assigned_at": None,
            "status": ComplaintStatus.ROUTED.value,
            "priority": priority.value,
            "priority_score": priority_score,
            "resolution_note": None,
            "resolved_at": None,
            "closed_at": None,
            "escalated": False,
            "escalation_reason": None,
            "timeline": [timeline_entry],
            "created_at": now,
            "updated_at": now,
        }

        await self.complaints.insert_one(complaint_doc)

        try:
            await self.notifier.notify_complaint_submitted(
                str(current_user.id), current_user.email, current_user.full_name,
                str(complaint_doc["_id"]), ticket_number, category.value,
                city_doc.get("name", ""),
            )
        except Exception:
            pass  # Notification failure must not block submission

        return self._doc_to_response(complaint_doc)

    async def update_complaint(
        self,
        complaint_id: str,
        payload: ComplaintUpdate,
        current_user: UserInDB,
    ) -> ComplaintResponse:
        if not ObjectId.is_valid(complaint_id):
            raise NotFoundException("Complaint")
        complaint_doc = await self.complaints.find_one({"_id": ObjectId(complaint_id)})
        if not complaint_doc:
            raise NotFoundException("Complaint")
        self._check_update_permission(complaint_doc, current_user)

        now = _utcnow()
        update_fields: dict = {"updated_at": now}
        new_status = payload.status

        if new_status:
            current_status = ComplaintStatus(complaint_doc["status"])
            _assert_valid_transition(current_status, new_status)
            update_fields["status"] = new_status.value
            if new_status == ComplaintStatus.RESOLVED:
                update_fields["resolved_at"] = now
            elif new_status == ComplaintStatus.CLOSED:
                update_fields["closed_at"] = now
            elif new_status == ComplaintStatus.ESCALATED:
                update_fields["escalated"] = True
                update_fields["escalation_reason"] = payload.note

        if payload.priority:
            update_fields["priority"] = payload.priority.value
        if payload.assigned_officer_id:
            await self._validate_officer_assignment(
                payload.assigned_officer_id, str(complaint_doc["department_id"])
            )
            update_fields["assigned_officer_id"] = ObjectId(payload.assigned_officer_id)
            update_fields["assigned_at"] = now
            if complaint_doc["status"] == ComplaintStatus.ROUTED.value:
                update_fields["status"] = ComplaintStatus.ASSIGNED.value
        if payload.resolution_note:
            update_fields["resolution_note"] = payload.resolution_note

        timeline_entry = {
            "status": update_fields.get("status", complaint_doc["status"]),
            "note": payload.note,
            "actor_id": ObjectId(current_user.id),
            "actor_role": current_user.role.value,
            "timestamp": now,
        }

        await self.complaints.update_one(
            {"_id": ObjectId(complaint_id)},
            {"$set": update_fields, "$push": {"timeline": timeline_entry}},
        )

        updated_doc = await self.complaints.find_one({"_id": ObjectId(complaint_id)})
        if new_status:
            try:
                citizen = await self.db.users.find_one({"_id": updated_doc["citizen_id"]})
                if citizen:
                    await self.notifier.notify_status_updated(
                        str(citizen["_id"]), citizen["email"], citizen["full_name"],
                        complaint_id, updated_doc["ticket_number"], new_status.value, payload.note,
                    )
            except Exception:
                pass

        return self._doc_to_response(updated_doc)

    async def get_complaint(self, complaint_id: str, current_user: UserInDB) -> ComplaintResponse:
        if not ObjectId.is_valid(complaint_id):
            raise NotFoundException("Complaint")
        complaint_doc = await self.complaints.find_one({"_id": ObjectId(complaint_id)})
        if not complaint_doc:
            raise NotFoundException("Complaint")
        self._check_read_permission(complaint_doc, current_user)
        return self._doc_to_response(complaint_doc)

    async def get_by_ticket(self, ticket_number: str, current_user: UserInDB) -> ComplaintResponse:
        complaint_doc = await self.complaints.find_one({"ticket_number": ticket_number.upper()})
        if not complaint_doc:
            raise NotFoundException("Complaint")
        self._check_read_permission(complaint_doc, current_user)
        return self._doc_to_response(complaint_doc)

    async def list_complaints(
        self, current_user: UserInDB, page: int = 1, page_size: int = 20,
        status: Optional[ComplaintStatus] = None, priority: Optional[ComplaintPriority] = None,
        category: Optional[ComplaintCategory] = None,
        city_id: Optional[str] = None, state_id: Optional[str] = None,
    ) -> PaginatedComplaints:
        query = self._build_list_query(current_user, status, priority, category, city_id, state_id)
        total = await self.complaints.count_documents(query)
        skip = (page - 1) * page_size
        cursor = (
            self.complaints
            .find(query, self._summary_projection())
            .sort("created_at", -1)
            .skip(skip)
            .limit(page_size)
        )
        docs = await cursor.to_list(length=page_size)
        items = [ComplaintSummary(**self._stringify_ids(doc)) for doc in docs]
        return PaginatedComplaints(total=total, page=page, page_size=page_size, items=items)

    async def list_my_complaints(
        self, current_user: UserInDB, page: int = 1, page_size: int = 20
    ) -> PaginatedComplaints:
        query = self._citizen_scope_query(str(current_user.id))
        total = await self.complaints.count_documents(query)
        skip = (page - 1) * page_size
        cursor = (
            self.complaints
            .find(query, self._summary_projection())
            .sort("created_at", -1)
            .skip(skip)
            .limit(page_size)
        )
        docs = await cursor.to_list(length=page_size)
        items = [ComplaintSummary(**self._stringify_ids(doc)) for doc in docs]
        return PaginatedComplaints(total=total, page=page, page_size=page_size, items=items)

    # ── Permission helpers ────────────────────────────────────────────────────

    def _check_read_permission(self, doc: dict, user: UserInDB) -> None:
        if user.role == UserRole.SUPER_ADMIN:
            return
        if user.role == UserRole.CITIZEN:
            if str(doc["citizen_id"]) != str(user.id):
                raise PermissionDeniedException("You can only view your own complaints.")
        if user.role in (UserRole.DEPARTMENT_OFFICER, UserRole.DEPARTMENT_ADMIN):
            if doc.get("department_id") and str(doc["department_id"]) != str(user.department_id):
                raise PermissionDeniedException("You can only view complaints in your department.")

    def _check_update_permission(self, doc: dict, user: UserInDB) -> None:
        if user.role == UserRole.SUPER_ADMIN:
            return
        if user.role == UserRole.CITIZEN:
            raise PermissionDeniedException("Citizens cannot update complaint status.")
        if user.role in (UserRole.DEPARTMENT_OFFICER, UserRole.DEPARTMENT_ADMIN):
            if doc.get("department_id") and str(doc["department_id"]) != str(user.department_id):
                raise PermissionDeniedException("You can only update complaints in your department.")

    async def _validate_officer_assignment(self, officer_id: str, department_id: str) -> dict:
        if not ObjectId.is_valid(officer_id):
            raise BadRequestException("Invalid officer ID.")
        officer = await self.db.users.find_one({
            "_id": ObjectId(officer_id),
            "role": UserRole.DEPARTMENT_OFFICER.value,
            "department_id": ObjectId(department_id),
            "is_active": True,
        })
        if not officer:
            raise BadRequestException("Officer not found or does not belong to this department.")
        return officer

    def _build_list_query(
        self, current_user: UserInDB,
        status, priority, category, city_id, state_id,
    ) -> dict:
        query: dict = {}
        if current_user.role == UserRole.CITIZEN:
            query.update(self._citizen_scope_query(str(current_user.id)))
        elif current_user.role in (UserRole.DEPARTMENT_OFFICER, UserRole.DEPARTMENT_ADMIN):
            department_id = str(current_user.department_id)
            if ObjectId.is_valid(department_id):
                query["$or"] = [
                    {"department_id": ObjectId(department_id)},
                    {"department_id": department_id},
                ]
            else:
                query["department_id"] = department_id
        if status:
            query["status"] = status.value
        if priority:
            query["priority"] = priority.value
        if category:
            query["category"] = category.value
        if city_id and ObjectId.is_valid(city_id):
            query["city_id"] = ObjectId(city_id)
        if state_id and ObjectId.is_valid(state_id):
            query["state_id"] = ObjectId(state_id)
        return query

    @staticmethod
    def _citizen_scope_query(citizen_id: str) -> dict:
        if ObjectId.is_valid(citizen_id):
            return {
                "$or": [
                    {"citizen_id": ObjectId(citizen_id)},
                    {"citizen_id": citizen_id},
                ]
            }
        return {"citizen_id": citizen_id}

    @staticmethod
    def _summary_projection() -> dict:
        return {
            "_id": 1, "ticket_number": 1, "title": 1, "category": 1,
            "status": 1, "priority": 1, "city_id": 1, "state_id": 1,
            "department_id": 1, "created_at": 1, "updated_at": 1,
        }

    @staticmethod
    def _stringify_ids(doc: dict) -> dict:
        result = dict(doc)
        for field in ["_id", "citizen_id", "state_id", "city_id", "department_id", "assigned_officer_id"]:
            if field in result and result[field]:
                result[field] = str(result[field])
        if "timeline" in result:
            for entry in result["timeline"]:
                if "actor_id" in entry:
                    entry["actor_id"] = str(entry["actor_id"])
        return result

    def _doc_to_response(self, doc: dict) -> ComplaintResponse:
        return ComplaintResponse(**self._stringify_ids(doc))
