"""
app/services/priority_engine.py
---------------------------------
Rule-based priority scoring engine for UCRP complaints. (Phase 2)

score_complaint(category, title, description) → (raw_score, ComplaintPriority)

Score → Priority bucket mapping:
  0.0 – 0.35  → LOW
  0.35 – 0.60 → MEDIUM
  0.60 – 0.80 → HIGH
  0.80 – 1.0  → CRITICAL
"""

from app.core.enums import ComplaintCategory, ComplaintPriority


# ── Category base weights ─────────────────────────────────────────────────────

CATEGORY_WEIGHTS: dict[ComplaintCategory, float] = {
    ComplaintCategory.POLICE_SAFETY:           0.80,
    ComplaintCategory.WATER_LEAKAGE:           0.65,
    ComplaintCategory.ELECTRICITY_STREETLIGHT: 0.60,
    ComplaintCategory.SEWER_BLOCKAGE:          0.55,
    ComplaintCategory.ROAD_POTHOLE:            0.40,
    ComplaintCategory.GARBAGE_SANITATION:      0.35,
    ComplaintCategory.OTHER:                   0.30,
}


# ── Urgency keywords ──────────────────────────────────────────────────────────

CRITICAL_KEYWORDS = {
    "fire", "accident", "death", "dead", "dying", "explosion",
    "collapse", "flood", "emergency", "critical", "life-threatening",
    "injured", "hospital", "bleeding", "attack", "crime", "shooting",
    "पानी नहीं", "आग", "मौत",
}

HIGH_KEYWORDS = {
    "urgent", "dangerous", "broken", "no water", "no power", "no electricity",
    "blocked", "overflow", "sewage", "smell", "dark", "pothole accident",
    "बिजली नहीं", "खराब",
}


def _keyword_boost(text: str) -> float:
    """Scan text for urgency keywords. Returns a boost value between 0.0 and 0.25."""
    text_lower = text.lower()
    for kw in CRITICAL_KEYWORDS:
        if kw in text_lower:
            return 0.25
    for kw in HIGH_KEYWORDS:
        if kw in text_lower:
            return 0.15
    return 0.0


def _priority_from_score(score: float) -> ComplaintPriority:
    """Map a 0.0–1.0 score to a priority bucket."""
    if score >= 0.80:
        return ComplaintPriority.CRITICAL
    elif score >= 0.60:
        return ComplaintPriority.HIGH
    elif score >= 0.35:
        return ComplaintPriority.MEDIUM
    else:
        return ComplaintPriority.LOW


def score_complaint(
    category: ComplaintCategory,
    title: str,
    description: str,
) -> tuple[float, ComplaintPriority]:
    """
    Compute a priority score and bucket for a complaint.

    Returns:
        Tuple of (raw_score: float, priority: ComplaintPriority)
    """
    base = CATEGORY_WEIGHTS.get(category, 0.30)
    combined_text = f"{title} {description}"
    boost = _keyword_boost(combined_text)
    raw_score = min(1.0, base + boost)
    priority = _priority_from_score(raw_score)
    return round(raw_score, 4), priority
