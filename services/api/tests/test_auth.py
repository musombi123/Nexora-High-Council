from datetime import datetime, timedelta, timezone
from urllib.parse import unquote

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



def test_report_requires_authentication():
    response = client.post("/api/v1/reports", json={
        "task_title": "Build runtime prototype",
        "outcome": "completed",
        "summary": "Prototype assembled",
        "details": "A test report with sufficient details.",
        "evidence_reference": "https://example.test/evidence/1",
    })
    assert response.status_code == 401


def test_contributor_cannot_prepare_council_wide_brief():
    client.post("/api/v1/auth/signup", json={
        "full_name": "Contributor Test",
        "email": "contributor@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": True,
    })
    submitted = client.post("/api/v1/reports", json={
        "task_title": "Build runtime prototype",
        "outcome": "completed",
        "summary": "Prototype assembled",
        "details": "A test report with sufficient details.",
        "evidence_reference": "https://example.test/evidence/1",
    })
    assert submitted.status_code == 201
    assert submitted.json()["status"] == "pending"
    prepared = client.post("/api/v1/council/briefs/prepare", json={
        "period_label": "Week 1, December 2026",
    })
    assert prepared.status_code == 403


def test_brief_cannot_be_prepared_without_reviewed_reports(monkeypatch):
    _create_chair(monkeypatch)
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
    assert response.status_code == 403


def test_chair_bootstrap_is_one_time_and_requires_environment_secret(monkeypatch):
    monkeypatch.setattr(settings, "chair_bootstrap_token", "test-bootstrap-secret")
    signup = client.post("/api/v1/auth/signup", json={
        "full_name": "Initial Chair",
        "email": "chair@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": True,
    })
    assert signup.status_code == 201

    denied = client.post("/api/v1/governance/bootstrap-chair")
    assert denied.status_code == 403

    bootstrapped = client.post(
        "/api/v1/governance/bootstrap-chair",
        headers={"X-Chair-Bootstrap-Token": "test-bootstrap-secret"},
    )
    assert bootstrapped.status_code == 201
    assert bootstrapped.json()["status"] == "chairperson_established"

    repeated = client.post(
        "/api/v1/governance/bootstrap-chair",
        headers={"X-Chair-Bootstrap-Token": "test-bootstrap-secret"},
    )
    assert repeated.status_code == 409


def test_only_chair_can_appoint_and_vacate_permanent_seats(monkeypatch):
    monkeypatch.setattr(settings, "chair_bootstrap_token", "test-bootstrap-secret")
    chair_signup = client.post("/api/v1/auth/signup", json={
        "full_name": "Initial Chair",
        "email": "chair@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": True,
    })
    client.post(
        "/api/v1/governance/bootstrap-chair",
        headers={"X-Chair-Bootstrap-Token": "test-bootstrap-secret"},
    )

    member_signup = client.post("/api/v1/auth/signup", json={
        "full_name": "Platform Applicant",
        "email": "platform@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": True,
    })
    member_id = member_signup.json()["id"]
    denied = client.post("/api/v1/governance/appointments", json={
        "user_id": member_id,
        "seat_slug": "platform",
        "reason": "Qualified for platform engineering responsibilities.",
    })
    assert denied.status_code == 403

    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "chair@example.com",
        "password": "A-long-test-password-123!",
    })
    appointed = client.post("/api/v1/governance/appointments", json={
        "user_id": member_id,
        "seat_slug": "platform",
        "reason": "Qualified for platform engineering responsibilities.",
    })
    assert appointed.status_code == 201
    appointment_id = appointed.json()["appointment_id"]
    assert appointed.json()["seat_name"] == "Platform"

    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "platform@example.com",
        "password": "A-long-test-password-123!",
    })
    report = client.post("/api/v1/reports", json={
        "task_title": "Platform integration report",
        "outcome": "completed",
        "summary": "Integration endpoint validated",
        "details": "Authenticated seat holder submitted this report.",
        "evidence_reference": "https://example.test/platform-proof",
    })
    assert report.status_code == 201
    assert report.json()["seat_attribution"] == "platform"
    assert client.get("/api/v1/reports/mine").json()["reports"][0]["seat_attribution"] == "platform"

    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "chair@example.com",
        "password": "A-long-test-password-123!",
    })
    roster = client.get("/api/v1/governance/appointments")
    assert roster.status_code == 200
    platform = next(item for item in roster.json()["permanent_seats"] if item["slug"] == "platform")
    assert platform["occupancy"]["user_id"] == member_id

    vacated = client.post(
        f"/api/v1/governance/appointments/{appointment_id}/vacate",
        json={"reason": "Appointment concluded following a recorded review."},
    )
    assert vacated.status_code == 200
    assert vacated.json()["status"] == "vacated"

    duplicate = client.post("/api/v1/governance/appointments", json={
        "user_id": member_id,
        "seat_slug": "platform",
        "reason": "Reappointment after vacancy review is approved.",
    })
    assert duplicate.status_code == 201


def test_desktop_requirement_is_enforced_by_appointment_api(monkeypatch):
    monkeypatch.setattr(settings, "chair_bootstrap_token", "test-bootstrap-secret")
    client.post("/api/v1/auth/signup", json={
        "full_name": "Initial Chair",
        "email": "chair@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": True,
    })
    client.post(
        "/api/v1/governance/bootstrap-chair",
        headers={"X-Chair-Bootstrap-Token": "test-bootstrap-secret"},
    )
    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/signup", json={
        "full_name": "Phone Applicant",
        "email": "phone@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": False,
    })
    member_id = client.get("/api/v1/auth/me").json()["id"]
    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "chair@example.com",
        "password": "A-long-test-password-123!",
    })
    response = client.post("/api/v1/governance/appointments", json={
        "user_id": member_id,
        "seat_slug": "engine",
        "reason": "Applicant is considered for a technical Council seat.",
    })
    assert response.status_code == 422


def test_applicant_directory_requires_chair_authority():
    client.post("/api/v1/auth/signup", json={
        "full_name": "Applicant One",
        "email": "one@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": True,
    })
    response = client.get("/api/v1/governance/applicants")
    assert response.status_code == 403


def test_chair_can_list_only_applicant_directory_fields(monkeypatch):
    monkeypatch.setattr(settings, "chair_bootstrap_token", "test-chair-secret")
    client.post("/api/v1/auth/signup", json={
        "full_name": "Initial Chair",
        "email": "chair@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": True,
    })
    bootstrapped = client.post(
        "/api/v1/governance/bootstrap-chair",
        headers={"X-Chair-Bootstrap-Token": "test-chair-secret"},
    )
    assert bootstrapped.status_code == 201

    client.post("/api/v1/auth/logout")
    first = client.post("/api/v1/auth/signup", json={
        "full_name": "Applicant One",
        "email": "one@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": True,
    }).json()
    client.post("/api/v1/auth/logout")
    second = client.post("/api/v1/auth/signup", json={
        "full_name": "Applicant Two",
        "email": "two@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": False,
    }).json()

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


def _create_chair(monkeypatch):
    monkeypatch.setattr(settings, "chair_bootstrap_token", "review-phase-secret")
    signup = client.post("/api/v1/auth/signup", json={
        "full_name": "Review Chair",
        "email": "review-chair@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": True,
    })
    assert signup.status_code == 201
    bootstrapped = client.post(
        "/api/v1/governance/bootstrap-chair",
        headers={"X-Chair-Bootstrap-Token": "review-phase-secret"},
    )
    assert bootstrapped.status_code == 201


def test_only_chair_can_review_reports_and_decisions_are_audited(monkeypatch):
    client.post("/api/v1/auth/signup", json={
        "full_name": "Contributor One",
        "email": "contributor-review@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": True,
    })
    report = client.post("/api/v1/reports", json={
        "task_title": "Complete gameplay integration",
        "outcome": "completed",
        "summary": "Integration completed and locally checked",
        "details": "The contributor reports the integration is complete.",
        "evidence_reference": "private://proof/gameplay-01",
    })
    report_id = report.json()["id"]
    denied = client.get("/api/v1/reports/review-queue")
    assert denied.status_code == 403
    client.post("/api/v1/auth/logout")

    _create_chair(monkeypatch)
    queue = client.get("/api/v1/reports/review-queue")
    assert queue.status_code == 200
    assert queue.json()["reports"][0]["id"] == report_id
    assert queue.json()["reports"][0]["submitter"]["email"] == "contributor-review@example.com"

    reviewed = client.post(f"/api/v1/reports/{report_id}/review", json={
        "decision": "accepted",
        "note": "Reviewed the submitted details and accepted for Council reporting.",
    })
    assert reviewed.status_code == 200
    assert reviewed.json()["review_status"] == "accepted"
    repeat = client.post(f"/api/v1/reports/{report_id}/review", json={
        "decision": "rejected",
        "note": "Attempt to alter an already accepted report.",
    })
    assert repeat.status_code == 409


def test_council_brief_requires_review_and_separate_chair_approval(monkeypatch):
    _create_chair(monkeypatch)
    opened = client.post("/api/v1/council/cycles", json={
        "cycle_reference": "CYCLE-REV-02",
        "period_label": "Cycle 02",
        "starts_at": "2026-12-01T00:00:00+03:00",
        "ends_at": "2026-12-31T23:59:59+03:00",
    })
    assert opened.status_code == 201
    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/signup", json={
        "full_name": "Contributor Two",
        "email": "contributor-two@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": True,
    })
    report = client.post("/api/v1/reports", json={
        "cycle_reference": "CYCLE-REV-02",
        "task_title": "Research procedural generation",
        "outcome": "completed",
        "summary": "Research notes compiled",
        "details": "The research contributor prepared a reproducible note.",
        "evidence_reference": "private://proof/research-02",
    }).json()
    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "review-chair@example.com",
        "password": "A-long-test-password-123!",
    })

    unreviewed = client.post("/api/v1/council/briefs/prepare", json={
        "period_label": "Cycle 02",
        "cycle_reference": "CYCLE-REV-02",
    })
    assert unreviewed.status_code == 409

    reviewed = client.post(f"/api/v1/reports/{report['id']}/review", json={
        "decision": "verified",
        "note": "Evidence reference was checked and the reported outcome verified.",
    })
    assert reviewed.status_code == 200

    prepared = client.post("/api/v1/council/briefs/prepare", json={
        "period_label": "Cycle 02",
        "cycle_reference": "CYCLE-REV-02",
    })
    assert prepared.status_code == 201
    brief = prepared.json()
    assert brief["report_count"] == 1
    assert brief["status"] == "awaiting_approval"
    assert "verified" in brief["body"]
    assert client.get("/api/v1/council/briefs").json()["briefs"][0]["id"] == brief["id"]

    approved = client.post(f"/api/v1/council/briefs/{brief['id']}/approve")
    assert approved.status_code == 200
    result = approved.json()
    assert result["status"] == "approved_for_manual_distribution"
    assert result["delivery_status"] == "prepared_not_sent"
    assert result["whatsapp_url"].startswith("https://wa.me/?text=")
    assert "Nothing has been sent" in result["message"]

    repeated = client.post(f"/api/v1/council/briefs/{brief['id']}/approve")
    assert repeated.status_code == 409


def _signup_specialist_test_user(name, email):
    response = client.post("/api/v1/auth/signup", json={
        "full_name": name,
        "email": email,
        "password": "A-long-test-password-123!",
        "has_desktop": True,
    })
    assert response.status_code == 201
    return response.json()["id"]


def _establish_specialist_test_chair(monkeypatch):
    monkeypatch.setattr(settings, "chair_bootstrap_token", "specialist-test-secret")
    client.post("/api/v1/auth/logout")
    response = client.post("/api/v1/auth/signup", json={
        "full_name": "Specialist Chair",
        "email": "specialist-chair@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": True,
    })
    assert response.status_code == 201
    result = client.post("/api/v1/governance/bootstrap-chair",
                         headers={"X-Chair-Bootstrap-Token": "specialist-test-secret"})
    assert result.status_code == 201


def _login_specialist_test_chair():
    client.post("/api/v1/auth/logout")
    response = client.post("/api/v1/auth/login", json={
        "email": "specialist-chair@example.com",
        "password": "A-long-test-password-123!",
    })
    assert response.status_code == 200


def _propose_and_approve_specialist(code, name, parent, monkeypatch):
    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "specialist-contributor@example.com",
        "password": "A-long-test-password-123!",
    })
    proposed = client.post("/api/v1/governance/specialist-seats/proposals", json={
        "code": code, "name": name, "parent_seat_slug": parent,
        "rationale": "This specialist capability needs a dedicated accountable workstream.",
    })
    assert proposed.status_code == 201
    seat_id = proposed.json()["specialist_seat_id"]
    _login_specialist_test_chair()
    decision = client.post(f"/api/v1/governance/specialist-seats/{seat_id}/decision", json={
        "decision": "approve",
        "note": "The proposed scope is justified and fits the parent seat mandate.",
    })
    assert decision.status_code == 200
    return seat_id


def test_specialist_seat_creation_requires_chair_approval_and_preserves_six_seats(monkeypatch):
    _signup_specialist_test_user("Specialist Contributor", "specialist-contributor@example.com")
    denied = client.get("/api/v1/governance/specialist-seats/register")
    assert denied.status_code == 403
    invalid_parent = client.post("/api/v1/governance/specialist-seats/proposals", json={
        "code": "render-pipeline", "name": "Rendering Pipeline",
        "parent_seat_slug": "not-a-permanent-seat",
        "rationale": "A dedicated rendering workstream is required for quality control.",
    })
    assert invalid_parent.status_code == 422
    proposed = client.post("/api/v1/governance/specialist-seats/proposals", json={
        "code": "render-pipeline", "name": "Rendering Pipeline",
        "parent_seat_slug": "engine",
        "rationale": "A dedicated rendering workstream is required for quality control.",
    })
    assert proposed.status_code == 201
    seat_id = proposed.json()["specialist_seat_id"]
    _establish_specialist_test_chair(monkeypatch)
    queue = client.get("/api/v1/governance/specialist-seats/proposals")
    assert queue.status_code == 200
    assert queue.json()["proposals"][0]["id"] == seat_id
    approved = client.post(f"/api/v1/governance/specialist-seats/{seat_id}/decision", json={
        "decision": "approve",
        "note": "The scope is necessary and correctly belongs under Engine.",
    })
    assert approved.status_code == 200
    assert approved.json()["status"] == "active"
    register = client.get("/api/v1/governance/specialist-seats/register")
    assert register.status_code == 200
    assert len(register.json()["specialist_seats"]) == 1
    assert len(client.get("/api/v1/governance/appointments").json()["permanent_seats"]) == 6


def test_specialist_seat_rejection_does_not_activate_proposal(monkeypatch):
    _signup_specialist_test_user("Specialist Contributor", "specialist-contributor@example.com")
    proposed = client.post("/api/v1/governance/specialist-seats/proposals", json={
        "code": "experimental-tools", "name": "Experimental Tools",
        "parent_seat_slug": "platform",
        "rationale": "This capability proposal is submitted for central evaluation.",
    })
    assert proposed.status_code == 201
    seat_id = proposed.json()["specialist_seat_id"]
    _establish_specialist_test_chair(monkeypatch)
    rejected = client.post(f"/api/v1/governance/specialist-seats/{seat_id}/decision", json={
        "decision": "reject",
        "note": "The proposed scope duplicates existing Platform responsibilities.",
    })
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"
    retry = client.post(f"/api/v1/governance/specialist-seats/{seat_id}/decision", json={
        "decision": "approve",
        "note": "Attempt to activate a rejected proposal later.",
    })
    assert retry.status_code == 404


def test_specialist_rename_merge_and_retirement_are_central_and_historical(monkeypatch):
    _signup_specialist_test_user("Specialist Contributor", "specialist-contributor@example.com")
    _establish_specialist_test_chair(monkeypatch)
    # Create and activate two specialist records under the same protected parent.
    first = _propose_and_approve_specialist("shader-pipeline", "Shader Pipeline", "art-world", monkeypatch)
    second = _propose_and_approve_specialist("environment-art", "Environment Art", "art-world", monkeypatch)

    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "specialist-contributor@example.com",
        "password": "A-long-test-password-123!",
    })
    rename = client.post(f"/api/v1/governance/specialist-seats/{first}/changes", json={
        "action": "rename", "requested_name": "Material and Shader Pipeline",
        "rationale": "The specialist scope has expanded to include material authoring and validation.",
    })
    assert rename.status_code == 201
    rename_id = rename.json()["proposal_id"]
    assert client.get("/api/v1/governance/specialist-seats/register").status_code == 403
    _login_specialist_test_chair()
    pending = client.get("/api/v1/governance/specialist-seat-changes/pending")
    assert pending.status_code == 200
    assert pending.json()["proposals"][0]["id"] == rename_id
    renamed = client.post(f"/api/v1/governance/specialist-seat-changes/{rename_id}/decision", json={
        "decision": "approve",
        "note": "The revised name accurately reflects the approved specialist scope.",
    })
    assert renamed.status_code == 200
    register = client.get("/api/v1/governance/specialist-seats/register").json()["specialist_seats"]
    assert next(item for item in register if item["id"] == first)["name"] == "Material and Shader Pipeline"

    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "specialist-contributor@example.com",
        "password": "A-long-test-password-123!",
    })
    merge = client.post(f"/api/v1/governance/specialist-seats/{first}/changes", json={
        "action": "merge", "successor_seat_id": second,
        "rationale": "Consolidate overlapping art pipeline work into one specialist workstream.",
    })
    assert merge.status_code == 201
    merge_id = merge.json()["proposal_id"]
    _login_specialist_test_chair()
    merged = client.post(f"/api/v1/governance/specialist-seat-changes/{merge_id}/decision", json={
        "decision": "approve",
        "note": "The two workstreams overlap and the successor can own the combined scope.",
    })
    assert merged.status_code == 200
    assert merged.json()["seat_status"] == "merged"
    assert merged.json()["successor_seat_id"] == second

    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "specialist-contributor@example.com",
        "password": "A-long-test-password-123!",
    })
    retirement = client.post(f"/api/v1/governance/specialist-seats/{second}/changes", json={
        "action": "retire",
        "rationale": "The specialist capability is no longer required as a separate workstream.",
    })
    assert retirement.status_code == 201
    retirement_id = retirement.json()["proposal_id"]
    _login_specialist_test_chair()
    retired = client.post(f"/api/v1/governance/specialist-seat-changes/{retirement_id}/decision", json={
        "decision": "approve",
        "note": "The capability is no longer required and is formally retired.",
    })
    assert retired.status_code == 200
    assert retired.json()["seat_status"] == "retired"
    final_register = client.get("/api/v1/governance/specialist-seats/register").json()["specialist_seats"]
    by_id = {item["id"]: item for item in final_register}
    assert by_id[first]["status"] == "merged"
    assert by_id[first]["successor_seat_id"] == second
    assert by_id[second]["status"] == "retired"


def _prepare_member_and_active_specialist(monkeypatch, member_email="specialist-member@example.com"):
    monkeypatch.setattr(settings, "chair_bootstrap_token", "specialist-appointment-secret")
    chair_signup = client.post("/api/v1/auth/signup", json={
        "full_name": "Appointment Chair",
        "email": "appointment-chair@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": True,
    })
    assert chair_signup.status_code == 201
    assert client.post(
        "/api/v1/governance/bootstrap-chair",
        headers={"X-Chair-Bootstrap-Token": "specialist-appointment-secret"},
    ).status_code == 201

    client.post("/api/v1/auth/logout")
    member = client.post("/api/v1/auth/signup", json={
        "full_name": "Approved Specialist Member",
        "email": member_email,
        "password": "A-long-test-password-123!",
        "has_desktop": True,
    })
    assert member.status_code == 201
    member_id = member.json()["id"]

    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "appointment-chair@example.com",
        "password": "A-long-test-password-123!",
    })
    permanent = client.post("/api/v1/governance/appointments", json={
        "user_id": member_id,
        "seat_slug": "engine",
        "reason": "Approved as a member through the permanent-seat appointment process.",
    })
    assert permanent.status_code == 201

    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": member_email,
        "password": "A-long-test-password-123!",
    })
    proposal = client.post("/api/v1/governance/specialist-seats/proposals", json={
        "code": "specialist-runtime-tools",
        "name": "Runtime Tools",
        "parent_seat_slug": "engine",
        "rationale": "A dedicated specialist workstream is required for runtime tooling and support.",
    })
    assert proposal.status_code == 201
    specialist_id = proposal.json()["specialist_seat_id"]

    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "appointment-chair@example.com",
        "password": "A-long-test-password-123!",
    })
    approved = client.post(f"/api/v1/governance/specialist-seats/{specialist_id}/decision", json={
        "decision": "approve",
        "note": "The proposed specialist scope is approved under the Engine seat.",
    })
    assert approved.status_code == 200
    return member_id, specialist_id


def test_specialist_appointment_is_chair_only_and_does_not_escalate_authority(monkeypatch):
    member_id, specialist_id = _prepare_member_and_active_specialist(monkeypatch)
    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "specialist-member@example.com",
        "password": "A-long-test-password-123!",
    })
    denied = client.post("/api/v1/governance/specialist-seat-appointments", json={
        "specialist_seat_id": specialist_id,
        "user_id": member_id,
        "reason": "The member requests appointment to this specialist workstream.",
    })
    assert denied.status_code == 403
    assert client.get("/api/v1/governance/specialist-seat-appointments/register").status_code == 403
    assert client.get("/api/v1/governance/specialist-seat-appointments/mine").json()["appointments"] == []

    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "appointment-chair@example.com",
        "password": "A-long-test-password-123!",
    })
    appointed = client.post("/api/v1/governance/specialist-seat-appointments", json={
        "specialist_seat_id": specialist_id,
        "user_id": member_id,
        "reason": "The member is appointed to this approved specialist workstream.",
    })
    assert appointed.status_code == 201
    assert appointed.json()["authority_scope"] == "specialist_seat_only"

    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "specialist-member@example.com",
        "password": "A-long-test-password-123!",
    })
    mine = client.get("/api/v1/governance/specialist-seat-appointments/mine")
    assert mine.status_code == 200
    assert len(mine.json()["appointments"]) == 1
    permanent = client.get("/api/v1/governance/me/appointment").json()
    assert permanent["is_chairperson"] is False
    assert permanent["appointment"]["seat_slug"] == "engine"


def test_specialist_appointment_rejects_applicant_chair_and_inactive_seat(monkeypatch):
    member_id, specialist_id = _prepare_member_and_active_specialist(monkeypatch)
    client.post("/api/v1/auth/logout")
    applicant = client.post("/api/v1/auth/signup", json={
        "full_name": "Unapproved Applicant",
        "email": "unapproved-specialist@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": True,
    })
    applicant_id = applicant.json()["id"]
    # The Chair cannot appoint an applicant merely by selecting them.
    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "appointment-chair@example.com",
        "password": "A-long-test-password-123!",
    })
    rejected = client.post("/api/v1/governance/specialist-seat-appointments", json={
        "specialist_seat_id": specialist_id,
        "user_id": applicant_id,
        "reason": "Attempt to appoint an account that has not become a member.",
    })
    assert rejected.status_code == 422
    chair_id = client.get("/api/v1/auth/me").json()["id"]
    chair_rejected = client.post("/api/v1/governance/specialist-seat-appointments", json={
        "specialist_seat_id": specialist_id,
        "user_id": chair_id,
        "reason": "Attempt to appoint the Chairperson to a subordinate specialist seat.",
    })
    assert chair_rejected.status_code == 409

    # A proposed seat is not appointable before central approval.
    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "specialist-member@example.com",
        "password": "A-long-test-password-123!",
    })
    proposed = client.post("/api/v1/governance/specialist-seats/proposals", json={
        "code": "pending-specialist-tools",
        "name": "Pending Specialist Tools",
        "parent_seat_slug": "engine",
        "rationale": "A possible workstream is submitted for future central consideration.",
    })
    pending_id = proposed.json()["specialist_seat_id"]
    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "appointment-chair@example.com",
        "password": "A-long-test-password-123!",
    })
    inactive = client.post("/api/v1/governance/specialist-seat-appointments", json={
        "specialist_seat_id": pending_id,
        "user_id": member_id,
        "reason": "Attempt to occupy a seat that is not approved and active.",
    })
    assert inactive.status_code == 409


def test_specialist_appointment_unique_occupancy_and_historical_reappointment(monkeypatch):
    member_id, specialist_id = _prepare_member_and_active_specialist(monkeypatch)
    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "appointment-chair@example.com",
        "password": "A-long-test-password-123!",
    })
    first = client.post("/api/v1/governance/specialist-seat-appointments", json={
        "specialist_seat_id": specialist_id,
        "user_id": member_id,
        "reason": "Initial appointment to the approved specialist workstream.",
    })
    assert first.status_code == 201
    duplicate_user = client.post("/api/v1/governance/specialist-seat-appointments", json={
        "specialist_seat_id": specialist_id,
        "user_id": member_id,
        "reason": "Attempt to create a second active appointment for one member.",
    })
    assert duplicate_user.status_code == 409

    vacated = client.post(
        f"/api/v1/governance/specialist-seat-appointments/{first.json()['appointment_id']}/vacate",
        json={"reason": "The initial appointment period has concluded."},
    )
    assert vacated.status_code == 200

    again = client.post("/api/v1/governance/specialist-seat-appointments", json={
        "specialist_seat_id": specialist_id,
        "user_id": member_id,
        "reason": "The member is reappointed following a fresh central decision.",
    })
    assert again.status_code == 201
    history = client.get("/api/v1/governance/specialist-seat-appointments/register").json()["appointments"]
    member_history = [row for row in history if row["user_id"] == member_id]
    assert len(member_history) == 2
    assert {row["status"] for row in member_history} == {"active", "vacated"}
    assert client.get("/api/v1/auth/me").json()["status"] == "chairperson"


def _specialist_mandate_payload(title="Runtime Tools remit"):
    return {
        "title": title,
        "purpose": "Coordinate and improve the approved specialist workstream within its parent seat.",
        "responsibilities": "Maintain the workstream plan, coordinate assigned contributors, identify blockers, and report progress.",
        "expected_outputs": "A maintained work plan, documented deliverables, and evidence references for completed work.",
        "reporting_requirements": "Submit structured progress reports to the parent seat at the agreed reporting cycle.",
        "authority_boundaries": "No Council-wide voting, budget approval, appointments, policy decisions, or powers outside the approved remit.",
        "working_interfaces": "Coordinate with the parent permanent seat and relevant temporary project teams.",
        "success_measures": "Progress is evidenced, accepted deliverables are traceable, and risks are raised promptly.",
    }


def test_specialist_mandate_requires_central_approval_and_grants_no_permissions(monkeypatch):
    member_id, specialist_id = _prepare_member_and_active_specialist(monkeypatch)
    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "specialist-member@example.com",
        "password": "A-long-test-password-123!",
    })
    proposed = client.post(
        f"/api/v1/governance/specialist-seats/{specialist_id}/mandates",
        json=_specialist_mandate_payload(),
    )
    assert proposed.status_code == 201
    mandate = proposed.json()["mandate"]
    assert mandate["version"] == 1
    assert mandate["status"] == "proposed"
    assert proposed.json()["message"].find("No new permissions") >= 0
    assert client.get("/api/v1/governance/specialist-seat-mandates/pending").status_code == 403

    duplicate = client.post(
        f"/api/v1/governance/specialist-seats/{specialist_id}/mandates",
        json=_specialist_mandate_payload("Duplicate remit"),
    )
    assert duplicate.status_code == 409

    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "appointment-chair@example.com",
        "password": "A-long-test-password-123!",
    })
    pending = client.get("/api/v1/governance/specialist-seat-mandates/pending")
    assert pending.status_code == 200
    assert len(pending.json()["mandates"]) == 1
    approved = client.post(
        f"/api/v1/governance/specialist-seat-mandates/{mandate['id']}/decision",
        json={"decision": "approve", "note": "The remit is approved as a documented role mandate."},
    )
    assert approved.status_code == 200
    assert approved.json()["mandate"]["status"] == "active"
    assert approved.json()["message"].find("does not automatically grant software permissions") >= 0

    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "specialist-member@example.com",
        "password": "A-long-test-password-123!",
    })
    active = client.get("/api/v1/governance/specialist-seat-mandates")
    assert active.status_code == 200
    assert active.json()["mandates"][0]["id"] == mandate["id"]


def test_specialist_mandate_versions_supersede_and_preserve_history(monkeypatch):
    member_id, specialist_id = _prepare_member_and_active_specialist(monkeypatch)
    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "specialist-member@example.com",
        "password": "A-long-test-password-123!",
    })
    first = client.post(
        f"/api/v1/governance/specialist-seats/{specialist_id}/mandates",
        json=_specialist_mandate_payload(),
    ).json()["mandate"]
    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "appointment-chair@example.com",
        "password": "A-long-test-password-123!",
    })
    assert client.post(
        f"/api/v1/governance/specialist-seat-mandates/{first['id']}/decision",
        json={"decision": "approve", "note": "Initial remit approved for the specialist seat."},
    ).status_code == 200

    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "specialist-member@example.com",
        "password": "A-long-test-password-123!",
    })
    second = client.post(
        f"/api/v1/governance/specialist-seats/{specialist_id}/mandates",
        json=_specialist_mandate_payload("Revised Runtime Tools remit"),
    )
    assert second.status_code == 201
    assert second.json()["mandate"]["version"] == 2

    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "appointment-chair@example.com",
        "password": "A-long-test-password-123!",
    })
    assert client.post(
        f"/api/v1/governance/specialist-seat-mandates/{second.json()['mandate']['id']}/decision",
        json={"decision": "approve", "note": "The revised remit replaces the earlier approved version."},
    ).status_code == 200
    history = client.get("/api/v1/governance/specialist-seat-mandates/register")
    assert history.status_code == 200
    versions = [row for row in history.json()["mandates"] if row["specialist_seat_id"] == specialist_id]
    assert {row["version"] for row in versions} == {1, 2}
    assert {row["status"] for row in versions} == {"active", "superseded"}


def test_specialist_mandate_rejects_non_active_seat_and_blank_fields(monkeypatch):
    member_id, specialist_id = _prepare_member_and_active_specialist(monkeypatch)
    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "specialist-member@example.com",
        "password": "A-long-test-password-123!",
    })
    invalid = _specialist_mandate_payload()
    invalid["authority_boundaries"] = " " * 30
    bad = client.post(
        f"/api/v1/governance/specialist-seats/{specialist_id}/mandates",
        json=invalid,
    )
    assert bad.status_code == 422


def _create_approved_specialist_work(monkeypatch):
    member_id, specialist_id = _prepare_member_and_active_specialist(monkeypatch, "work-member@example.com")
    # The setup helper leaves the Chair signed in.
    appointment = client.post("/api/v1/governance/specialist-seat-appointments", json={
        "specialist_seat_id": specialist_id,
        "user_id": member_id,
        "reason": "Appointed to the active specialist seat for its approved workstream.",
    })
    assert appointment.status_code == 201

    mandate_proposal = client.post(
        f"/api/v1/governance/specialist-seats/{specialist_id}/mandates",
        json=_specialist_mandate_payload("Approved workstream mandate"),
    )
    assert mandate_proposal.status_code == 201
    mandate_id = mandate_proposal.json()["mandate"]["id"]
    approved = client.post(
        f"/api/v1/governance/specialist-seat-mandates/{mandate_id}/decision",
        json={"decision": "approve", "note": "The specialist workstream remit is approved."},
    )
    assert approved.status_code == 200
    return member_id, specialist_id, mandate_id


def _work_assignment_payload(member_id, specialist_id, mandate_id):
    return {
        "specialist_seat_id": specialist_id,
        "mandate_id": mandate_id,
        "assigned_to_user_id": member_id,
        "title": "Deliver a scoped runtime tooling review",
        "objective": "Assess the current runtime tooling workflow and identify evidence-backed improvements.",
        "deliverable": "A written review with prioritised findings and implementation references.",
        "acceptance_criteria": "The review addresses the agreed scope, cites reproducible evidence, and identifies risks and next steps.",
    }


def test_specialist_work_assignment_requires_chair_and_active_mandate(monkeypatch):
    member_id, specialist_id, mandate_id = _create_approved_specialist_work(monkeypatch)
    payload = _work_assignment_payload(member_id, specialist_id, mandate_id)

    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "work-member@example.com",
        "password": "A-long-test-password-123!",
    })
    denied = client.post("/api/v1/work/assignments", json=payload)
    assert denied.status_code == 403
    assert client.get("/api/v1/work/register").status_code == 403

    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "appointment-chair@example.com",
        "password": "A-long-test-password-123!",
    })
    wrong_seat = dict(payload, specialist_seat_id=specialist_id + 999)
    assert client.post("/api/v1/work/assignments", json=wrong_seat).status_code == 409

    assignment = client.post("/api/v1/work/assignments", json=payload)
    assert assignment.status_code == 201
    item = assignment.json()["assignment"]
    assert item["status"] == "assigned"
    assert item["mandate_id"] == mandate_id
    assert item["assigned_to_user_id"] == member_id
    assert assignment.json()["message"].find("grants no authority") >= 0


def test_specialist_work_updates_are_scoped_and_acceptance_is_separate(monkeypatch):
    member_id, specialist_id, mandate_id = _create_approved_specialist_work(monkeypatch)
    created = client.post("/api/v1/work/assignments", json=_work_assignment_payload(member_id, specialist_id, mandate_id))
    assert created.status_code == 201
    assignment_id = created.json()["assignment"]["id"]

    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "work-member@example.com",
        "password": "A-long-test-password-123!",
    })
    mine = client.get("/api/v1/work/mine")
    assert mine.status_code == 200
    assert [row["id"] for row in mine.json()["assignments"]] == [assignment_id]

    missing_evidence = client.post(f"/api/v1/work/assignments/{assignment_id}/update", json={
        "status": "submitted",
        "note": "The deliverable is ready for central acceptance review.",
        "evidence_references": [],
    })
    assert missing_evidence.status_code == 422

    blocked = client.post(f"/api/v1/work/assignments/{assignment_id}/update", json={
        "status": "blocked",
        "note": "Waiting for a required runtime test environment.",
        "evidence_references": ["issue:NEXORA-42"],
    })
    assert blocked.status_code == 200
    assert blocked.json()["assignment"]["status"] == "blocked"

    submitted = client.post(f"/api/v1/work/assignments/{assignment_id}/update", json={
        "status": "submitted",
        "note": "The scoped review is complete and ready for acceptance.",
        "evidence_references": ["report:runtime-review-v1"],
    })
    assert submitted.status_code == 200
    assert submitted.json()["assignment"]["status"] == "submitted"

    duplicate_update = client.post(f"/api/v1/work/assignments/{assignment_id}/update", json={
        "status": "in_progress",
        "note": "Trying to change a submission before central review.",
        "evidence_references": [],
    })
    assert duplicate_update.status_code == 409

    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "appointment-chair@example.com",
        "password": "A-long-test-password-123!",
    })
    accepted = client.post(f"/api/v1/work/assignments/{assignment_id}/decision", json={
        "decision": "accept",
        "note": "The deliverable meets the recorded acceptance criteria.",
    })
    assert accepted.status_code == 200
    assert accepted.json()["assignment"]["status"] == "accepted"
    assert len(client.get(f"/api/v1/work/assignments/{assignment_id}/history").json()["events"]) == 4

    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "work-member@example.com",
        "password": "A-long-test-password-123!",
    })
    closed_update = client.post(f"/api/v1/work/assignments/{assignment_id}/update", json={
        "status": "in_progress",
        "note": "Attempting to reopen accepted work.",
        "evidence_references": [],
    })
    assert closed_update.status_code == 409


def test_work_assignment_cannot_be_updated_by_another_member(monkeypatch):
    member_id, specialist_id, mandate_id = _create_approved_specialist_work(monkeypatch)
    created = client.post("/api/v1/work/assignments", json=_work_assignment_payload(member_id, specialist_id, mandate_id))
    assert created.status_code == 201
    assignment_id = created.json()["assignment"]["id"]

    client.post("/api/v1/auth/signup", json={
        "full_name": "Unassigned Observer",
        "email": "observer-work@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": False,
    })
    denied = client.post(f"/api/v1/work/assignments/{assignment_id}/update", json={
        "status": "in_progress",
        "note": "Attempting to update another person's assigned work.",
        "evidence_references": [],
    })
    assert denied.status_code == 404
    assert client.get(f"/api/v1/work/assignments/{assignment_id}/history").status_code == 404


def _open_cycle(cycle_reference="CYCLE-AUTO-01"):
    return client.post("/api/v1/council/cycles", json={
        "cycle_reference": cycle_reference,
        "period_label": "Automated monitoring test cycle",
        "starts_at": "2026-12-01T00:00:00+03:00",
        "ends_at": "2026-12-31T23:59:59+03:00",
    })


def test_reporting_cycles_are_chair_controlled_and_close_with_immutable_snapshot(monkeypatch):
    client.post("/api/v1/auth/signup", json={
        "full_name": "Cycle Applicant",
        "email": "cycle-applicant@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": True,
    })
    denied = client.post("/api/v1/council/cycles", json={
        "cycle_reference": "CYCLE-DENIED",
        "period_label": "Not authorised",
        "starts_at": "2026-12-01T00:00:00+03:00",
        "ends_at": "2026-12-31T23:59:59+03:00",
    })
    assert denied.status_code == 403
    assert client.get("/api/v1/council/cycles/dashboard").status_code == 403

    client.post("/api/v1/auth/logout")
    _create_chair(monkeypatch)
    opened = _open_cycle()
    assert opened.status_code == 201
    cycle = opened.json()["cycle"]
    assert cycle["status"] == "open"
    assert _open_cycle().status_code == 409

    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "cycle-applicant@example.com",
        "password": "A-long-test-password-123!",
    })
    report = client.post("/api/v1/reports", json={
        "cycle_reference": "CYCLE-AUTO-01",
        "task_title": "Submit cycle evidence",
        "outcome": "completed",
        "summary": "Cycle evidence submitted",
        "details": "A member submitted evidence during the formal reporting window.",
        "evidence_reference": "private://cycle/evidence-01",
    })
    assert report.status_code == 201

    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "review-chair@example.com",
        "password": "A-long-test-password-123!",
    })
    dashboard = client.get("/api/v1/council/cycles/dashboard")
    assert dashboard.status_code == 200
    metrics = dashboard.json()["cycles"][0]["live_metrics"]
    assert metrics["reports_total"] == 1
    assert metrics["reports_pending_review"] == 1

    closed = client.post(f"/api/v1/council/cycles/{cycle['id']}/close", json={
        "note": "The reporting window has ended and the Chair is preserving its recorded snapshot.",
    })
    assert closed.status_code == 200
    snapshot = closed.json()["cycle"]["closure_snapshot"]
    assert snapshot["metrics"]["reports_total"] == 1
    assert snapshot["metrics"]["reports_pending_review"] == 1
    assert client.post(f"/api/v1/council/cycles/{cycle['id']}/close", json={
        "note": "Attempting to close the same reporting cycle a second time.",
    }).status_code == 409
    history = client.get(f"/api/v1/council/cycles/{cycle['id']}/history")
    assert [event["event_type"] for event in history.json()["events"]] == ["cycle_opened", "cycle_closed"]

    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "cycle-applicant@example.com",
        "password": "A-long-test-password-123!",
    })
    late_report = client.post("/api/v1/reports", json={
        "cycle_reference": "CYCLE-AUTO-01",
        "task_title": "Late cycle submission",
        "outcome": "completed",
        "summary": "Late report",
        "details": "This report should not be attached to a closed cycle.",
        "evidence_reference": "private://cycle/late",
    })
    assert late_report.status_code == 409


def test_work_assignments_are_counted_in_their_reporting_cycle(monkeypatch):
    member_id, specialist_id, mandate_id = _create_approved_specialist_work(monkeypatch)
    opened = _open_cycle("CYCLE-WORK-01")
    assert opened.status_code == 201
    payload = _work_assignment_payload(member_id, specialist_id, mandate_id)
    payload["cycle_reference"] = "CYCLE-WORK-01"
    assignment = client.post("/api/v1/work/assignments", json=payload)
    assert assignment.status_code == 201
    assert assignment.json()["assignment"]["cycle_reference"] == "CYCLE-WORK-01"

    dashboard = client.get("/api/v1/council/cycles/dashboard")
    assert dashboard.status_code == 200
    metrics = dashboard.json()["cycles"][0]["live_metrics"]
    assert metrics["assignments_total"] == 1
    assert metrics["assignments_accepted"] == 0


def test_cycle_dates_require_timezone_and_end_after_start(monkeypatch):
    _create_chair(monkeypatch)
    missing_timezone = client.post("/api/v1/council/cycles", json={
        "cycle_reference": "CYCLE-NO-TZ",
        "period_label": "Missing timezone",
        "starts_at": "2026-12-01T00:00:00",
        "ends_at": "2026-12-31T23:59:59+03:00",
    })
    assert missing_timezone.status_code == 422
    invalid_order = client.post("/api/v1/council/cycles", json={
        "cycle_reference": "CYCLE-INVALID",
        "period_label": "Invalid date order",
        "starts_at": "2026-12-31T00:00:00+03:00",
        "ends_at": "2026-12-01T00:00:00+03:00",
    })
    assert invalid_order.status_code == 422


def test_scheduled_automation_is_disabled_without_secret():
    settings.automation_job_token = ""
    response = client.post("/api/v1/automation/run")
    assert response.status_code == 503


def test_scheduled_automation_rejects_invalid_secret():
    settings.automation_job_token = "a-long-test-only-secret"
    response = client.post(
        "/api/v1/automation/run",
        headers={"X-Automation-Job-Token": "wrong-secret"},
    )
    assert response.status_code == 403
    settings.automation_job_token = ""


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
    settings.automation_job_token = ""


def test_notification_inbox_requires_authentication():
    response = client.get("/api/v1/automation/notifications")
    assert response.status_code == 401


def test_scheduler_creates_idempotent_overdue_alerts_for_member_and_chair(monkeypatch):
    member_id, specialist_id, mandate_id = _create_approved_specialist_work(monkeypatch)
    payload = _work_assignment_payload(member_id, specialist_id, mandate_id)
    payload["due_at"] = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    created = client.post("/api/v1/work/assignments", json=payload)
    assert created.status_code == 201

    settings.automation_job_token = "deadline-job-test-secret"
    first = client.post("/api/v1/automation/run", headers={
        "X-Automation-Job-Token": "deadline-job-test-secret",
    })
    second = client.post("/api/v1/automation/run", headers={
        "X-Automation-Job-Token": "deadline-job-test-secret",
    })
    assert first.status_code == 200
    assert first.json()["created_notifications"]["overdue"] == 2
    assert second.status_code == 200
    assert second.json()["created_notifications"]["overdue"] == 0
    settings.automation_job_token = ""

    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "work-member@example.com",
        "password": "A-long-test-password-123!",
    })
    member_alerts = client.get("/api/v1/automation/notifications")
    assert member_alerts.status_code == 200
    assert len(member_alerts.json()["notifications"]) == 1
    assert member_alerts.json()["notifications"][0]["category"] == "overdue"

    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "appointment-chair@example.com",
        "password": "A-long-test-password-123!",
    })
    chair_alerts = client.get("/api/v1/automation/notifications")
    assert chair_alerts.status_code == 200
    assert len(chair_alerts.json()["notifications"]) == 1
    assert chair_alerts.json()["notifications"][0]["category"] == "overdue"


def test_member_can_disable_and_restore_own_notification_category():
    signup = client.post("/api/v1/auth/signup", json={
        "full_name": "Preference Member",
        "email": "preference-member@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": False,
    })
    assert signup.status_code == 201
    initial = client.get("/api/v1/automation/preferences")
    assert initial.status_code == 200
    assert initial.json()["preferences"][0]["in_app_enabled"] is True
    disabled = client.put("/api/v1/automation/preferences", json={
        "category": "due_soon", "in_app_enabled": False,
    })
    assert disabled.status_code == 200
    assert disabled.json()["in_app_enabled"] is False
    restored = client.put("/api/v1/automation/preferences", json={
        "category": "due_soon", "in_app_enabled": True,
    })
    assert restored.status_code == 200
    invalid = client.put("/api/v1/automation/preferences", json={
        "category": "email", "in_app_enabled": True,
    })
    assert invalid.status_code == 422


def test_chair_can_configure_automation_policy_and_view_run_history(monkeypatch):
    _create_chair(monkeypatch)
    policy = client.get("/api/v1/automation/policy")
    assert policy.status_code == 200
    assert policy.json()["reminder_window_hours"] == 24
    updated = client.put("/api/v1/automation/policy", json={
        "enabled": True,
        "reminder_window_hours": 48,
        "notify_chair_on_overdue": False,
        "notify_chair_on_blocked": True,
        "decision_note": "Maintain central escalation for blocked assignments.",
    })
    assert updated.status_code == 200
    assert updated.json()["reminder_window_hours"] == 48
    policy_events = client.get("/api/v1/automation/policy/events")
    assert policy_events.status_code == 200
    assert policy_events.json()["events"][0]["decision_note"] == "Maintain central escalation for blocked assignments."
    run = client.post("/api/v1/automation/run-now")
    assert run.status_code == 200
    assert run.json()["status"] == "succeeded"
    history = client.get("/api/v1/automation/runs")
    assert history.status_code == 200
    assert history.json()["runs"][0]["trigger"] == "chair_manual"
    assert history.json()["runs"][0]["status"] == "succeeded"


def test_non_chair_cannot_change_global_automation_policy():
    client.post("/api/v1/auth/signup", json={
        "full_name": "Policy Applicant",
        "email": "policy-applicant@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": False,
    })
    denied = client.put("/api/v1/automation/policy", json={
        "enabled": False,
        "reminder_window_hours": 48,
        "notify_chair_on_overdue": False,
        "notify_chair_on_blocked": False,
        "decision_note": "Pause central escalation during controlled policy review.",
    })
    assert denied.status_code == 403
    assert client.get("/api/v1/automation/runs").status_code == 403


def test_disabled_automation_policy_records_successful_noop(monkeypatch):
    _create_chair(monkeypatch)
    client.put("/api/v1/automation/policy", json={
        "enabled": False,
        "reminder_window_hours": 24,
        "notify_chair_on_overdue": True,
        "notify_chair_on_blocked": True,
    })
    run = client.post("/api/v1/automation/run-now")
    assert run.status_code == 200
    assert run.json()["created_notifications"] == {
        "due_soon": 0, "overdue": 0, "blocked": 0,
    }


def test_member_preference_is_respected_by_scheduled_deadline_evaluation(monkeypatch):
    member_id, specialist_id, mandate_id = _create_approved_specialist_work(monkeypatch)
    payload = _work_assignment_payload(member_id, specialist_id, mandate_id)
    payload["due_at"] = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()
    created = client.post("/api/v1/work/assignments", json=payload)
    assert created.status_code == 201

    client.post("/api/v1/auth/logout")
    client.post("/api/v1/auth/login", json={
        "email": "work-member@example.com",
        "password": "A-long-test-password-123!",
    })
    saved = client.put("/api/v1/automation/preferences", json={
        "category": "due_soon", "in_app_enabled": False,
    })
    assert saved.status_code == 200

    settings.automation_job_token = "preference-job-test-secret"
    run = client.post("/api/v1/automation/run", headers={
        "X-Automation-Job-Token": "preference-job-test-secret",
    })
    settings.automation_job_token = ""
    assert run.status_code == 200
    assert run.json()["created_notifications"]["due_soon"] == 0
    inbox = client.get("/api/v1/automation/notifications")
    assert inbox.status_code == 200
    assert inbox.json()["notifications"] == []


def _create_responsibility_user(name, email):
    response = client.post("/api/v1/auth/signup", json={
        "full_name": name,
        "email": email,
        "password": "A-long-test-password-123!",
        "has_desktop": True,
    })
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _responsibility_payload(owner_id, assignee_id, reviewer_id, **overrides):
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


def _create_active_participation(reference, participant_id, sponsor_id, scope_reference=None, relationship_type="researcher"):
    response = client.post("/api/v1/organisation/participations", json={
        "reference": reference,
        "user_id": participant_id,
        "relationship_type": relationship_type,
        "sponsor_user_id": sponsor_id,
        "scope_reference": scope_reference,
        "purpose": "A defined participation relationship with a named sponsor and agreed scope.",
        "access_scope": "Only the resources required for the named responsibility and submitted evidence.",
        "starts_at": "2026-12-01T00:00:00Z",
    })
    assert response.status_code == 201, response.text
    participation_id = response.json()["participation"]["id"]
    approved = client.post(f"/api/v1/organisation/participations/{participation_id}/approve", json={
        "note": "Participation and its limited scope are approved.",
    })
    assert approved.status_code == 200, approved.text
    return participation_id


def test_responsibility_lifecycle_requires_approval_acceptance_evidence_and_independent_review(monkeypatch):
    _create_chair(monkeypatch)
    owner_id = _create_responsibility_user("Accountable Owner", "owner@example.com")
    assignee_id = _create_responsibility_user("Assigned Contributor", "assigned-contributor@example.com")
    reviewer_id = _create_responsibility_user("Independent Reviewer", "reviewer@example.com")
    client.post("/api/v1/auth/logout")
    _login_as("review-chair@example.com")
    _create_active_participation("PARTICIPATION-RECORD-001", assignee_id, owner_id)

    created = client.post("/api/v1/responsibilities", json=_responsibility_payload(owner_id, assignee_id, reviewer_id))
    assert created.status_code == 201, created.text
    responsibility_id = created.json()["responsibility"]["id"]
    assert created.json()["responsibility"]["status"] == "proposed"
    approved = client.post(f"/api/v1/responsibilities/{responsibility_id}/approve")
    assert approved.status_code == 200, approved.text
    assert approved.json()["responsibility"]["status"] == "assigned"

    client.post("/api/v1/auth/logout")
    _login_as("assigned-contributor@example.com")
    accepted = client.post(f"/api/v1/responsibilities/{responsibility_id}/accept")
    assert accepted.status_code == 200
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
    client.post("/api/v1/auth/logout")
    _login_as("reviewer@example.com")
    reviewed = client.post(f"/api/v1/responsibilities/{responsibility_id}/review", json={
        "decision": "accept", "note": "Evidence and acceptance criteria have been reviewed.",
    })
    assert reviewed.status_code == 200
    assert reviewed.json()["responsibility"]["status"] == "accepted_complete"
    events = client.get(f"/api/v1/responsibilities/{responsibility_id}/events")
    assert [event["event_type"] for event in events.json()["events"]] == [
        "proposed", "approved", "assignee_accepted", "submitted_for_review", "deliverable_reviewed",
    ]


def test_non_chair_cannot_approve_and_unrelated_user_cannot_read_responsibility(monkeypatch):
    _create_chair(monkeypatch)
    owner_id = _create_responsibility_user("Scoped Owner", "scoped-owner@example.com")
    reviewer_id = _create_responsibility_user("Scoped Reviewer", "scoped-reviewer@example.com")
    _create_responsibility_user("Unrelated User", "outsider@example.com")
    client.post("/api/v1/auth/logout")
    _login_as("scoped-owner@example.com")

    created = client.post("/api/v1/responsibilities", json=_responsibility_payload(owner_id, owner_id, reviewer_id))
    assert created.status_code == 201, created.text
    responsibility_id = created.json()["responsibility"]["id"]
    assert client.post(f"/api/v1/responsibilities/{responsibility_id}/approve").status_code == 403
    assert client.get("/api/v1/responsibilities/register").status_code == 403

    client.post("/api/v1/auth/logout")
    _login_as("outsider@example.com")
    assert client.get("/api/v1/responsibilities/mine").json()["responsibilities"] == []
    assert client.get(f"/api/v1/responsibilities/{responsibility_id}/events").status_code == 404


def test_level_three_approval_requires_active_seat_mandate_and_appointment(monkeypatch):
    _create_chair(monkeypatch)
    owner_id = _create_responsibility_user("Specialist Owner", "specialist-owner@example.com")
    reviewer_id = _create_responsibility_user("Specialist Reviewer", "specialist-reviewer@example.com")
    client.post("/api/v1/auth/logout")
    _login_as("review-chair@example.com")

    data = _responsibility_payload(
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
    assert "active seat" in approved.json()["detail"]


def test_chair_reassignment_creates_new_version_and_requires_new_assignee_acceptance(monkeypatch):
    _create_chair(monkeypatch)
    first_owner = _create_responsibility_user("First Owner", "first-owner@example.com")
    second_owner = _create_responsibility_user("Second Owner", "second-owner@example.com")
    first_assignee = _create_responsibility_user("First Assignee", "first-assignee@example.com")
    second_assignee = _create_responsibility_user("Second Assignee", "second-assignee@example.com")
    first_reviewer = _create_responsibility_user("First Reviewer", "first-reviewer@example.com")
    second_reviewer = _create_responsibility_user("Second Reviewer", "second-reviewer@example.com")
    client.post("/api/v1/auth/logout")
    _login_as("review-chair@example.com")
    _create_active_participation("NEX-PARTICIPATION-FIRST", first_assignee, first_owner)
    _create_active_participation("NEX-PARTICIPATION-SECOND", second_assignee, second_owner)

    created = client.post("/api/v1/responsibilities", json=_responsibility_payload(
        first_owner, first_assignee, first_reviewer,
        scope_reference="NEX-PARTICIPATION-FIRST",
    ))
    assert created.status_code == 201, created.text
    responsibility_id = created.json()["responsibility"]["id"]
    assert client.post(f"/api/v1/responsibilities/{responsibility_id}/approve").status_code == 200
    reassigned = client.post(f"/api/v1/responsibilities/{responsibility_id}/reassign", json={
        "accountable_owner_user_id": second_owner,
        "assignee_user_id": second_assignee,
        "reviewer_user_id": second_reviewer,
        "scope_reference": "NEX-PARTICIPATION-SECOND",
        "reason": "The original assignee is no longer available for this agreed delivery.",
    })
    assert reassigned.status_code == 200, reassigned.text
    item = reassigned.json()["responsibility"]
    assert item["version"] == 2
    assert item["assignee_user_id"] == second_assignee
    assert item["scope_reference"] == "NEX-PARTICIPATION-SECOND"
    assert item["status"] == "assigned"

    client.post("/api/v1/auth/logout")
    _login_as("second-assignee@example.com")
    assert client.post(f"/api/v1/responsibilities/{responsibility_id}/accept").status_code == 200
    events = client.get(f"/api/v1/responsibilities/{responsibility_id}/events").json()["events"]
    reassignment = next(event for event in events if event["event_type"] == "reassigned")
    assert reassignment["event_payload"]["before"]["assignee_user_id"] == first_assignee
    assert reassignment["event_payload"]["after"]["assignee_user_id"] == second_assignee


def _login_as(email):
    response = client.post("/api/v1/auth/login", json={
        "email": email,
        "password": "A-long-test-password-123!",
    })
    assert response.status_code == 200, response.text


def test_level_four_and_five_responsibility_approval_uses_active_unit_and_participation_registers(monkeypatch):
    _create_chair(monkeypatch)
    lead_id = _create_responsibility_user("Branch Lead", "branch-lead@example.com")
    contributor_id = _create_responsibility_user("Branch Contributor", "branch-contributor@example.com")
    reviewer_id = _create_responsibility_user("Branch Reviewer", "branch-reviewer@example.com")
    client.post("/api/v1/auth/logout")
    _login_as("review-chair@example.com")

    unit = client.post("/api/v1/organisation/units", json={
        "reference": "NEX-BRANCH-001",
        "unit_type": "branch",
        "name": "Approved Research Branch",
        "purpose": "Coordinate a defined branch capability and its approved work.",
        "scope_description": "A bounded branch scope recorded centrally for accountable delivery.",
        "accountable_lead_user_id": lead_id,
        "starts_at": "2026-12-01T00:00:00Z",
    })
    assert unit.status_code == 201, unit.text
    unit_id = unit.json()["unit"]["id"]
    assert client.post(f"/api/v1/organisation/units/{unit_id}/approve", json={
        "note": "The branch scope and accountable lead have been centrally reviewed.",
    }).status_code == 200

    participation = client.post("/api/v1/organisation/participations", json={
        "reference": "NEX-PARTICIPANT-001",
        "user_id": contributor_id,
        "relationship_type": "researcher",
        "sponsor_user_id": lead_id,
        "scope_reference": "NEX-BRANCH-001",
        "purpose": "Contribute research deliverables within the approved branch scope.",
        "access_scope": "Only the named project workspace and evidence submitted for this responsibility.",
        "starts_at": "2026-12-01T00:00:00Z",
    })
    assert participation.status_code == 201, participation.text
    participation_id = participation.json()["participation"]["id"]
    assert client.post(f"/api/v1/organisation/participations/{participation_id}/approve", json={
        "note": "Research participation and its limited scope are approved.",
    }).status_code == 200

    level_four = _responsibility_payload(
        lead_id, contributor_id, reviewer_id,
        reference="NEX-BRANCH-DELIVERY-001",
        organisational_level=4,
        responsibility_class="branch",
        scope_reference="NEX-BRANCH-001",
    )
    created_four = client.post("/api/v1/responsibilities", json=level_four)
    assert created_four.status_code == 201, created_four.text
    four_id = created_four.json()["responsibility"]["id"]
    approved_four = client.post(f"/api/v1/responsibilities/{four_id}/approve")
    assert approved_four.status_code == 200, approved_four.text

    level_five = _responsibility_payload(
        lead_id, contributor_id, reviewer_id,
        reference="NEX-CONTRIBUTOR-DELIVERY-001",
        organisational_level=5,
        responsibility_class="contributor",
        scope_reference="NEX-PARTICIPANT-001",
    )
    created_five = client.post("/api/v1/responsibilities", json=level_five)
    assert created_five.status_code == 201, created_five.text
    five_id = created_five.json()["responsibility"]["id"]
    approved_five = client.post(f"/api/v1/responsibilities/{five_id}/approve")
    assert approved_five.status_code == 200, approved_five.text

    suspended = client.post(f"/api/v1/organisation/units/{unit_id}/lifecycle?action=suspend", json={
        "note": "The branch is paused pending a central scope review.",
    })
    assert suspended.status_code == 200, suspended.text
    client.post("/api/v1/auth/logout")
    _login_as("branch-contributor@example.com")
    assert client.post(f"/api/v1/responsibilities/{four_id}/accept").status_code == 409
    assert client.post(f"/api/v1/responsibilities/{five_id}/accept").status_code == 409


def test_observer_participation_cannot_be_used_for_a_delivery_assignment(monkeypatch):
    _create_chair(monkeypatch)
    sponsor_id = _create_responsibility_user("Observer Sponsor", "observer-sponsor@example.com")
    observer_id = _create_responsibility_user("Council Observer", "observer@example.com")
    reviewer_id = _create_responsibility_user("Observer Reviewer", "observer-reviewer@example.com")
    client.post("/api/v1/auth/logout")
    _login_as("review-chair@example.com")

    observer = client.post("/api/v1/organisation/participations", json={
        "reference": "NEX-OBSERVER-001",
        "user_id": observer_id,
        "relationship_type": "observer",
        "sponsor_user_id": sponsor_id,
        "purpose": "Observe approved public progress summaries without delivery duties.",
        "access_scope": "Read-only access to expressly shared summaries; no private evidence or task authority.",
        "starts_at": "2026-12-01T00:00:00Z",
    })
    assert observer.status_code == 201, observer.text
    observer_id_record = observer.json()["participation"]["id"]
    assert client.post(f"/api/v1/organisation/participations/{observer_id_record}/approve", json={
        "note": "Observer participation is approved with the stated restricted scope.",
    }).status_code == 200

    data = _responsibility_payload(
        sponsor_id, observer_id, reviewer_id,
        reference="NEX-OBSERVER-TASK-001",
        organisational_level=5,
        responsibility_class="contributor",
        scope_reference="NEX-OBSERVER-001",
    )
    created = client.post("/api/v1/responsibilities", json=data)
    assert created.status_code == 201, created.text
    responsibility_id = created.json()["responsibility"]["id"]
    denied = client.post(f"/api/v1/responsibilities/{responsibility_id}/approve")
    assert denied.status_code == 409
    assert "observers cannot receive" in denied.json()["detail"]


def test_whatsapp_channel_invite_is_only_returned_to_chair_and_active_council_members(monkeypatch):
    invite = "https://chat.whatsapp.com/test-private-invite"
    monkeypatch.setattr(settings, "council_whatsapp_invite_url", invite)
    applicant = client.post("/api/v1/auth/signup", json={
        "full_name": "Applicant One",
        "email": "channel-applicant@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": True,
    })
    assert applicant.status_code == 201
    assert client.get("/api/v1/governance/me/whatsapp-channel").status_code == 403

    client.post("/api/v1/auth/logout")
    chair = client.post("/api/v1/auth/signup", json={
        "full_name": "Council Chair",
        "email": "channel-chair@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": True,
    })
    assert chair.status_code == 201
    monkeypatch.setattr(settings, "chair_bootstrap_token", "channel-chair-secret")
    established = client.post("/api/v1/governance/bootstrap-chair", headers={
        "X-Chair-Bootstrap-Token": "channel-chair-secret",
    })
    assert established.status_code == 201
    response = client.get("/api/v1/governance/me/whatsapp-channel")
    assert response.status_code == 200
    assert response.json() == {"invite_url": invite}


def test_whatsapp_channel_endpoint_rejects_unconfigured_invite(monkeypatch):
    monkeypatch.setattr(settings, "council_whatsapp_invite_url", "")
    client.post("/api/v1/auth/signup", json={
        "full_name": "Council Chair",
        "email": "channel-unconfigured@example.com",
        "password": "A-long-test-password-123!",
        "has_desktop": True,
    })
    monkeypatch.setattr(settings, "chair_bootstrap_token", "channel-chair-secret")
    established = client.post("/api/v1/governance/bootstrap-chair", headers={
        "X-Chair-Bootstrap-Token": "channel-chair-secret",
    })
    assert established.status_code == 201
    response = client.get("/api/v1/governance/me/whatsapp-channel")
    assert response.status_code == 503
