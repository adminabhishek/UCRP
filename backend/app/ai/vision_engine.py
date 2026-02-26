from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urlparse

import httpx

from app.ai.schemas import VisionResult
from app.core.logging import get_logger

logger = get_logger(__name__)


class VisionProvider(Protocol):
    async def analyze_image(self, media_url: str) -> dict:
        """Return provider-native vision output as a dict."""


@dataclass
class HTTPVisionProvider:
    """
    External vision-provider adapter.
    Replace this class with a concrete provider integration.
    """

    endpoint: str | None = None
    timeout_seconds: float = 10.0

    async def analyze_image(self, media_url: str) -> dict:
        if not self.endpoint:
            return self._fallback_payload(media_url)

        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            response = await client.post(self.endpoint, json={"media_url": media_url})
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict):
                raise ValueError("Vision provider returned a non-object response.")
            return payload

    @staticmethod
    def _fallback_payload(media_url: str) -> dict:
        path = urlparse(media_url).path.lower()
        tokens = [x for x in path.replace("-", "_").split("_") if x]

        obj_candidates = {
            "garbage": "garbage",
            "trash": "garbage",
            "pothole": "pothole",
            "drain": "drain",
            "sewer": "sewer",
            "water": "water",
            "leak": "water_leak",
            "streetlight": "streetlight",
            "electric": "electric_pole",
        }

        detected = [v for k, v in obj_candidates.items() if any(k in t for t in tokens)]
        if not detected:
            detected = ["public_infrastructure"]

        return {
            "detected_objects": detected[:10],
            "scene_type": "outdoor_street",
            "caption": "Citizen submitted media showing a civic issue in public space.",
        }


class VisionEngine:
    def __init__(self, provider: VisionProvider):
        self.provider = provider

    async def analyze_media(self, media_url: str) -> VisionResult:
        """
        Analyze an image and return normalized, schema-validated output.
        """
        payload = await self.provider.analyze_image(media_url)
        result = VisionResult.model_validate(payload, strict=True)
        logger.info(
            "Vision analysis complete",
            extra={"objects_count": len(result.detected_objects), "scene_type": result.scene_type},
        )
        return result

