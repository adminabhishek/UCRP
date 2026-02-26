"""
app/api/v1/routes/ai.py
-----------------------
AI-assisted pre-submission complaint analysis endpoint.
"""

import json
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Request, UploadFile
from motor.motor_asyncio import AsyncIOMotorDatabase
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.ai.orchestrator import ComplaintAIOrchestrator
from app.ai.schemas import ComplaintAIRequest, ComplaintAIResponse
from app.api.v1.deps import require_active_user
from app.core.exceptions import BadRequestException
from app.db.database import get_db
from app.models.user import UserInDB
from app.utils.file_upload import save_upload_file

router = APIRouter(prefix="/ai", tags=["AI"])


class AnalyzeUploadQueuedResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    analysis_id: str
    status: str
    message: str


class AnalyzeUploadStatusResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    analysis_id: str
    status: str
    result: ComplaintAIResponse | None = None
    error: str | None = None


class ComplaintRefineRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(..., min_length=1, max_length=500)
    current_category: str = Field(..., min_length=1)
    current_sub_category: str = Field(default="general", min_length=1)
    current_severity: str = Field(..., min_length=1)


class ComplaintRefineResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    proposed_update: dict
    reason: str


def get_ai_orchestrator(db: AsyncIOMotorDatabase = Depends(get_db)) -> ComplaintAIOrchestrator:
    return ComplaintAIOrchestrator(db=db)


async def _execute_analysis_job(
    db: AsyncIOMotorDatabase,
    orchestrator: ComplaintAIOrchestrator,
    analysis_id: str,
    payload: ComplaintAIRequest,
    user_id: str,
) -> None:
    await db.ai_analysis_jobs.update_one(
        {"analysis_id": analysis_id, "user_id": user_id},
        {"$set": {"status": "processing", "started_at": datetime.now(timezone.utc)}},
    )
    try:
        result = await orchestrator.analyze_complaint(payload=payload, user_id=user_id)
        await db.ai_analysis_jobs.update_one(
            {"analysis_id": analysis_id, "user_id": user_id},
            {
                "$set": {
                    "status": "completed",
                    "result": result.model_dump(mode="json"),
                    "completed_at": datetime.now(timezone.utc),
                }
            },
        )
    except Exception as exc:
        await db.ai_analysis_jobs.update_one(
            {"analysis_id": analysis_id, "user_id": user_id},
            {
                "$set": {
                    "status": "failed",
                    "error": str(exc),
                    "completed_at": datetime.now(timezone.utc),
                }
            },
        )


@router.post(
    "/analyze-complaint",
    response_model=ComplaintAIResponse,
    summary="Analyze complaint draft media and return AI suggestions",
    description=(
        "This endpoint analyzes uploaded media URL + location + optional text and returns "
        "structured AI suggestions. It never creates or updates complaints."
    ),
)
async def analyze_complaint(
    payload: ComplaintAIRequest,
    current_user: UserInDB = Depends(require_active_user),
    orchestrator: ComplaintAIOrchestrator = Depends(get_ai_orchestrator),
) -> ComplaintAIResponse:
    return await orchestrator.analyze_complaint(payload=payload, user_id=str(current_user.id))


@router.post(
    "/analyze-complaint-upload",
    response_model=ComplaintAIResponse,
    summary="Analyze uploaded media and return AI suggestions",
    description=(
        "Multipart endpoint for pre-submission AI assistance. "
        "Accepts a single media file and a JSON `data` payload. "
        "Does not save complaint records."
    ),
)
async def analyze_complaint_upload(
    request: Request,
    data: str = Form(...),
    media: UploadFile = File(...),
    current_user: UserInDB = Depends(require_active_user),
    orchestrator: ComplaintAIOrchestrator = Depends(get_ai_orchestrator),
) -> ComplaintAIResponse:
    try:
        payload_data = json.loads(data)
        if not isinstance(payload_data, dict):
            raise ValueError("data must be a JSON object")
    except (json.JSONDecodeError, ValueError) as exc:
        raise BadRequestException(f"Invalid AI analysis payload: {exc}")

    media_type = payload_data.get("media_type")
    if media_type not in {"image", "video"}:
        content_type = (media.content_type or "").lower()
        media_type = "video" if content_type.startswith("video/") else "image"

    saved_path = await save_upload_file(media, kind="video" if media_type == "video" else "image")
    normalized_path = saved_path.replace("\\", "/")
    base_url = str(request.base_url).rstrip("/")
    media_url = f"{base_url}/{normalized_path}"

    payload_data["media_url"] = media_url
    payload_data["media_type"] = media_type

    try:
        payload = ComplaintAIRequest(**payload_data)
    except ValidationError as exc:
        raise BadRequestException(f"Invalid AI request schema: {exc}")

    return await orchestrator.analyze_complaint(payload=payload, user_id=str(current_user.id))


@router.post(
    "/analyze-complaint-upload-async",
    response_model=AnalyzeUploadQueuedResponse,
    summary="Upload media and queue asynchronous AI analysis",
)
async def analyze_complaint_upload_async(
    request: Request,
    background_tasks: BackgroundTasks,
    data: str = Form(...),
    media: UploadFile = File(...),
    current_user: UserInDB = Depends(require_active_user),
    orchestrator: ComplaintAIOrchestrator = Depends(get_ai_orchestrator),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> AnalyzeUploadQueuedResponse:
    try:
        payload_data = json.loads(data)
        if not isinstance(payload_data, dict):
            raise ValueError("data must be a JSON object")
    except (json.JSONDecodeError, ValueError) as exc:
        raise BadRequestException(f"Invalid AI analysis payload: {exc}")

    media_type = payload_data.get("media_type")
    if media_type not in {"image", "video"}:
        content_type = (media.content_type or "").lower()
        media_type = "video" if content_type.startswith("video/") else "image"

    saved_path = await save_upload_file(media, kind="video" if media_type == "video" else "image")
    normalized_path = saved_path.replace("\\", "/")
    media_url = f"{str(request.base_url).rstrip('/')}/{normalized_path}"

    payload_data["media_url"] = media_url
    payload_data["media_type"] = media_type

    try:
        payload = ComplaintAIRequest(**payload_data)
    except ValidationError as exc:
        raise BadRequestException(f"Invalid AI request schema: {exc}")

    analysis_id = uuid4().hex
    user_id = str(current_user.id)
    await db.ai_analysis_jobs.insert_one(
        {
            "analysis_id": analysis_id,
            "user_id": user_id,
            "status": "queued",
            "request_payload": payload.model_dump(mode="json"),
            "created_at": datetime.now(timezone.utc),
            "result": None,
            "error": None,
        }
    )
    background_tasks.add_task(_execute_analysis_job, db, orchestrator, analysis_id, payload, user_id)

    return AnalyzeUploadQueuedResponse(
        analysis_id=analysis_id,
        status="queued",
        message="Media uploaded successfully. AI analysis started.",
    )


@router.get(
    "/analyze-complaint-result/{analysis_id}",
    response_model=AnalyzeUploadStatusResponse,
    summary="Get asynchronous AI analysis status/result",
)
async def analyze_complaint_result(
    analysis_id: str,
    current_user: UserInDB = Depends(require_active_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> AnalyzeUploadStatusResponse:
    doc = await db.ai_analysis_jobs.find_one({"analysis_id": analysis_id, "user_id": str(current_user.id)})
    if not doc:
        raise BadRequestException("Analysis job not found.")

    result = None
    if doc.get("result"):
        result = ComplaintAIResponse.model_validate(doc["result"], strict=True)
    return AnalyzeUploadStatusResponse(
        analysis_id=analysis_id,
        status=doc.get("status", "queued"),
        result=result,
        error=doc.get("error"),
    )


@router.post(
    "/refine-complaint",
    response_model=ComplaintRefineResponse,
    summary="AI chat refinement with explicit structured update proposal",
)
async def refine_complaint(
    payload: ComplaintRefineRequest,
    current_user: UserInDB = Depends(require_active_user),
) -> ComplaintRefineResponse:
    text = payload.message.lower()
    proposed_update: dict = {}
    reason = "No high-impact update suggested."

    if "drain" in text or "sewer" in text or "block" in text:
        proposed_update["sub_category"] = "Drain Blockage"
        proposed_update["severity"] = "high"
        reason = "Drain obstruction increases public health risk."
    elif "fire" in text or "injury" in text or "danger" in text:
        proposed_update["severity"] = "critical"
        reason = "Safety keywords indicate elevated risk."
    elif "minor" in text:
        proposed_update["severity"] = "low"
        reason = "User indicates low-impact issue."

    return ComplaintRefineResponse(proposed_update=proposed_update, reason=reason)
