from __future__ import annotations

from dataclasses import dataclass

from app.ai.schemas import ConfidenceResult, DuplicateResult, RoutingValidationResult, VisionResult


@dataclass
class ConfidenceEngine:
    threshold: float = 0.75

    def compute(
        self,
        *,
        llm_confidence: float,
        vision_output: VisionResult,
        duplicate_output: DuplicateResult,
        routing_output: RoutingValidationResult,
    ) -> ConfidenceResult:
        risk_flags: list[str] = []

        object_signal = min(1.0, len(vision_output.detected_objects) / 5.0)
        base = (llm_confidence * 0.7) + (object_signal * 0.2) + ((1.0 - duplicate_output.similarity_score) * 0.1)

        if duplicate_output.is_duplicate:
            base -= 0.2
            risk_flags.append("possible_duplicate")

        if routing_output.was_overridden:
            base -= 0.08
            risk_flags.append("routing_overridden")

        final_score = max(0.0, min(1.0, round(base, 3)))
        if final_score >= 0.75:
            level = "high"
            requires_manual = False
            requires_manual_category = False
        elif final_score >= 0.5:
            level = "medium"
            requires_manual = True
            requires_manual_category = False
            risk_flags.append("user_confirmation_required")
        else:
            level = "low"
            requires_manual = True
            requires_manual_category = True
            risk_flags.append("manual_category_selection_required")

        if requires_manual:
            risk_flags.append("manual_review_required")

        return ConfidenceResult(
            final_confidence=final_score,
            threshold=self.threshold,
            requires_manual_confirmation=requires_manual,
            requires_manual_category_selection=requires_manual_category,
            confidence_level=level,
            risk_flags=sorted(set(risk_flags)),
        )
