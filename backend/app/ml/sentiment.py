from __future__ import annotations

import re
from typing import Any

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

_analyzer = SentimentIntensityAnalyzer()

# Lightweight topic lexicon tailored to SDC Vibe Coding & Vibe Analysis Bootcamp
TOPIC_KEYWORDS: dict[str, list[str]] = {
    "Tools & Setup": [
        "setup", "install", "installation", "api key", "key", "environment", "env", "repo",
        "github", "cursor", "vscode", "ide", "notebook", "colab", "tool", "tools", "broken",
        "error", "config", "dependency", "dependencies", "docker", "python", "إعداد", "تثبيت", "أدوات",
    ],
    "Pacing": [
        "fast", "slow", "pace", "pacing", "rushed", "rush", "speed", "quickly", "too quick",
        "catch up", "behind", "overwhelming", "follow along", "سريع", "بطيء", "وتيرة",
    ],
    "Hands-on Labs": [
        "lab", "labs", "exercise", "exercises", "hands-on", "hands on", "practical", "practice",
        "project", "capstone", "build", "coding", "demo", "demos", "notebook", "dashboard",
        "dataset", "تطبيق", "عملي", "مشروع", "تمارين",
    ],
    "Instructor Clarity": [
        "instructor", "instructors", "teacher", "mentor", "explain", "explained", "explanation",
        "clarity", "clear", "unclear", "confusing", "engaging", "speaker", "presenter", "q&a",
        "مدرب", "شرح", "واضح", "ملهم",
    ],
    "Content Depth": [
        "depth", "deep", "basic", "advanced", "beginner", "content", "curriculum", "material",
        "slides", "theory", "examples", "real-world", "real world", "prompt", "prompts", "vibe",
        "محتوى", "عمق", "مبتدئ", "متقدم",
    ],
    "Schedule & Time": [
        "time", "break", "breaks", "long", "short", "schedule", "session", "hours", "timing",
        "duration", "evening", "weekend", "recording", "recordings", "وقت", "استراحة", "جدول",
    ],
    "Support & Community": [
        "support", "help", "discord", "slack", "community", "peer", "team", "group",
        "collaboration", "feedback", "office hours", "ta", "assistant", "دعم", "مجتمع", "مساعدة",
    ],
}

# Small Arabic polarity hints so bilingual comments get reasonable fallback scores
_ARABIC_POS = ["ممتاز", "رائع", "جميل", "مفيد", "واضح", "أحببت", "شكرا", "شكرًا", "مذهل", "حلو"]
_ARABIC_NEG = ["سيء", "صعب", "مشكلة", "سريع جدا", "بطيء", "غير واضح", "ممل", "فشل", "ناقص", "مربك"]


def extract_topics(text: str) -> list[str]:
    if not text:
        return []
    low = text.lower()
    matched: list[str] = []
    for topic, keywords in TOPIC_KEYWORDS.items():
        for kw in keywords:
            if " " in kw or any("\u0600" <= ch <= "\u06ff" for ch in kw):
                if kw in low:
                    matched.append(topic)
                    break
            else:
                if re.search(rf"\b{re.escape(kw)}\b", low):
                    matched.append(topic)
                    break
    return matched


def score_sentiment(
    text_positive: str = "",
    text_improvement: str = "",
    text_other: str = "",
    overall_rating: float | None = None,
) -> dict[str, Any]:
    """Compute sentiment score, label, confidence, topics, and rating-sentiment mismatch."""
    combined = " ".join(t.strip() for t in [text_positive, text_improvement, text_other] if t and t.strip())
    topics = extract_topics(combined)

    if not combined:
        # No qualitative text: derive weak neutral or rating-aligned fallback
        if overall_rating is not None:
            if overall_rating >= 4.0:
                return {
                    "sentiment_label": "positive",
                    "sentiment_score": round((overall_rating - 3.0) / 2.5, 3),
                    "confidence": 0.42,
                    "topics": topics,
                    "mismatch_flag": False,
                    "mismatch_reason": None,
                }
            if overall_rating <= 2.5:
                return {
                    "sentiment_label": "negative",
                    "sentiment_score": round((overall_rating - 3.0) / 2.5, 3),
                    "confidence": 0.42,
                    "topics": topics,
                    "mismatch_flag": False,
                    "mismatch_reason": None,
                }
        return {
            "sentiment_label": "neutral",
            "sentiment_score": 0.0,
            "confidence": 0.3,
            "topics": topics,
            "mismatch_flag": False,
            "mismatch_reason": None,
        }

    # Analyze positive & improvement fields separately so constructive requests are weighed appropriately
    base_compound = _analyzer.polarity_scores(combined)["compound"]

    # Check if text contains Arabic characters and adjust gently
    if any("\u0600" <= ch <= "\u06ff" for ch in combined):
        low = combined.lower()
        ar_pos = sum(1 for w in _ARABIC_POS if w in low)
        ar_neg = sum(1 for w in _ARABIC_NEG if w in low)
        if ar_pos or ar_neg:
            ar_score = (ar_pos - ar_neg) / max(1, ar_pos + ar_neg)
            base_compound = (base_compound * 0.4) + (ar_score * 0.6)

    # Extra signal when negative words appear strongly in the improvement prompt
    imp_score = _analyzer.polarity_scores(text_improvement)["compound"] if text_improvement else 0.0
    pos_score = _analyzer.polarity_scores(text_positive)["compound"] if text_positive else 0.0

    # Weighted blend when both structured boxes are provided
    if text_positive and text_improvement:
        compound = 0.55 * pos_score + 0.45 * imp_score
    elif text_improvement and not text_positive:
        compound = 0.7 * imp_score + 0.3 * base_compound
    else:
        compound = base_compound

    # Penalize common bootcamp complaint phrases VADER sometimes treats as neutral
    complaint_phrases = [
        "too fast", "too slow", "kept failing", "didn't work", "did not work", "broken",
        "rushed", "hard to follow", "fell behind", "wasted time", "api key issue",
        "ran out of time", "not enough time", "confusing", "frustrating", "needs more",
        "lacking", "no breaks", "couldn't keep up", "could not keep up",
    ]
    low_combined = combined.lower()
    low_imp = (text_improvement or "").lower()
    complaint_hits = sum(1 for p in complaint_phrases if p in low_combined)
    imp_complaint_hits = sum(1 for p in complaint_phrases if p in low_imp)
    if complaint_hits > 0:
        compound = max(-1.0, compound - min(0.6, 0.22 * complaint_hits))

    compound = float(max(-1.0, min(1.0, compound)))

    if compound >= 0.12:
        label = "positive"
    elif compound <= -0.10:
        label = "negative"
    else:
        label = "neutral"

    # Confidence increases with stronger polarity and longer text
    word_count = len(combined.split())
    length_bonus = min(0.25, word_count / 60.0)
    confidence = round(min(0.97, 0.48 + abs(compound) * 0.35 + length_bonus), 2)

    mismatch_flag = False
    mismatch_reason = None
    if overall_rating is not None:
        if overall_rating >= 4.0 and (compound <= -0.22 or imp_complaint_hits >= 2):
            mismatch_flag = True
            mismatch_reason = (
                f"High rating ({int(overall_rating)}/5) paired with critical comment "
                f"(sentiment {compound:+.2f})."
            )
        elif overall_rating <= 2.0 and compound >= 0.35:
            mismatch_flag = True
            mismatch_reason = (
                f"Low rating ({int(overall_rating)}/5) paired with positive comment "
                f"(sentiment {compound:+.2f})."
            )

    return {
        "sentiment_label": label,
        "sentiment_score": round(compound, 3),
        "confidence": confidence,
        "topics": topics,
        "mismatch_flag": mismatch_flag,
        "mismatch_reason": mismatch_reason,
    }
