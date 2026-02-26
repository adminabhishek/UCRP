from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import List, Protocol

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.ai.schemas import DuplicateResult
from app.core.logging import get_logger

logger = get_logger(__name__)


class EmbeddingProvider(Protocol):
    async def embed_text(self, text: str) -> List[float]:
        """Return dense embedding vector for input text."""


@dataclass
class HashEmbeddingProvider:
    """
    Deterministic embedding provider abstraction for local operation.
    Swap with managed embedding API without touching duplicate engine callers.
    """

    dimensions: int = 128

    async def embed_text(self, text: str) -> List[float]:
        tokens = [t for t in text.lower().split() if t]
        if not tokens:
            return [0.0] * self.dimensions

        vector = [0.0] * self.dimensions
        for token in tokens:
            vector[hash(token) % self.dimensions] += 1.0

        norm = math.sqrt(sum(v * v for v in vector)) or 1.0
        return [v / norm for v in vector]


def _cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    if len(vec_a) != len(vec_b) or not vec_a:
        return 0.0
    return max(0.0, min(1.0, sum(a * b for a, b in zip(vec_a, vec_b))))


class DuplicateEngine:
    def __init__(self, db: AsyncIOMotorDatabase, embedding_provider: EmbeddingProvider):
        self.db = db
        self.embedding_provider = embedding_provider

    async def find_similar_complaints(self, text: str, location: dict) -> DuplicateResult:
        clean_text = (text or "").strip()
        if len(clean_text) < 10:
            return DuplicateResult(is_duplicate=False, similarity_score=0.0, similar_ids=[])

        query: dict = {"created_at": {"$gte": datetime.now(timezone.utc) - timedelta(days=30)}}

        coords = location.get("coordinates") if isinstance(location, dict) else None
        if isinstance(coords, list) and len(coords) == 2:
            query["location"] = {
                "$near": {
                    "$geometry": {"type": "Point", "coordinates": coords},
                    "$maxDistance": 1500,
                }
            }

        candidates = await self.db.complaints.find(
            query,
            {"_id": 1, "title": 1, "description": 1},
        ).limit(200).to_list(length=200)

        if not candidates:
            return DuplicateResult(is_duplicate=False, similarity_score=0.0, similar_ids=[])

        base_embedding = await self.embedding_provider.embed_text(clean_text)
        scored: list[tuple[str, float]] = []
        for item in candidates:
            candidate_text = f"{item.get('title', '')}. {item.get('description', '')}".strip()
            candidate_embedding = await self.embedding_provider.embed_text(candidate_text)
            score = _cosine_similarity(base_embedding, candidate_embedding)
            scored.append((str(item["_id"]), score))

        scored.sort(key=lambda x: x[1], reverse=True)
        top = scored[:3]
        top_score = top[0][1] if top else 0.0
        similar_ids = [item_id for item_id, score in top if score >= 0.65]

        result = DuplicateResult(
            is_duplicate=top_score >= 0.8,
            similarity_score=round(top_score, 3),
            similar_ids=similar_ids,
        )
        logger.info(
            "Duplicate detection complete",
            extra={"is_duplicate": result.is_duplicate, "similarity_score": result.similarity_score},
        )
        return result
