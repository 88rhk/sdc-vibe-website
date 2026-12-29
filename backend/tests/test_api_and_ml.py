import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Use an isolated SQLite DB for tests
TEST_DB = BACKEND_DIR / "data" / "test_sdc_vibe.db"
if TEST_DB.exists():
    TEST_DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"

from app.core.database import Base, get_db
from app.core.security import hash_password
from app.main import app
from app.models.entities import AdminUser
from scripts.seed_demo_data import seed_database


@pytest.fixture(scope="module")
def client():
    engine = create_engine(os.environ["DATABASE_URL"], connect_args={"check_same_thread": False}, future=True)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    db = TestingSession()
    seed_database(db, quiet=True)
    db.close()

    def override_get_db():
        s = TestingSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    engine.dispose()
    if TEST_DB.exists():
        try:
            TEST_DB.unlink()
        except OSError:
            pass


def _login(client: TestClient, email: str = "admin@sdcvibe.com", password: str = "admin123") -> dict:
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    token = r.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health(client: TestClient):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_protected_endpoints_require_auth(client: TestClient):
    for path in ["/api/surveys", "/api/dashboard/summary", "/api/responses", "/api/ml/insights"]:
        r = client.get(path)
        assert r.status_code == 401, f"{path} should return 401 without auth"


def test_login_and_role_permissions(client: TestClient):
    bad = client.post("/api/auth/login", json={"email": "admin@sdcvibe.com", "password": "wrong"})
    assert bad.status_code == 401

    mentor_headers = _login(client, "mentor@sdcvibe.com", "mentor123")
    # Viewer can read dashboard
    dash = client.get("/api/dashboard/summary", headers=mentor_headers)
    assert dash.status_code == 200
    # Viewer cannot create surveys
    deny = client.post("/api/surveys", json={"title": "Blocked Survey"}, headers=mentor_headers)
    assert deny.status_code == 403


def test_survey_crud_and_public_submission_flow(client: TestClient):
    headers = _login(client)

    # Create survey from default SDC template
    create_r = client.post(
        "/api/surveys",
        headers=headers,
        json={
            "title": "Test Cohort Workshop",
            "track": "Both",
            "cohort": "Test Cohort",
            "use_default_template": True,
        },
    )
    assert create_r.status_code == 201, create_r.text
    survey = create_r.json()
    sid = survey["id"]
    slug = survey["slug"]
    assert len(survey["questions"]) >= 10

    # Draft survey is not accepting public responses
    pub_draft = client.get(f"/api/public/surveys/{slug}")
    assert pub_draft.status_code == 200
    assert pub_draft.json()["is_accepting_responses"] is False

    # Publish survey
    pub_r = client.post(f"/api/surveys/{sid}/publish", headers=headers)
    assert pub_r.status_code == 200
    assert pub_r.json()["status"] == "active"

    # Fetch active survey
    pub_active = client.get(f"/api/public/surveys/{slug}")
    assert pub_active.status_code == 200
    assert pub_active.json()["is_accepting_responses"] is True
    questions = pub_active.json()["questions"]

    # Missing required answers -> 422
    bad_sub = client.post(f"/api/public/surveys/{slug}/responses", json={"answers": []})
    assert bad_sub.status_code == 422

    # Valid submission with rating-sentiment mismatch
    answers = []
    for q in questions:
        if q["type"] == "single_choice":
            answers.append({"question_id": q["id"], "text_value": "Vibe Coding"})
        elif q["type"] == "rating":
            answers.append({"question_id": q["id"], "numeric_value": 5})
        elif q["type"] == "nps":
            answers.append({"question_id": q["id"], "numeric_value": 9})
        elif q["type"] == "long_text" and "improve" in q["prompt"].lower():
            answers.append({
                "question_id": q["id"],
                "text_value": "The setup kept failing and API key issues were frustrating and rushed.",
            })
        elif q["type"] == "long_text":
            answers.append({"question_id": q["id"], "text_value": "Great live coding session!"})

    sub_payload = {"submission_token": "tok-test-1", "answers": answers}
    ok_sub = client.post(f"/api/public/surveys/{slug}/responses", json=sub_payload)
    assert ok_sub.status_code == 201, ok_sub.text

    # Duplicate submission guard -> 409
    dup_sub = client.post(f"/api/public/surveys/{slug}/responses", json=sub_payload)
    assert dup_sub.status_code == 409

    # Close survey -> blocks new submissions
    close_r = client.post(f"/api/surveys/{sid}/close", headers=headers)
    assert close_r.status_code == 200
    closed_sub = client.post(f"/api/public/surveys/{slug}/responses", json={"answers": answers})
    assert closed_sub.status_code == 400

    # Delete test survey cleanly
    del_r = client.delete(f"/api/surveys/{sid}", headers=headers)
    assert del_r.status_code == 200


def test_dashboard_and_export(client: TestClient):
    headers = _login(client)
    summary = client.get("/api/dashboard/summary", headers=headers)
    assert summary.status_code == 200
    data = summary.json()
    assert data["total_responses"] >= 100
    assert 1 <= data["avg_rating"] <= 5
    assert "nps" in data and data["nps"]["total"] > 0

    trends = client.get("/api/dashboard/trends", headers=headers)
    assert trends.status_code == 200
    assert len(trends.json()["points"]) > 3

    breakdown = client.get("/api/dashboard/breakdown", headers=headers)
    assert breakdown.status_code == 200
    assert len(breakdown.json()["categories"]) >= 4

    export_csv = client.get("/api/responses/export?format=csv", headers=headers)
    assert export_csv.status_code == 200
    assert "text/csv" in export_csv.headers["content-type"]

    export_json = client.get("/api/responses/export?format=json", headers=headers)
    assert export_json.status_code == 200
    assert len(export_json.json()) >= 100


def test_ml_pipeline_full_and_cold_start(client: TestClient):
    headers = _login(client)

    # Full mode global analysis
    run_full = client.post("/api/ml/analyze", headers=headers, json={"survey_id": "all"})
    assert run_full.status_code == 200, run_full.text
    run_data = run_full.json()["run"]
    assert run_data["mode"] == "full"
    assert run_data["sample_size"] >= 100
    assert len(run_data["drivers"]) >= 4
    assert run_data["metrics"]["driver_model"]["status"] == "full"
    assert "regression_comparison" in run_data["metrics"]["driver_model"]

    insights_r = client.get("/api/ml/insights", headers=headers)
    assert insights_r.status_code == 200
    insights = insights_r.json()["insights"]
    assert len(insights) >= 1

    # Update insight status
    first_id = insights[0]["id"]
    patch_r = client.patch(f"/api/ml/insights/{first_id}", headers=headers, json={"status": "planned"})
    assert patch_r.status_code == 200
    assert patch_r.json()["status"] == "planned"

    # Cold-start mode on small pulse survey
    surveys = client.get("/api/surveys", headers=headers).json()
    pulse = next(s for s in surveys if s["slug"] == "vibe-coding-pulse")
    run_cold = client.post("/api/ml/analyze", headers=headers, json={"survey_id": pulse["id"]})
    assert run_cold.status_code == 200
    assert run_cold.json()["run"]["mode"] == "cold_start"
