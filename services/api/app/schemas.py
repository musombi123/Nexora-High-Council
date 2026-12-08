from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class SignupRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    has_desktop: bool

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise ValueError("Enter your full name.")
        return cleaned


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    has_desktop: bool
    status: str
    standing: str

    model_config = ConfigDict(from_attributes=True)


class CouncilReportCreate(BaseModel):
    cycle_reference: str | None = Field(default=None, max_length=64)
    task_title: str = Field(min_length=3, max_length=180)
    outcome: str
    summary: str = Field(min_length=3, max_length=500)
    details: str = Field(min_length=3, max_length=10000)
    evidence_reference: str = Field(min_length=3, max_length=500)

    @field_validator("outcome")
    @classmethod
    def valid_outcome(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in {"completed", "blocked", "needs_attention", "failed"}:
            raise ValueError("Outcome must be completed, blocked, needs_attention or failed.")
        return cleaned

    @field_validator("task_title", "summary", "details", "evidence_reference")
    @classmethod
    def clean_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("This field cannot be blank.")
        return cleaned




class SeatAppointmentCreate(BaseModel):
    user_id: int = Field(gt=0)
    seat_slug: str = Field(min_length=2, max_length=64)
    reason: str = Field(min_length=10, max_length=2000)

    @field_validator("seat_slug")
    @classmethod
    def clean_seat_slug(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not cleaned:
            raise ValueError("A permanent seat is required.")
        return cleaned

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 10:
            raise ValueError("Provide a meaningful appointment reason.")
        return cleaned


class SeatVacateRequest(BaseModel):
    reason: str = Field(min_length=10, max_length=2000)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 10:
            raise ValueError("Provide a meaningful reason for vacating the seat.")
        return cleaned


class CouncilReportReviewRequest(BaseModel):
    decision: str
    note: str = Field(min_length=10, max_length=3000)

    @field_validator("decision")
    @classmethod
    def valid_decision(cls, value: str) -> str:
        cleaned = value.strip().lower()
        allowed = {"accepted", "rejected", "correction_requested", "verified"}
        if cleaned not in allowed:
            raise ValueError("Decision must be accepted, rejected, correction_requested or verified.")
        return cleaned

    @field_validator("note")
    @classmethod
    def clean_note(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 10:
            raise ValueError("Provide a meaningful review note.")
        return cleaned


class CouncilBriefRequest(BaseModel):
    period_label: str = Field(min_length=2, max_length=80)
    cycle_reference: str | None = Field(default=None, max_length=64)
