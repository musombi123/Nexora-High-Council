import json
from datetime import datetime, timezone
from urllib.parse import quote
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.domain.authority import require_chairperson
from app.domain.seats import COUNCIL_SEATS
from app.models import (
    CouncilBrief, CouncilReport, CouncilReportReviewEvent, MessageOutbox,
    CouncilReportingCycle, CouncilReportingCycleEvent, SeatAppointment,
    SpecialistWorkAssignment, ResponsibilityRecord, User,
)
from app.routes.auth import get_current_user
from app.schemas import (CouncilBriefRequest, CouncilReportCreate, CouncilReportReviewRequest, CouncilReportingCycleCreate, CouncilReportingCycleClose)

router = APIRouter(prefix="/api/v1", tags=["reporting"])
SEAT_NAMES = {seat.slug: seat.name for seat in COUNCIL_SEATS}


def _report_payload(item: CouncilReport, submitter: User | None = None) -> dict[str, object]:
    result: dict[str, object] = {
        "id": item.id,
        "task_title": item.task_title,
        "outcome": item.outcome,
        "summary": item.summary,
        "details": item.details,
        "evidence_reference": item.evidence_reference,
        "review_status": item.review_status,
        "submitted_at": item.submitted_at.isoformat(),
        "seat_attribution": item.permanent_seat_slug,
        "cycle_reference": item.cycle_reference,
    }
    if submitter is not None:
        result["submitter"] = {"id": submitter.id, "full_name": submitter.full_name, "email": submitter.email}
    return result


@router.post("/reports", status_code=status.HTTP_201_CREATED)
def submit_report(payload: CouncilReportCreate, db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)) -> dict[str, object]:
    appointment = db.scalar(select(SeatAppointment).where(
        SeatAppointment.user_id == user.id, SeatAppointment.status == "active"
    ))
    seat_slug = appointment.seat_slug if appointment else "unassigned"
    if payload.cycle_reference:
        cycle = db.scalar(select(CouncilReportingCycle).where(
            CouncilReportingCycle.cycle_reference == payload.cycle_reference.strip()
        ))
        if cycle is None or cycle.status != "open":
            raise HTTPException(status_code=409, detail="Reports can only be submitted to an existing open reporting cycle.")
    report = CouncilReport(
        submitter_user_id=user.id, permanent_seat_slug=seat_slug,
        cycle_reference=payload.cycle_reference.strip() if payload.cycle_reference else None, task_title=payload.task_title,
        outcome=payload.outcome, summary=payload.summary, details=payload.details,
        evidence_reference=payload.evidence_reference, review_status="pending",
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return {"id": report.id, "status": report.review_status, "seat_attribution": seat_slug,
            "message": "Report received and queued for central review. Submission does not establish verification."}


@router.get("/reports/mine")
def list_my_reports(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict[str, object]:
    reports = db.scalars(select(CouncilReport).where(
        CouncilReport.submitter_user_id == user.id
    ).order_by(CouncilReport.submitted_at.desc())).all()
    return {"reports": [{
        "id": item.id, "task_title": item.task_title, "outcome": item.outcome,
        "summary": item.summary, "review_status": item.review_status,
        "submitted_at": item.submitted_at.isoformat(), "seat_attribution": item.permanent_seat_slug,
    } for item in reports]}


@router.get("/reports/review-queue")
def review_queue(db: Session = Depends(get_db),
                 chair: User = Depends(require_chairperson)) -> dict[str, object]:
    rows = db.execute(
        select(CouncilReport, User).join(User, User.id == CouncilReport.submitter_user_id)
        .where(CouncilReport.review_status.in_(["pending", "correction_requested"]))
        .order_by(CouncilReport.submitted_at.asc(), CouncilReport.id.asc()).limit(500)
    ).all()
    return {"reports": [_report_payload(report, submitter) for report, submitter in rows]}


@router.post("/reports/{report_id}/review")
def review_report(report_id: int, payload: CouncilReportReviewRequest,
                  db: Session = Depends(get_db),
                  chair: User = Depends(require_chairperson)) -> dict[str, object]:
    report = db.get(CouncilReport, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found.")
    if report.review_status in {"rejected", "verified"}:
        raise HTTPException(status_code=409, detail="This report is closed to further review decisions.")
    if report.review_status == "accepted":
        raise HTTPException(status_code=409, detail="Accepted reports cannot be changed through the initial review workflow.")
    report.review_status = payload.decision
    event = CouncilReportReviewEvent(
        report_id=report.id, reviewer_user_id=chair.id,
        decision=payload.decision, note=payload.note,
    )
    db.add(event)
    db.commit()
    db.refresh(report)
    return {"report_id": report.id, "review_status": report.review_status,
            "review_event_id": event.id, "message": "Review decision recorded in the report history."}


@router.get("/council/briefs")
def list_council_briefs(db: Session = Depends(get_db),
                        _: User = Depends(require_chairperson)) -> dict[str, object]:
    briefs = db.scalars(select(CouncilBrief).order_by(CouncilBrief.generated_at.desc()).limit(100)).all()
    return {"briefs": [{
        "id": brief.id, "brief_reference": brief.brief_reference,
        "reporting_period": brief.reporting_period, "status": brief.status,
        "generated_at": brief.generated_at.isoformat(),
        "source_report_ids": [int(value) for value in brief.source_report_ids.split(",") if value],
    } for brief in briefs]}


@router.post("/council/briefs/prepare", status_code=status.HTTP_201_CREATED)
def prepare_council_brief(payload: CouncilBriefRequest, db: Session = Depends(get_db),
                          chair: User = Depends(require_chairperson)) -> dict[str, object]:
    query = select(CouncilReport).where(CouncilReport.review_status.in_(["accepted", "verified"]))
    if payload.cycle_reference:
        query = query.where(CouncilReport.cycle_reference == payload.cycle_reference.strip())
    reports = db.scalars(query.order_by(CouncilReport.submitted_at.asc(), CouncilReport.id.asc())).all()
    if not reports:
        raise HTTPException(status_code=409, detail="No accepted or verified reports are available for this period.")
    from app.domain.reporting import build_council_brief
    rows = [{
        "id": item.id,
        "seat_name": SEAT_NAMES.get(item.permanent_seat_slug, "UNASSIGNED CONTRIBUTOR REPORTS"),
        "task_title": item.task_title, "outcome": item.outcome, "summary": item.summary,
        "evidence_reference": item.evidence_reference, "review_status": item.review_status,
    } for item in reports]
    body = build_council_brief(rows, payload.period_label)

    # Responsibilities have no reporting-cycle foreign key yet. Include a clearly
    # labelled point-in-time register snapshot rather than falsely attributing them
    # to the selected report cycle.
    snapshot_at = datetime.now(timezone.utc)
    open_statuses = ("assigned", "accepted", "in_progress", "blocked", "changes_requested", "submitted")
    active_responsibilities = db.scalars(select(ResponsibilityRecord).where(
        ResponsibilityRecord.status.in_(open_statuses)
    )).all()
    snapshot = {
        "open": len(active_responsibilities),
        "overdue": sum(1 for item in active_responsibilities if item.due_at and (item.due_at.replace(tzinfo=timezone.utc) if item.due_at.tzinfo is None else item.due_at.astimezone(timezone.utc)) <= snapshot_at and item.status != "blocked"),
        "blocked": sum(1 for item in active_responsibilities if item.status == "blocked"),
        "submitted_awaiting_review": sum(1 for item in active_responsibilities if item.status == "submitted"),
    }
    body += "\\n\\nCURRENT RESPONSIBILITY REGISTER SNAPSHOT"
    body += f"\\nSnapshot time: {snapshot_at.isoformat()}"
    body += "\\nThis is a point-in-time count of the full active register, not a count restricted to the selected reporting cycle."
    body += f"\\n- Open responsibilities: {snapshot['open']}"
    body += f"\\n- Overdue responsibilities: {snapshot['overdue']}"
    body += f"\\n- Blocked responsibilities: {snapshot['blocked']}"
    body += f"\\n- Submitted and awaiting independent review: {snapshot['submitted_awaiting_review']}"
    body += "\\nThese counts reflect recorded statuses and dates. They do not establish misconduct or independently verify evidence."

    reference = f"NXC-{uuid4().hex[:12].upper()}"
    brief = CouncilBrief(
        brief_reference=reference, reporting_period=payload.period_label,
        source_report_ids=",".join(str(item.id) for item in reports),
        body=body, status="awaiting_approval",
    )
    db.add(brief)
    db.commit()
    db.refresh(brief)
    return {"id": brief.id, "brief_reference": brief.brief_reference,
            "status": brief.status, "report_count": len(reports),
            "source_report_ids": [item.id for item in reports], "body": body,
            "message": "Council-wide brief prepared from accepted and verified reports. Chair approval is required before WhatsApp hand-off."}


@router.get("/council/briefs/{brief_id}")
def get_council_brief(brief_id: int, db: Session = Depends(get_db),
                      _: User = Depends(require_chairperson)) -> dict[str, object]:
    brief = db.get(CouncilBrief, brief_id)
    if brief is None:
        raise HTTPException(status_code=404, detail="Council Brief not found.")
    return {"id": brief.id, "brief_reference": brief.brief_reference,
            "reporting_period": brief.reporting_period, "status": brief.status,
            "body": brief.body,
            "source_report_ids": [int(value) for value in brief.source_report_ids.split(",") if value],
            "generated_at": brief.generated_at.isoformat()}


@router.post("/council/briefs/{brief_id}/approve")
def approve_council_brief(brief_id: int, db: Session = Depends(get_db),
                          chair: User = Depends(require_chairperson)) -> dict[str, object]:
    brief = db.get(CouncilBrief, brief_id)
    if brief is None:
        raise HTTPException(status_code=404, detail="Council Brief not found.")
    if brief.status != "awaiting_approval":
        raise HTTPException(status_code=409, detail="Only a brief awaiting approval can be approved.")
    brief.status = "approved_for_manual_distribution"
    db.add(MessageOutbox(
        brief_id=brief.id, channel="whatsapp_click_to_send",
        destination_key="council-whatsapp-manual", payload=brief.body,
        status="prepared_not_sent", idempotency_key=f"manual-whatsapp:{brief.brief_reference}",
    ))
    db.commit()
    return {"brief_reference": brief.brief_reference,
            "status": brief.status, "delivery_status": "prepared_not_sent",
            "whatsapp_url": "https://wa.me/?text=" + quote(brief.body, safe=""),
            "message": "Chair approval recorded. WhatsApp will open with a prefilled message; a human must review and tap Send. Nothing has been sent by this platform."}



def _cycle_counts(db: Session, cycle_reference: str) -> dict[str, int]:
    assignments = select(SpecialistWorkAssignment).where(
        SpecialistWorkAssignment.cycle_reference == cycle_reference
    )
    reports = select(CouncilReport).where(CouncilReport.cycle_reference == cycle_reference)
    now = datetime.now(timezone.utc)
    return {
        "assignments_total": db.scalar(select(func.count()).select_from(assignments.subquery())) or 0,
        "assignments_overdue": db.scalar(select(func.count()).select_from(
            assignments.where(
                SpecialistWorkAssignment.due_at.is_not(None),
                SpecialistWorkAssignment.due_at < now,
                SpecialistWorkAssignment.status.not_in(["accepted", "cancelled"]),
            ).subquery()
        )) or 0,
        "assignments_blocked": db.scalar(select(func.count()).select_from(
            assignments.where(SpecialistWorkAssignment.status == "blocked").subquery()
        )) or 0,
        "assignments_submitted_awaiting_review": db.scalar(select(func.count()).select_from(
            assignments.where(SpecialistWorkAssignment.status == "submitted").subquery()
        )) or 0,
        "assignments_accepted": db.scalar(select(func.count()).select_from(
            assignments.where(SpecialistWorkAssignment.status == "accepted").subquery()
        )) or 0,
        "assignments_without_evidence": db.scalar(select(func.count()).select_from(
            assignments.where(
                SpecialistWorkAssignment.status == "submitted",
                SpecialistWorkAssignment.evidence_references == "[]",
            ).subquery()
        )) or 0,
        "reports_total": db.scalar(select(func.count()).select_from(reports.subquery())) or 0,
        "reports_pending_review": db.scalar(select(func.count()).select_from(
            reports.where(CouncilReport.review_status == "pending").subquery()
        )) or 0,
        "reports_correction_requested": db.scalar(select(func.count()).select_from(
            reports.where(CouncilReport.review_status == "correction_requested").subquery()
        )) or 0,
        "reports_accepted": db.scalar(select(func.count()).select_from(
            reports.where(CouncilReport.review_status == "accepted").subquery()
        )) or 0,
        "reports_verified": db.scalar(select(func.count()).select_from(
            reports.where(CouncilReport.review_status == "verified").subquery()
        )) or 0,
        "reports_rejected": db.scalar(select(func.count()).select_from(
            reports.where(CouncilReport.review_status == "rejected").subquery()
        )) or 0,
    }


def _cycle_payload(cycle: CouncilReportingCycle, db: Session, include_metrics: bool = True) -> dict[str, object]:
    result: dict[str, object] = {
        "id": cycle.id,
        "cycle_reference": cycle.cycle_reference,
        "period_label": cycle.period_label,
        "starts_at": cycle.starts_at.isoformat(),
        "ends_at": cycle.ends_at.isoformat(),
        "status": cycle.status,
        "created_at": cycle.created_at.isoformat(),
        "closed_at": cycle.closed_at.isoformat() if cycle.closed_at else None,
    }
    if include_metrics and cycle.closure_snapshot:
        result["closure_snapshot"] = json.loads(cycle.closure_snapshot)
    if include_metrics and cycle.status == "open":
        result["live_metrics"] = _cycle_counts(db, cycle.cycle_reference)
    return result


@router.post("/council/cycles", status_code=status.HTTP_201_CREATED)
def create_reporting_cycle(
    payload: CouncilReportingCycleCreate,
    db: Session = Depends(get_db),
    chair: User = Depends(require_chairperson),
) -> dict[str, object]:
    if payload.ends_at <= payload.starts_at:
        raise HTTPException(status_code=422, detail="Cycle end must be later than its start.")
    existing = db.scalar(select(CouncilReportingCycle).where(
        CouncilReportingCycle.cycle_reference == payload.cycle_reference
    ))
    if existing is not None:
        raise HTTPException(status_code=409, detail="That reporting cycle reference already exists.")
    cycle = CouncilReportingCycle(
        cycle_reference=payload.cycle_reference,
        period_label=payload.period_label,
        starts_at=payload.starts_at,
        ends_at=payload.ends_at,
        status="open",
        created_by_user_id=chair.id,
    )
    db.add(cycle)
    db.flush()
    db.add(CouncilReportingCycleEvent(
        cycle_id=cycle.id,
        actor_user_id=chair.id,
        event_type="cycle_opened",
        event_payload=json.dumps({
            "cycle_reference": cycle.cycle_reference,
            "period_label": cycle.period_label,
            "starts_at": cycle.starts_at.isoformat(),
            "ends_at": cycle.ends_at.isoformat(),
        }, sort_keys=True),
    ))
    db.commit()
    db.refresh(cycle)
    return {"cycle": _cycle_payload(cycle, db), "message": "Reporting cycle opened. Members can now submit reports against this cycle."}


@router.get("/council/cycles")
def list_reporting_cycles(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict[str, object]:
    cycles = db.scalars(select(CouncilReportingCycle).order_by(
        CouncilReportingCycle.created_at.desc(), CouncilReportingCycle.id.desc()
    ).limit(100)).all()
    return {"cycles": [_cycle_payload(cycle, db, include_metrics=False) for cycle in cycles]}


@router.get("/council/cycles/dashboard")
def reporting_cycle_dashboard(
    db: Session = Depends(get_db),
    _: User = Depends(require_chairperson),
) -> dict[str, object]:
    cycles = db.scalars(select(CouncilReportingCycle).order_by(
        CouncilReportingCycle.created_at.desc(), CouncilReportingCycle.id.desc()
    ).limit(100)).all()
    return {
        "cycles": [_cycle_payload(cycle, db) for cycle in cycles],
        "monitoring": {
            "calculation": "Live counts from recorded assignments and reports; no performance score is inferred.",
            "generated_at": datetime.now(timezone.utc).isoformat(),
        },
    }


@router.post("/council/cycles/{cycle_id}/close")
def close_reporting_cycle(
    cycle_id: int,
    payload: CouncilReportingCycleClose,
    db: Session = Depends(get_db),
    chair: User = Depends(require_chairperson),
) -> dict[str, object]:
    cycle = db.get(CouncilReportingCycle, cycle_id)
    if cycle is None:
        raise HTTPException(status_code=404, detail="Reporting cycle not found.")
    if cycle.status != "open":
        raise HTTPException(status_code=409, detail="Only an open reporting cycle can be closed.")
    metrics = _cycle_counts(db, cycle.cycle_reference)
    snapshot = {
        "cycle_reference": cycle.cycle_reference,
        "period_label": cycle.period_label,
        "closed_at": datetime.now(timezone.utc).isoformat(),
        "closed_by_user_id": chair.id,
        "closure_note": payload.note,
        "metrics": metrics,
        "interpretation": "Counts describe recorded system activity at closure. They are not a performance rating and do not independently verify evidence.",
    }
    cycle.status = "closed"
    cycle.closed_at = datetime.now(timezone.utc)
    cycle.closed_by_user_id = chair.id
    cycle.closure_snapshot = json.dumps(snapshot, sort_keys=True)
    db.add(CouncilReportingCycleEvent(
        cycle_id=cycle.id,
        actor_user_id=chair.id,
        event_type="cycle_closed",
        event_payload=json.dumps(snapshot, sort_keys=True),
    ))
    db.commit()
    db.refresh(cycle)
    return {"cycle": _cycle_payload(cycle, db, include_metrics=True), "message": "Cycle closed. Its reporting snapshot is preserved; existing assignments and report history remain available."}


@router.get("/council/cycles/{cycle_id}/history")
def reporting_cycle_history(
    cycle_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_chairperson),
) -> dict[str, object]:
    cycle = db.get(CouncilReportingCycle, cycle_id)
    if cycle is None:
        raise HTTPException(status_code=404, detail="Reporting cycle not found.")
    events = db.scalars(select(CouncilReportingCycleEvent).where(
        CouncilReportingCycleEvent.cycle_id == cycle_id
    ).order_by(CouncilReportingCycleEvent.created_at.asc(), CouncilReportingCycleEvent.id.asc())).all()
    return {"events": [{
        "id": event.id,
        "event_type": event.event_type,
        "actor_user_id": event.actor_user_id,
        "event_payload": json.loads(event.event_payload),
        "created_at": event.created_at.isoformat(),
    } for event in events]}
