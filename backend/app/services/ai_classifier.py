"""
app/services/ai_classifier.py
------------------------------
Keyword-based complaint classifier with Hindi/Hinglish support. (Phase 3)

classify_complaint(title, description) → (ComplaintCategory, confidence)
suggest_categories(title, description, top_k) → [(category, confidence), ...]
"""

import re
from typing import Optional, Tuple, List
from app.core.enums import ComplaintCategory

CATEGORY_KEYWORDS: dict[ComplaintCategory, set[str]] = {
    ComplaintCategory.GARBAGE_SANITATION: {
        "garbage", "trash", "waste", "litter", "dump", "dustbin", "sanitation",
        "rubbish", "refuse", "dirty", "smell", "stink", "flies", "rats",
        "sweeper", "cleaning", "mcd", "municipal", "कूड़ा", "कचरा", "गंदगी", "सफाई", "कूड़ेदान",
        "kooda", "kachra", "gandagi", "safai",
    },
    ComplaintCategory.WATER_LEAKAGE: {
        "water", "leak", "leakage", "pipe", "burst", "overflow", "drip",
        "tap", "faucet", "supply", "no water", "jal", "pipeline",
        "water board", "tank", "valve", "पानी", "रिसाव", "नल", "पाइप", "जल", "टंकी", "पानी नहीं",
        "paani", "risav", "jal board",
    },
    ComplaintCategory.ELECTRICITY_STREETLIGHT: {
        "electricity", "power", "light", "streetlight", "lamp", "pole",
        "transformer", "outage", "no power", "blackout", "voltage",
        "wire", "cable", "meter", "bill", "discom", "bijli", "बिजली", "बत्ती", "लाइट", "ट्रांसफार्मर", "बिजली नहीं",
        "batti", "current", "power cut",
    },
    ComplaintCategory.ROAD_POTHOLE: {
        "road", "pothole", "crater", "crack", "damage", "repair",
        "pavement", "highway", "street", "construction", "pwd",
        "asphalt", "tar", "patch", "सड़क", "गड्ढा", "रोड", "मरम्मत",
        "sadak", "gaddha",
    },
    ComplaintCategory.SEWER_BLOCKAGE: {
        "sewer", "sewage", "drain", "drainage", "blockage", "clog",
        "overflow", "manhole", "choke", "foul smell", "waste water",
        "gutter", "nalla", "nala", "नाली", "सीवर", "गटर", "रुकावट", "बदबू",
        "naali", "block",
    },
    ComplaintCategory.POLICE_SAFETY: {
        "police", "safety", "security", "crime", "theft", "robbery",
        "assault", "fight", "violence", "danger", "emergency",
        "law", "order", "station", "fir", "complaint", "harassment",
        "accident", "injury", "threat", "पुलिस", "सुरक्षा", "चोरी", "लड़ाई", "खतरा", "दुर्घटना",
        "chori", "khatra", "ladai",
    },
}

KEYWORD_MATCH_SCORE = 0.25
TITLE_BOOST = 0.30
CONFIDENCE_THRESHOLD = 0.50


def _clean_text(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^\w\s\u0900-\u097F]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _tokenize(text: str) -> set[str]:
    words = text.split()
    tokens = set(words)
    for i in range(len(words) - 1):
        bigram = f"{words[i]} {words[i+1]}"
        tokens.add(bigram)
    return tokens


def classify_complaint(title: str, description: str) -> Tuple[ComplaintCategory, float]:
    """
    Classify a complaint into a category using keyword matching.

    Returns:
        (ComplaintCategory, confidence_score 0.0–1.0)
    """
    clean_title = _clean_text(title)
    clean_desc = _clean_text(description)
    title_tokens = _tokenize(clean_title)
    desc_tokens = _tokenize(clean_desc)
    all_tokens = title_tokens | desc_tokens

    scores: dict[ComplaintCategory, float] = {}

    for category, keywords in CATEGORY_KEYWORDS.items():
        score = 0.0
        for keyword in keywords:
            keyword_clean = _clean_text(keyword)
            if keyword_clean in all_tokens:
                score += KEYWORD_MATCH_SCORE
                if keyword_clean in title_tokens:
                    score += TITLE_BOOST
            elif keyword_clean in clean_title or keyword_clean in clean_desc:
                score += KEYWORD_MATCH_SCORE * 0.5
        scores[category] = min(1.0, score)

    if not scores:
        return ComplaintCategory.OTHER, 0.0

    best_category = max(scores, key=scores.get)
    best_score = scores[best_category]

    if best_score < CONFIDENCE_THRESHOLD:
        return ComplaintCategory.OTHER, best_score

    return best_category, round(best_score, 4)


def suggest_categories(
    title: str, description: str, top_k: int = 3
) -> List[Tuple[ComplaintCategory, float]]:
    """Return top-k most likely categories with confidence scores."""
    clean_title = _clean_text(title)
    clean_desc = _clean_text(description)
    title_tokens = _tokenize(clean_title)
    desc_tokens = _tokenize(clean_desc)
    all_tokens = title_tokens | desc_tokens

    scores: dict[ComplaintCategory, float] = {}

    for category, keywords in CATEGORY_KEYWORDS.items():
        score = 0.0
        for keyword in keywords:
            keyword_clean = _clean_text(keyword)
            if keyword_clean in all_tokens:
                score += KEYWORD_MATCH_SCORE
                if keyword_clean in title_tokens:
                    score += TITLE_BOOST
            elif keyword_clean in clean_title or keyword_clean in clean_desc:
                score += KEYWORD_MATCH_SCORE * 0.5
        if score > 0:
            scores[category] = min(1.0, score)

    sorted_scores = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    return [(cat, round(score, 4)) for cat, score in sorted_scores[:top_k]]
