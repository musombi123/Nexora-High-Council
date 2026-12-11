import hmac
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.domain.authority import require_chairperson
from app.domain.seats import COUNCIL_SEATS
from app.models import (
    ChairpersonAuthority,
    OrganisationRegisterEvent,
    SeatAppointment,
    SpecialistSeat,
    SpecialistSeatChangeProposal,
    SpecialistSeatAppointment,
    SpecialistSeatMandate,
    User,
)
from app.routes.auth import get_current_user
from app.schemas import (
    SeatAppointmentCreate, SeatVacateRequest,
    SpecialistSeatChangeCreate, SpecialistSeatChangeDecision,
    SpecialistSeatProposalCreate, SpecialistSeatProposalDecision,
    SpecialistSeatAppointmentCreate, SpecialistSeatAppointmentEnd,
    SpecialistSeatMandateCreate, SpecialistSeatMandateDecision,
)
from app.settings import settings

router = APIRouter(prefix="/api/v1/governance", tags=["governance-authority"])
SEATS_BY_SLUG = {seat.slug: seat for seat in COUNCIL_SEATS}


@router.get("/bootstrap-status")
def chair_bootstrap_status(db: Session = Depends(get_db)) -> dict[str, bool]:
    """Expose only whether initial setup is complete; never expose Chair identity."""
    return {"established": db.get(ChairpersonAuthority, 1) is not None}


@router.post("/bootstrap-chair", status_code=status.HTTP_201_CREATED)
def bootstrap_chairperson(
    x_chair_bootstrap_token: str | None = Header(default=None, alias="X-Chair-Bootstrap-Token"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    configured = settings.chair_bootstrap_token
    if not configured:
        raise HTTPException(status_code=503, detail="Chair bootstrap is not configured.")
    if not x_chair_bootstrap_token or not hmac.compare_digest(
        x_chair_bootstrap_token, configured
    ):
        raise HTTPException(status_code=403, detail="Invalid bootstrap credential.")

    if db.get(ChairpersonAuthority, 1) is not None:
        raise HTTPException(status_code=409, detail="A Chairperson has already been established.")
    existing_seat = db.scalar(
        select(SeatAppointment).where(
            SeatAppointment.user_id == user.id,
            SeatAppointment.status == "active",
        )
    )
    if existing_seat:
        raise HTTPException(
            status_code=409,
            detail="A permanent-seat holder cannot become Chairperson while holding that seat.",
        )

    authority = ChairpersonAuthority(id=1, user_id=user.id)
    user.status = "chairperson"
    user.standing = "chairperson"
    db.add(authority)
    db.add(
        OrganisationRegisterEvent(
            event_type="chairperson_bootstrapped",
            entity_type="chairperson_authority",
            entity_id="1",
            actor_user_id=user.id,
            event_payload='{"method":"one_time_environment_secret","authority":"chairperson"}',
        )
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Chairperson authority was already established.") from None

    return {
        "status": "chairperson_established",
        "user_id": user.id,
        "message": "This account now holds the single Chairperson authority.",
    }


@router.get("/me/appointment")
def my_appointment(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    chair = db.get(ChairpersonAuthority, 1)
    appointment = db.scalar(
        select(SeatAppointment).where(
            SeatAppointment.user_id == user.id,
            SeatAppointment.status == "active",
        )
    )
    seat = SEATS_BY_SLUG.get(appointment.seat_slug) if appointment else None
    return {
        "is_chairperson": bool(chair and chair.user_id == user.id),
        "appointment": (
            {
                "id": appointment.id,
                "seat_slug": appointment.seat_slug,
                "seat_name": seat.name if seat else appointment.seat_slug,
                "appointed_at": appointment.appointed_at.isoformat(),
            }
            if appointment
            else None
        ),
    }


@router.get("/me/whatsapp-channel")
def my_whatsapp_channel(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, str]:
    """Return the Council invite only to the Chairperson or an active permanent-seat holder."""
    chair = db.get(ChairpersonAuthority, 1)
    is_chair = bool(chair and chair.user_id == user.id)
    appointment = db.scalar(select(SeatAppointment).where(
        SeatAppointment.user_id == user.id,
        SeatAppointment.status == "active",
    ))
    if not is_chair and appointment is None:
        raise HTTPException(status_code=403, detail="High Council channel access requires an active Council appointment.")
    invite_url = settings.council_whatsapp_invite_url.strip()
    if not invite_url.startswith("https://chat.whatsapp.com/"):
        raise HTTPException(status_code=503, detail="The official Council WhatsApp channel has not been configured.")
    return {"invite_url": invite_url}


@router.get("/applicants")
def list_applicants(
    db: Session = Depends(get_db),
    _: User = Depends(require_chairperson),
) -> dict[str, object]:
    """Return the minimum directory fields needed for Chair appointment decisions."""
    applicants = db.scalars(
        select(User)
        .where(User.status == "applicant")
        .order_by(User.created_at.asc(), User.id.asc())
        .limit(200)
    ).all()
    return {
        "applicants": [
            {
                "id": item.id,
                "full_name": item.full_name,
                "email": item.email,
                "has_desktop": item.has_desktop,
                "status": item.status,
                "created_at": item.created_at.isoformat(),
            }
            for item in applicants
        ]
    }


@router.get("/appointments")
def list_appointments(
    db: Session = Depends(get_db),
    _: User = Depends(require_chairperson),
) -> dict[str, object]:
    active = db.scalars(
        select(SeatAppointment).where(SeatAppointment.status == "active")
    ).all()
    active_by_slug = {item.seat_slug: item for item in active}
    return {
        "permanent_seats": [
            {
                "number": seat.number,
                "slug": seat.slug,
                "name": seat.name,
                "occupancy": (
                    {
                        "appointment_id": active_by_slug[seat.slug].id,
                        "user_id": active_by_slug[seat.slug].user_id,
                        "appointed_at": active_by_slug[seat.slug].appointed_at.isoformat(),
                    }
                    if seat.slug in active_by_slug
                    else None
                ),
            }
            for seat in COUNCIL_SEATS
        ]
    }


@router.post("/appointments", status_code=status.HTTP_201_CREATED)
def appoint_member(
    payload: SeatAppointmentCreate,
    db: Session = Depends(get_db),
    chair: User = Depends(require_chairperson),
) -> dict[str, object]:
    seat = SEATS_BY_SLUG.get(payload.seat_slug)
    if seat is None:
        raise HTTPException(status_code=404, detail="That is not one of the six protected seats.")

    member = db.get(User, payload.user_id)
    if member is None:
        raise HTTPException(status_code=404, detail="Applicant account not found.")
    chair_authority = db.get(ChairpersonAuthority, 1)
    if chair_authority and chair_authority.user_id == member.id:
        raise HTTPException(status_code=409, detail="The Chairperson is separate from the six permanent seats.")
    if seat.requires_desktop and not member.has_desktop:
        raise HTTPException(
            status_code=422,
            detail="This permanent seat requires confirmed laptop or desktop access.",
        )

    active_user_appointment = db.scalar(
        select(SeatAppointment).where(
            SeatAppointment.user_id == member.id,
            SeatAppointment.status == "active",
        )
    )
    if active_user_appointment:
        raise HTTPException(status_code=409, detail="This person already occupies a permanent seat.")

    active_seat_appointment = db.scalar(
        select(SeatAppointment).where(
            SeatAppointment.seat_slug == seat.slug,
            SeatAppointment.status == "active",
        )
    )
    if active_seat_appointment:
        raise HTTPException(status_code=409, detail="This permanent seat is already occupied.")

    appointment = SeatAppointment(
        user_id=member.id,
        seat_slug=seat.slug,
        appointed_by_user_id=chair.id,
        appointment_reason=payload.reason,
        status="active",
    )
    member.status = "member"
    member.standing = "high_council"
    db.add(appointment)
    db.flush()
    db.add(
        OrganisationRegisterEvent(
            event_type="permanent_seat_appointed",
            entity_type="seat_appointment",
            entity_id=str(appointment.id),
            actor_user_id=chair.id,
            event_payload=json.dumps(
                {"user_id": member.id, "seat_slug": seat.slug, "reason": payload.reason}
            ),
        )
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="The seat or applicant was appointed concurrently. Refresh the register.",
        ) from None

    return {
        "appointment_id": appointment.id,
        "user_id": member.id,
        "seat_slug": seat.slug,
        "seat_name": seat.name,
        "status": "active",
        "message": "Appointment recorded in the organisational register.",
    }


@router.post("/appointments/{appointment_id}/vacate")
def vacate_seat(
    appointment_id: int,
    payload: SeatVacateRequest,
    db: Session = Depends(get_db),
    chair: User = Depends(require_chairperson),
) -> dict[str, object]:
    appointment = db.get(SeatAppointment, appointment_id)
    if appointment is None or appointment.status != "active":
        raise HTTPException(status_code=404, detail="Active seat appointment not found.")

    appointment.status = "vacated"
    appointment.ended_at = datetime.now(timezone.utc)
    appointment.ended_by_user_id = chair.id
    appointment.end_reason = payload.reason
    member = db.get(User, appointment.user_id)
    if member is not None:
        member.status = "applicant"
        member.standing = "applicant"

    db.add(
        OrganisationRegisterEvent(
            event_type="permanent_seat_vacated",
            entity_type="seat_appointment",
            entity_id=str(appointment.id),
            actor_user_id=chair.id,
            event_payload=json.dumps(
                {
                    "user_id": appointment.user_id,
                    "seat_slug": appointment.seat_slug,
                    "reason": payload.reason,
                }
            ),
        )
    )
    db.commit()
    return {
        "appointment_id": appointment.id,
        "seat_slug": appointment.seat_slug,
        "status": "vacated",
        "message": "Seat vacancy recorded. The historical appointment remains in the register.",
    }


@router.get("/specialist-seats")
def active_specialist_seats(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict[str, object]:
    rows = db.scalars(select(SpecialistSeat).where(
        SpecialistSeat.status == "active"
    ).order_by(SpecialistSeat.parent_seat_slug.asc(), SpecialistSeat.name.asc())).all()
    return {"specialist_seats": [{
        "id": item.id, "code": item.code, "name": item.name,
        "parent_seat_slug": item.parent_seat_slug,
    } for item in rows]}


# Specialist seats are dynamic Level 3 records. The six Level 2 seats remain
# application-owned constants and are never mutated by these endpoints.
@router.get("/specialist-seats/register")
def specialist_seat_register(
    db: Session = Depends(get_db),
    _: User = Depends(require_chairperson),
) -> dict[str, object]:
    rows = db.scalars(select(SpecialistSeat).order_by(SpecialistSeat.created_at.asc(), SpecialistSeat.id.asc())).all()
    return {"specialist_seats": [{
        "id": item.id, "code": item.code, "name": item.name,
        "parent_seat_slug": item.parent_seat_slug, "status": item.status,
        "proposal_reason": item.proposal_reason, "decision_note": item.decision_note,
        "proposed_by_user_id": item.proposed_by_user_id,
        "approved_by_user_id": item.approved_by_user_id,
        "successor_seat_id": item.successor_seat_id,
        "created_at": item.created_at.isoformat(),
        "decided_at": item.decided_at.isoformat() if item.decided_at else None,
        "retired_at": item.retired_at.isoformat() if item.retired_at else None,
    } for item in rows]}


@router.post("/specialist-seats/proposals", status_code=status.HTTP_201_CREATED)
def propose_specialist_seat(
    payload: SpecialistSeatProposalCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    if payload.parent_seat_slug not in SEATS_BY_SLUG:
        raise HTTPException(status_code=422, detail="A specialist seat must belong to one of the six protected permanent seats.")
    if payload.code in SEATS_BY_SLUG:
        raise HTTPException(status_code=409, detail="A specialist code cannot reuse a protected permanent-seat identifier.")
    if db.scalar(select(SpecialistSeat).where(SpecialistSeat.code == payload.code)):
        raise HTTPException(status_code=409, detail="That specialist-seat code has already been used. Historical codes are never reused.")
    seat = SpecialistSeat(
        code=payload.code, name=payload.name, parent_seat_slug=payload.parent_seat_slug,
        status="proposed", proposal_reason=payload.rationale, proposed_by_user_id=user.id,
    )
    db.add(seat)
    db.flush()
    db.add(OrganisationRegisterEvent(
        event_type="specialist_seat_proposed", entity_type="specialist_seat",
        entity_id=str(seat.id), actor_user_id=user.id,
        event_payload=json.dumps({
            "code": seat.code, "name": seat.name,
            "parent_seat_slug": seat.parent_seat_slug, "rationale": seat.proposal_reason,
        }),
    ))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="That specialist-seat code is already registered.") from None
    return {"specialist_seat_id": seat.id, "status": seat.status,
            "message": "Specialist-seat proposal recorded. It has no authority or active status until the Chair approves it."}


@router.get("/specialist-seats/proposals")
def pending_specialist_seat_proposals(
    db: Session = Depends(get_db),
    _: User = Depends(require_chairperson),
) -> dict[str, object]:
    rows = db.scalars(select(SpecialistSeat).where(
        SpecialistSeat.status == "proposed"
    ).order_by(SpecialistSeat.created_at.asc(), SpecialistSeat.id.asc())).all()
    return {"proposals": [{
        "id": item.id, "code": item.code, "name": item.name,
        "parent_seat_slug": item.parent_seat_slug, "proposal_reason": item.proposal_reason,
        "proposed_by_user_id": item.proposed_by_user_id, "created_at": item.created_at.isoformat(),
    } for item in rows]}


@router.post("/specialist-seats/{seat_id}/decision")
def decide_specialist_seat_proposal(
    seat_id: int,
    payload: SpecialistSeatProposalDecision,
    db: Session = Depends(get_db),
    chair: User = Depends(require_chairperson),
) -> dict[str, object]:
    seat = db.get(SpecialistSeat, seat_id)
    if seat is None or seat.status != "proposed":
        raise HTTPException(status_code=404, detail="Pending specialist-seat proposal not found.")
    seat.approved_by_user_id = chair.id
    seat.decision_note = payload.note
    seat.decided_at = datetime.now(timezone.utc)
    if payload.decision == "approve":
        seat.status = "active"
        event_type = "specialist_seat_approved"
    else:
        seat.status = "rejected"
        event_type = "specialist_seat_rejected"
    db.add(OrganisationRegisterEvent(
        event_type=event_type, entity_type="specialist_seat",
        entity_id=str(seat.id), actor_user_id=chair.id,
        event_payload=json.dumps({
            "code": seat.code, "name": seat.name,
            "parent_seat_slug": seat.parent_seat_slug,
            "decision": payload.decision, "note": payload.note,
        }),
    ))
    db.commit()
    return {"specialist_seat_id": seat.id, "status": seat.status,
            "message": "Central specialist-seat decision recorded in the organisational register."}


@router.post("/specialist-seats/{seat_id}/changes", status_code=status.HTTP_201_CREATED)
def propose_specialist_seat_change(
    seat_id: int,
    payload: SpecialistSeatChangeCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    seat = db.get(SpecialistSeat, seat_id)
    if seat is None or seat.status != "active":
        raise HTTPException(status_code=404, detail="Only an active specialist seat can be changed.")
    pending = db.scalar(select(SpecialistSeatChangeProposal).where(
        SpecialistSeatChangeProposal.specialist_seat_id == seat.id,
        SpecialistSeatChangeProposal.status == "pending",
    ))
    if pending:
        raise HTTPException(status_code=409, detail="A change proposal is already awaiting a central decision for this seat.")
    if payload.action == "rename" and not payload.requested_name:
        raise HTTPException(status_code=422, detail="A proposed new name is required for a rename.")
    if payload.action != "rename" and payload.requested_name:
        raise HTTPException(status_code=422, detail="A new name is only valid for a rename proposal.")
    successor = None
    if payload.action == "merge":
        if not payload.successor_seat_id:
            raise HTTPException(status_code=422, detail="Select an active successor specialist seat for a merge.")
        successor = db.get(SpecialistSeat, payload.successor_seat_id)
        if successor is None or successor.status != "active" or successor.id == seat.id:
            raise HTTPException(status_code=422, detail="The merge target must be a different active specialist seat.")
        if successor.parent_seat_slug != seat.parent_seat_slug:
            raise HTTPException(status_code=422, detail="A merge must remain within the same protected parent seat.")
    elif payload.successor_seat_id is not None:
        raise HTTPException(status_code=422, detail="A successor seat is only valid for a merge.")
    proposal = SpecialistSeatChangeProposal(
        specialist_seat_id=seat.id, action=payload.action,
        requested_name=payload.requested_name, successor_seat_id=payload.successor_seat_id,
        rationale=payload.rationale, proposed_by_user_id=user.id, status="pending",
    )
    db.add(proposal)
    db.flush()
    db.add(OrganisationRegisterEvent(
        event_type=f"specialist_seat_{payload.action}_proposed",
        entity_type="specialist_seat_change_proposal", entity_id=str(proposal.id),
        actor_user_id=user.id,
        event_payload=json.dumps({
            "specialist_seat_id": seat.id, "action": payload.action,
            "requested_name": payload.requested_name,
            "successor_seat_id": payload.successor_seat_id, "rationale": payload.rationale,
        }),
    ))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="A pending change proposal already exists for this specialist seat.") from None
    return {"proposal_id": proposal.id, "status": proposal.status,
            "message": "Change proposal recorded. The existing specialist seat remains unchanged until central approval."}


@router.get("/specialist-seat-changes/pending")
def pending_specialist_seat_changes(
    db: Session = Depends(get_db),
    _: User = Depends(require_chairperson),
) -> dict[str, object]:
    rows = db.scalars(select(SpecialistSeatChangeProposal).where(
        SpecialistSeatChangeProposal.status == "pending"
    ).order_by(SpecialistSeatChangeProposal.created_at.asc(), SpecialistSeatChangeProposal.id.asc())).all()
    return {"proposals": [{
        "id": item.id, "specialist_seat_id": item.specialist_seat_id,
        "action": item.action, "requested_name": item.requested_name,
        "successor_seat_id": item.successor_seat_id, "rationale": item.rationale,
        "proposed_by_user_id": item.proposed_by_user_id, "created_at": item.created_at.isoformat(),
    } for item in rows]}


@router.post("/specialist-seat-changes/{proposal_id}/decision")
def decide_specialist_seat_change(
    proposal_id: int,
    payload: SpecialistSeatChangeDecision,
    db: Session = Depends(get_db),
    chair: User = Depends(require_chairperson),
) -> dict[str, object]:
    proposal = db.get(SpecialistSeatChangeProposal, proposal_id)
    if proposal is None or proposal.status != "pending":
        raise HTTPException(status_code=404, detail="Pending specialist-seat change proposal not found.")
    seat = db.get(SpecialistSeat, proposal.specialist_seat_id)
    if seat is None or seat.status != "active":
        raise HTTPException(status_code=409, detail="The target specialist seat is no longer active.")
    proposal.status = "approved" if payload.decision == "approve" else "rejected"
    proposal.reviewed_by_user_id = chair.id
    proposal.decision_note = payload.note
    proposal.decided_at = datetime.now(timezone.utc)
    event_type = f"specialist_seat_{proposal.action}_{proposal.status}"
    event_payload = {
        "specialist_seat_id": seat.id, "code": seat.code,
        "action": proposal.action, "decision": payload.decision,
        "decision_note": payload.note, "rationale": proposal.rationale,
    }
    if payload.decision == "approve":
        if proposal.action == "rename":
            seat.name = proposal.requested_name or seat.name
            event_payload["new_name"] = seat.name
        elif proposal.action == "merge":
            successor = db.get(SpecialistSeat, proposal.successor_seat_id) if proposal.successor_seat_id else None
            if successor is None or successor.status != "active" or successor.id == seat.id:
                raise HTTPException(status_code=409, detail="The proposed merge target is no longer active.")
            if successor.parent_seat_slug != seat.parent_seat_slug:
                raise HTTPException(status_code=409, detail="The merge target no longer belongs to the same parent seat.")
            seat.status = "merged"
            seat.successor_seat_id = successor.id
            seat.retired_at = datetime.now(timezone.utc)
            event_payload["successor_seat_id"] = successor.id
        elif proposal.action == "retire":
            seat.status = "retired"
            seat.retired_at = datetime.now(timezone.utc)
    db.add(OrganisationRegisterEvent(
        event_type=event_type, entity_type="specialist_seat",
        entity_id=str(seat.id), actor_user_id=chair.id,
        event_payload=json.dumps(event_payload),
    ))
    db.commit()
    return {"proposal_id": proposal.id, "specialist_seat_id": seat.id,
            "proposal_status": proposal.status, "seat_status": seat.status,
            "successor_seat_id": seat.successor_seat_id,
            "message": "Specialist-seat change decision recorded. Historical seat and report references are retained."}




# Mandates define a seat's approved remit. They do not grant application
# permissions; those require a separate, explicit authority design.
def _mandate_payload(mandate: SpecialistSeatMandate) -> dict[str, object]:
    return {
        "id": mandate.id,
        "specialist_seat_id": mandate.specialist_seat_id,
        "version": mandate.version,
        "title": mandate.title,
        "purpose": mandate.purpose,
        "responsibilities": mandate.responsibilities,
        "expected_outputs": mandate.expected_outputs,
        "reporting_requirements": mandate.reporting_requirements,
        "authority_boundaries": mandate.authority_boundaries,
        "working_interfaces": mandate.working_interfaces,
        "success_measures": mandate.success_measures,
        "status": mandate.status,
        "proposed_by_user_id": mandate.proposed_by_user_id,
        "reviewed_by_user_id": mandate.reviewed_by_user_id,
        "decision_note": mandate.decision_note,
        "created_at": mandate.created_at.isoformat(),
        "decided_at": mandate.decided_at.isoformat() if mandate.decided_at else None,
    }


@router.get("/specialist-seat-mandates")
def list_specialist_seat_mandates(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict[str, object]:
    rows = db.scalars(
        select(SpecialistSeatMandate)
        .where(SpecialistSeatMandate.status == "active")
        .order_by(SpecialistSeatMandate.specialist_seat_id.asc())
    ).all()
    return {"mandates": [_mandate_payload(row) for row in rows]}


@router.get("/specialist-seat-mandates/pending")
def pending_specialist_seat_mandates(
    db: Session = Depends(get_db),
    _: User = Depends(require_chairperson),
) -> dict[str, object]:
    rows = db.scalars(
        select(SpecialistSeatMandate)
        .where(SpecialistSeatMandate.status == "proposed")
        .order_by(SpecialistSeatMandate.created_at.asc(), SpecialistSeatMandate.id.asc())
        .limit(500)
    ).all()
    return {"mandates": [_mandate_payload(row) for row in rows]}


@router.get("/specialist-seat-mandates/register")
def specialist_seat_mandate_register(
    db: Session = Depends(get_db),
    _: User = Depends(require_chairperson),
) -> dict[str, object]:
    rows = db.scalars(
        select(SpecialistSeatMandate)
        .order_by(SpecialistSeatMandate.specialist_seat_id.asc(),
                  SpecialistSeatMandate.version.desc())
        .limit(2000)
    ).all()
    return {"mandates": [_mandate_payload(row) for row in rows]}


@router.post("/specialist-seats/{seat_id}/mandates", status_code=status.HTTP_201_CREATED)
def propose_specialist_seat_mandate(
    seat_id: int,
    payload: SpecialistSeatMandateCreate,
    db: Session = Depends(get_db),
    proposer: User = Depends(get_current_user),
) -> dict[str, object]:
    seat = db.get(SpecialistSeat, seat_id)
    if seat is None:
        raise HTTPException(status_code=404, detail="Specialist seat not found.")
    if seat.status != "active":
        raise HTTPException(status_code=409, detail="Only an active specialist seat can receive a mandate proposal.")
    pending = db.scalar(select(SpecialistSeatMandate).where(
        SpecialistSeatMandate.specialist_seat_id == seat.id,
        SpecialistSeatMandate.status == "proposed",
    ))
    if pending:
        raise HTTPException(status_code=409, detail="A mandate proposal is already pending for this specialist seat.")
    latest = db.scalar(
        select(SpecialistSeatMandate)
        .where(SpecialistSeatMandate.specialist_seat_id == seat.id)
        .order_by(SpecialistSeatMandate.version.desc())
        .limit(1)
    )
    mandate = SpecialistSeatMandate(
        specialist_seat_id=seat.id,
        version=(latest.version + 1) if latest else 1,
        title=payload.title,
        purpose=payload.purpose,
        responsibilities=payload.responsibilities,
        expected_outputs=payload.expected_outputs,
        reporting_requirements=payload.reporting_requirements,
        authority_boundaries=payload.authority_boundaries,
        working_interfaces=payload.working_interfaces,
        success_measures=payload.success_measures,
        proposed_by_user_id=proposer.id,
        status="proposed",
    )
    db.add(mandate)
    try:
        db.flush()
        db.add(OrganisationRegisterEvent(
            event_type="specialist_seat_mandate_proposed",
            entity_type="specialist_seat_mandate",
            entity_id=str(mandate.id),
            actor_user_id=proposer.id,
            event_payload=json.dumps({
                "specialist_seat_id": seat.id,
                "version": mandate.version,
                "title": mandate.title,
                "status": "proposed",
                "permissions_granted": False,
            }),
        ))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A mandate proposal or version change was recorded concurrently. Refresh the register.",
        ) from None
    return {"mandate": _mandate_payload(mandate), "message": "Mandate proposal recorded for central review. No new permissions were granted."}


@router.post("/specialist-seat-mandates/{mandate_id}/decision")
def decide_specialist_seat_mandate(
    mandate_id: int,
    payload: SpecialistSeatMandateDecision,
    db: Session = Depends(get_db),
    chair: User = Depends(require_chairperson),
) -> dict[str, object]:
    mandate = db.get(SpecialistSeatMandate, mandate_id)
    if mandate is None or mandate.status != "proposed":
        raise HTTPException(status_code=404, detail="Pending specialist-seat mandate not found.")
    seat = db.get(SpecialistSeat, mandate.specialist_seat_id)
    if seat is None or seat.status != "active":
        raise HTTPException(status_code=409, detail="The specialist seat is no longer active; mandate cannot be approved.")
    if payload.decision == "approve":
        active = db.scalar(select(SpecialistSeatMandate).where(
            SpecialistSeatMandate.specialist_seat_id == seat.id,
            SpecialistSeatMandate.status == "active",
        ))
        if active:
            active.status = "superseded"
    mandate.status = "active" if payload.decision == "approve" else "rejected"
    mandate.reviewed_by_user_id = chair.id
    mandate.decision_note = payload.note
    mandate.decided_at = datetime.now(timezone.utc)
    db.add(OrganisationRegisterEvent(
        event_type=("specialist_seat_mandate_approved" if payload.decision == "approve" else "specialist_seat_mandate_rejected"),
        entity_type="specialist_seat_mandate",
        entity_id=str(mandate.id),
        actor_user_id=chair.id,
        event_payload=json.dumps({
            "specialist_seat_id": seat.id,
            "version": mandate.version,
            "decision": payload.decision,
            "decision_note": payload.note,
            "permissions_granted": False,
        }),
    ))
    db.commit()
    return {
        "mandate": _mandate_payload(mandate),
        "message": "Mandate decision recorded. Approval defines the documented remit only; it does not automatically grant software permissions.",
    }


# Specialist-seat appointments are subordinate appointments only. They do not
# create permanent Council standing, Council-wide voting rights or Chair powers.
@router.get("/specialist-seat-appointments/mine")
def my_specialist_appointments(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, object]:
    rows = db.execute(
        select(SpecialistSeatAppointment, SpecialistSeat)
        .join(SpecialistSeat, SpecialistSeat.id == SpecialistSeatAppointment.specialist_seat_id)
        .where(
            SpecialistSeatAppointment.user_id == user.id,
            SpecialistSeatAppointment.status == "active",
        )
        .order_by(SpecialistSeatAppointment.appointed_at.desc())
    ).all()
    return {"appointments": [{
        "appointment_id": appointment.id,
        "specialist_seat_id": seat.id,
        "code": seat.code,
        "name": seat.name,
        "parent_seat_slug": seat.parent_seat_slug,
        "appointed_at": appointment.appointed_at.isoformat(),
    } for appointment, seat in rows]}


@router.get("/specialist-seat-appointments/eligible-members")
def eligible_specialist_appointment_members(
    db: Session = Depends(get_db),
    _: User = Depends(require_chairperson),
) -> dict[str, object]:
    chair = db.get(ChairpersonAuthority, 1)
    rows = db.scalars(
        select(User)
        .where(User.status == "member", User.standing == "high_council")
        .order_by(User.full_name.asc(), User.id.asc())
        .limit(500)
    ).all()
    return {"members": [{
        "id": member.id,
        "full_name": member.full_name,
        "email": member.email,
        "has_desktop": member.has_desktop,
        "is_chairperson": bool(chair and chair.user_id == member.id),
    } for member in rows if not chair or member.id != chair.user_id]}


@router.get("/specialist-seat-appointments/register")
def specialist_appointment_register(
    db: Session = Depends(get_db),
    _: User = Depends(require_chairperson),
) -> dict[str, object]:
    rows = db.execute(
        select(SpecialistSeatAppointment, SpecialistSeat, User)
        .join(SpecialistSeat, SpecialistSeat.id == SpecialistSeatAppointment.specialist_seat_id)
        .join(User, User.id == SpecialistSeatAppointment.user_id)
        .order_by(SpecialistSeatAppointment.appointed_at.desc(), SpecialistSeatAppointment.id.desc())
        .limit(1000)
    ).all()
    return {"appointments": [{
        "id": appointment.id,
        "specialist_seat_id": seat.id,
        "specialist_seat_name": seat.name,
        "specialist_seat_code": seat.code,
        "parent_seat_slug": seat.parent_seat_slug,
        "user_id": member.id,
        "member_name": member.full_name,
        "member_email": member.email,
        "status": appointment.status,
        "appointment_reason": appointment.appointment_reason,
        "appointed_at": appointment.appointed_at.isoformat(),
        "appointed_by_user_id": appointment.appointed_by_user_id,
        "ended_at": appointment.ended_at.isoformat() if appointment.ended_at else None,
        "ended_by_user_id": appointment.ended_by_user_id,
        "end_reason": appointment.end_reason,
    } for appointment, seat, member in rows]}


@router.post("/specialist-seat-appointments", status_code=status.HTTP_201_CREATED)
def appoint_specialist_member(
    payload: SpecialistSeatAppointmentCreate,
    db: Session = Depends(get_db),
    chair: User = Depends(require_chairperson),
) -> dict[str, object]:
    seat = db.get(SpecialistSeat, payload.specialist_seat_id) if hasattr(payload, "specialist_seat_id") else None
    if seat is None:
        raise HTTPException(status_code=422, detail="A valid active specialist-seat ID is required.")
    if seat.status != "active":
        raise HTTPException(status_code=409, detail="Only an approved active specialist seat can be occupied.")

    pending_change = db.scalar(select(SpecialistSeatChangeProposal).where(
        SpecialistSeatChangeProposal.status == "pending",
        (
            (SpecialistSeatChangeProposal.specialist_seat_id == seat.id)
            | (SpecialistSeatChangeProposal.successor_seat_id == seat.id)
        ),
    ))
    if pending_change:
        raise HTTPException(status_code=409, detail="This specialist seat is subject to a pending structural change.")

    member = db.get(User, payload.user_id)
    if member is None:
        raise HTTPException(status_code=404, detail="Member account not found.")
    authority = db.get(ChairpersonAuthority, 1)
    if authority and authority.user_id == member.id:
        raise HTTPException(status_code=409, detail="The Chairperson cannot occupy a specialist seat.")
    if member.status != "member" or member.standing != "high_council":
        raise HTTPException(
            status_code=422,
            detail="Specialist appointments are currently limited to existing approved members. Applicants and observers are not eligible.",
        )

    occupied_seat = db.scalar(select(SpecialistSeatAppointment).where(
        SpecialistSeatAppointment.specialist_seat_id == seat.id,
        SpecialistSeatAppointment.status == "active",
    ))
    if occupied_seat:
        raise HTTPException(status_code=409, detail="This specialist seat already has an active appointee.")
    active_member_appointment = db.scalar(select(SpecialistSeatAppointment).where(
        SpecialistSeatAppointment.user_id == member.id,
        SpecialistSeatAppointment.status == "active",
    ))
    if active_member_appointment:
        raise HTTPException(status_code=409, detail="This member already holds an active specialist appointment.")

    appointment = SpecialistSeatAppointment(
        specialist_seat_id=seat.id,
        user_id=member.id,
        appointed_by_user_id=chair.id,
        appointment_reason=payload.reason,
        status="active",
    )
    db.add(appointment)
    try:
        db.flush()
        db.add(OrganisationRegisterEvent(
            event_type="specialist_seat_member_appointed",
            entity_type="specialist_seat_appointment",
            entity_id=str(appointment.id),
            actor_user_id=chair.id,
            event_payload=json.dumps({
                "specialist_seat_id": seat.id,
                "specialist_seat_code": seat.code,
                "user_id": member.id,
                "reason": payload.reason,
                "authority_scope": "specialist_seat_only",
            }),
        ))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="The specialist seat or member already has an active specialist appointment. Refresh the register.",
        ) from None
    return {
        "appointment_id": appointment.id,
        "specialist_seat_id": seat.id,
        "specialist_seat_name": seat.name,
        "user_id": member.id,
        "status": "active",
        "authority_scope": "specialist_seat_only",
        "message": "Specialist appointment recorded. It grants no permanent Council or Chair authority.",
    }


@router.post("/specialist-seat-appointments/{appointment_id}/vacate")
def vacate_specialist_appointment(
    appointment_id: int,
    payload: SpecialistSeatAppointmentEnd,
    db: Session = Depends(get_db),
    chair: User = Depends(require_chairperson),
) -> dict[str, object]:
    appointment = db.get(SpecialistSeatAppointment, appointment_id)
    if appointment is None or appointment.status != "active":
        raise HTTPException(status_code=404, detail="Active specialist-seat appointment not found.")
    appointment.status = "vacated"
    appointment.ended_at = datetime.now(timezone.utc)
    appointment.ended_by_user_id = chair.id
    appointment.end_reason = payload.reason
    db.add(OrganisationRegisterEvent(
        event_type="specialist_seat_member_vacated",
        entity_type="specialist_seat_appointment",
        entity_id=str(appointment.id),
        actor_user_id=chair.id,
        event_payload=json.dumps({
            "specialist_seat_id": appointment.specialist_seat_id,
            "user_id": appointment.user_id,
            "reason": payload.reason,
            "membership_status_unchanged": True,
        }),
    ))
    db.commit()
    return {
        "appointment_id": appointment.id,
        "status": "vacated",
        "message": "Specialist appointment ended. Membership and any permanent Council appointment remain unchanged.",
    }
