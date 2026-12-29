from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_admin
from app.ml.pipeline import run_ml_pipeline
from app.models.entities import AdminUser, MLInsight, MLRun
from app.schemas.schemas import MLAnalyzeRequest, MLInsightStatusUpdate

router = APIRouter(prefix="/api/ml", tags=["ml"])


def _serialize_run(run: MLRun) -> dict:
    return {
        "id": run.id,
        "survey_id": run.survey_id,
        "model_version": run.model_version,
        "sample_size": run.sample_size,
        "mode": run.mode,
        "status": run.status,
        "metrics": run.metrics or {},
        "drivers": run.drivers or [],
        "clusters": run.clusters or [],
        "anomalies": run.anomalies or [],
        "data_quality": run.data_quality or {},
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
    }


def _serialize_insight(ins: MLInsight) -> dict:
    return {
        "id": ins.id,
        "ml_run_id": ins.ml_run_id,
        "survey_id": ins.survey_id,
        "category": ins.category,
        "track": ins.track,
        "priority": ins.priority,
        "source": ins.source,
        "title": ins.title,
        "suggestion": ins.suggestion,
        "evidence": ins.evidence or {},
        "confidence": ins.confidence,
        "is_preliminary": ins.is_preliminary,
        "status": ins.status,
        "created_at": ins.created_at.isoformat() if ins.created_at else None,
    }


@router.post("/analyze")
def trigger_analysis(
    payload: MLAnalyzeRequest,
    db: Session = Depends(get_db),
    _user: AdminUser = Depends(require_admin),
):
    sid = None if (not payload.survey_id or payload.survey_id == "all") else payload.survey_id
    run = run_ml_pipeline(db, survey_id=sid)
    insights = db.query(MLInsight).filter(MLInsight.ml_run_id == run.id).all()
    return {
        "run": _serialize_run(run),
        "insights": [_serialize_insight(i) for i in insights],
    }


@router.get("/runs")
def list_runs(
    survey_id: Optional[str] = Query(default=None),
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
    _user: AdminUser = Depends(get_current_user),
):
    q = db.query(MLRun).order_by(MLRun.started_at.desc())
    if survey_id and survey_id != "all":
        q = q.filter(MLRun.survey_id == survey_id)
    elif survey_id == "all":
        q = q.filter(MLRun.survey_id.is_(None))
    return {"runs": [_serialize_run(r) for r in q.limit(limit).all()]}


@router.get("/drivers")
def get_latest_drivers(
    survey_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _user: AdminUser = Depends(get_current_user),
):
    q = db.query(MLRun).filter(MLRun.status == "completed").order_by(MLRun.completed_at.desc())
    if survey_id and survey_id != "all":
        q = q.filter(MLRun.survey_id == survey_id)
    else:
        q = q.filter(MLRun.survey_id.is_(None))
    run = q.first()
    if not run:
        return {"run": None, "drivers": [], "clusters": [], "anomalies": [], "metrics": {}, "data_quality": {}}
    return {
        "run": _serialize_run(run),
        "drivers": run.drivers or [],
        "clusters": run.clusters or [],
        "anomalies": run.anomalies or [],
        "metrics": run.metrics or {},
        "data_quality": run.data_quality or {},
    }


@router.get("/insights")
def list_insights(
    survey_id: Optional[str] = Query(default=None),
    priority: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    track: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _user: AdminUser = Depends(get_current_user),
):
    # Return insights from the latest completed run for the requested scope
    run_q = db.query(MLRun).filter(MLRun.status == "completed").order_by(MLRun.completed_at.desc())
    if survey_id and survey_id != "all":
        run_q = run_q.filter(MLRun.survey_id == survey_id)
    else:
        run_q = run_q.filter(MLRun.survey_id.is_(None))
    latest_run = run_q.first()
    if not latest_run:
        return {"run_id": None, "mode": "none", "insights": []}

    q = db.query(MLInsight).filter(MLInsight.ml_run_id == latest_run.id)
    if priority and priority != "all":
        q = q.filter(MLInsight.priority == priority)
    if status and status != "all":
        q = q.filter(MLInsight.status == status)
    if track and track != "all":
        q = q.filter(MLInsight.track == track)

    items = q.all()
    order = {"high": 0, "medium": 1, "low": 2}
    items.sort(key=lambda x: (order.get(x.priority, 3), -x.confidence))
    return {
        "run_id": latest_run.id,
        "mode": latest_run.mode,
        "sample_size": latest_run.sample_size,
        "completed_at": latest_run.completed_at.isoformat() if latest_run.completed_at else None,
        "insights": [_serialize_insight(i) for i in items],
    }


@router.patch("/insights/{insight_id}")
def update_insight_status(
    insight_id: str,
    payload: MLInsightStatusUpdate,
    db: Session = Depends(get_db),
    _user: AdminUser = Depends(require_admin),
):
    ins = db.query(MLInsight).filter(MLInsight.id == insight_id).first()
    if not ins:
        raise HTTPException(status_code=404, detail="Insight not found")
    ins.status = payload.status
    db.commit()
    db.refresh(ins)
    return _serialize_insight(ins)
