from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.domain.responsibility_automation import evaluate_responsibility_deadlines
from app.models import (
    AutomationPolicy,
    ChairpersonAuthority,
    GovernanceNotification,
    NotificationPreference,
    ResponsibilityRecord,
    User,
)


def _database():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    return engine


def _user(db: Session, email: str) -> User:
    user = User(
        email=email,
        email_normalized=email,
        full_name=email.split("@")[0],
        password_hash="not-used-in-this-test",
        has_desktop=False,
        status="member",
        standing="good",
    )
    db.add(user)
    db.flush()
    return user


def _responsibility(owner, assignee, reviewer, *, status, due_at, reference="NEX-AUTO-001"):
    return ResponsibilityRecord(
        reference=reference,
        version=1,
        title=f"Deliver {reference}",
        purpose="Test deadline monitoring.",
        organisational_level=5,
        responsibility_class="contributor",
        scope_description="A test-only bounded responsibility.",
        scope_reference="PARTICIPATION-TEST",
        authority_basis_reference="TEST-RESOLUTION",
        accountable_owner_user_id=owner.id,
        assignee_user_id=assignee.id,
        reviewer_user_id=reviewer.id,
        proposed_by_user_id=owner.id,
        deliverable="A completed test deliverable.",
        acceptance_criteria="Automated test assertions pass.",
        authority_boundaries="No authority or permission is granted.",
        due_at=due_at,
        status=status,
    )


def test_responsibility_due_soon_is_idempotent_and_does_not_change_status():
    engine = _database()
    now = datetime(2026, 12, 9, 12, tzinfo=timezone.utc)
    with Session(engine, expire_on_commit=False) as db:
        owner = _user(db, "owner@example.test")
        assignee = _user(db, "assignee@example.test")
        reviewer = _user(db, "reviewer@example.test")
        db.add(AutomationPolicy(id=1, enabled=True, reminder_window_hours=24,
                                notify_chair_on_overdue=True, notify_chair_on_blocked=True))
        item = _responsibility(owner, assignee, reviewer, status="accepted",
                               due_at=now + timedelta(hours=4))
        db.add(item)
        db.commit()

        first = evaluate_responsibility_deadlines(db, now)
        second = evaluate_responsibility_deadlines(db, now)

        assert first == {"due_soon": 1, "overdue": 0, "blocked": 0}
        assert second == {"due_soon": 0, "overdue": 0, "blocked": 0}
        assert item.status == "accepted"
        notifications = db.scalars(select(GovernanceNotification)).all()
        assert len(notifications) == 1
        assert notifications[0].recipient_user_id == assignee.id
        assert notifications[0].assignment_id is None
    engine.dispose()


def test_blocked_responsibility_notifies_owner_assignee_and_chair_once():
    engine = _database()
    now = datetime(2026, 12, 9, 12, tzinfo=timezone.utc)
    with Session(engine, expire_on_commit=False) as db:
        chair = _user(db, "chair@example.test")
        owner = _user(db, "owner@example.test")
        assignee = _user(db, "assignee@example.test")
        reviewer = _user(db, "reviewer@example.test")
        db.add(ChairpersonAuthority(id=1, user_id=chair.id))
        db.add(AutomationPolicy(id=1, enabled=True, reminder_window_hours=24,
                                notify_chair_on_overdue=True, notify_chair_on_blocked=True))
        item = _responsibility(owner, assignee, reviewer, status="blocked",
                               due_at=now + timedelta(days=2))
        db.add(item)
        db.commit()

        first = evaluate_responsibility_deadlines(db, now)
        second = evaluate_responsibility_deadlines(db, now)

        assert first == {"due_soon": 0, "overdue": 0, "blocked": 3}
        assert second == {"due_soon": 0, "overdue": 0, "blocked": 0}
        recipients = {row.recipient_user_id for row in db.scalars(select(GovernanceNotification)).all()}
        assert recipients == {chair.id, owner.id, assignee.id}
        assert item.status == "blocked"
    engine.dispose()


def test_responsibility_notification_preference_and_closed_status_are_respected():
    engine = _database()
    now = datetime(2026, 12, 9, 12, tzinfo=timezone.utc)
    with Session(engine, expire_on_commit=False) as db:
        owner = _user(db, "owner@example.test")
        assignee = _user(db, "assignee@example.test")
        reviewer = _user(db, "reviewer@example.test")
        db.add(AutomationPolicy(id=1, enabled=True, reminder_window_hours=24,
                                notify_chair_on_overdue=True, notify_chair_on_blocked=True))
        db.add(NotificationPreference(user_id=assignee.id, category="overdue", in_app_enabled=False))
        overdue = _responsibility(owner, assignee, reviewer, status="in_progress",
                                  due_at=now - timedelta(hours=1), reference="NEX-AUTO-OVERDUE")
        complete = _responsibility(owner, assignee, reviewer, status="accepted_complete",
                                   due_at=now - timedelta(hours=2), reference="NEX-AUTO-COMPLETE")
        db.add_all([overdue, complete])
        db.commit()

        counts = evaluate_responsibility_deadlines(db, now)

        assert counts == {"due_soon": 0, "overdue": 1, "blocked": 0}
        rows = db.scalars(select(GovernanceNotification)).all()
        assert len(rows) == 1
        assert rows[0].recipient_user_id == owner.id
        assert overdue.status == "in_progress"
        assert complete.status == "accepted_complete"
    engine.dispose()
