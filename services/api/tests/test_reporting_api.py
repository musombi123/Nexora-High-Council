from urllib.parse import unquote

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def override_get_db():
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


def setup_function():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    client.cookies.clear()


def create_account():
    response = client.post("/api/v1/auth/signup", json={
        "full_name": "Contributor Test",
        "email": "contributor@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": True,
    })
    assert response.status_code == 201


def test_report_requires_authentication():
    response = client.post("/api/v1/reports", json={
        "task_title": "Build runtime prototype",
        "outcome": "completed",
        "summary": "Prototype assembled",
        "details": "A test report with sufficient details.",
        "evidence_reference": "https://example.test/evidence/1",
    })
    assert response.status_code == 401


def test_report_submission_and_whatsapp_brief_preparation():
    create_account()
    submitted = client.post("/api/v1/reports", json={
        "cycle_reference": "CYCLE-001",
        "task_title": "Build runtime prototype",
        "outcome": "completed",
        "summary": "Prototype assembled",
        "details": "A test report with sufficient details.",
        "evidence_reference": "https://example.test/evidence/1",
    })
    assert submitted.status_code == 201
    assert submitted.json()["seat_attribution"] == "unassigned"
    assert submitted.json()["status"] == "pending"

    prepared = client.post("/api/v1/council/briefs/prepare", json={
        "period_label": "Week 1, December 2026",
    })
    assert prepared.status_code == 200
    body = prepared.json()
    assert body["report_count"] == 1
    assert body["delivery_status"] == "not_sent_user_must_review_and_tap_send"
    assert body["status"] == "awaiting_human_review"
    assert body["whatsapp_url"].startswith("https://wa.me/?text=")
    assert "UNASSIGNED CONTRIBUTOR REPORTS" in unquote(body["whatsapp_url"])
    assert "Nothing has been sent" in body["message"]


def test_brief_cannot_be_prepared_without_reports():
    create_account()
    response = client.post("/api/v1/council/briefs/prepare", json={
        "period_label": "Week 1",
    })
    assert response.status_code == 409
