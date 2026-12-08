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
Base.metadata.create_all(bind=engine)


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


def test_signup_creates_applicant_and_http_only_session():
    response = client.post("/api/v1/auth/signup", json={
        "full_name": "Test Member",
        "email": "member@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": False,
    })
    assert response.status_code == 201
    assert response.json()["status"] == "applicant"
    assert response.json()["standing"] == "applicant"
    assert response.headers["set-cookie"].lower().find("httponly") >= 0
    assert client.get("/api/v1/auth/me").status_code == 200


def test_duplicate_email_is_rejected_case_insensitively():
    payload = {
        "full_name": "Test Member",
        "email": "member@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": False,
    }
    assert client.post("/api/v1/auth/signup", json=payload).status_code == 201
    payload["email"] = "MEMBER@example.com"
    assert client.post("/api/v1/auth/signup", json=payload).status_code == 409


def test_login_and_logout_revoke_session():
    client.post("/api/v1/auth/signup", json={
        "full_name": "Test Member",
        "email": "member@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": True,
    })
    login = client.post("/api/v1/auth/login", json={
        "email": "MEMBER@example.com",
        "password": "A-long-test-password-123!",
    })
    assert login.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 200
    assert client.post("/api/v1/auth/logout").status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401


def test_bad_credentials_do_not_create_session():
    response = client.post("/api/v1/auth/login", json={
        "email": "missing@example.com",
        "password": "incorrect",
    })
    assert response.status_code == 401
    assert client.get("/api/v1/auth/me").status_code == 401

from urllib.parse import unquote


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
    client.post("/api/v1/auth/signup", json={
        "full_name": "Contributor Test",
        "email": "contributor@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": True,
    })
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
    client.post("/api/v1/auth/signup", json={
        "full_name": "Contributor Test",
        "email": "contributor@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": True,
    })
    response = client.post("/api/v1/council/briefs/prepare", json={
        "period_label": "Week 1",
    })
    assert response.status_code == 409


def test_contributor_cannot_prepare_another_users_reports():
    client.post("/api/v1/auth/signup", json={
        "full_name": "First Contributor",
        "email": "first@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": True,
    })
    submitted = client.post("/api/v1/reports", json={
        "task_title": "Private contributor task",
        "outcome": "completed",
        "summary": "Private report summary",
        "details": "Private details for the first contributor.",
        "evidence_reference": "https://example.test/private-evidence",
    })
    assert submitted.status_code == 201
    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/signup", json={
        "full_name": "Second Contributor",
        "email": "second@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": True,
    })
    assert client.get("/api/v1/reports/mine").json()["reports"] == []
    response = client.post("/api/v1/council/briefs/prepare", json={
        "period_label": "Week 1",
    })
    assert response.status_code == 409
