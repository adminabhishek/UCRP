from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from uuid import uuid4

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.ai.confidence_engine import ConfidenceEngine
from app.ai.duplicate_engine import DuplicateEngine, HashEmbeddingProvider
from app.ai.llm_engine import HTTPLLMProvider, LLMEngine
from app.ai.logging_service import AILoggingService
from app.ai.routing_validator import RoutingValidator
from app.ai.schemas import (
    AIDecisionLog,
    AISuggestions,
    ComplaintAIRequest,
    ComplaintAIResponse,
    DuplicateResult,
    VisionResult,
)
from app.ai.vision_engine import HTTPVisionProvider, VisionEngine
from app.core.enums import ComplaintCategory, ComplaintPriority
from app.core.logging import get_logger

logger = get_logger(__name__)


class ComplaintAIOrchestrator:
    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.vision_engine = VisionEngine(provider=HTTPVisionProvider())
        self.llm_engine = LLMEngine(provider=HTTPLLMProvider())
        self.duplicate_engine = DuplicateEngine(db=db, embedding_provider=HashEmbeddingProvider())
        self.routing_validator = RoutingValidator(db=db)
        self.confidence_engine = ConfidenceEngine()
        self.logging_service = AILoggingService(db=db)

    async def analyze_complaint(self, payload: ComplaintAIRequest, user_id: str) -> ComplaintAIResponse:
        request_id = uuid4().hex
        warnings: list[str] = []

        try:
            if payload.media_type == "video":
                warnings.append("Video semantic extraction is not enabled yet; using media metadata fallback.")

            duplicate_seed_text = payload.user_text or ""
            location_geo = self._to_geojson_location(payload)
            duplicate_task = asyncio.create_task(
                self.duplicate_engine.find_similar_complaints(duplicate_seed_text, location_geo)
            )

            vision_result = await self.vision_engine.analyze_media(str(payload.media_url))
            enriched = await self._enrich_context(payload=payload, user_id=user_id)
            llm_context = {
                "caption": vision_result.caption,
                "detected_objects": vision_result.detected_objects,
                "location": payload.location.model_dump() if payload.location else None,
                "user_text": payload.user_text or "",
                "upload_time": enriched["upload_time"],
                "user_profile_city": enriched["user_profile_city"],
                "nearby_complaints": enriched["nearby_complaints"],
            }
            llm_result = await self.llm_engine.classify_issue(llm_context)

            try:
                duplicate_result = await self._resolve_duplicate_task(
                    duplicate_task=duplicate_task,
                    fallback_text=f"{payload.user_text or ''} {llm_result.summary}".strip(),
                    location_geo=location_geo,
                )
            except Exception:
                logger.exception("Duplicate detection failed; continuing without duplicate flag", extra={"request_id": request_id})
                duplicate_result = DuplicateResult(is_duplicate=False, similarity_score=0.0, similar_ids=[])
                warnings.append("Duplicate detection unavailable for this analysis.")

            routing_result = await self.routing_validator.validate_department(
                category=llm_result.category,
                state_id=payload.state_id,
                city_id=payload.city_id,
                suggested_department=llm_result.suggested_department,
            )

            confidence_result = self.confidence_engine.compute(
                llm_confidence=llm_result.confidence,
                vision_output=vision_result,
                duplicate_output=duplicate_result,
                routing_output=routing_result,
            )

            suggestions = AISuggestions(
                category=llm_result.category,
                sub_category=llm_result.sub_category,
                severity=llm_result.severity,
                suggested_department_id=routing_result.final_department_id,
                suggested_department_name=routing_result.final_department_name,
                summary=llm_result.summary,
                confidence=confidence_result.final_confidence,
                vision=vision_result,
            )

            response = ComplaintAIResponse(
                status="ok",
                request_id=request_id,
                ai_suggestions=suggestions,
                routing_validation=routing_result,
                requires_user_confirmation=confidence_result.requires_manual_confirmation,
                duplicate_info=duplicate_result,
                risk_flags=confidence_result.risk_flags,
                warnings=warnings,
            )

            await self.logging_service.log_decision(
                AIDecisionLog(
                    request_id=request_id,
                    user_id=user_id,
                    request_payload=payload.model_dump(mode="json"),
                    vision_output=vision_result.model_dump(mode="json"),
                    llm_output=llm_result.model_dump(mode="json"),
                    duplicate_output=duplicate_result.model_dump(mode="json"),
                    routing_output=routing_result.model_dump(mode="json"),
                    confidence_output=confidence_result.model_dump(mode="json"),
                    final_output=response.model_dump(mode="json"),
                )
            )
            return response
        except Exception as exc:
            logger.exception("AI complaint analysis failed", extra={"request_id": request_id})
            fallback = self._fallback_response(request_id=request_id)
            warnings.append("AI pipeline degraded. Returned fallback suggestion for manual review.")
            fallback.warnings = warnings
            try:
                await self.logging_service.log_decision(
                    AIDecisionLog(
                        request_id=request_id,
                        user_id=user_id,
                        request_payload=payload.model_dump(mode="json"),
                        vision_output={},
                        llm_output={},
                        duplicate_output=fallback.duplicate_info.model_dump(mode="json"),
                        routing_output={},
                        confidence_output={"error": str(exc)},
                        final_output=fallback.model_dump(mode="json"),
                    )
                )
            except Exception:
                logger.exception("Failed to persist fallback AI decision log", extra={"request_id": request_id})
            return fallback

    async def _resolve_duplicate_task(
        self,
        *,
        duplicate_task: "asyncio.Task[DuplicateResult]",
        fallback_text: str,
        location_geo: dict,
    ) -> DuplicateResult:
        result = await duplicate_task
        if result.similarity_score > 0.0 or len(fallback_text) < 10:
            return result
        return await self.duplicate_engine.find_similar_complaints(fallback_text, location_geo)

    @staticmethod
    def _to_geojson_location(payload: ComplaintAIRequest) -> dict:
        if not payload.location:
            return {}
        return {
            "type": "Point",
            "coordinates": [payload.location.longitude, payload.location.latitude],
        }

    async def _enrich_context(self, payload: ComplaintAIRequest, user_id: str) -> dict:
        now_iso = datetime.now(timezone.utc).isoformat()
        user_city = None
        try:
            if ObjectId.is_valid(user_id):
                user_doc = await self.db.users.find_one({"_id": ObjectId(user_id)}, {"city_id": 1})
                if user_doc and user_doc.get("city_id"):
                    user_city = str(user_doc["city_id"])
        except Exception:
            logger.exception("Failed to fetch user profile enrichment")

        nearby: list[str] = []
        location_geo = self._to_geojson_location(payload)
        coords = location_geo.get("coordinates")
        if isinstance(coords, list) and len(coords) == 2:
            try:
                nearby_docs = await self.db.complaints.find(
                    {
                        "location": {
                            "$near": {
                                "$geometry": {"type": "Point", "coordinates": coords},
                                "$maxDistance": 500,
                            }
                        }
                    },
                    {"category": 1, "ticket_number": 1},
                ).limit(10).to_list(length=10)
                nearby = [
                    f"{doc.get('ticket_number', 'unknown')}:{doc.get('category', 'other')}"
                    for doc in nearby_docs
                ]
            except Exception:
                logger.exception("Failed to load nearby complaints enrichment")

        return {
            "upload_time": now_iso,
            "user_profile_city": user_city or payload.city_id,
            "nearby_complaints": nearby,
        }

    @staticmethod
    def _fallback_response(request_id: str) -> ComplaintAIResponse:
        return ComplaintAIResponse(
            status="fallback",
            request_id=request_id,
            ai_suggestions=AISuggestions(
                category=ComplaintCategory.OTHER,
                sub_category="unknown",
                severity=ComplaintPriority.MEDIUM,
                suggested_department_id=None,
                suggested_department_name=None,
                summary="AI could not confidently analyze this complaint. Please fill details manually.",
                confidence=0.35,
                vision=VisionResult(
                    detected_objects=[],
                    scene_type="unknown",
                    caption="Analysis unavailable.",
                ),
            ),
            routing_validation={
                "suggested_department_raw": "unknown",
                "final_department_id": None,
                "final_department_name": None,
                "was_overridden": False,
                "reason": "Routing validation unavailable in fallback mode.",
            },
            requires_user_confirmation=True,
            duplicate_info=DuplicateResult(
                is_duplicate=False,
                similarity_score=0.0,
                similar_ids=[],
            ),
            risk_flags=["manual_review_required", "ai_fallback"],
            warnings=[],
        )
