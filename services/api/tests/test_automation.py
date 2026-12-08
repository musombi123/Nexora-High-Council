from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.settings import settings

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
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
    client.cookies.clear()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    settings.automation_job_token = ""


def test_scheduled_automation_is_disabled_without_secret():
    response = client.post("/api/v1/automation/run")
    assert response.status_code == 503


def test_scheduled_automation_rejects_invalid_secret():
    settings.automation_job_token = "a-long-test-only-secret"
    response = client.post(
        "/api/v1/automation/run",
        headers={"X-Automation-Job-Token": "wrong-secret"},
    )
    assert response.status_code == 403


def test_scheduled_automation_runs_with_configured_secret():
    settings.automation_job_token = "a-long-test-only-secret"
    response = client.post(
        "/api/v1/automation/run",
        headers={"X-Automation-Job-Token": "a-long-test-only-secret"},
    )
    assert response.status_code == 200
    assert response.json()["created_notifications"] == {
        "due_soon": 0, "overdue": 0, "blocked": 0
    }
    assert response.json()["delivery"] == "in_app_only"


def test_notification_inbox_requires_authentication():
    response = client.get("/api/v1/automation/notifications")
    assert response.status_code == 401


def test_authenticated_member_can_read_own_empty_notification_inbox():
    signup = client.post("/api/v1/auth/signup", json={
        "full_name": "Notification Member",
        "email": "notification-member@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": False,
    })
    assert signup.status_code == 201
    response = client.get("/api/v1/automation/notifications")
    assert response.status_code == 200
    assert response.json() == {"notifications": []}
