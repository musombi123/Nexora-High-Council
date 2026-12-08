import hmac
from datetime import datetime, timedelta, timezone
from urllib.parse import quote
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.domain.authority import require_chairperson
from app.models import (
    ChairpersonAuthority,
    CouncilAutomationDigest,
    GovernanceNotification,
    SpecialistWorkAssignment,
    User,
)
from app.routes.auth import get_current_user
from app.settings import settings

router = APIRouter(prefix="/api/v1/automation", tags=["automation"])


def _aware(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _notify_once(
    db: Session,
    recipient_id: int,
    assignment: SpecialistWorkAssignment,
    category: str,
    title: str,
    body: str,
) -> bool:
    key = f"work:{assignment.id}:{category}:user:{recipient_id}:v1"
    if db.scalar(select(GovernanceNotification.id).where(
        GovernanceNotification.idempotency_key == key
    )) is not None:
        return False
    db.add(GovernanceNotification(
        recipient_user_id=recipient_id,
        assignment_id=assignment.id,
        category=category,
        title=title,
        body=body,
        idempotency_key=key,
    ))
    return True


def evaluate_work_deadlines(db: Session, now: datetime | None = None) -> dict[str, int]:
    """Create deduplicated reminder/escalation notifications from current assignment state."""
    current = _aware(now or datetime.now(timezone.utc))
    window = current + timedelta(hours=max(1, settings.reminder_window_hours))
    authority = db.get(ChairpersonAuthority, 1)
    chair_id = authority.user_id if authority else None
    created = {"due_soon": 0, "overdue": 0, "blocked": 0}

    assignments = db.scalars(select(SpecialistWorkAssignment).where(
        SpecialistWorkAssignment.status.not_in(["accepted", "cancelled", "submitted"])
    )).all()
    for item in assignments:
        if item.status == "blocked":
            recipients = {item.assigned_to_user_id}
            if chair_id is not None:
                recipients.add(chair_id)
            for recipient in recipients:
                created["blocked"] += _notify_once(
                    db, recipient, item, "blocked",
                    f"Blocked work: {item.title}",
                    f"Assignment #{item.id} is marked blocked. Review the recorded blocker and coordinate a response. This alert does not determine fault or misconduct.",
                )
            continue

        if item.due_at is None:
            continue
        due = _aware(item.due_at)
        if due <= current:
            recipients = {item.assigned_to_user_id}
            if chair_id is not None:
                recipients.add(chair_id)
            for recipient in recipients:
                created["overdue"] += _notify_once(
                    db, recipient, item, "overdue",
                    f"Overdue work: {item.title}",
                    f"Assignment #{item.id} passed its recorded due date ({due.isoformat()}) and is still {item.status}. Check the latest progress before taking action.",
                )
        elif due <= window and item.status in {"assigned", "in_progress"}:
            created["due_soon"] += _notify_once(
                db, item.assigned_to_user_id, item, "due_soon",
                f"Deadline approaching: {item.title}",
                f"Assignment #{item.id} is due at {due.isoformat()}. Review the acceptance criteria and report any blocker early.",
            )

    db.commit()
    return created


@router.post("/run")
def run_scheduled_automation(
    x_automation_job_token: str | None = Header(default=None, alias="X-Automation-Job-Token"),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    configured = settings.automation_job_token
    if not configured:
        raise HTTPException(status_code=503, detail="Scheduled automation is disabled until AUTOMATION_JOB_TOKEN is configured.")
    if not x_automation_job_token or not hmac.compare_digest(x_automation_job_token, configured):
        raise HTTPException(status_code=403, detail="Invalid automation job credential.")
    counts = evaluate_work_deadlines(db)
    return {
        "status": "completed",
        "created_notifications": counts,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "delivery": "in_app_only",
        "message": "Notifications were recorded. No email or WhatsApp message was sent.",
    }


@router.get("/notifications")
def list_my_notifications(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    rows = db.scalars(select(GovernanceNotification).where(
        GovernanceNotification.recipient_user_id == user.id
    ).order_by(GovernanceNotification.created_at.desc(), GovernanceNotification.id.desc()).limit(100)).all()
    return {"notifications": [{
        "id": row.id, "category": row.category, "title": row.title, "body": row.body,
        "assignment_id": row.assignment_id, "created_at": row.created_at.isoformat(),
        "read_at": row.read_at.isoformat() if row.read_at else None,
    } for row in rows]}


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    row = db.scalar(select(GovernanceNotification).where(
        GovernanceNotification.id == notification_id,
        GovernanceNotification.recipient_user_id == user.id,
    ))
    if row is None:
        raise HTTPException(status_code=404, detail="Notification not found.")
    if row.read_at is None:
        row.read_at = datetime.now(timezone.utc)
        db.commit()
    return {"id": row.id, "read": True}


@router.post("/whatsapp-digest")
def prepare_whatsapp_digest(
    db: Session = Depends(get_db),
    chair: User = Depends(require_chairperson),
) -> dict[str, object]:
    rows = db.scalars(select(GovernanceNotification).where(
        GovernanceNotification.category.in_(["overdue", "blocked"]),
        GovernanceNotification.created_at >= datetime.now(timezone.utc) - timedelta(days=7),
    ).order_by(GovernanceNotification.created_at.asc(), GovernanceNotification.id.asc()).limit(100)).all()
    if not rows:
        raise HTTPException(status_code=409, detail="There are no recent overdue or blocked alerts to include.")
    lines = [
        "NEXORA HIGH COUNCIL — OPERATIONAL ALERT DIGEST",
        "Prepared automatically from recorded assignment statuses. Review before sharing.",
        "",
    ]
    for row in rows:
        lines.append(f"- [{row.category.upper()}] {row.title}: {row.body}")
    lines.extend(["", "This digest is an operational alert, not a finding of misconduct."])
    payload = "\n".join(lines)
    reference = f"NXA-{uuid4().hex[:12].upper()}"
    digest = CouncilAutomationDigest(
        digest_reference=reference, payload=payload,
        status="prepared_not_sent", created_by_user_id=chair.id,
    )
    db.add(digest)
    db.commit()
    db.refresh(digest)
    return {
        "digest_reference": reference,
        "status": "prepared_not_sent",
        "payload": payload,
        "whatsapp_url": "https://wa.me/?text=" + quote(payload, safe=""),
        "message": "Digest prepared. WhatsApp opens with prefilled text; a human must choose the destination, review and tap Send. The platform has not sent or delivered anything.",
    }
