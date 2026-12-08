import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.domain.authority import require_chairperson
from app.models import (
    ChairpersonAuthority,
    CouncilReportingCycle,
    OrganisationRegisterEvent,
    SpecialistSeat,
    SpecialistSeatAppointment,
    SpecialistSeatMandate,
    SpecialistWorkAssignment,
    SpecialistWorkAssignmentEvent,
    User,
)
from app.routes.auth import get_current_user
from app.schemas import (
    SpecialistWorkAssignmentCreate,
    SpecialistWorkDecision,
    SpecialistWorkUpdate,
)

router = APIRouter(prefix="/api/v1/work", tags=["specialist-work"])


def _event(db: Session, assignment: SpecialistWorkAssignment, actor: User, event_type: str, payload: dict) -> None:
    db.add(SpecialistWorkAssignmentEvent(
        assignment_id=assignment.id,
        actor_user_id=actor.id,
        event_type=event_type,
        event_payload=json.dumps(payload, sort_keys=True),
    ))


def _payload(item: SpecialistWorkAssignment) -> dict[str, object]:
    return {
        "id": item.id,
        "specialist_seat_id": item.specialist_seat_id,
        "mandate_id": item.mandate_id,
        "cycle_reference": item.cycle_reference,
        "appointment_id": item.appointment_id,
        "assigned_to_user_id": item.assigned_to_user_id,
        "assigned_by_user_id": item.assigned_by_user_id,
        "title": item.title,
        "objective": item.objective,
        "deliverable": item.deliverable,
        "acceptance_criteria": item.acceptance_criteria,
        "due_at": item.due_at.isoformat() if item.due_at else None,
        "status": item.status,
        "progress_note": item.progress_note,
        "submission_note": item.submission_note,
        "evidence_references": json.loads(item.evidence_references or "[]"),
        "decision_note": item.decision_note,
        "decided_by_user_id": item.decided_by_user_id,
        "decided_at": item.decided_at.isoformat() if item.decided_at else None,
        "created_at": item.created_at.isoformat(),
        "updated_at": item.updated_at.isoformat(),
    }


@router.get("/mine")
def my_work_assignments(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    rows = db.scalars(
        select(SpecialistWorkAssignment)
        .where(SpecialistWorkAssignment.assigned_to_user_id == user.id)
        .order_by(SpecialistWorkAssignment.created_at.desc(), SpecialistWorkAssignment.id.desc())
        .limit(500)
    ).all()
    return {"assignments": [_payload(item) for item in rows]}


@router.get("/register")
def work_assignment_register(
    db: Session = Depends(get_db),
    _: User = Depends(require_chairperson),
) -> dict[str, object]:
    rows = db.scalars(
        select(SpecialistWorkAssignment)
        .order_by(SpecialistWorkAssignment.created_at.desc(), SpecialistWorkAssignment.id.desc())
        .limit(1000)
    ).all()
    return {"assignments": [_payload(item) for item in rows]}


@router.post("/assignments", status_code=status.HTTP_201_CREATED)
def create_work_assignment(
    payload: SpecialistWorkAssignmentCreate,
    db: Session = Depends(get_db),
    chair: User = Depends(require_chairperson),
) -> dict[str, object]:
    seat = db.get(SpecialistSeat, payload.specialist_seat_id)
    if seat is None or seat.status != "active":
        raise HTTPException(status_code=409, detail="Work can only be assigned to an active specialist seat.")

    mandate = db.get(SpecialistSeatMandate, payload.mandate_id)
    if mandate is None or mandate.status != "active" or mandate.specialist_seat_id != seat.id:
        raise HTTPException(status_code=409, detail="Select an approved active mandate belonging to this specialist seat.")

    appointment = db.scalar(select(SpecialistSeatAppointment).where(
        SpecialistSeatAppointment.specialist_seat_id == seat.id,
        SpecialistSeatAppointment.user_id == payload.assigned_to_user_id,
        SpecialistSeatAppointment.status == "active",
    ))
    if appointment is None:
        raise HTTPException(status_code=409, detail="The assignee must hold the active appointment for this specialist seat.")

    member = db.get(User, payload.assigned_to_user_id)
    if member is None or member.status != "member" or member.standing != "high_council":
        raise HTTPException(status_code=409, detail="The assignee must remain an approved member.")

    if payload.due_at is not None and payload.due_at.tzinfo is None:
        raise HTTPException(status_code=422, detail="Due date must include a timezone offset.")

    cycle = None
    if payload.cycle_reference:
        cycle = db.scalar(select(CouncilReportingCycle).where(
            CouncilReportingCycle.cycle_reference == payload.cycle_reference.strip()
        ))
        if cycle is None or cycle.status != "open":
            raise HTTPException(status_code=409, detail="Work can only be assigned to an existing open reporting cycle.")

    assignment = SpecialistWorkAssignment(
        specialist_seat_id=seat.id,
        mandate_id=mandate.id,
        cycle_reference=cycle.cycle_reference if cycle else None,
        appointment_id=appointment.id,
        assigned_to_user_id=member.id,
        assigned_by_user_id=chair.id,
        title=payload.title,
        objective=payload.objective,
        deliverable=payload.deliverable,
        acceptance_criteria=payload.acceptance_criteria,
        due_at=payload.due_at,
        status="assigned",
        evidence_references="[]",
    )
    db.add(assignment)
    db.flush()
    _event(db, assignment, chair, "assigned", {
        "specialist_seat_id": seat.id,
        "mandate_id": mandate.id,
        "cycle_reference": cycle.cycle_reference if cycle else None,
        "mandate_version": mandate.version,
        "appointment_id": appointment.id,
        "assigned_to_user_id": member.id,
        "title": assignment.title,
        "due_at": assignment.due_at.isoformat() if assignment.due_at else None,
    })
    db.add(OrganisationRegisterEvent(
        event_type="specialist_work_assigned",
        entity_type="specialist_work_assignment",
        entity_id=str(assignment.id),
        actor_user_id=chair.id,
        event_payload=json.dumps({
            "specialist_seat_id": seat.id,
            "mandate_id": mandate.id,
            "appointment_id": appointment.id,
            "assigned_to_user_id": member.id,
            "authority_granted": False,
        }, sort_keys=True),
    ))
    db.commit()
    db.refresh(assignment)
    return {
        "assignment": _payload(assignment),
        "message": "Work assigned under the approved mandate. This assignment grants no authority beyond the specified deliverable.",
    }


@router.post("/assignments/{assignment_id}/update")
def update_work_assignment(
    assignment_id: int,
    payload: SpecialistWorkUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    assignment = db.get(SpecialistWorkAssignment, assignment_id)
    if assignment is None or assignment.assigned_to_user_id != user.id:
        raise HTTPException(status_code=404, detail="Work assignment not found.")
    if assignment.status in {"accepted", "cancelled"}:
        raise HTTPException(status_code=409, detail="This assignment is closed and cannot be updated.")

    appointment = db.get(SpecialistSeatAppointment, assignment.appointment_id)
    if appointment is None or appointment.status != "active" or appointment.user_id != user.id:
        raise HTTPException(status_code=403, detail="An active specialist-seat appointment is required to update this assignment.")

    if assignment.status == "submitted":
        raise HTTPException(status_code=409, detail="This submission is awaiting central review. Wait for a Chair decision.")

    if payload.status == "submitted" and not payload.evidence_references:
        raise HTTPException(status_code=422, detail="At least one evidence reference is required before submission.")

    old_status = assignment.status
    assignment.status = payload.status
    assignment.progress_note = payload.note
    if payload.status == "submitted":
        assignment.submission_note = payload.note
    current_refs = json.loads(assignment.evidence_references or "[]")
    assignment.evidence_references = json.dumps(list(dict.fromkeys(current_refs + payload.evidence_references)))
    _event(db, assignment, user, "submitted" if payload.status == "submitted" else "progress_updated", {
        "previous_status": old_status,
        "status": payload.status,
        "note": payload.note,
        "evidence_references_added": payload.evidence_references,
    })
    db.commit()
    db.refresh(assignment)
    return {"assignment": _payload(assignment), "message": "Work update recorded in the assignment history."}


@router.post("/assignments/{assignment_id}/decision")
def decide_work_assignment(
    assignment_id: int,
    payload: SpecialistWorkDecision,
    db: Session = Depends(get_db),
    chair: User = Depends(require_chairperson),
) -> dict[str, object]:
    assignment = db.get(SpecialistWorkAssignment, assignment_id)
    if assignment is None:
        raise HTTPException(status_code=404, detail="Work assignment not found.")
    if assignment.status in {"accepted", "cancelled"}:
        raise HTTPException(status_code=409, detail="This assignment is already closed.")

    if payload.decision == "accept":
        if assignment.status != "submitted":
            raise HTTPException(status_code=409, detail="Only a submitted deliverable can be accepted.")
        if not json.loads(assignment.evidence_references or "[]") or len(assignment.submission_note.strip()) < 10:
            raise HTTPException(status_code=409, detail="A submission note and evidence reference are required for acceptance.")
        assignment.status = "accepted"
        event_type = "accepted"
    elif payload.decision == "request_changes":
        if assignment.status != "submitted":
            raise HTTPException(status_code=409, detail="Changes can only be requested for a submitted deliverable.")
        assignment.status = "in_progress"
        event_type = "changes_requested"
    else:
        assignment.status = "cancelled"
        event_type = "cancelled"

    assignment.decision_note = payload.note
    assignment.decided_by_user_id = chair.id
    assignment.decided_at = datetime.now(timezone.utc)
    _event(db, assignment, chair, event_type, {
        "decision": payload.decision,
        "note": payload.note,
        "new_status": assignment.status,
    })
    db.add(OrganisationRegisterEvent(
        event_type=f"specialist_work_{event_type}",
        entity_type="specialist_work_assignment",
        entity_id=str(assignment.id),
        actor_user_id=chair.id,
        event_payload=json.dumps({"decision": payload.decision, "status": assignment.status}, sort_keys=True),
    ))
    db.commit()
    db.refresh(assignment)
    return {"assignment": _payload(assignment), "message": f"Work decision recorded: {assignment.status}."}


@router.get("/assignments/{assignment_id}/history")
def work_assignment_history(
    assignment_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    assignment = db.get(SpecialistWorkAssignment, assignment_id)
    if assignment is None:
        raise HTTPException(status_code=404, detail="Work assignment not found.")
    authority = db.get(ChairpersonAuthority, 1)
    is_chair = bool(authority and authority.user_id == user.id)
    if assignment.assigned_to_user_id != user.id and not is_chair:
        raise HTTPException(status_code=404, detail="Work assignment not found.")
    events = db.scalars(
        select(SpecialistWorkAssignmentEvent)
        .where(SpecialistWorkAssignmentEvent.assignment_id == assignment.id)
        .order_by(SpecialistWorkAssignmentEvent.created_at.asc(), SpecialistWorkAssignmentEvent.id.asc())
    ).all()
    return {"events": [{
        "id": event.id,
        "event_type": event.event_type,
        "actor_user_id": event.actor_user_id,
        "event_payload": json.loads(event.event_payload),
        "created_at": event.created_at.isoformat(),
    } for event in events]}
