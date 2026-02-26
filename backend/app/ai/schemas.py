from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator

from app.core.enums import ComplaintCategory, ComplaintPriority


class StrictBaseModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class AILocation(StrictBaseModel):
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    address_text: Optional[str] = Field(default=None, max_length=500)
    state: Optional[str] = Field(default=None, max_length=100)
    city: Optional[str] = Field(default=None, max_length=100)
    ward: Optional[str] = Field(default=None, max_length=100)
    pincode: Optional[str] = Field(default=None, max_length=20)


class ComplaintAIRequest(StrictBaseModel):
    media_url: HttpUrl
    media_type: Literal["image", "video"] = "image"
    state_id: str = Field(..., min_length=1)
    city_id: str = Field(..., min_length=1)
    location: Optional[AILocation] = None
    user_text: Optional[str] = Field(default=None, max_length=2000)


class VisionResult(StrictBaseModel):
    detected_objects: List[str] = Field(default_factory=list, max_length=50)
    scene_type: str = Field(..., min_length=1, max_length=100)
    caption: str = Field(..., min_length=1, max_length=1000)


class ClassificationContext(StrictBaseModel):
    caption: str = Field(..., min_length=1, max_length=1000)
    detected_objects: List[str] = Field(default_factory=list, max_length=50)
    location: Optional[AILocation] = None
    user_text: Optional[str] = Field(default=None, max_length=2000)
    upload_time: Optional[str] = None
    user_profile_city: Optional[str] = None
    nearby_complaints: List[str] = Field(default_factory=list, max_length=20)


class ClassificationResult(StrictBaseModel):
    category: ComplaintCategory
    sub_category: str = Field(..., min_length=1, max_length=100)
    severity: ComplaintPriority
    suggested_department: str = Field(..., min_length=1, max_length=150)
    summary: str = Field(..., min_length=1, max_length=1000)
    confidence: float = Field(..., ge=0.0, le=1.0)


class DuplicateResult(StrictBaseModel):
    is_duplicate: bool
    similarity_score: float = Field(..., ge=0.0, le=1.0)
    similar_ids: List[str] = Field(default_factory=list, max_length=10)


class RoutingValidationResult(StrictBaseModel):
    suggested_department_raw: str = Field(..., min_length=1, max_length=150)
    final_department_id: Optional[str] = None
    final_department_name: Optional[str] = None
    was_overridden: bool = False
    reason: str = Field(..., min_length=1, max_length=500)


class ConfidenceResult(StrictBaseModel):
    final_confidence: float = Field(..., ge=0.0, le=1.0)
    threshold: float = Field(..., ge=0.0, le=1.0)
    requires_manual_confirmation: bool
    requires_manual_category_selection: bool = False
    confidence_level: Literal["high", "medium", "low"]
    risk_flags: List[str] = Field(default_factory=list, max_length=10)


class AISuggestions(StrictBaseModel):
    category: ComplaintCategory
    sub_category: str = Field(..., min_length=1, max_length=100)
    severity: ComplaintPriority
    suggested_department_id: Optional[str] = None
    suggested_department_name: Optional[str] = None
    summary: str = Field(..., min_length=1, max_length=1000)
    confidence: float = Field(..., ge=0.0, le=1.0)
    vision: VisionResult


class ComplaintAIResponse(StrictBaseModel):
    status: Literal["ok", "fallback"]
    request_id: str = Field(..., min_length=8, max_length=64)
    ai_suggestions: AISuggestions
    routing_validation: RoutingValidationResult
    requires_user_confirmation: bool
    duplicate_info: DuplicateResult
    risk_flags: List[str] = Field(default_factory=list, max_length=10)
    warnings: List[str] = Field(default_factory=list, max_length=10)


class AIDecisionLog(StrictBaseModel):
    request_id: str
    user_id: str
    request_payload: Dict[str, Any]
    vision_output: Dict[str, Any]
    llm_output: Dict[str, Any]
    duplicate_output: Dict[str, Any]
    routing_output: Dict[str, Any]
    confidence_output: Dict[str, Any]
    final_output: Dict[str, Any]

    @field_validator("request_id", "user_id")
    @classmethod
    def _non_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("value cannot be empty")
        return value
