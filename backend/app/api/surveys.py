from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.security import get_current_user, require_admin
from app.models.entities import AdminUser, Answer, Question, Response, Survey
from app.schemas.schemas import (
    QuestionBase,
    QuestionOut,
    SurveyCreate,
    SurveyDetailOut,
    SurveySummaryOut,
    SurveyUpdate,
)
from app.services.templates import DEFAULT_SDC_TEMPLATE_QUESTIONS, generate_unique_slug

router = APIRouter(prefix="/api/surveys", tags=["surveys"])


def _compute_survey_stats(db: Session, survey_ids: list[str]) -> dict[str, dict]:
    if not survey_ids:
        return {}
    responses = db.query(Response.id, Response.survey_id).filter(Response.survey_id.in_(survey_ids)).all()
    resp_counts: dict[str, int] = defaultdict(int)
    resp_to_survey: dict[str, str] = {}
    for rid, sid in responses:
        resp_counts[sid] += 1
        resp_to_survey[rid] = sid

    overall_scores: dict[str, list[float]] = defaultdict(list)
    nps_scores: dict[str, list[float]] = defaultdict(list)

    if resp_to_survey:
        rows = (
            db.query(Answer.response_id, Answer.numeric_value, Question.type, Question.category)
            .join(Question, Question.id == Answer.question_id)
            .filter(
                Answer.response_id.in_(list(resp_to_survey.keys())),
                Answer.numeric_value.is_not(None),
                Question.type.in_(["rating", "nps"]),
            )
            .all()
        )
        for rid, num, qtype, qcat in rows:
            sid = resp_to_survey[rid]
            if qtype == "rating" and (qcat or "").strip().lower() == "overall":
                overall_scores[sid].append(float(num))
            elif qtype == "nps":
                nps_scores[sid].append(float(num))

    stats: dict[str, dict] = {}
    for sid in survey_ids:
        o_vals = overall_scores.get(sid, [])
        n_vals = nps_scores.get(sid, [])
        nps_calc = None
        if n_vals:
            promoters = sum(1 for v in n_vals if v >= 9)
            detractors = sum(1 for v in n_vals if v <= 6)
            nps_calc = round((promoters - detractors) / len(n_vals) * 100.0, 1)
        stats[sid] = {
            "response_count": resp_counts.get(sid, 0),
            "avg_rating": round(sum(o_vals) / len(o_vals), 2) if o_vals else None,
            "nps_score": nps_calc,
        }
    return stats


def _to_summary(survey: Survey, stats: dict) -> SurveySummaryOut:
    active_questions = [q for q in survey.questions if not q.is_archived]
    s = stats.get(survey.id, {"response_count": 0, "avg_rating": None, "nps_score": None})
    return SurveySummaryOut(
        id=survey.id,
        title=survey.title,
        slug=survey.slug,
        description=survey.description,
        track=survey.track,
        cohort=survey.cohort,
        status=survey.status,
        is_anonymous=survey.is_anonymous,
        prevent_duplicates=survey.prevent_duplicates,
        max_responses=survey.max_responses,
        opens_at=survey.opens_at,
        closes_at=survey.closes_at,
        created_at=survey.created_at,
        updated_at=survey.updated_at,
        question_count=len(active_questions),
        response_count=s["response_count"],
        avg_rating=s["avg_rating"],
        nps_score=s["nps_score"],
    )


def _to_detail(survey: Survey, stats: dict) -> SurveyDetailOut:
    base = _to_summary(survey, stats).model_dump()
    active_qs = [QuestionOut.model_validate(q) for q in survey.questions if not q.is_archived]
    active_qs.sort(key=lambda x: x.sort_order)
    return SurveyDetailOut(
        **base,
        welcome_message=survey.welcome_message,
        thank_you_message=survey.thank_you_message,
        questions=active_qs,
    )


@router.get("/template/default")
def get_default_template(_user: AdminUser = Depends(get_current_user)):
    return {
        "title": "SDC Vibe Coding & Vibe Analysis Bootcamp — Feedback Survey",
        "description": "Share your honest feedback on sessions, hands-on labs, pacing, and tools to help shape the next cohort.",
        "welcome_message": "Thanks for joining the SDC Vibe Coding & Vibe Analysis Bootcamp! This quick 2-minute survey is anonymous and directly informs improvements.",
        "thank_you_message": "Thank you for helping improve the SDC Vibe Bootcamp! Your insights go directly to our organizers and ML feedback advisor.",
        "questions": DEFAULT_SDC_TEMPLATE_QUESTIONS,
    }


@router.get("", response_model=list[SurveySummaryOut])
def list_surveys(db: Session = Depends(get_db), _user: AdminUser = Depends(get_current_user)):
    surveys = (
        db.query(Survey)
        .options(joinedload(Survey.questions))
        .order_by(Survey.updated_at.desc())
        .all()
    )
    stats = _compute_survey_stats(db, [s.id for s in surveys])
    return [_to_summary(s, stats) for s in surveys]


@router.post("", response_model=SurveyDetailOut, status_code=status.HTTP_201_CREATED)
def create_survey(
    payload: SurveyCreate,
    db: Session = Depends(get_db),
    user: AdminUser = Depends(require_admin),
):
    slug = generate_unique_slug(db, payload.slug or payload.title)
    survey = Survey(
        created_by=user.id,
        title=payload.title.strip(),
        slug=slug,
        description=payload.description,
        welcome_message=payload.welcome_message,
        thank_you_message=payload.thank_you_message,
        track=payload.track,
        cohort=payload.cohort,
        status="draft",
        is_anonymous=payload.is_anonymous,
        prevent_duplicates=payload.prevent_duplicates,
        max_responses=payload.max_responses,
        opens_at=payload.opens_at,
        closes_at=payload.closes_at,
    )
    db.add(survey)
    db.flush()

    source_questions: list[dict] = []
    if payload.questions:
        source_questions = [q.model_dump() for q in payload.questions]
    elif payload.use_default_template:
        source_questions = DEFAULT_SDC_TEMPLATE_QUESTIONS

    for idx, qd in enumerate(source_questions):
        db.add(
            Question(
                survey_id=survey.id,
                type=qd["type"],
                category=qd.get("category") or "General",
                prompt=qd["prompt"],
                helper_text=qd.get("helper_text") or "",
                options=qd.get("options"),
                required=bool(qd.get("required", True)),
                sort_order=int(qd.get("sort_order", idx)),
                is_archived=False,
            )
        )

    db.commit()
    db.refresh(survey)
    stats = _compute_survey_stats(db, [survey.id])
    return _to_detail(survey, stats)


@router.get("/{survey_id}", response_model=SurveyDetailOut)
def get_survey(survey_id: str, db: Session = Depends(get_db), _user: AdminUser = Depends(get_current_user)):
    survey = db.query(Survey).options(joinedload(Survey.questions)).filter(Survey.id == survey_id).first()
    if not survey:
        raise HTTPException(status_code=404, detail="Survey not found")
    stats = _compute_survey_stats(db, [survey.id])
    return _to_detail(survey, stats)


@router.put("/{survey_id}", response_model=SurveyDetailOut)
def update_survey(
    survey_id: str,
    payload: SurveyUpdate,
    db: Session = Depends(get_db),
    _user: AdminUser = Depends(require_admin),
):
    survey = db.query(Survey).options(joinedload(Survey.questions)).filter(Survey.id == survey_id).first()
    if not survey:
        raise HTTPException(status_code=404, detail="Survey not found")

    if payload.title is not None:
        survey.title = payload.title.strip()
    if payload.slug is not None and payload.slug.strip() and payload.slug.strip() != survey.slug:
        survey.slug = generate_unique_slug(db, payload.slug.strip(), exclude_id=survey.id)
    for field in (
        "description", "welcome_message", "thank_you_message", "track", "cohort",
        "status", "is_anonymous", "prevent_duplicates", "max_responses", "opens_at", "closes_at",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(survey, field, val)

    if payload.questions is not None:
        _sync_questions(db, survey, payload.questions)

    survey.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(survey)
    stats = _compute_survey_stats(db, [survey.id])
    return _to_detail(survey, stats)


def _sync_questions(db: Session, survey: Survey, incoming: list[QuestionBase]):
    existing_by_id = {q.id: q for q in survey.questions}
    keep_ids: set[str] = set()

    for idx, qin in enumerate(incoming):
        if qin.id and qin.id in existing_by_id:
            q = existing_by_id[qin.id]
            q.type = qin.type
            q.category = qin.category
            q.prompt = qin.prompt
            q.helper_text = qin.helper_text
            q.options = qin.options
            q.required = qin.required
            q.sort_order = idx
            q.is_archived = False
            keep_ids.add(q.id)
        else:
            new_q = Question(
                survey_id=survey.id,
                type=qin.type,
                category=qin.category,
                prompt=qin.prompt,
                helper_text=qin.helper_text,
                options=qin.options,
                required=qin.required,
                sort_order=idx,
                is_archived=False,
            )
            db.add(new_q)
            db.flush()
            keep_ids.add(new_q.id)

    for q in survey.questions:
        if q.id not in keep_ids:
            has_answers = db.query(Answer.id).filter(Answer.question_id == q.id).first() is not None
            if has_answers:
                q.is_archived = True
            else:
                db.delete(q)


@router.post("/{survey_id}/publish", response_model=SurveyDetailOut)
def publish_survey(survey_id: str, db: Session = Depends(get_db), _user: AdminUser = Depends(require_admin)):
    survey = db.query(Survey).options(joinedload(Survey.questions)).filter(Survey.id == survey_id).first()
    if not survey:
        raise HTTPException(status_code=404, detail="Survey not found")
    active_qs = [q for q in survey.questions if not q.is_archived]
    if not active_qs:
        raise HTTPException(status_code=400, detail="Add at least one question before publishing.")
    survey.status = "active"
    survey.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(survey)
    return _to_detail(survey, _compute_survey_stats(db, [survey.id]))


@router.post("/{survey_id}/close", response_model=SurveyDetailOut)
def close_survey(survey_id: str, db: Session = Depends(get_db), _user: AdminUser = Depends(require_admin)):
    survey = db.query(Survey).options(joinedload(Survey.questions)).filter(Survey.id == survey_id).first()
    if not survey:
        raise HTTPException(status_code=404, detail="Survey not found")
    survey.status = "closed"
    survey.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(survey)
    return _to_detail(survey, _compute_survey_stats(db, [survey.id]))


@router.post("/{survey_id}/duplicate", response_model=SurveyDetailOut, status_code=status.HTTP_201_CREATED)
def duplicate_survey(
    survey_id: str,
    db: Session = Depends(get_db),
    user: AdminUser = Depends(require_admin),
):
    orig = db.query(Survey).options(joinedload(Survey.questions)).filter(Survey.id == survey_id).first()
    if not orig:
        raise HTTPException(status_code=404, detail="Survey not found")

    new_title = f"{orig.title} (Copy)"
    copy = Survey(
        created_by=user.id,
        title=new_title,
        slug=generate_unique_slug(db, f"{orig.slug}-copy"),
        description=orig.description,
        welcome_message=orig.welcome_message,
        thank_you_message=orig.thank_you_message,
        track=orig.track,
        cohort=orig.cohort,
        status="draft",
        is_anonymous=orig.is_anonymous,
        prevent_duplicates=orig.prevent_duplicates,
        max_responses=orig.max_responses,
    )
    db.add(copy)
    db.flush()
    for idx, q in enumerate(sorted([q for q in orig.questions if not q.is_archived], key=lambda x: x.sort_order)):
        db.add(
            Question(
                survey_id=copy.id,
                type=q.type,
                category=q.category,
                prompt=q.prompt,
                helper_text=q.helper_text,
                options=q.options,
                required=q.required,
                sort_order=idx,
                is_archived=False,
            )
        )
    db.commit()
    db.refresh(copy)
    return _to_detail(copy, _compute_survey_stats(db, [copy.id]))


@router.delete("/{survey_id}")
def delete_survey(survey_id: str, db: Session = Depends(get_db), _user: AdminUser = Depends(require_admin)):
    survey = db.query(Survey).filter(Survey.id == survey_id).first()
    if not survey:
        raise HTTPException(status_code=404, detail="Survey not found")
    db.delete(survey)
    db.commit()
    return {"ok": True}
