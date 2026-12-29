from __future__ import annotations

import csv
import io
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.entities import AdminUser, Answer, MLInsight, Response, ResponseMLTag, Survey

router = APIRouter(prefix="/api", tags=["dashboard"])


def _load_filtered_responses(
    db: Session,
    survey_id: Optional[str] = None,
    track: Optional[str] = None,
    sentiment: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    min_rating: Optional[float] = None,
    max_rating: Optional[float] = None,
    search: Optional[str] = None,
) -> list[Response]:
    q = db.query(Response).options(
        joinedload(Response.answers).joinedload(Answer.question),
        joinedload(Response.ml_tag),
        joinedload(Response.survey),
    )
    if survey_id and survey_id != "all":
        q = q.filter(Response.survey_id == survey_id)
    if track and track != "all":
        q = q.filter(Response.track_selected == track)
    if date_from:
        try:
            dt_from = datetime.fromisoformat(date_from.replace("Z", "+00:00"))
            q = q.filter(Response.submitted_at >= dt_from)
        except ValueError:
            pass
    if date_to:
        try:
            dt_to = datetime.fromisoformat(date_to.replace("Z", "+00:00"))
            if len(date_to) == 10:
                dt_to = dt_to.replace(hour=23, minute=59, second=59, tzinfo=timezone.utc)
            q = q.filter(Response.submitted_at <= dt_to)
        except ValueError:
            pass

    items = q.order_by(Response.submitted_at.desc()).all()

    filtered: list[Response] = []
    search_low = (search or "").strip().lower()
    for r in items:
        if sentiment and sentiment != "all":
            if not r.ml_tag or r.ml_tag.sentiment_label != sentiment:
                continue
        overall = _extract_overall(r)
        if min_rating is not None and (overall is None or overall < min_rating):
            continue
        if max_rating is not None and (overall is None or overall > max_rating):
            continue
        if search_low:
            blob = " ".join(
                (a.text_value or "") for a in r.answers if a.text_value
            ).lower()
            if search_low not in blob and search_low not in (r.track_selected or "").lower() and search_low not in (r.session_label or "").lower():
                continue
        filtered.append(r)
    return filtered


def _extract_overall(r: Response) -> Optional[float]:
    fallback = None
    for a in r.answers:
        if a.question and a.question.type == "rating" and a.numeric_value is not None:
            cat = (a.question.category or "").strip().lower()
            if cat == "overall":
                return float(a.numeric_value)
            if fallback is None:
                fallback = float(a.numeric_value)
    return fallback


def _extract_nps(r: Response) -> Optional[float]:
    for a in r.answers:
        if a.question and a.question.type == "nps" and a.numeric_value is not None:
            return float(a.numeric_value)
    return None


def _serialize_response_row(r: Response) -> dict:
    overall = _extract_overall(r)
    nps = _extract_nps(r)
    pos_text = ""
    imp_text = ""
    other_texts = []
    ratings_map: dict[str, float] = {}

    for a in r.answers:
        if not a.question:
            continue
        cat = a.question.category or "General"
        if a.question.type == "rating" and a.numeric_value is not None:
            ratings_map[cat] = float(a.numeric_value)
        elif a.question.type in ("short_text", "long_text") and a.text_value:
            clow = cat.lower()
            if "positive" in clow or "worked best" in (a.question.prompt or "").lower():
                pos_text = a.text_value
            elif "improvement" in clow or "improve" in (a.question.prompt or "").lower():
                imp_text = a.text_value
            else:
                other_texts.append(a.text_value)

    tag = r.ml_tag
    return {
        "id": r.id,
        "survey_id": r.survey_id,
        "survey_title": r.survey.title if r.survey else "Survey",
        "track_selected": r.track_selected,
        "session_label": r.session_label,
        "submitted_at": r.submitted_at.isoformat(),
        "overall_rating": overall,
        "nps": nps,
        "ratings": ratings_map,
        "text_positive": pos_text,
        "text_improvement": imp_text,
        "other_texts": other_texts,
        "sentiment_label": tag.sentiment_label if tag else "neutral",
        "sentiment_score": tag.sentiment_score if tag else 0.0,
        "confidence": tag.confidence if tag else 0.0,
        "topics": tag.topics if tag else [],
        "mismatch_flag": bool(tag.mismatch_flag) if tag else False,
        "mismatch_reason": tag.mismatch_reason if tag else None,
    }


@router.get("/dashboard/summary")
def dashboard_summary(
    survey_id: Optional[str] = Query(default=None),
    track: Optional[str] = Query(default=None),
    sentiment: Optional[str] = Query(default=None),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _user: AdminUser = Depends(get_current_user),
):
    responses = _load_filtered_responses(db, survey_id, track, sentiment, date_from, date_to)
    total = len(responses)

    overall_vals = [v for r in responses if (v := _extract_overall(r)) is not None]
    nps_vals = [v for r in responses if (v := _extract_nps(r)) is not None]

    avg_rating = round(sum(overall_vals) / len(overall_vals), 2) if overall_vals else 0.0

    promoters = sum(1 for v in nps_vals if v >= 9)
    passives = sum(1 for v in nps_vals if 7 <= v <= 8)
    detractors = sum(1 for v in nps_vals if v <= 6)
    nps_total = len(nps_vals)
    nps_score = round((promoters - detractors) / nps_total * 100.0, 1) if nps_total else 0.0

    sent_counts = Counter((r.ml_tag.sentiment_label if r.ml_tag else "neutral") for r in responses)
    track_counts = Counter(r.track_selected for r in responses)
    topic_counts = Counter()
    mismatch_count = 0
    star_dist = {i: 0 for i in range(1, 6)}

    for r in responses:
        ov = _extract_overall(r)
        if ov is not None:
            star_dist[max(1, min(5, int(round(ov))))] += 1
        if r.ml_tag:
            for t in (r.ml_tag.topics or []):
                topic_counts[t] += 1
            if r.ml_tag.mismatch_flag:
                mismatch_count += 1

    # Recent delta: compare latest 30% vs earlier 70% if enough data
    rating_delta = 0.0
    if len(overall_vals) >= 10:
        ordered = sorted(responses, key=lambda x: x.submitted_at)
        cut = int(len(ordered) * 0.7)
        early = [v for r in ordered[:cut] if (v := _extract_overall(r)) is not None]
        late = [v for r in ordered[cut:] if (v := _extract_overall(r)) is not None]
        if early and late:
            rating_delta = round((sum(late) / len(late)) - (sum(early) / len(early)), 2)

    active_surveys = db.query(Survey.id).filter(Survey.status == "active").count()
    open_high_insights = db.query(MLInsight.id).filter(MLInsight.status == "open", MLInsight.priority == "high").count()

    # Recent highlights & top 3 open insights
    recent_comments = [
        _serialize_response_row(r)
        for r in responses
        if any(a.question and a.question.type in ("short_text", "long_text") and a.text_value for a in r.answers)
    ][:6]

    top_insights_rows = (
        db.query(MLInsight)
        .filter(MLInsight.status.in_(["open", "planned"]))
        .order_by(MLInsight.created_at.desc())
        .limit(12)
        .all()
    )
    prio_rank = {"high": 0, "medium": 1, "low": 2}
    # Deduplicate by fingerprint keeping newest
    seen_fp = set()
    top_insights = []
    for ins in top_insights_rows:
        if ins.fingerprint in seen_fp:
            continue
        seen_fp.add(ins.fingerprint)
        top_insights.append({
            "id": ins.id,
            "title": ins.title,
            "category": ins.category,
            "track": ins.track,
            "priority": ins.priority,
            "confidence": ins.confidence,
            "is_preliminary": ins.is_preliminary,
            "status": ins.status,
            "suggestion": ins.suggestion,
        })
    top_insights.sort(key=lambda x: (prio_rank.get(x["priority"], 3), -x["confidence"]))

    return {
        "total_responses": total,
        "active_surveys": active_surveys,
        "avg_rating": avg_rating,
        "rating_delta": rating_delta,
        "nps": {
            "score": nps_score,
            "promoters": promoters,
            "passives": passives,
            "detractors": detractors,
            "total": nps_total,
        },
        "sentiment": {
            "positive": sent_counts.get("positive", 0),
            "neutral": sent_counts.get("neutral", 0),
            "negative": sent_counts.get("negative", 0),
            "mismatches": mismatch_count,
        },
        "rating_distribution": [{"stars": s, "label": f"{s}★", "count": star_dist[s]} for s in range(1, 6)],
        "tracks": [{"track": k, "count": v} for k, v in track_counts.items()],
        "top_topics": [{"topic": k, "count": v} for k, v in topic_counts.most_common(7)],
        "open_high_insights": open_high_insights,
        "recent_comments": recent_comments,
        "top_insights": top_insights[:3],
    }


@router.get("/dashboard/trends")
def dashboard_trends(
    survey_id: Optional[str] = Query(default=None),
    track: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _user: AdminUser = Depends(get_current_user),
):
    responses = _load_filtered_responses(db, survey_id, track)
    by_day: dict[str, dict] = defaultdict(lambda: {"ratings": [], "sentiments": [], "count": 0})

    for r in responses:
        day = r.submitted_at.strftime("%Y-%m-%d")
        by_day[day]["count"] += 1
        ov = _extract_overall(r)
        if ov is not None:
            by_day[day]["ratings"].append(ov)
        if r.ml_tag:
            by_day[day]["sentiments"].append(r.ml_tag.sentiment_score)

    points = []
    for day in sorted(by_day.keys()):
        d = by_day[day]
        points.append({
            "date": day,
            "responses": d["count"],
            "avg_rating": round(sum(d["ratings"]) / len(d["ratings"]), 2) if d["ratings"] else None,
            "avg_sentiment": round(sum(d["sentiments"]) / len(d["sentiments"]), 3) if d["sentiments"] else 0.0,
        })
    return {"points": points}


@router.get("/dashboard/breakdown")
def dashboard_breakdown(
    survey_id: Optional[str] = Query(default=None),
    track: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _user: AdminUser = Depends(get_current_user),
):
    responses = _load_filtered_responses(db, survey_id, track)
    cat_scores: dict[str, list[float]] = defaultdict(list)
    cat_by_track: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    highlights = Counter()
    confident_yes = 0
    confident_total = 0

    for r in responses:
        tr = r.track_selected or "Both"
        for a in r.answers:
            if not a.question:
                continue
            cat = a.question.category or "General"
            if a.question.type == "rating" and a.numeric_value is not None:
                val = float(a.numeric_value)
                cat_scores[cat].append(val)
                cat_by_track[cat][tr].append(val)
            elif a.question.type == "multi_choice" and isinstance(a.json_value, list):
                for item in a.json_value:
                    highlights[str(item)] += 1
            elif a.question.type == "yes_no" and a.numeric_value is not None:
                confident_total += 1
                if float(a.numeric_value) >= 0.5:
                    confident_yes += 1

    categories = []
    for cat, vals in cat_scores.items():
        if cat.lower() == "overall":
            continue
        track_avgs = {
            tr: round(sum(tv) / len(tv), 2)
            for tr, tv in cat_by_track[cat].items()
            if tv
        }
        categories.append({
            "category": cat,
            "avg_score": round(sum(vals) / len(vals), 2),
            "count": len(vals),
            "vibe_coding": track_avgs.get("Vibe Coding"),
            "vibe_analysis": track_avgs.get("Vibe Analysis"),
            "both": track_avgs.get("Both"),
        })
    categories.sort(key=lambda x: x["avg_score"], reverse=True)

    return {
        "categories": categories,
        "highlights": [{"label": k, "count": v} for k, v in highlights.most_common(8)],
        "readiness_pct": round(confident_yes / confident_total * 100.0, 1) if confident_total else None,
    }


@router.get("/responses")
def list_responses(
    survey_id: Optional[str] = Query(default=None),
    track: Optional[str] = Query(default=None),
    sentiment: Optional[str] = Query(default=None),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    min_rating: Optional[float] = Query(default=None),
    max_rating: Optional[float] = Query(default=None),
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=15, ge=5, le=100),
    db: Session = Depends(get_db),
    _user: AdminUser = Depends(get_current_user),
):
    rows = _load_filtered_responses(
        db, survey_id, track, sentiment, date_from, date_to, min_rating, max_rating, search
    )
    total = len(rows)
    start = (page - 1) * page_size
    page_items = rows[start : start + page_size]
    return {
        "items": [_serialize_response_row(r) for r in page_items],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
    }


@router.get("/responses/export")
def export_responses(
    format: str = Query(default="csv", pattern="^(csv|json)$"),
    survey_id: Optional[str] = Query(default=None),
    track: Optional[str] = Query(default=None),
    sentiment: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _user: AdminUser = Depends(get_current_user),
):
    rows = _load_filtered_responses(db, survey_id, track, sentiment, search=search)
    serialized = [_serialize_response_row(r) for r in rows]

    if format == "json":
        payload = json.dumps(serialized, indent=2, ensure_ascii=False)
        return StreamingResponse(
            io.BytesIO(payload.encode("utf-8")),
            media_type="application/json",
            headers={"Content-Disposition": 'attachment; filename="sdc_vibe_feedback.json"'},
        )

    buf = io.StringIO()
    fieldnames = [
        "id", "survey_title", "track_selected", "session_label", "submitted_at",
        "overall_rating", "nps", "sentiment_label", "sentiment_score",
        "topics", "mismatch_flag", "text_positive", "text_improvement",
    ]
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    for item in serialized:
        writer.writerow({
            "id": item["id"],
            "survey_title": item["survey_title"],
            "track_selected": item["track_selected"],
            "session_label": item["session_label"],
            "submitted_at": item["submitted_at"],
            "overall_rating": item["overall_rating"],
            "nps": item["nps"],
            "sentiment_label": item["sentiment_label"],
            "sentiment_score": item["sentiment_score"],
            "topics": "; ".join(item["topics"]),
            "mismatch_flag": item["mismatch_flag"],
            "text_positive": item["text_positive"],
            "text_improvement": item["text_improvement"],
        })
    return StreamingResponse(
        io.BytesIO(buf.getvalue().encode("utf-8-sig")),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="sdc_vibe_feedback.csv"'},
    )


@router.get("/responses/{response_id}")
def get_response_detail(
    response_id: str,
    db: Session = Depends(get_db),
    _user: AdminUser = Depends(get_current_user),
):
    r = (
        db.query(Response)
        .options(
            joinedload(Response.answers).joinedload(Answer.question),
            joinedload(Response.ml_tag),
            joinedload(Response.survey),
        )
        .filter(Response.id == response_id)
        .first()
    )
    if not r:
        raise HTTPException(status_code=404, detail="Response not found")
    data = _serialize_response_row(r)
    data["full_answers"] = [
        {
            "question_id": a.question_id,
            "prompt": a.question.prompt if a.question else "",
            "type": a.question.type if a.question else "",
            "category": a.question.category if a.question else "",
            "numeric_value": a.numeric_value,
            "text_value": a.text_value,
            "json_value": a.json_value,
        }
        for a in sorted(r.answers, key=lambda x: (x.question.sort_order if x.question else 0))
    ]
    return data
