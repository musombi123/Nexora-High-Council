from datetime import datetime, timezone

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.models import ResponsibilityRecord, User, FoundryAssignmentOutbox
from app.routes.foundry_integration import (
    _canonical,
    _safe_refs,
    configured,
    dispatch_pending_assignments,
    enqueue_accepted_responsibility,
)


def _db():
    engine=create_engine("sqlite://",connect_args={"check_same_thread":False},poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    return engine


def _user(db,email):
    row=User(email=email,email_normalized=email,full_name=email.split("@")[0],
             password_hash="test",has_desktop=False,status="member",standing="good")
    db.add(row); db.flush(); return row


def test_accepted_responsibility_creates_one_durable_outbox_record():
    engine=_db()
    with Session(engine,expire_on_commit=False) as db:
        owner=_user(db,"owner@test.invalid"); assignee=_user(db,"assignee@test.invalid"); reviewer=_user(db,"reviewer@test.invalid")
        item=ResponsibilityRecord(reference="NEX-ENG-001",version=1,title="Build engine profiling",
            purpose="Deliver profiling capability.",organisational_level=2,responsibility_class="permanent_seat",
            scope_description="Engine performance work.",scope_reference=None,authority_basis_reference="CHAIR-001",
            parent_seat_slug="engine",accountable_owner_user_id=owner.id,assignee_user_id=assignee.id,
            reviewer_user_id=reviewer.id,proposed_by_user_id=owner.id,deliverable="Profiling report",
            acceptance_criteria="Reproducible measurements and reviewer verification.",
            authority_boundaries="No production release authority.",due_at=datetime(2026,12,20,tzinfo=timezone.utc),
            status="accepted")
        db.add(item); db.flush()
        first=enqueue_accepted_responsibility(db,item)
        second=enqueue_accepted_responsibility(db,item)
        db.commit()
        rows=db.scalars(select(FoundryAssignmentOutbox)).all()
        assert len(rows)==1
        assert first.id==second.id
        assert first.assignment_ref==f"NXC-RESP-{item.id}-V1"
        assert first.status=="pending"
        assert '"assignee_ref": "'+str(assignee.id)+'"' in first.payload_json
    engine.dispose()


def test_delivery_is_a_safe_noop_when_not_configured(monkeypatch):
    monkeypatch.setattr("app.routes.foundry_integration.settings.foundry_api_base_url","")
    monkeypatch.setattr("app.routes.foundry_integration.settings.foundry_integration_secret","")
    engine=_db()
    with Session(engine) as db:
        assert dispatch_pending_assignments(db)=={"configured":False,"sent":0,"failed":0}
    engine.dispose()


def test_hmac_canonical_payload_is_stable_and_path_query_is_excluded():
    first=_canonical("GET","/api/v1/council/events?after_id=4","123",b"")
    second=_canonical("GET","/api/v1/council/events?after_id=9","123",b"")
    assert first==second
    assert first.startswith(b"GET")


def test_evidence_allowlist_rejects_local_paths_and_non_https_urls():
    assert _safe_refs(["https://github.com/org/repo/pull/1","foundry://artifact/sha256:abc","C:/Users/private/file","http://insecure.test"])==[
        "https://github.com/org/repo/pull/1","foundry://artifact/sha256:abc"
    ]
