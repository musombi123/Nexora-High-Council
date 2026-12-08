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
    User,
)
from app.routes.auth import get_current_user
from app.schemas import SeatAppointmentCreate, SeatVacateRequest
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
