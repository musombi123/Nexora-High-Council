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
PASSWORD = "A-long-test-password-123!"


def setup_function():
    client.cookies.clear()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def signup(name: str, email: str) -> int:
    response = client.post("/api/v1/auth/signup", json={
        "full_name": name,
        "email": email,
        "password": PASSWORD,
        "has_desktop": True,
    })
    assert response.status_code == 201, response.text
    return response.json()["id"]


def login(email: str) -> None:
    response = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.text


def create_chair(monkeypatch) -> int:
    monkeypatch.setattr(settings, "chair_bootstrap_token", "responsibility-test-secret")
    chair_id = signup("Register Chair", "register-chair@example.com")
    response = client.post(
        "/api/v1/governance/bootstrap-chair",
        headers={"X-Chair-Bootstrap-Token": "responsibility-test-secret"},
    )
    assert response.status_code == 201, response.text
    return chair_id


def proposal(owner_id: int, assignee_id: int, reviewer_id: int, **overrides) -> dict:
    data = {
        "reference": "NEX-DELIVERY-001",
        "title": "Deliver scoped contributor milestone",
        "purpose": "Record a specific agreed deliverable and its accountable owner.",
        "organisational_level": 5,
        "responsibility_class": "contributor",
        "scope_description": "A bounded contributor task with a named sponsor and review path.",
        "scope_reference": "PARTICIPATION-RECORD-001",
        "authority_basis_reference": "COUNCIL-RESOLUTION-2026-001",
        "accountable_owner_user_id": owner_id,
        "assignee_user_id": assignee_id,
        "reviewer_user_id": reviewer_id,
        "deliverable": "A documented and tested milestone with its supporting evidence.",
        "acceptance_criteria": "The reviewer can reproduce the result and confirm every stated criterion.",
        "authority_boundaries": "No office, spending, hiring, disciplinary or system permission is granted.",
    }
    data.update(overrides)
    return data


def test_responsibility_lifecycle_requires_approval_acceptance_evidence_and_independent_review(monkeypatch):
    chair_id = create_chair(monkeypatch)
    owner_id = signup("Accountable Owner", "owner@example.com")
    reviewer_id = signup("Independent Reviewer", "reviewer@example.com")
    client.post("/api/v1/auth/logout")
    login("register-chair@example.com")

    created = client.post("/api/v1/responsibilities", json=proposal(owner_id, owner_id, reviewer_id))
    assert created.status_code == 201, created.text
    item = created.json()["responsibility"]
    assert item["status"] == "proposed"
    responsibility_id = item["id"]

    approved = client.post(f"/api/v1/responsibilities/{responsibility_id}/approve")
    assert approved.status_code == 200, approved.text
    assert approved.json()["responsibility"]["status"] == "assigned"

    client.post("/api/v1/auth/logout")
    login("owner@example.com")
    accepted = client.post(f"/api/v1/responsibilities/{responsibility_id}/accept")
    assert accepted.status_code == 200
    assert accepted.json()["responsibility"]["status"] == "accepted"

    no_evidence = client.post(f"/api/v1/responsibilities/{responsibility_id}/update", json={
        "status": "submitted", "note": "Deliverable is ready for independent review.", "evidence_references": [],
    })
    assert no_evidence.status_code == 422

    submitted = client.post(f"/api/v1/responsibilities/{responsibility_id}/update", json={
        "status": "submitted",
        "note": "The milestone is complete and ready for independent review.",
        "evidence_references": ["private://evidence/milestone-001"],
    })
    assert submitted.status_code == 200
    assert submitted.json()["responsibility"]["status"] == "submitted"

    client.post("/api/v1/auth/logout")
    login("reviewer@example.com")
    reviewed = client.post(f"/api/v1/responsibilities/{responsibility_id}/review", json={
        "decision": "accept", "note": "Evidence and acceptance criteria have been reviewed.",
    })
    assert reviewed.status_code == 200
    assert reviewed.json()["responsibility"]["status"] == "accepted_complete"
    events = client.get(f"/api/v1/responsibilities/{responsibility_id}/events")
    assert events.status_code == 200
    assert [event["event_type"] for event in events.json()["events"]] == [
        "proposed", "approved", "assignee_accepted", "submitted_for_review", "deliverable_reviewed",
    ]


def test_non_chair_cannot_approve_and_unrelated_user_cannot_read_record(monkeypatch):
    create_chair(monkeypatch)
    owner_id = signup("Scoped Owner", "scoped-owner@example.com")
    reviewer_id = signup("Scoped Reviewer", "scoped-reviewer@example.com")
    outsider_id = signup("Unrelated User", "outsider@example.com")
    client.post("/api/v1/auth/logout")
    login("scoped-owner@example.com")

    created = client.post("/api/v1/responsibilities", json=proposal(owner_id, owner_id, reviewer_id))
    assert created.status_code == 201, created.text
    responsibility_id = created.json()["responsibility"]["id"]
    assert client.post(f"/api/v1/responsibilities/{responsibility_id}/approve").status_code == 403
    assert client.get("/api/v1/responsibilities/register").status_code == 403

    client.post("/api/v1/auth/logout")
    login("outsider@example.com")
    assert client.get("/api/v1/responsibilities/mine").json()["responsibilities"] == []
    assert client.get(f"/api/v1/responsibilities/{responsibility_id}/events").status_code == 404


def test_level_three_requires_active_specialist_seat_mandate_and_owner_appointment(monkeypatch):
    create_chair(monkeypatch)
    owner_id = signup("Specialist Owner", "specialist-owner@example.com")
    reviewer_id = signup("Specialist Reviewer", "specialist-reviewer@example.com")
    client.post("/api/v1/auth/logout")
    login("register-chair@example.com")

    data = proposal(
        owner_id, owner_id, reviewer_id,
        reference="NEX-SPECIALIST-001",
        organisational_level=3,
        responsibility_class="specialist",
        specialist_seat_id=999,
        mandate_id=999,
        parent_seat_slug=None,
        scope_reference=None,
    )
    created = client.post("/api/v1/responsibilities", json=data)
    assert created.status_code == 201, created.text
    responsibility_id = created.json()["responsibility"]["id"]
    approved = client.post(f"/api/v1/responsibilities/{responsibility_id}/approve")
    assert approved.status_code == 409
    assert "active specialist seat" in approved.json()["detail"]


def test_chair_reassignment_creates_new_version_and_requires_new_assignee_acceptance(monkeypatch):
    create_chair(monkeypatch)
    first_owner = signup("First Owner", "first-owner@example.com")
    second_owner = signup("Second Owner", "second-owner@example.com")
    first_reviewer = signup("First Reviewer", "first-reviewer@example.com")
    second_reviewer = signup("Second Reviewer", "second-reviewer@example.com")
    client.post("/api/v1/auth/logout")
    login("register-chair@example.com")

    created = client.post("/api/v1/responsibilities", json=proposal(first_owner, first_owner, first_reviewer))
    assert created.status_code == 201, created.text
    responsibility_id = created.json()["responsibility"]["id"]
    assert client.post(f"/api/v1/responsibilities/{responsibility_id}/approve").status_code == 200

    reassigned = client.post(f"/api/v1/responsibilities/{responsibility_id}/reassign", json={
        "accountable_owner_user_id": second_owner,
        "assignee_user_id": second_owner,
        "reviewer_user_id": second_reviewer,
        "reason": "The original assignee is no longer available for this agreed delivery.",
    })
    assert reassigned.status_code == 200, reassigned.text
    item = reassigned.json()["responsibility"]
    assert item["version"] == 2
    assert item["assignee_user_id"] == second_owner
    assert item["status"] == "assigned"

    client.post("/api/v1/auth/logout")
    login("second-owner@example.com")
    accepted = client.post(f"/api/v1/responsibilities/{responsibility_id}/accept")
    assert accepted.status_code == 200
    events = client.get(f"/api/v1/responsibilities/{responsibility_id}/events").json()["events"]
    reassignment = next(event for event in events if event["event_type"] == "reassigned")
    assert reassignment["event_payload"]["before"]["assignee_user_id"] == first_owner
    assert reassignment["event_payload"]["after"]["assignee_user_id"] == second_owner
