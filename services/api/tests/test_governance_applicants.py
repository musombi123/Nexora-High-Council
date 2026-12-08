from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.settings import settings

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
    client.cookies.clear()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def create_account(name: str, email: str, desktop: bool = True) -> dict:
    response = client.post("/api/v1/auth/signup", json={
        "full_name": name,
        "email": email,
        "password": "A-long-test-password-123!",
        "has_desktop": desktop,
    })
    assert response.status_code == 201
    return response.json()


def establish_chair(monkeypatch):
    monkeypatch.setattr(settings, "chair_bootstrap_token", "test-chair-secret")
    create_account("Initial Chair", "chair@example.com")
    response = client.post(
        "/api/v1/governance/bootstrap-chair",
        headers={"X-Chair-Bootstrap-Token": "test-chair-secret"},
    )
    assert response.status_code == 201
    return response


def test_applicant_directory_requires_chair_authority():
    create_account("Applicant One", "one@example.com")
    response = client.get("/api/v1/governance/applicants")
    assert response.status_code == 403


def test_chair_can_list_only_applicant_directory_fields(monkeypatch):
    establish_chair(monkeypatch)
    client.post("/api/v1/auth/logout")
    first = create_account("Applicant One", "one@example.com", desktop=True)
    second = create_account("Applicant Two", "two@example.com", desktop=False)

    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "chair@example.com",
        "password": "A-long-test-password-123!",
    })
    response = client.get("/api/v1/governance/applicants")
    assert response.status_code == 200
    applicants = response.json()["applicants"]
    assert {item["id"] for item in applicants} == {first["id"], second["id"]}
    assert all(set(item) == {
        "id", "full_name", "email", "has_desktop", "status", "created_at"
    } for item in applicants)
    assert all(item["status"] == "applicant" for item in applicants)
