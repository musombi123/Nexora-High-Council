import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.domain.authority import require_chairperson
from app.domain.seats import COUNCIL_SEATS
from app.models import (
    ChairpersonAuthority,
    OrganisationalUnit,
    OrganisationalUnitEvent,
    ParticipationEvent,
    ParticipationRecord,
    User,
)
from app.routes.auth import get_current_user
from app.schemas import (
    OrganisationalRegisterDecision,
    OrganisationalUnitCreate,
    ParticipationRecordCreate,
)

router = APIRouter(prefix="/api/v1/organisation", tags=["organisation-register"])
SEAT_SLUGS = {seat.slug for seat in COUNCIL_SEATS}


def _date_expired(value: datetime) -> bool:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value <= datetime.now(timezone.utc)


def _date_not_started(value: datetime) -> bool:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value > datetime.now(timezone.utc)


def _unit_payload(item: OrganisationalUnit) -> dict[str, object]:
    return {
        "id": item.id, "reference": item.reference, "unit_type": item.unit_type,
        "name": item.name, "purpose": item.purpose, "scope_description": item.scope_description,
        "parent_reference": item.parent_reference, "parent_seat_slug": item.parent_seat_slug,
        "accountable_lead_user_id": item.accountable_lead_user_id,
        "starts_at": item.starts_at.isoformat(),
        "review_at": item.review_at.isoformat() if item.review_at else None,
        "ends_at": item.ends_at.isoformat() if item.ends_at else None,
        "status": item.status, "proposed_by_user_id": item.proposed_by_user_id,
        "approved_by_user_id": item.approved_by_user_id, "decision_note": item.decision_note,
        "created_at": item.created_at.isoformat(),
    }


def _participation_payload(item: ParticipationRecord) -> dict[str, object]:
    return {
        "id": item.id, "reference": item.reference, "user_id": item.user_id,
        "relationship_type": item.relationship_type, "sponsor_user_id": item.sponsor_user_id,
        "scope_reference": item.scope_reference, "purpose": item.purpose,
        "access_scope": item.access_scope, "starts_at": item.starts_at.isoformat(),
        "ends_at": item.ends_at.isoformat() if item.ends_at else None,
        "status": item.status, "proposed_by_user_id": item.proposed_by_user_id,
        "approved_by_user_id": item.approved_by_user_id, "decision_note": item.decision_note,
        "created_at": item.created_at.isoformat(),
    }


def _record_unit_event(db: Session, item: OrganisationalUnit, actor: User, event_type: str, payload: dict) -> None:
    db.add(OrganisationalUnitEvent(
        unit_id=item.id, actor_user_id=actor.id, event_type=event_type,
        event_payload=json.dumps(payload, sort_keys=True, default=str),
    ))


def _record_participation_event(db: Session, item: ParticipationRecord, actor: User, event_type: str, payload: dict) -> None:
    db.add(ParticipationEvent(
        participation_id=item.id, actor_user_id=actor.id, event_type=event_type,
        event_payload=json.dumps(payload, sort_keys=True, default=str),
    ))


@router.get("/units/register")
def list_organisational_units(
    db: Session = Depends(get_db),
    _: User = Depends(require_chairperson),
) -> dict[str, object]:
    rows = db.scalars(select(OrganisationalUnit).order_by(OrganisationalUnit.created_at.desc()).limit(2000)).all()
    return {"units": [_unit_payload(item) for item in rows]}


@router.get("/units/mine")
def my_organisational_units(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    scope_refs = select(ParticipationRecord.scope_reference).where(
        ParticipationRecord.user_id == user.id,
        ParticipationRecord.status == "active",
        ParticipationRecord.scope_reference.is_not(None),
    )
    rows = db.scalars(select(OrganisationalUnit).where(or_(
        OrganisationalUnit.accountable_lead_user_id == user.id,
        OrganisationalUnit.reference.in_(scope_refs),
    )).order_by(OrganisationalUnit.created_at.desc()).limit(500)).all()
    return {"units": [_unit_payload(item) for item in rows]}


@router.get("/units/{unit_id}/events")
def organisational_unit_events(
    unit_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    item = db.get(OrganisationalUnit, unit_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Organisational unit not found.")
    chair = db.get(ChairpersonAuthority, 1)
    is_chair = bool(chair and chair.user_id == user.id)
    is_participant = db.scalar(select(ParticipationRecord.id).where(
        ParticipationRecord.scope_reference == item.reference,
        ParticipationRecord.user_id == user.id,
        ParticipationRecord.status == "active",
    )) is not None
    if not is_chair and item.accountable_lead_user_id != user.id and not is_participant:
        raise HTTPException(status_code=404, detail="Organisational unit not found.")
    rows = db.scalars(select(OrganisationalUnitEvent).where(
        OrganisationalUnitEvent.unit_id == item.id,
    ).order_by(OrganisationalUnitEvent.created_at.asc(), OrganisationalUnitEvent.id.asc())).all()
    return {"events": [{
        "id": row.id, "actor_user_id": row.actor_user_id, "event_type": row.event_type,
        "event_payload": json.loads(row.event_payload), "created_at": row.created_at.isoformat(),
    } for row in rows]}


@router.post("/units", status_code=status.HTTP_201_CREATED)
def propose_organisational_unit(
    payload: OrganisationalUnitCreate,
    db: Session = Depends(get_db),
    chair: User = Depends(require_chairperson),
) -> dict[str, object]:
    lead = db.get(User, payload.accountable_lead_user_id)
    if lead is None:
        raise HTTPException(status_code=404, detail="Accountable lead account not found.")
    if payload.parent_seat_slug and payload.parent_seat_slug not in SEAT_SLUGS:
        raise HTTPException(status_code=422, detail="Parent seat must be one of the six protected permanent seats.")
    if payload.parent_reference:
        parent = db.scalar(select(OrganisationalUnit).where(
            OrganisationalUnit.reference == payload.parent_reference,
            OrganisationalUnit.status == "active",
        ))
        if parent is None:
            raise HTTPException(status_code=409, detail="A parent unit must exist and be active before this unit is proposed.")
    if payload.ends_at and payload.ends_at <= payload.starts_at:
        raise HTTPException(status_code=422, detail="Unit end date must be later than its start date.")
    if payload.review_at and payload.review_at < payload.starts_at:
        raise HTTPException(status_code=422, detail="Unit review date cannot precede its start date.")
    item = OrganisationalUnit(
        reference=payload.reference, unit_type=payload.unit_type, name=payload.name,
        purpose=payload.purpose, scope_description=payload.scope_description,
        parent_reference=payload.parent_reference, parent_seat_slug=payload.parent_seat_slug,
        accountable_lead_user_id=lead.id, starts_at=payload.starts_at,
        review_at=payload.review_at, ends_at=payload.ends_at, status="proposed",
        proposed_by_user_id=chair.id,
    )
    db.add(item)
    try:
        db.flush()
        _record_unit_event(db, item, chair, "proposed", {
            "reference": item.reference, "unit_type": item.unit_type,
            "accountable_lead_user_id": item.accountable_lead_user_id,
            "authority_granted": False,
        })
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="That organisational unit reference already exists.") from None
    db.refresh(item)
    return {"unit": _unit_payload(item), "message": "Level 4 unit proposed. It remains inactive until central approval."}


@router.post("/units/{unit_id}/approve")
def approve_organisational_unit(
    unit_id: int,
    payload: OrganisationalRegisterDecision,
    db: Session = Depends(get_db),
    chair: User = Depends(require_chairperson),
) -> dict[str, object]:
    item = db.get(OrganisationalUnit, unit_id)
    if item is None or item.status != "proposed":
        raise HTTPException(status_code=404, detail="Pending organisational unit proposal not found.")
    if item.parent_reference:
        parent = db.scalar(select(OrganisationalUnit).where(
            OrganisationalUnit.reference == item.parent_reference,
            OrganisationalUnit.status == "active",
        ))
        if parent is None:
            raise HTTPException(status_code=409, detail="The proposed parent unit is no longer active.")
    if _date_not_started(item.starts_at) or (item.ends_at and _date_expired(item.ends_at)):
        raise HTTPException(status_code=409, detail="The organisational unit is outside its approved effective dates.")
    item.status = "active"
    item.approved_by_user_id = chair.id
    item.decision_note = payload.note
    item.updated_at = datetime.now(timezone.utc)
    _record_unit_event(db, item, chair, "approved", {
        "note": payload.note, "status": "active", "authority_granted": False,
    })
    db.commit()
    db.refresh(item)
    return {"unit": _unit_payload(item), "message": "Level 4 register entry activated. This does not grant additional application permissions."}


@router.post("/units/{unit_id}/lifecycle")
def change_unit_lifecycle(
    unit_id: int,
    payload: OrganisationalRegisterDecision,
    action: str,
    db: Session = Depends(get_db),
    chair: User = Depends(require_chairperson),
) -> dict[str, object]:
    item = db.get(OrganisationalUnit, unit_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Organisational unit not found.")
    if action not in {"suspend", "close", "reactivate"}:
        raise HTTPException(status_code=422, detail="Action must be suspend, close or reactivate.")
    allowed = {"suspend": {"active"}, "close": {"active", "suspended"}, "reactivate": {"suspended"}}
    if item.status not in allowed[action]:
        raise HTTPException(status_code=409, detail=f"Cannot {action} an organisational unit in its current state.")
    if action == "reactivate" and (_date_not_started(item.starts_at) or (item.ends_at and _date_expired(item.ends_at))):
        raise HTTPException(status_code=409, detail="The organisational unit is outside its approved effective dates.")
    if action == "reactivate" and item.parent_reference:
        parent = db.scalar(select(OrganisationalUnit).where(
            OrganisationalUnit.reference == item.parent_reference,
            OrganisationalUnit.status == "active",
        ))
        if parent is None:
            raise HTTPException(status_code=409, detail="The parent unit must be active before reactivation.")
    before = item.status
    item.status = {"suspend": "suspended", "close": "closed", "reactivate": "active"}[action]
    item.decision_note = payload.note
    item.updated_at = datetime.now(timezone.utc)
    _record_unit_event(db, item, chair, action, {"before": before, "after": item.status, "note": payload.note})
    db.commit()
    db.refresh(item)
    return {"unit": _unit_payload(item)}


@router.get("/participations/register")
def list_participation_records(
    db: Session = Depends(get_db),
    _: User = Depends(require_chairperson),
) -> dict[str, object]:
    rows = db.scalars(select(ParticipationRecord).order_by(ParticipationRecord.created_at.desc()).limit(3000)).all()
    return {"participations": [_participation_payload(item) for item in rows]}


@router.get("/participations/mine")
def my_participation_records(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    rows = db.scalars(select(ParticipationRecord).where(or_(
        ParticipationRecord.user_id == user.id,
        ParticipationRecord.sponsor_user_id == user.id,
    )).order_by(ParticipationRecord.created_at.desc()).limit(500)).all()
    return {"participations": [_participation_payload(item) for item in rows]}


@router.get("/participations/{participation_id}/events")
def participation_events(
    participation_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    item = db.get(ParticipationRecord, participation_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Participation record not found.")
    chair = db.get(ChairpersonAuthority, 1)
    if user.id not in {item.user_id, item.sponsor_user_id} and not (chair and chair.user_id == user.id):
        raise HTTPException(status_code=404, detail="Participation record not found.")
    rows = db.scalars(select(ParticipationEvent).where(
        ParticipationEvent.participation_id == item.id,
    ).order_by(ParticipationEvent.created_at.asc(), ParticipationEvent.id.asc())).all()
    return {"events": [{
        "id": row.id, "actor_user_id": row.actor_user_id, "event_type": row.event_type,
        "event_payload": json.loads(row.event_payload), "created_at": row.created_at.isoformat(),
    } for row in rows]}


@router.post("/participations", status_code=status.HTTP_201_CREATED)
def propose_participation(
    payload: ParticipationRecordCreate,
    db: Session = Depends(get_db),
    chair: User = Depends(require_chairperson),
) -> dict[str, object]:
    if payload.user_id == payload.sponsor_user_id:
        raise HTTPException(status_code=422, detail="Participation must have a separate sponsor.")
    if db.get(User, payload.user_id) is None or db.get(User, payload.sponsor_user_id) is None:
        raise HTTPException(status_code=404, detail="Participant and sponsor accounts must exist.")
    if payload.scope_reference:
        unit = db.scalar(select(OrganisationalUnit).where(
            OrganisationalUnit.reference == payload.scope_reference,
            OrganisationalUnit.status == "active",
        ))
        if unit is None:
            raise HTTPException(status_code=409, detail="Participation scope must reference an active organisational unit.")
    if payload.ends_at and payload.ends_at <= payload.starts_at:
        raise HTTPException(status_code=422, detail="Participation end date must be later than its start date.")
    item = ParticipationRecord(
        reference=payload.reference, user_id=payload.user_id,
        relationship_type=payload.relationship_type, sponsor_user_id=payload.sponsor_user_id,
        scope_reference=payload.scope_reference, purpose=payload.purpose,
        access_scope=payload.access_scope, starts_at=payload.starts_at,
        ends_at=payload.ends_at, status="proposed", proposed_by_user_id=chair.id,
    )
    db.add(item)
    try:
        db.flush()
        _record_participation_event(db, item, chair, "proposed", {
            "reference": item.reference, "user_id": item.user_id,
            "relationship_type": item.relationship_type, "sponsor_user_id": item.sponsor_user_id,
            "scope_reference": item.scope_reference, "application_permissions_granted": False,
        })
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="That participation reference already exists.") from None
    db.refresh(item)
    return {"participation": _participation_payload(item), "message": "Participation proposed. No application permissions are granted by this record."}


@router.post("/participations/{participation_id}/approve")
def approve_participation(
    participation_id: int,
    payload: OrganisationalRegisterDecision,
    db: Session = Depends(get_db),
    chair: User = Depends(require_chairperson),
) -> dict[str, object]:
    item = db.get(ParticipationRecord, participation_id)
    if item is None or item.status != "proposed":
        raise HTTPException(status_code=404, detail="Pending participation proposal not found.")
    if item.scope_reference:
        unit = db.scalar(select(OrganisationalUnit).where(
            OrganisationalUnit.reference == item.scope_reference,
            OrganisationalUnit.status == "active",
        ))
        if unit is None:
            raise HTTPException(status_code=409, detail="Participation scope must still be an active organisational unit.")
    if _date_not_started(item.starts_at) or (item.ends_at and _date_expired(item.ends_at)):
        raise HTTPException(status_code=409, detail="The participation record is outside its approved effective dates.")
    item.status = "active"
    item.approved_by_user_id = chair.id
    item.decision_note = payload.note
    item.updated_at = datetime.now(timezone.utc)
    _record_participation_event(db, item, chair, "approved", {
        "note": payload.note, "status": "active", "application_permissions_granted": False,
    })
    db.commit()
    db.refresh(item)
    return {"participation": _participation_payload(item), "message": "Participation activated. Access permissions remain separately controlled."}


@router.post("/participations/{participation_id}/lifecycle")
def change_participation_lifecycle(
    participation_id: int,
    payload: OrganisationalRegisterDecision,
    action: str,
    db: Session = Depends(get_db),
    chair: User = Depends(require_chairperson),
) -> dict[str, object]:
    item = db.get(ParticipationRecord, participation_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Participation record not found.")
    if action not in {"suspend", "end", "reactivate"}:
        raise HTTPException(status_code=422, detail="Action must be suspend, end or reactivate.")
    allowed = {"suspend": {"active"}, "end": {"active", "suspended"}, "reactivate": {"suspended"}}
    if item.status not in allowed[action]:
        raise HTTPException(status_code=409, detail=f"Cannot {action} a participation record in its current state.")
    if action == "reactivate" and (_date_not_started(item.starts_at) or (item.ends_at and _date_expired(item.ends_at))):
        raise HTTPException(status_code=409, detail="The participation record is outside its approved effective dates.")
    if action == "reactivate" and item.scope_reference:
        unit = db.scalar(select(OrganisationalUnit).where(
            OrganisationalUnit.reference == item.scope_reference,
            OrganisationalUnit.status == "active",
        ))
        if unit is None:
            raise HTTPException(status_code=409, detail="The participation scope must be active before reactivation.")
    before = item.status
    item.status = {"suspend": "suspended", "end": "ended", "reactivate": "active"}[action]
    item.decision_note = payload.note
    item.updated_at = datetime.now(timezone.utc)
    _record_participation_event(db, item, chair, action, {"before": before, "after": item.status, "note": payload.note})
    db.commit()
    db.refresh(item)
    return {"participation": _participation_payload(item)}
