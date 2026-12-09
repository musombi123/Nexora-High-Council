import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.domain.authority import require_chairperson
from app.routes.foundry_integration import enqueue_accepted_responsibility
from app.domain.seats import COUNCIL_SEATS
from app.models import (
    ChairpersonAuthority,
    OrganisationalUnit,
    ParticipationRecord,
    ResponsibilityEvent,
    ResponsibilityRecord,
    SeatAppointment,
    SpecialistSeat,
    SpecialistSeatAppointment,
    SpecialistSeatMandate,
    User,
)
from app.routes.auth import get_current_user
from app.schemas import (
    ResponsibilityProposalCreate,
    ResponsibilityReassignment,
    ResponsibilityReviewDecision,
    ResponsibilityWorkUpdate,
)

router = APIRouter(prefix="/api/v1/responsibilities", tags=["responsibility-register"])
SEAT_SLUGS = {seat.slug for seat in COUNCIL_SEATS}


def _event(db: Session, item: ResponsibilityRecord, actor: User, event_type: str, payload: dict) -> None:
    db.add(ResponsibilityEvent(
        responsibility_id=item.id,
        actor_user_id=actor.id,
        event_type=event_type,
        event_payload=json.dumps(payload, sort_keys=True, default=str),
    ))


def _payload(item: ResponsibilityRecord) -> dict[str, object]:
    return {
        "id": item.id,
        "reference": item.reference,
        "version": item.version,
        "title": item.title,
        "purpose": item.purpose,
        "organisational_level": item.organisational_level,
        "responsibility_class": item.responsibility_class,
        "scope_description": item.scope_description,
        "scope_reference": item.scope_reference,
        "authority_basis_reference": item.authority_basis_reference,
        "parent_seat_slug": item.parent_seat_slug,
        "specialist_seat_id": item.specialist_seat_id,
        "mandate_id": item.mandate_id,
        "accountable_owner_user_id": item.accountable_owner_user_id,
        "assignee_user_id": item.assignee_user_id,
        "reviewer_user_id": item.reviewer_user_id,
        "proposed_by_user_id": item.proposed_by_user_id,
        "approved_by_user_id": item.approved_by_user_id,
        "deliverable": item.deliverable,
        "acceptance_criteria": item.acceptance_criteria,
        "authority_boundaries": item.authority_boundaries,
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


def _require_user_ids(db: Session, owner_id: int, assignee_id: int, reviewer_id: int) -> None:
    if reviewer_id in {owner_id, assignee_id}:
        raise HTTPException(status_code=422, detail="The reviewer must be independent of the accountable owner and assignee.")
    user_ids = {owner_id, assignee_id, reviewer_id}
    existing = set(db.scalars(select(User.id).where(User.id.in_(user_ids))).all())
    if existing != user_ids:
        raise HTTPException(status_code=422, detail="Every named owner, assignee and reviewer must have an existing account.")


def _date_expired(value: datetime) -> bool:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value <= datetime.now(timezone.utc)


def _date_not_started(value: datetime) -> bool:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value > datetime.now(timezone.utc)


def _validate_approval_basis(db: Session, item: ResponsibilityRecord, chair: User) -> None:
    level = item.organisational_level
    if level == 1:
        authority = db.get(ChairpersonAuthority, 1)
        if item.responsibility_class != "central" or authority is None or authority.user_id != item.accountable_owner_user_id:
            raise HTTPException(status_code=409, detail="Level 1 responsibilities must be assigned to the established Chairperson.")
    elif level == 2:
        if item.responsibility_class != "permanent_seat" or item.parent_seat_slug not in SEAT_SLUGS:
            raise HTTPException(status_code=409, detail="Level 2 responsibilities must reference one of the six protected permanent seats.")
        appointment = db.scalar(select(SeatAppointment).where(
            SeatAppointment.seat_slug == item.parent_seat_slug,
            SeatAppointment.user_id == item.accountable_owner_user_id,
            SeatAppointment.status == "active",
        ))
        if appointment is None:
            raise HTTPException(status_code=409, detail="The accountable owner must hold the active appointment for the referenced permanent seat.")
    elif level == 3:
        if item.responsibility_class != "specialist" or not item.specialist_seat_id or not item.mandate_id:
            raise HTTPException(status_code=409, detail="Level 3 responsibilities require an active specialist seat and approved mandate version.")
        seat = db.get(SpecialistSeat, item.specialist_seat_id)
        mandate = db.get(SpecialistSeatMandate, item.mandate_id)
        appointment = db.scalar(select(SpecialistSeatAppointment).where(
            SpecialistSeatAppointment.specialist_seat_id == item.specialist_seat_id,
            SpecialistSeatAppointment.user_id == item.accountable_owner_user_id,
            SpecialistSeatAppointment.status == "active",
        ))
        if seat is None or seat.status != "active" or mandate is None or mandate.status != "active" or mandate.specialist_seat_id != seat.id or appointment is None:
            raise HTTPException(status_code=409, detail="Level 3 approval requires the active seat, its active mandate and its active accountable appointee.")
    elif level == 4:
        if item.responsibility_class not in {"branch", "unit", "project"} or not item.scope_reference:
            raise HTTPException(status_code=409, detail="Level 4 responsibilities require a branch, unit or project class and its approved register reference.")
        unit = db.scalar(select(OrganisationalUnit).where(
            OrganisationalUnit.reference == item.scope_reference,
            OrganisationalUnit.status == "active",
        ))
        if unit is None or _date_not_started(unit.starts_at) or (unit.ends_at and _date_expired(unit.ends_at)):
            raise HTTPException(status_code=409, detail="The referenced Level 4 organisational unit must be active and within its approved dates.")
        if unit.parent_reference:
            parent = db.scalar(select(OrganisationalUnit).where(
                OrganisationalUnit.reference == unit.parent_reference,
                OrganisationalUnit.status == "active",
            ))
            if parent is None:
                raise HTTPException(status_code=409, detail="The parent organisational unit must remain active.")
        if unit.unit_type != item.responsibility_class or unit.accountable_lead_user_id != item.accountable_owner_user_id:
            raise HTTPException(status_code=409, detail="The responsibility class and accountable owner must match the active Level 4 unit register.")
        if item.assignee_user_id != unit.accountable_lead_user_id:
            participation = db.scalar(select(ParticipationRecord).where(
                ParticipationRecord.user_id == item.assignee_user_id,
                ParticipationRecord.scope_reference == unit.reference,
                ParticipationRecord.status == "active",
            ))
            if participation is None or participation.relationship_type == "observer" or (participation.ends_at and _date_expired(participation.ends_at)):
                raise HTTPException(status_code=409, detail="A Level 4 assignee must be the unit lead or an active non-observer participant in that unit.")
    elif level == 5:
        if item.responsibility_class != "contributor" or not item.scope_reference:
            raise HTTPException(status_code=409, detail="Level 5 responsibilities require contributor classification and a recorded participation/sponsorship reference.")
        participation = db.scalar(select(ParticipationRecord).where(
            ParticipationRecord.reference == item.scope_reference,
            ParticipationRecord.status == "active",
        ))
        if participation is None or _date_not_started(participation.starts_at) or (participation.ends_at and _date_expired(participation.ends_at)):
            raise HTTPException(status_code=409, detail="The referenced Level 5 participation record must be active and within its approved dates.")
        if participation.user_id != item.assignee_user_id or participation.sponsor_user_id != item.accountable_owner_user_id or participation.relationship_type == "observer":
            raise HTTPException(status_code=409, detail="The Level 5 assignee, accountable sponsor and participation record must match; observers cannot receive delivery assignments.")
        if participation.scope_reference:
            unit = db.scalar(select(OrganisationalUnit).where(
                OrganisationalUnit.reference == participation.scope_reference,
                OrganisationalUnit.status == "active",
            ))
            if unit is None or _date_not_started(unit.starts_at) or (unit.ends_at and _date_expired(unit.ends_at)):
                raise HTTPException(status_code=409, detail="The Level 5 participation's linked organisational unit must remain active and within its approved dates.")
    else:
        raise HTTPException(status_code=422, detail="Organisational level must be between 1 and 5.")

    if item.reviewer_user_id in {item.accountable_owner_user_id, item.assignee_user_id}:
        raise HTTPException(status_code=409, detail="The reviewer must be independent of the accountable owner and assignee.")


@router.get("/mine")
def my_responsibilities(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    rows = db.scalars(
        select(ResponsibilityRecord)
        .where(or_(
            ResponsibilityRecord.accountable_owner_user_id == user.id,
            ResponsibilityRecord.assignee_user_id == user.id,
            ResponsibilityRecord.reviewer_user_id == user.id,
        ))
        .order_by(ResponsibilityRecord.created_at.desc(), ResponsibilityRecord.id.desc())
        .limit(500)
    ).all()
    return {"responsibilities": [_payload(item) for item in rows]}


@router.get("/register")
def responsibility_register(
    db: Session = Depends(get_db),
    _: User = Depends(require_chairperson),
) -> dict[str, object]:
    rows = db.scalars(
        select(ResponsibilityRecord)
        .order_by(ResponsibilityRecord.created_at.desc(), ResponsibilityRecord.id.desc())
        .limit(2000)
    ).all()
    return {"responsibilities": [_payload(item) for item in rows]}


@router.get("/{responsibility_id}/events")
def responsibility_events(
    responsibility_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    item = db.get(ResponsibilityRecord, responsibility_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Responsibility not found.")
    chair = db.get(ChairpersonAuthority, 1)
    if user.id not in {item.accountable_owner_user_id, item.assignee_user_id, item.reviewer_user_id} and not (chair and chair.user_id == user.id):
        raise HTTPException(status_code=404, detail="Responsibility not found.")
    rows = db.scalars(select(ResponsibilityEvent).where(
        ResponsibilityEvent.responsibility_id == item.id
    ).order_by(ResponsibilityEvent.created_at.asc(), ResponsibilityEvent.id.asc())).all()
    return {"events": [{
        "id": row.id,
        "actor_user_id": row.actor_user_id,
        "event_type": row.event_type,
        "event_payload": json.loads(row.event_payload),
        "created_at": row.created_at.isoformat(),
    } for row in rows]}


@router.post("", status_code=status.HTTP_201_CREATED)
def propose_responsibility(
    payload: ResponsibilityProposalCreate,
    db: Session = Depends(get_db),
    proposer: User = Depends(get_current_user),
) -> dict[str, object]:
    _require_user_ids(db, payload.accountable_owner_user_id, payload.assignee_user_id, payload.reviewer_user_id)
    item = ResponsibilityRecord(
        reference=payload.reference,
        version=1,
        title=payload.title,
        purpose=payload.purpose,
        organisational_level=payload.organisational_level,
        responsibility_class=payload.responsibility_class,
        scope_description=payload.scope_description,
        scope_reference=payload.scope_reference,
        authority_basis_reference=payload.authority_basis_reference,
        parent_seat_slug=payload.parent_seat_slug,
        specialist_seat_id=payload.specialist_seat_id,
        mandate_id=payload.mandate_id,
        accountable_owner_user_id=payload.accountable_owner_user_id,
        assignee_user_id=payload.assignee_user_id,
        reviewer_user_id=payload.reviewer_user_id,
        proposed_by_user_id=proposer.id,
        deliverable=payload.deliverable,
        acceptance_criteria=payload.acceptance_criteria,
        authority_boundaries=payload.authority_boundaries,
        due_at=payload.due_at,
        status="proposed",
        evidence_references="[]",
    )
    db.add(item)
    try:
        db.flush()
        _event(db, item, proposer, "proposed", {
            "reference": item.reference,
            "version": item.version,
            "accountable_owner_user_id": item.accountable_owner_user_id,
            "assignee_user_id": item.assignee_user_id,
            "reviewer_user_id": item.reviewer_user_id,
            "authority_granted": False,
        })
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="That responsibility reference and version already exist.") from None
    db.refresh(item)
    return {"responsibility": _payload(item), "message": "Proposal recorded. It is not an active obligation until central approval and assignee acceptance."}


@router.post("/{responsibility_id}/approve")
def approve_responsibility(
    responsibility_id: int,
    db: Session = Depends(get_db),
    chair: User = Depends(require_chairperson),
) -> dict[str, object]:
    item = db.get(ResponsibilityRecord, responsibility_id)
    if item is None or item.status != "proposed":
        raise HTTPException(status_code=404, detail="Pending responsibility proposal not found.")
    _validate_approval_basis(db, item, chair)
    item.status = "assigned"
    item.approved_by_user_id = chair.id
    item.decided_by_user_id = chair.id
    item.decided_at = datetime.now(timezone.utc)
    item.decision_note = "Approved by the central Chairperson authority."
    _event(db, item, chair, "approved", {
        "authority_basis_reference": item.authority_basis_reference,
        "assignee_user_id": item.assignee_user_id,
        "reviewer_user_id": item.reviewer_user_id,
        "authority_granted": False,
    })
    db.commit()
    db.refresh(item)
    return {"responsibility": _payload(item), "message": "Responsibility approved and assigned. This record grants no office, financial, disciplinary or system permission."}



@router.post("/{responsibility_id}/reassign")
def reassign_responsibility(
    responsibility_id: int,
    payload: ResponsibilityReassignment,
    db: Session = Depends(get_db),
    chair: User = Depends(require_chairperson),
) -> dict[str, object]:
    item = db.get(ResponsibilityRecord, responsibility_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Responsibility not found.")
    if item.status not in {"assigned", "accepted", "in_progress", "blocked", "changes_requested"}:
        raise HTTPException(status_code=409, detail="Only an open responsibility can be reassigned.")
    _require_user_ids(
        db,
        payload.accountable_owner_user_id,
        payload.assignee_user_id,
        payload.reviewer_user_id,
    )
    before = {
        "version": item.version,
        "accountable_owner_user_id": item.accountable_owner_user_id,
        "assignee_user_id": item.assignee_user_id,
        "reviewer_user_id": item.reviewer_user_id,
        "scope_reference": item.scope_reference,
        "status": item.status,
    }
    item.accountable_owner_user_id = payload.accountable_owner_user_id
    item.assignee_user_id = payload.assignee_user_id
    item.reviewer_user_id = payload.reviewer_user_id
    item.scope_reference = payload.scope_reference if payload.scope_reference is not None else item.scope_reference
    _validate_approval_basis(db, item, chair)
    item.version += 1
    item.status = "assigned"
    item.approved_by_user_id = chair.id
    item.decided_by_user_id = chair.id
    item.decided_at = datetime.now(timezone.utc)
    item.decision_note = payload.reason
    item.progress_note = ""
    item.submission_note = ""
    item.evidence_references = "[]"
    item.updated_at = datetime.now(timezone.utc)
    _event(db, item, chair, "reassigned", {
        "before": before,
        "after": {
            "version": item.version,
            "accountable_owner_user_id": item.accountable_owner_user_id,
            "assignee_user_id": item.assignee_user_id,
            "reviewer_user_id": item.reviewer_user_id,
            "scope_reference": item.scope_reference,
            "status": item.status,
        },
        "reason": payload.reason,
        "new_assignee_must_accept": True,
    })
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="The responsibility version could not be recorded. Refresh and review the register.") from None
    db.refresh(item)
    return {"responsibility": _payload(item), "message": "Reassignment recorded as a new version. The new assignee must accept it."}


@router.post("/{responsibility_id}/accept")
def accept_responsibility(
    responsibility_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    item = db.get(ResponsibilityRecord, responsibility_id)
    if item is None or item.assignee_user_id != user.id:
        raise HTTPException(status_code=404, detail="Responsibility not found.")
    if item.status != "assigned":
        raise HTTPException(status_code=409, detail="Only an approved assignment awaiting acceptance can be accepted.")
    _validate_approval_basis(db, item, user)
    item.status = "accepted"
    item.updated_at = datetime.now(timezone.utc)
    _event(db, item, user, "assignee_accepted", {"status": "accepted"})
    enqueue_accepted_responsibility(db, item)
    db.commit()
    db.refresh(item)
    return {"responsibility": _payload(item)}


@router.post("/{responsibility_id}/update")
def update_responsibility(
    responsibility_id: int,
    payload: ResponsibilityWorkUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    item = db.get(ResponsibilityRecord, responsibility_id)
    if item is None or item.assignee_user_id != user.id:
        raise HTTPException(status_code=404, detail="Responsibility not found.")
    if item.status not in {"accepted", "in_progress", "blocked", "changes_requested"}:
        raise HTTPException(status_code=409, detail="This responsibility is not open for work updates.")
    _validate_approval_basis(db, item, user)
    if payload.status == "submitted" and not payload.evidence_references:
        raise HTTPException(status_code=422, detail="Attach at least one evidence reference before submitting a deliverable.")
    item.status = payload.status
    item.progress_note = payload.note
    if payload.status == "submitted":
        item.submission_note = payload.note
        item.evidence_references = json.dumps(payload.evidence_references)
    item.updated_at = datetime.now(timezone.utc)
    _event(db, item, user, "work_updated" if payload.status != "submitted" else "submitted_for_review", {
        "status": payload.status,
        "note": payload.note,
        "evidence_references": payload.evidence_references if payload.status == "submitted" else [],
    })
    db.commit()
    db.refresh(item)
    return {"responsibility": _payload(item)}


@router.post("/{responsibility_id}/review")
def review_responsibility(
    responsibility_id: int,
    payload: ResponsibilityReviewDecision,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    item = db.get(ResponsibilityRecord, responsibility_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Responsibility not found.")
    chair = db.get(ChairpersonAuthority, 1)
    is_chair = bool(chair and chair.user_id == user.id)
    if user.id != item.reviewer_user_id and not is_chair:
        raise HTTPException(status_code=403, detail="Only the recorded reviewer or Chairperson may decide this submission.")
    if user.id in {item.accountable_owner_user_id, item.assignee_user_id}:
        raise HTTPException(status_code=403, detail="An accountable owner or assignee cannot accept their own deliverable.")
    if item.status != "submitted":
        raise HTTPException(status_code=409, detail="Only a submitted deliverable can be reviewed.")
    if payload.decision == "accept":
        item.status = "accepted_complete"
    elif payload.decision == "request_changes":
        item.status = "changes_requested"
    else:
        item.status = "cancelled"
    item.decision_note = payload.note
    item.decided_by_user_id = user.id
    item.decided_at = datetime.now(timezone.utc)
    item.updated_at = datetime.now(timezone.utc)
    _event(db, item, user, "deliverable_reviewed", {
        "decision": payload.decision,
        "note": payload.note,
        "evidence_references": json.loads(item.evidence_references or "[]"),
    })
    db.commit()
    db.refresh(item)
    return {"responsibility": _payload(item), "message": "Review decision recorded. Evidence is not labelled independently verified unless a separate verification process is completed."}
