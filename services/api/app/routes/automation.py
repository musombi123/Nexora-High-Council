import hmac
import json
from datetime import datetime, timedelta, timezone
from urllib.parse import quote
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.domain.authority import require_chairperson
from app.models import (
    AutomationJobRun,
    AutomationPolicy,
    AutomationPolicyEvent,
    ChairpersonAuthority,
    CouncilAutomationDigest,
    GovernanceNotification,
    NotificationPreference,
    SpecialistWorkAssignment,
    User,
)
from app.routes.auth import get_current_user
from app.domain.responsibility_automation import evaluate_responsibility_deadlines
from app.settings import settings
from app.routes.foundry_integration import dispatch_pending_assignments, reconcile_foundry_events

router = APIRouter(prefix="/api/v1/automation", tags=["automation"])
CATEGORIES = ("due_soon", "overdue", "blocked")


class NotificationPreferenceUpdate(BaseModel):
    category: str
    in_app_enabled: bool

    @field_validator("category")
    @classmethod
    def valid_category(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in CATEGORIES:
            raise ValueError("Category must be due_soon, overdue or blocked.")
        return cleaned


class AutomationPolicyUpdate(BaseModel):
    enabled: bool
    reminder_window_hours: int = Field(ge=1, le=720)
    notify_chair_on_overdue: bool
    notify_chair_on_blocked: bool
    decision_note: str = Field(min_length=10, max_length=1000)

    @field_validator("decision_note")
    @classmethod
    def clean_decision_note(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 10:
            raise ValueError("Provide a meaningful policy-change reason.")
        return cleaned


def _aware(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _preference_enabled(db: Session, user_id: int, category: str) -> bool:
    preference = db.scalar(select(NotificationPreference).where(
        NotificationPreference.user_id == user_id,
        NotificationPreference.category == category,
    ))
    return preference.in_app_enabled if preference is not None else True


def _notify_once(
    db: Session,
    recipient_id: int,
    assignment: SpecialistWorkAssignment,
    category: str,
    title: str,
    body: str,
) -> bool:
    if not _preference_enabled(db, recipient_id, category):
        return False
    key = f"work:{assignment.id}:{category}:user:{recipient_id}:v1"
    if db.scalar(select(GovernanceNotification.id).where(
        GovernanceNotification.idempotency_key == key
    )) is not None:
        return False
    try:
        with db.begin_nested():
            db.add(GovernanceNotification(
                recipient_user_id=recipient_id,
                assignment_id=assignment.id,
                category=category,
                title=title,
                body=body,
                idempotency_key=key,
            ))
            db.flush()
        return True
    except IntegrityError:
        # Another scheduler worker may have inserted the same recipient/event concurrently.
        return False


def _get_policy(db: Session) -> AutomationPolicy:
    policy = db.get(AutomationPolicy, 1)
    if policy is None:
        policy = AutomationPolicy(
            id=1,
            enabled=True,
            reminder_window_hours=settings.reminder_window_hours,
            notify_chair_on_overdue=True,
            notify_chair_on_blocked=True,
        )
        db.add(policy)
        db.flush()
    return policy


def evaluate_work_deadlines(db: Session, now: datetime | None = None) -> dict[str, int]:
    """Create recipient-scoped, preference-aware notifications from recorded work state."""
    current = _aware(now or datetime.now(timezone.utc))
    policy = _get_policy(db)
    created = {"due_soon": 0, "overdue": 0, "blocked": 0}
    if not policy.enabled:
        db.commit()
        return created

    responsibility_counts = evaluate_responsibility_deadlines(db, current)
    for category, count in responsibility_counts.items():
        created[category] += count

    window = current + timedelta(hours=policy.reminder_window_hours)
    authority = db.get(ChairpersonAuthority, 1)
    chair_id = authority.user_id if authority else None
    assignments = db.scalars(select(SpecialistWorkAssignment).where(
        SpecialistWorkAssignment.status.not_in(["accepted", "cancelled", "submitted"])
    )).all()

    for item in assignments:
        if item.status == "blocked":
            recipients = {item.assigned_to_user_id}
            if chair_id is not None and policy.notify_chair_on_blocked:
                recipients.add(chair_id)
            for recipient in recipients:
                created["blocked"] += int(_notify_once(
                    db, recipient, item, "blocked",
                    f"Blocked work: {item.title}",
                    f"Assignment #{item.id} is marked blocked. Review the recorded blocker and coordinate a response. This alert does not determine fault or misconduct.",
                ))
            continue

        if item.due_at is None:
            continue
        due = _aware(item.due_at)
        if due <= current:
            recipients = {item.assigned_to_user_id}
            if chair_id is not None and policy.notify_chair_on_overdue:
                recipients.add(chair_id)
            for recipient in recipients:
                created["overdue"] += int(_notify_once(
                    db, recipient, item, "overdue",
                    f"Overdue work: {item.title}",
                    f"Assignment #{item.id} passed its recorded due date ({due.isoformat()}) and is still {item.status}. Check the latest progress before taking action.",
                ))
        elif due <= window and item.status in {"assigned", "in_progress"}:
            created["due_soon"] += int(_notify_once(
                db, item.assigned_to_user_id, item, "due_soon",
                f"Deadline approaching: {item.title}",
                f"Assignment #{item.id} is due at {due.isoformat()}. Review the acceptance criteria and report any blocker early.",
            ))

    db.commit()
    return created


def _execute_run(db: Session, trigger: str) -> dict[str, object]:
    run = AutomationJobRun(
        run_reference=f"NXRUN-{uuid4().hex[:12].upper()}",
        trigger=trigger,
        status="running",
        summary_json="{}",
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    try:
        counts = evaluate_work_deadlines(db)
        foundry_delivery = dispatch_pending_assignments(db)
        try:
            foundry_events = reconcile_foundry_events(db)
        except Exception as exc:
            # A Foundry outage must not turn a successful Council notification
            # cycle into a failed run; the event cursor remains unchanged.
            foundry_events = {"configured": True, "received": 0, "applied": 0, "error": str(exc)[:500]}
        foundry_summary = {"assignment_delivery": foundry_delivery, "event_reconciliation": foundry_events}
        run = db.get(AutomationJobRun, run.id)
        run.status = "succeeded"
        run.completed_at = datetime.now(timezone.utc)
        run.summary_json = json.dumps({"notifications": counts, "foundry_integration": foundry_summary}, sort_keys=True)
        db.commit()
        return {
            "run_reference": run.run_reference,
            "status": run.status,
            "created_notifications": counts,
            "foundry_integration": foundry_summary,
            "started_at": run.started_at.isoformat(),
            "completed_at": run.completed_at.isoformat(),
            "delivery": "in_app_only",
            "message": "Notifications were recorded. No email or WhatsApp message was sent.",
        }
    except Exception:
        db.rollback()
        failed = db.get(AutomationJobRun, run.id)
        if failed is not None:
            failed.status = "failed"
            failed.completed_at = datetime.now(timezone.utc)
            failed.error_message = "Automation evaluation failed. Inspect service logs using the run reference."
            db.commit()
        raise


def _run_payload(run: AutomationJobRun) -> dict[str, object]:
    return {
        "id": run.id,
        "run_reference": run.run_reference,
        "trigger": run.trigger,
        "status": run.status,
        "started_at": run.started_at.isoformat(),
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        "summary": json.loads(run.summary_json or "{}"),
        "error_message": run.error_message,
    }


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
    return _execute_run(db, "scheduler")


@router.post("/run-now")
def run_automation_now(
    db: Session = Depends(get_db),
    chair: User = Depends(require_chairperson),
) -> dict[str, object]:
    return _execute_run(db, "chair_manual")


@router.get("/runs")
def list_automation_runs(
    db: Session = Depends(get_db),
    _: User = Depends(require_chairperson),
) -> dict[str, object]:
    rows = db.scalars(select(AutomationJobRun).order_by(
        AutomationJobRun.started_at.desc(), AutomationJobRun.id.desc()
    ).limit(50)).all()
    return {"runs": [_run_payload(row) for row in rows]}


@router.get("/policy")
def get_automation_policy(
    db: Session = Depends(get_db),
    _: User = Depends(require_chairperson),
) -> dict[str, object]:
    policy = _get_policy(db)
    db.commit()
    latest_event = db.scalar(select(AutomationPolicyEvent).order_by(AutomationPolicyEvent.id.desc()).limit(1))
    return {
        "enabled": policy.enabled,
        "reminder_window_hours": policy.reminder_window_hours,
        "notify_chair_on_overdue": policy.notify_chair_on_overdue,
        "notify_chair_on_blocked": policy.notify_chair_on_blocked,
        "decision_note": latest_event.decision_note if latest_event else "",
        "updated_at": policy.updated_at.isoformat(),
    }


@router.put("/policy")
def update_automation_policy(
    payload: AutomationPolicyUpdate,
    db: Session = Depends(get_db),
    chair: User = Depends(require_chairperson),
) -> dict[str, object]:
    policy = _get_policy(db)
    before = {
        "enabled": policy.enabled,
        "reminder_window_hours": policy.reminder_window_hours,
        "notify_chair_on_overdue": policy.notify_chair_on_overdue,
        "notify_chair_on_blocked": policy.notify_chair_on_blocked,
    }
    policy.enabled = payload.enabled
    policy.reminder_window_hours = payload.reminder_window_hours
    policy.notify_chair_on_overdue = payload.notify_chair_on_overdue
    policy.notify_chair_on_blocked = payload.notify_chair_on_blocked
    policy.updated_by_user_id = chair.id
    policy.updated_at = datetime.now(timezone.utc)
    after = {
        "enabled": policy.enabled,
        "reminder_window_hours": policy.reminder_window_hours,
        "notify_chair_on_overdue": policy.notify_chair_on_overdue,
        "notify_chair_on_blocked": policy.notify_chair_on_blocked,
    }
    db.add(AutomationPolicyEvent(
        actor_user_id=chair.id,
        before_json=json.dumps(before, sort_keys=True),
        after_json=json.dumps(after, sort_keys=True),
        decision_note=payload.decision_note,
    ))
    db.commit()
    return {**after, "decision_note": payload.decision_note, "updated_at": policy.updated_at.isoformat()}


@router.get("/policy/events")
def list_automation_policy_events(
    db: Session = Depends(get_db),
    _: User = Depends(require_chairperson),
) -> dict[str, object]:
    rows = db.scalars(select(AutomationPolicyEvent).order_by(
        AutomationPolicyEvent.created_at.desc(), AutomationPolicyEvent.id.desc()
    ).limit(50)).all()
    return {"events": [{
        "id": row.id,
        "actor_user_id": row.actor_user_id,
        "before": json.loads(row.before_json),
        "after": json.loads(row.after_json),
        "decision_note": row.decision_note,
        "created_at": row.created_at.isoformat(),
    } for row in rows]}


@router.get("/preferences")
def get_notification_preferences(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    rows = db.scalars(select(NotificationPreference).where(
        NotificationPreference.user_id == user.id
    )).all()
    saved = {row.category: row.in_app_enabled for row in rows}
    return {"preferences": [
        {"category": category, "in_app_enabled": saved.get(category, True)}
        for category in CATEGORIES
    ], "available_channels": ["in_app"]}


@router.put("/preferences")
def update_notification_preference(
    payload: NotificationPreferenceUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    row = db.scalar(select(NotificationPreference).where(
        NotificationPreference.user_id == user.id,
        NotificationPreference.category == payload.category,
    ))
    if row is None:
        row = NotificationPreference(
            user_id=user.id,
            category=payload.category,
            in_app_enabled=payload.in_app_enabled,
        )
        db.add(row)
    else:
        row.in_app_enabled = payload.in_app_enabled
        row.updated_at = datetime.now(timezone.utc)
    db.commit()
    return {"category": row.category, "in_app_enabled": row.in_app_enabled}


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
