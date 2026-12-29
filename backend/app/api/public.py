from __future__ import annotations

import time
from collections import defaultdict, deque
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.ml.pipeline import tag_single_response
from app.models.entities import Answer, Question, Response, Survey
from app.schemas.schemas import PublicSurveyOut, QuestionOut, ResponseSubmitRequest

router = APIRouter(prefix="/api/public", tags=["public"])

# Lightweight in-memory burst rate limiter: max 25 submissions per IP per minute
_RATE_WINDOW = 60.0
_RATE_LIMIT = 25
_ip_hits: dict[str, deque[float]] = defaultdict(deque)


def _check_rate_limit(request: Request):
    client_ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    q = _ip_hits[client_ip]
    while q and now - q[0] > _RATE_WINDOW:
        q.popleft()
    if len(q) >= _RATE_LIMIT:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many submissions from this connection. Please wait a minute and try again.",
        )
    q.append(now)


def _availability(db: Session, survey: Survey) -> tuple[bool, str | None]:
    if survey.status == "draft":
        return False, "This survey has not been published yet."
    if survey.status == "closed":
        return False, "This survey is now closed and no longer accepting responses."
    now = datetime.now(timezone.utc)
    if survey.opens_at:
        opens = survey.opens_at if survey.opens_at.tzinfo else survey.opens_at.replace(tzinfo=timezone.utc)
        if now < opens:
            return False, "This survey is not open yet. Please check back later."
    if survey.closes_at:
        closes = survey.closes_at if survey.closes_at.tzinfo else survey.closes_at.replace(tzinfo=timezone.utc)
        if now > closes:
            return False, "This survey deadline has passed."
    if survey.max_responses:
        cnt = db.query(Response.id).filter(Response.survey_id == survey.id).count()
        if cnt >= survey.max_responses:
            return False, "This survey has reached its maximum number of responses."
    return True, None


@router.get("/surveys/{slug}", response_model=PublicSurveyOut)
def get_public_survey(slug: str, db: Session = Depends(get_db)):
    survey = (
        db.query(Survey)
        .options(joinedload(Survey.questions))
        .filter(Survey.slug == slug)
        .first()
    )
    if not survey:
        raise HTTPException(status_code=404, detail="Survey not found. Check your link and try again.")
    accepting, reason = _availability(db, survey)
    qs = [QuestionOut.model_validate(q) for q in survey.questions if not q.is_archived]
    qs.sort(key=lambda x: x.sort_order)
    return PublicSurveyOut(
        id=survey.id,
        title=survey.title,
        slug=survey.slug,
        description=survey.description,
        welcome_message=survey.welcome_message,
        thank_you_message=survey.thank_you_message,
        track=survey.track,
        cohort=survey.cohort,
        status=survey.status,
        is_anonymous=survey.is_anonymous,
        prevent_duplicates=survey.prevent_duplicates,
        is_accepting_responses=accepting,
        unavailable_reason=reason,
        questions=qs,
    )


@router.post("/surveys/{slug}/responses", status_code=status.HTTP_201_CREATED)
def submit_public_response(
    slug: str,
    payload: ResponseSubmitRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    _check_rate_limit(request)

    survey = (
        db.query(Survey)
        .options(joinedload(Survey.questions))
        .filter(Survey.slug == slug)
        .first()
    )
    if not survey:
        raise HTTPException(status_code=404, detail="Survey not found")

    accepting, reason = _availability(db, survey)
    if not accepting:
        raise HTTPException(status_code=400, detail=reason or "Survey is not accepting responses.")

    if survey.prevent_duplicates and payload.submission_token:
        existing = (
            db.query(Response.id)
            .filter(
                Response.survey_id == survey.id,
                Response.submission_token == payload.submission_token,
            )
            .first()
        )
        if existing:
            raise HTTPException(
                status_code=409,
                detail="You have already submitted feedback for this survey from this browser.",
            )

    active_questions = {q.id: q for q in survey.questions if not q.is_archived}
    answers_by_qid = {a.question_id: a for a in payload.answers}

    # Validate required questions and answer ranges
    derived_track = payload.track_selected or (survey.track if survey.track in ("Vibe Coding", "Vibe Analysis") else "Both")
    for qid, q in active_questions.items():
        ans = answers_by_qid.get(qid)
        has_val = False
        if ans:
            if q.type in ("rating", "nps", "yes_no"):
                has_val = ans.numeric_value is not None
                if has_val and q.type == "rating" and not (1 <= ans.numeric_value <= 5):
                    raise HTTPException(status_code=422, detail=f"Rating for '{q.prompt}' must be between 1 and 5.")
                if has_val and q.type == "nps" and not (0 <= ans.numeric_value <= 10):
                    raise HTTPException(status_code=422, detail=f"NPS for '{q.prompt}' must be between 0 and 10.")
            elif q.type in ("short_text", "long_text"):
                has_val = bool(ans.text_value and ans.text_value.strip())
            elif q.type == "single_choice":
                has_val = bool(ans.text_value and ans.text_value.strip())
                if has_val and (q.category or "").strip().lower() == "track":
                    if ans.text_value.strip() in ("Vibe Coding", "Vibe Analysis", "Both"):
                        derived_track = ans.text_value.strip()
            elif q.type == "multi_choice":
                has_val = bool(isinstance(ans.json_value, list) and len(ans.json_value) > 0)

        if q.required and not has_val:
            raise HTTPException(status_code=422, detail=f"Please answer the required question: '{q.prompt}'")

    resp = Response(
        survey_id=survey.id,
        track_selected=derived_track,
        session_label=(payload.session_label or survey.cohort or "General")[:80],
        respondent_name=None if survey.is_anonymous else (payload.respondent_name or None),
        respondent_email=None if survey.is_anonymous else (payload.respondent_email or None),
        submission_token=payload.submission_token,
        submitted_at=datetime.now(timezone.utc),
    )
    db.add(resp)
    db.flush()

    for qid, ans in answers_by_qid.items():
        if qid not in active_questions:
            continue
        q = active_questions[qid]
        db.add(
            Answer(
                response_id=resp.id,
                question_id=qid,
                numeric_value=ans.numeric_value,
                text_value=ans.text_value.strip() if isinstance(ans.text_value, str) else None,
                json_value=ans.json_value,
            )
        )

    db.flush()
    # Refresh with relationships so immediate ML sentiment tagging works cleanly
    full_resp = (
        db.query(Response)
        .options(joinedload(Response.answers).joinedload(Answer.question))
        .filter(Response.id == resp.id)
        .first()
    )
    tag = tag_single_response(db, full_resp)
    db.commit()

    return {
        "id": resp.id,
        "survey_id": survey.id,
        "track_selected": resp.track_selected,
        "thank_you_message": survey.thank_you_message,
        "sentiment_label": tag.sentiment_label,
    }
