"""Deadline and blocker evaluation for the central Responsibility Register.

Notifications are recipient-scoped, preference-aware and idempotent. This module
only records in-app alerts; it never changes responsibility status or imposes sanctions.
"""
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    AutomationPolicy,
    ChairpersonAuthority,
    GovernanceNotification,
    NotificationPreference,
    ResponsibilityRecord,
)


def _aware(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _preference_enabled(db: Session, user_id: int, category: str) -> bool:
    preference = db.scalar(select(NotificationPreference).where(
        NotificationPreference.user_id == user_id,
        NotificationPreference.category == category,
    ))
    return preference.in_app_enabled if preference is not None else True


def _notify_responsibility_once(
    db: Session,
    item: ResponsibilityRecord,
    recipient_id: int,
    category: str,
    title: str,
    body: str,
) -> bool:
    if not _preference_enabled(db, recipient_id, category):
        return False
    key = f"responsibility:{item.id}:v{item.version}:{category}:user:{recipient_id}:v1"
    if db.scalar(select(GovernanceNotification.id).where(
        GovernanceNotification.idempotency_key == key
    )) is not None:
        return False
    try:
        with db.begin_nested():
            db.add(GovernanceNotification(
                recipient_user_id=recipient_id,
                assignment_id=None,
                category=category,
                title=title,
                body=body,
                idempotency_key=key,
            ))
            db.flush()
        return True
    except IntegrityError:
        return False


def evaluate_responsibility_deadlines(
    db: Session,
    now: datetime | None = None,
) -> dict[str, int]:
    """Evaluate approved open responsibilities without mutating their lifecycle."""
    current = _aware(now or datetime.now(timezone.utc))
    policy = db.get(AutomationPolicy, 1)
    created = {"due_soon": 0, "overdue": 0, "blocked": 0}
    if policy is None or not policy.enabled:
        return created

    window = current + timedelta(hours=policy.reminder_window_hours)
    authority = db.get(ChairpersonAuthority, 1)
    chair_id = authority.user_id if authority else None
    open_statuses = ("assigned", "accepted", "in_progress", "blocked", "changes_requested")
    records = db.scalars(select(ResponsibilityRecord).where(
        ResponsibilityRecord.status.in_(open_statuses)
    )).all()

    for item in records:
        recipients: set[int] = {item.assignee_user_id}
        if item.accountable_owner_user_id:
            recipients.add(item.accountable_owner_user_id)

        if item.status == "blocked":
            if chair_id is not None and policy.notify_chair_on_blocked:
                recipients.add(chair_id)
            for recipient_id in recipients:
                created["blocked"] += int(_notify_responsibility_once(
                    db, item, recipient_id, "blocked",
                    f"Blocked responsibility: {item.title}",
                    f"{item.reference} (version {item.version}) is recorded as blocked. Review the assignee's latest blocker and coordinate within the approved scope. This alert does not determine fault or misconduct.",
                ))
            continue

        if item.due_at is None:
            continue
        due = _aware(item.due_at)
        if due <= current:
            if chair_id is not None and policy.notify_chair_on_overdue:
                recipients.add(chair_id)
            for recipient_id in recipients:
                created["overdue"] += int(_notify_responsibility_once(
                    db, item, recipient_id, "overdue",
                    f"Overdue responsibility: {item.title}",
                    f"{item.reference} (version {item.version}) passed its recorded due date ({due.isoformat()}) and remains {item.status}. Review the latest recorded progress before deciding any follow-up.",
                ))
        elif due <= window and item.status in {"assigned", "accepted", "in_progress", "changes_requested"}:
            created["due_soon"] += int(_notify_responsibility_once(
                db, item, item.assignee_user_id, "due_soon",
                f"Responsibility deadline approaching: {item.title}",
                f"{item.reference} (version {item.version}) is due at {due.isoformat()}. Review the deliverable and acceptance criteria, and record any blocker early.",
            ))

    return created
