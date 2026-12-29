from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session, joinedload

from app.core.config import MIN_ML_SAMPLE_SIZE
from app.ml.advisor import generate_admin_insights
from app.ml.anomalies import detect_anomalies
from app.ml.clustering import cluster_feedback_themes
from app.ml.drivers import analyze_key_drivers
from app.ml.preprocessing import build_response_dataframe
from app.ml.sentiment import score_sentiment
from app.models.entities import Answer, MLInsight, MLRun, Response, ResponseMLTag


def tag_single_response(db: Session, response: Response) -> ResponseMLTag:
    """Fast real-time sentiment & topic tagging for a newly submitted guest response."""
    pos_parts, imp_parts, other_parts = [], [], []
    overall_rating: Optional[float] = None

    for ans in response.answers:
        q = ans.question
        if q is None:
            continue
        cat = (q.category or "").strip().lower()
        if q.type == "rating" and ans.numeric_value is not None:
            if cat == "overall" or overall_rating is None:
                overall_rating = float(ans.numeric_value)
        elif q.type in ("short_text", "long_text") and ans.text_value:
            txt = ans.text_value.strip()
            if not txt:
                continue
            if "positive" in cat or "worked best" in (q.prompt or "").lower():
                pos_parts.append(txt)
            elif "improvement" in cat or "improve" in (q.prompt or "").lower():
                imp_parts.append(txt)
            else:
                other_parts.append(txt)

    res = score_sentiment(
        text_positive=" ".join(pos_parts),
        text_improvement=" ".join(imp_parts),
        text_other=" ".join(other_parts),
        overall_rating=overall_rating,
    )

    tag = db.query(ResponseMLTag).filter(ResponseMLTag.response_id == response.id).first()
    if tag is None:
        tag = ResponseMLTag(response_id=response.id)
        db.add(tag)

    tag.sentiment_label = res["sentiment_label"]
    tag.sentiment_score = res["sentiment_score"]
    tag.confidence = res["confidence"]
    tag.topics = res["topics"]
    tag.mismatch_flag = res["mismatch_flag"]
    tag.mismatch_reason = res["mismatch_reason"]
    db.flush()
    return tag


def run_ml_pipeline(db: Session, survey_id: Optional[str] = None) -> MLRun:
    """Execute the full ML advisory pipeline and persist tags, run metrics, and prioritized insights."""
    q = (
        db.query(Response)
        .options(joinedload(Response.answers).joinedload(Answer.question))
        .order_by(Response.submitted_at.asc())
    )
    if survey_id:
        q = q.filter(Response.survey_id == survey_id)
    responses = q.all()

    run = MLRun(
        survey_id=survey_id,
        model_version="sdc-ml-v1.0",
        sample_size=len(responses),
        mode="cold_start" if len(responses) < MIN_ML_SAMPLE_SIZE else "full",
        status="running",
        started_at=datetime.now(timezone.utc),
    )
    db.add(run)
    db.flush()

    if not responses:
        run.status = "completed"
        run.completed_at = datetime.now(timezone.utc)
        run.data_quality = {"total_rows": 0, "note": "No responses available yet."}
        db.commit()
        db.refresh(run)
        return run

    df, data_quality = build_response_dataframe(responses)

    # 1. Sentiment, topics, and mismatch detection
    sent_labels, sent_scores, sent_confs, topics_list, mm_flags, mm_reasons = [], [], [], [], [], []
    for _, row in df.iterrows():
        res = score_sentiment(
            text_positive=str(row.get("text_positive", "")),
            text_improvement=str(row.get("text_improvement", "")),
            text_other=str(row.get("text_other", "")),
            overall_rating=None if _is_na(row.get("rating_overall")) else float(row["rating_overall"]),
        )
        sent_labels.append(res["sentiment_label"])
        sent_scores.append(res["sentiment_score"])
        sent_confs.append(res["confidence"])
        topics_list.append(res["topics"])
        mm_flags.append(res["mismatch_flag"])
        mm_reasons.append(res["mismatch_reason"])

    df["sentiment_label"] = sent_labels
    df["sentiment_score"] = sent_scores
    df["sentiment_confidence"] = sent_confs
    df["topics"] = topics_list
    df["mismatch_flag"] = mm_flags
    df["mismatch_reason"] = mm_reasons

    # 2. Theme clustering
    clusters, resp_cluster_map, cluster_meta = cluster_feedback_themes(df)

    # 3. Supervised driver analysis + model comparison + track slice errors
    drivers, driver_metrics = analyze_key_drivers(df)

    # 4. Anomaly detection
    anomalies = detect_anomalies(df)

    # 5. Persist per-response ML tags
    existing_tags = {
        t.response_id: t
        for t in db.query(ResponseMLTag)
        .filter(ResponseMLTag.response_id.in_(df["response_id"].tolist()))
        .all()
    }
    for _, row in df.iterrows():
        rid = str(row["response_id"])
        tag = existing_tags.get(rid)
        if tag is None:
            tag = ResponseMLTag(response_id=rid)
            db.add(tag)
        tag.sentiment_label = str(row["sentiment_label"])
        tag.sentiment_score = float(row["sentiment_score"])
        tag.confidence = float(row["sentiment_confidence"])
        tag.topics = list(row["topics"])
        tag.cluster_id = resp_cluster_map.get(rid)
        tag.mismatch_flag = bool(row["mismatch_flag"])
        tag.mismatch_reason = row["mismatch_reason"]

    # 6. Preserve admin workflow statuses across re-runs by fingerprint
    prev_status_q = db.query(MLInsight)
    if survey_id:
        prev_status_q = prev_status_q.filter(MLInsight.survey_id == survey_id)
    else:
        prev_status_q = prev_status_q.filter(MLInsight.survey_id.is_(None))
    prev_statuses = {
        ins.fingerprint: ins.status
        for ins in prev_status_q.order_by(MLInsight.created_at.asc()).all()
    }

    is_preliminary = len(responses) < MIN_ML_SAMPLE_SIZE
    insights_data = generate_admin_insights(
        df=df,
        drivers=drivers,
        clusters=clusters,
        anomalies=anomalies,
        is_preliminary=is_preliminary,
    )

    for item in insights_data:
        db.add(
            MLInsight(
                ml_run_id=run.id,
                survey_id=survey_id,
                fingerprint=item["fingerprint"],
                category=item["category"],
                track=item["track"],
                priority=item["priority"],
                source=item["source"],
                title=item["title"],
                suggestion=item["suggestion"],
                evidence=item["evidence"],
                confidence=item["confidence"],
                is_preliminary=item["is_preliminary"],
                status=prev_statuses.get(item["fingerprint"], "open"),
            )
        )

    run.drivers = drivers
    run.clusters = clusters
    run.anomalies = anomalies
    run.data_quality = data_quality
    run.metrics = {
        "driver_model": driver_metrics,
        "clustering": cluster_meta,
        "sentiment_summary": {
            "positive": int((df["sentiment_label"] == "positive").sum()),
            "neutral": int((df["sentiment_label"] == "neutral").sum()),
            "negative": int((df["sentiment_label"] == "negative").sum()),
            "mismatches": int(df["mismatch_flag"].sum()),
        },
        "min_sample_threshold": MIN_ML_SAMPLE_SIZE,
    }
    run.status = "completed"
    run.completed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(run)
    return run


def _is_na(v) -> bool:
    try:
        import pandas as pd
        return bool(pd.isna(v))
    except Exception:
        return v is None
