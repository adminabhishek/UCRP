from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Dict, Protocol

import httpx

from app.ai.schemas import ClassificationContext, ClassificationResult
from app.core.enums import ComplaintCategory, ComplaintPriority
from app.core.logging import get_logger

logger = get_logger(__name__)


class LLMProvider(Protocol):
    async def classify(self, context: dict) -> dict | str:
        """Return model output (JSON dict or JSON string)."""


@dataclass
class HTTPLLMProvider:
    """
    External LLM provider adapter.
    Replace endpoint/prompt contract without changing orchestration code.
    """

    endpoint: str | None = None
    timeout_seconds: float = 12.0

    async def classify(self, context: dict) -> dict | str:
        if not self.endpoint:
            return self._fallback(context)

        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            response = await client.post(self.endpoint, json=context)
            response.raise_for_status()
            return response.json()

    @staticmethod
    def _fallback(context: dict) -> dict:
        text = " ".join(
            [
                str(context.get("caption", "")),
                " ".join(context.get("detected_objects", [])),
                str(context.get("user_text", "")),
            ]
        ).lower()

        mapping = [
            (ComplaintCategory.GARBAGE_SANITATION, ["garbage", "trash", "waste", "dump"]),
            (ComplaintCategory.WATER_LEAKAGE, ["water", "leak", "pipeline", "overflow"]),
            (ComplaintCategory.ELECTRICITY_STREETLIGHT, ["streetlight", "electric", "power", "wire"]),
            (ComplaintCategory.ROAD_POTHOLE, ["pothole", "road", "crack", "asphalt"]),
            (ComplaintCategory.SEWER_BLOCKAGE, ["sewer", "drain", "drainage", "blockage"]),
            (ComplaintCategory.POLICE_SAFETY, ["theft", "crime", "assault", "unsafe"]),
        ]

        category = ComplaintCategory.OTHER
        confidence = 0.55
        for candidate, keys in mapping:
            if any(k in text for k in keys):
                category = candidate
                confidence = 0.78
                break

        severity = ComplaintPriority.MEDIUM
        if any(k in text for k in ["fire", "injury", "danger", "electrocution", "accident"]):
            severity = ComplaintPriority.CRITICAL
            confidence = max(confidence, 0.84)
        elif any(k in text for k in ["major", "blocked", "flood", "unsafe"]):
            severity = ComplaintPriority.HIGH
            confidence = max(confidence, 0.8)
        elif any(k in text for k in ["minor", "small", "few"]):
            severity = ComplaintPriority.LOW

        department_by_category = {
            ComplaintCategory.GARBAGE_SANITATION: "Sanitation Department",
            ComplaintCategory.WATER_LEAKAGE: "Water Works Department",
            ComplaintCategory.ELECTRICITY_STREETLIGHT: "Electricity & Streetlight Cell",
            ComplaintCategory.ROAD_POTHOLE: "Roads & Infrastructure Department",
            ComplaintCategory.SEWER_BLOCKAGE: "Sewerage Department",
            ComplaintCategory.POLICE_SAFETY: "Police & Public Safety",
            ComplaintCategory.OTHER: "Civic Operations Desk",
        }

        return {
            "category": category.value,
            "sub_category": "general",
            "severity": severity.value,
            "suggested_department": department_by_category[category],
            "summary": "AI analyzed uploaded media and citizen context to produce this complaint draft.",
            "confidence": round(confidence, 3),
        }


class LLMEngine:
    def __init__(self, provider: LLMProvider):
        self.provider = provider

    async def classify_issue(self, context: dict) -> ClassificationResult:
        normalized_context = ClassificationContext.model_validate(context, strict=True)
        last_error: Exception | None = None
        for attempt in range(2):
            try:
                raw_output = await self.provider.classify(normalized_context.model_dump())
                parsed = self._parse_provider_output(raw_output)
                result = ClassificationResult.model_validate(parsed, strict=True)
                logger.info(
                    "LLM classification complete",
                    extra={"category": result.category.value, "severity": result.severity.value, "attempt": attempt + 1},
                )
                return result
            except Exception as exc:
                last_error = exc
                logger.warning("Invalid LLM JSON output, retrying", extra={"attempt": attempt + 1})
        assert last_error is not None
        raise last_error

    @staticmethod
    def _parse_provider_output(raw_output: dict | str) -> Dict[str, Any]:
        if isinstance(raw_output, dict):
            return raw_output
        if isinstance(raw_output, str):
            parsed = json.loads(raw_output)
            if not isinstance(parsed, dict):
                raise ValueError("LLM provider output is not a JSON object.")
            return parsed
        raise ValueError("Unsupported LLM provider output type.")
