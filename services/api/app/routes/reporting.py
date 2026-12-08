from urllib.parse import quote
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.domain.seats import COUNCIL_SEATS
from app.models import CouncilBrief, CouncilReport, MessageOutbox, SeatAppointment, User
from app.routes.auth import get_current_user
from app.schemas import CouncilBriefRequest, CouncilReportCreate

router = APIRouter(prefix="/api/v1", tags=["reporting"])


@router.post("/reports", status_code=status.HTTP_201_CREATED)
def submit_report(
    payload: CouncilReportCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    appointment = db.scalar(
        select(SeatAppointment).where(
            SeatAppointment.user_id == user.id,
            SeatAppointment.status == "active",
        )
    )
    seat_slug = appointment.seat_slug if appointment else "unassigned"
    report = CouncilReport(
        submitter_user_id=user.id,
        permanent_seat_slug=seat_slug,
        cycle_reference=payload.cycle_reference,
        task_title=payload.task_title,
        outcome=payload.outcome,
        summary=payload.summary,
        details=payload.details,
        evidence_reference=payload.evidence_reference,
        review_status="pending",
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return {
        "id": report.id,
        "status": report.review_status,
        "seat_attribution": seat_slug,
        "message": "Report received. It is pending review; seat attribution reflects the active appointment at submission time.",
    }


@router.get("/reports/mine")
def list_my_reports(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    reports = db.scalars(
        select(CouncilReport)
        .where(CouncilReport.submitter_user_id == user.id)
        .order_by(CouncilReport.submitted_at.desc())
    ).all()
    return {
        "reports": [
            {
                "id": item.id,
                "task_title": item.task_title,
                "outcome": item.outcome,
                "summary": item.summary,
                "review_status": item.review_status,
                "submitted_at": item.submitted_at.isoformat(),
                "seat_attribution": item.permanent_seat_slug,
            }
            for item in reports
        ]
    }


@router.post("/council/briefs/prepare")
def prepare_council_brief(
    payload: CouncilBriefRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    reports = db.scalars(
        select(CouncilReport)
        .where(
            CouncilReport.review_status == "pending",
            CouncilReport.submitter_user_id == user.id,
        )
        .order_by(CouncilReport.submitted_at.asc())
    ).all()
    if not reports:
        raise HTTPException(status_code=409, detail="There are no pending reports to include.")

    from app.domain.reporting import build_council_brief

    rows = [
        {
            "id": item.id,
            "seat_name": next((seat.name for seat in COUNCIL_SEATS if seat.slug == item.permanent_seat_slug), "UNASSIGNED CONTRIBUTOR REPORTS"),
            "task_title": item.task_title,
            "outcome": item.outcome,
            "summary": item.summary,
            "evidence_reference": item.evidence_reference,
            "review_status": item.review_status,
        }
        for item in reports
    ]
    body = build_council_brief(rows, payload.period_label)
    reference = f"NXC-{uuid4().hex[:12].upper()}"
    brief = CouncilBrief(
        brief_reference=reference,
        reporting_period=payload.period_label,
        source_report_ids=",".join(str(item.id) for item in reports),
        body=body,
        status="awaiting_human_review",
    )
    db.add(brief)
    db.flush()
    outbox = MessageOutbox(
        brief_id=brief.id,
        channel="whatsapp_click_to_send",
        destination_key="council-whatsapp-manual",
        payload=body,
        status="prepared_not_sent",
        idempotency_key=f"manual-whatsapp:{reference}",
    )
    db.add(outbox)
    db.commit()
    db.refresh(brief)
    # wa.me opens the user's WhatsApp composer. It does not send anything.
    whatsapp_url = "https://wa.me/?text=" + quote(body, safe="")
    return {
        "brief_reference": brief.brief_reference,
        "status": brief.status,
        "report_count": len(reports),
        "source_report_ids": [item.id for item in reports],
        "body": body,
        "whatsapp_url": whatsapp_url,
        "delivery_status": "not_sent_user_must_review_and_tap_send",
        "message": "Review the complete brief before opening WhatsApp. Nothing has been sent.",
    }
