import re
import secrets
from sqlalchemy.orm import Session

from app.models.entities import Survey


def slugify(text: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9\s-]", "", text).strip().lower()
    cleaned = re.sub(r"[\s_-]+", "-", cleaned).strip("-")
    return cleaned[:80] or f"survey-{secrets.token_hex(3)}"


def generate_unique_slug(db: Session, desired: str, exclude_id: str | None = None) -> str:
    base = slugify(desired)
    candidate = base
    counter = 2
    while True:
        q = db.query(Survey).filter(Survey.slug == candidate)
        if exclude_id:
            q = q.filter(Survey.id != exclude_id)
        if q.first() is None:
            return candidate
        candidate = f"{base}-{counter}"
        counter += 1


DEFAULT_SDC_TEMPLATE_QUESTIONS = [
    {
        "type": "single_choice",
        "category": "Track",
        "prompt": "Which SDC Bootcamp track did you attend?",
        "helper_text": "Helps us tailor recommendations per track.",
        "options": {"choices": ["Vibe Coding", "Vibe Analysis", "Both"]},
        "required": True,
        "sort_order": 0,
    },
    {
        "type": "rating",
        "category": "Overall",
        "prompt": "How would you rate your overall bootcamp experience?",
        "helper_text": "1 = Needs major improvement, 5 = Outstanding",
        "options": {"min": 1, "max": 5, "minLabel": "Poor", "maxLabel": "Outstanding"},
        "required": True,
        "sort_order": 1,
    },
    {
        "type": "rating",
        "category": "Instructor Clarity",
        "prompt": "How clear and engaging were the instructors?",
        "helper_text": "Consider explanations, live demos, and Q&A handling.",
        "options": {"min": 1, "max": 5, "minLabel": "Unclear", "maxLabel": "Very Clear"},
        "required": True,
        "sort_order": 2,
    },
    {
        "type": "rating",
        "category": "Hands-on Labs",
        "prompt": "How valuable were the hands-on labs and practical exercises?",
        "helper_text": "Rate how well the exercises reinforced core concepts.",
        "options": {"min": 1, "max": 5, "minLabel": "Low Value", "maxLabel": "Very Valuable"},
        "required": True,
        "sort_order": 3,
    },
    {
        "type": "rating",
        "category": "Pacing",
        "prompt": "How appropriate was the pacing and difficulty level?",
        "helper_text": "1 = Too fast/hard to follow, 5 = Just right",
        "options": {"min": 1, "max": 5, "minLabel": "Off Pace", "maxLabel": "Just Right"},
        "required": True,
        "sort_order": 4,
    },
    {
        "type": "rating",
        "category": "Tools & Setup",
        "prompt": "How smooth were the tools, AI workflows, and environment setup?",
        "helper_text": "Think about installation, API keys, templates, and starter repos.",
        "options": {"min": 1, "max": 5, "minLabel": "Frustrating", "maxLabel": "Seamless"},
        "required": True,
        "sort_order": 5,
    },
    {
        "type": "rating",
        "category": "Content Depth",
        "prompt": "How well did the content depth meet your expectations?",
        "helper_text": "1 = Too shallow or too rushed, 5 = Deep and practical",
        "options": {"min": 1, "max": 5, "minLabel": "Too Basic", "maxLabel": "Excellent Depth"},
        "required": True,
        "sort_order": 6,
    },
    {
        "type": "nps",
        "category": "NPS",
        "prompt": "How likely are you to recommend the SDC Vibe Coding & Vibe Analysis Bootcamp to a colleague or friend?",
        "helper_text": "0 = Not at all likely, 10 = Extremely likely",
        "options": {"min": 0, "max": 10},
        "required": True,
        "sort_order": 7,
    },
    {
        "type": "multi_choice",
        "category": "Highlights",
        "prompt": "Which parts of the bootcamp did you enjoy the most?",
        "helper_text": "Select all that apply.",
        "options": {
            "choices": [
                "Live Vibe Coding Demos",
                "Data Analysis & Insights Labs",
                "Prompt Engineering Tips",
                "Mentor Q&A Support",
                "Real-World Capstone Project",
                "Peer Collaboration",
            ]
        },
        "required": False,
        "sort_order": 8,
    },
    {
        "type": "yes_no",
        "category": "Readiness",
        "prompt": "Do you feel confident applying these workflows in your own projects?",
        "helper_text": "",
        "options": None,
        "required": False,
        "sort_order": 9,
    },
    {
        "type": "long_text",
        "category": "Qualitative Positive",
        "prompt": "What worked best for you during the bootcamp?",
        "helper_text": "Share a moment, tool, or exercise you loved.",
        "options": {"placeholder": "e.g., The live dashboard lab really clicked for me..."},
        "required": False,
        "sort_order": 10,
    },
    {
        "type": "long_text",
        "category": "Qualitative Improvement",
        "prompt": "What should we improve for the next session or cohort?",
        "helper_text": "Be candid — your feedback directly drives our next iteration.",
        "options": {"placeholder": "e.g., Share the setup guide a day earlier..."},
        "required": False,
        "sort_order": 11,
    },
]
