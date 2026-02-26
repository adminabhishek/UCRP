"""
app/api/v1/routes/complaints.py
---------------------------------
Complaint CRUD endpoints for UCRP.

Routes:
  POST   /complaints                     Submit a new complaint (citizen)
  GET    /complaints                     List complaints (role-scoped)
  GET    /complaints/my                  Citizen's own complaints
  GET    /complaints/ticket/{ticket_no}  Get by human-readable ticket number
  GET    /complaints/{id}                Get single complaint by ObjectId
  PATCH  /complaints/{id}               Update status/priority/assignment (staff)
"""

import json
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Request, UploadFile, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.api.v1.deps import get_current_officer, get_current_super_admin, require_active_user
from app.core.enums import ComplaintCategory, ComplaintPriority, ComplaintStatus
from app.core.exceptions import BadRequestException
from app.db.database import get_db
from app.models.complaint import ComplaintResponse, ComplaintUpdate, PaginatedComplaints
from app.models.user import UserInDB
from app.services.complaint_service import ComplaintService
from app.utils.file_upload import save_multiple_uploads

router = APIRouter(prefix="/complaints", tags=["Complaints"])


def get_complaint_service(db: AsyncIOMotorDatabase = Depends(get_db)) -> ComplaintService:
    return ComplaintService(db)


@router.post(
    "",
    response_model=ComplaintResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a new complaint",
    description=(
        "Multipart form endpoint. Send complaint data as JSON in the `data` field "
        "and up to 3 images as `images` file parts. "
        "Category is optional — the AI classifier will detect it."
    ),
)
async def submit_complaint(
    request: Request,
    current_user: UserInDB = Depends(require_active_user),
    service: ComplaintService = Depends(get_complaint_service),
) -> ComplaintResponse:
    form = await request.form()
    data = form.get("data")
    if not isinstance(data, str):
        raise BadRequestException("Missing required multipart field: data")

    try:
        from app.models.complaint import ComplaintCreate
        payload = ComplaintCreate(**json.loads(data))
    except (json.JSONDecodeError, ValueError) as e:
        raise BadRequestException(f"Invalid complaint data: {e}")

    images = [x for x in form.getlist("images") if isinstance(x, UploadFile)]
    videos = [x for x in form.getlist("videos") if isinstance(x, UploadFile)]

    image_paths: List[str] = []
    if images:
        valid_images = [img for img in images if img and img.filename]
        image_paths = await save_multiple_uploads(valid_images, max_files=3)

    video_paths: List[str] = []
    if videos:
        valid_videos = [vid for vid in videos if vid and vid.filename]
        video_paths = await save_multiple_uploads(valid_videos, max_files=2, kind="video")

    return await service.submit_complaint(
        payload=payload, images=image_paths, videos=video_paths, current_user=current_user,
    )


@router.get(
    "",
    response_model=PaginatedComplaints,
    summary="List complaints (role-scoped)",
)
async def list_complaints(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    status: Optional[ComplaintStatus] = Query(default=None),
    priority: Optional[ComplaintPriority] = Query(default=None),
    category: Optional[ComplaintCategory] = Query(default=None),
    city_id: Optional[str] = Query(default=None),
    state_id: Optional[str] = Query(default=None),
    current_user: UserInDB = Depends(require_active_user),
    service: ComplaintService = Depends(get_complaint_service),
) -> PaginatedComplaints:
    return await service.list_complaints(
        current_user=current_user, page=page, page_size=page_size,
        status=status, priority=priority, category=category,
        city_id=city_id, state_id=state_id,
    )


@router.get(
    "/my",
    response_model=PaginatedComplaints,
    summary="Get current citizen's own complaints",
)
async def my_complaints(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: UserInDB = Depends(require_active_user),
    service: ComplaintService = Depends(get_complaint_service),
) -> PaginatedComplaints:
    return await service.list_my_complaints(
        current_user=current_user, page=page, page_size=page_size,
    )


@router.get(
    "/ticket/{ticket_number}",
    response_model=ComplaintResponse,
    summary="Get complaint by ticket number (e.g. UCRP-2026-00001)",
)
async def get_by_ticket(
    ticket_number: str,
    current_user: UserInDB = Depends(require_active_user),
    service: ComplaintService = Depends(get_complaint_service),
) -> ComplaintResponse:
    return await service.get_by_ticket(
        ticket_number=ticket_number, current_user=current_user,
    )


@router.get(
    "/{complaint_id}",
    response_model=ComplaintResponse,
    summary="Get full complaint details by ID",
)
async def get_complaint(
    complaint_id: str,
    current_user: UserInDB = Depends(require_active_user),
    service: ComplaintService = Depends(get_complaint_service),
) -> ComplaintResponse:
    return await service.get_complaint(
        complaint_id=complaint_id, current_user=current_user,
    )


@router.patch(
    "/{complaint_id}",
    response_model=ComplaintResponse,
    summary="Update complaint status, priority, or assignment (staff only)",
)
async def update_complaint(
    complaint_id: str,
    payload: ComplaintUpdate,
    current_user: UserInDB = Depends(get_current_officer),
    service: ComplaintService = Depends(get_complaint_service),
) -> ComplaintResponse:
    return await service.update_complaint(
        complaint_id=complaint_id, payload=payload, current_user=current_user,
    )
