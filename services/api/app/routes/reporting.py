from urllib.parse import quote
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.domain.authority import require_chairperson
from app.domain.seats import COUNCIL_SEATS
from app.models import (
    CouncilBrief, CouncilReport, CouncilReportReviewEvent, MessageOutbox,
    SeatAppointment, User,
)
from app.routes.auth import get_current_user
from app.schemas import CouncilBriefRequest, CouncilReportCreate, CouncilReportReviewRequest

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
    report = CouncilReport(
        submitter_user_id=user.id, permanent_seat_slug=seat_slug,
        cycle_reference=payload.cycle_reference, task_title=payload.task_title,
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
