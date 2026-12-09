from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, ValidationInfo, field_validator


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


class SpecialistSeatProposalCreate(BaseModel):
    code: str = Field(min_length=3, max_length=64)
    name: str = Field(min_length=3, max_length=120)
    parent_seat_slug: str = Field(min_length=2, max_length=64)
    rationale: str = Field(min_length=20, max_length=3000)

    @field_validator("code")
    @classmethod
    def valid_code(cls, value: str) -> str:
        import re
        cleaned = value.strip().lower()
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", cleaned):
            raise ValueError("Use a stable lowercase code with letters, numbers and hyphens.")
        return cleaned

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 3:
            raise ValueError("A specialist-seat name must contain at least three characters.")
        return cleaned

    @field_validator("rationale")
    @classmethod
    def clean_rationale(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 20:
            raise ValueError("Explain the capability gap and intended scope in at least 20 characters.")
        return cleaned

    @field_validator("parent_seat_slug")
    @classmethod
    def clean_parent(cls, value: str) -> str:
        return value.strip().lower()


class SpecialistSeatProposalDecision(BaseModel):
    decision: str
    note: str = Field(min_length=10, max_length=3000)

    @field_validator("decision")
    @classmethod
    def valid_decision(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in {"approve", "reject"}:
            raise ValueError("Decision must be approve or reject.")
        return cleaned

    @field_validator("note")
    @classmethod
    def clean_note(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 10:
            raise ValueError("Provide a meaningful decision note.")
        return cleaned


class SpecialistSeatChangeCreate(BaseModel):
    action: str
    requested_name: str | None = Field(default=None, min_length=3, max_length=120)
    successor_seat_id: int | None = Field(default=None, gt=0)
    rationale: str = Field(min_length=20, max_length=3000)

    @field_validator("action")
    @classmethod
    def valid_action(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in {"rename", "merge", "retire"}:
            raise ValueError("Action must be rename, merge or retire.")
        return cleaned

    @field_validator("requested_name")
    @classmethod
    def clean_requested_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(value.split())
        if len(cleaned) < 3:
            raise ValueError("A new specialist-seat name must contain at least three characters.")
        return cleaned

    @field_validator("rationale")
    @classmethod
    def clean_change_rationale(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 20:
            raise ValueError("Provide a meaningful change rationale of at least 20 characters.")
        return cleaned


class SpecialistSeatChangeDecision(BaseModel):
    decision: str
    note: str = Field(min_length=10, max_length=3000)

    @field_validator("decision")
    @classmethod
    def valid_decision(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in {"approve", "reject"}:
            raise ValueError("Decision must be approve or reject.")
        return cleaned

    @field_validator("note")
    @classmethod
    def clean_note(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 10:
            raise ValueError("Provide a meaningful decision note.")
        return cleaned


class SpecialistSeatAppointmentCreate(BaseModel):
    specialist_seat_id: int = Field(gt=0)
    user_id: int = Field(gt=0)
    reason: str = Field(min_length=20, max_length=3000)

    @field_validator("reason")
    @classmethod
    def clean_appointment_reason(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 20:
            raise ValueError("Provide a meaningful appointment reason of at least 20 characters.")
        return cleaned


class SpecialistSeatAppointmentEnd(BaseModel):
    reason: str = Field(min_length=10, max_length=3000)

    @field_validator("reason")
    @classmethod
    def clean_end_reason(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 10:
            raise ValueError("Provide a meaningful vacancy reason.")
        return cleaned


class SpecialistSeatMandateCreate(BaseModel):
    title: str = Field(min_length=5, max_length=160)
    purpose: str = Field(min_length=20, max_length=3000)
    responsibilities: str = Field(min_length=20, max_length=6000)
    expected_outputs: str = Field(min_length=20, max_length=6000)
    reporting_requirements: str = Field(min_length=10, max_length=3000)
    authority_boundaries: str = Field(min_length=20, max_length=4000)
    working_interfaces: str = Field(min_length=10, max_length=3000)
    success_measures: str = Field(min_length=20, max_length=4000)

    @field_validator(
        "title", "purpose", "responsibilities", "expected_outputs",
        "reporting_requirements", "authority_boundaries", "working_interfaces",
        "success_measures",
    )
    @classmethod
    def normalise_mandate_text(cls, value: str, info: ValidationInfo) -> str:
        cleaned = "\n".join(
            " ".join(line.split()) for line in value.splitlines() if line.strip()
        )
        minimums = {
            "title": 5, "purpose": 20, "responsibilities": 20,
            "expected_outputs": 20, "reporting_requirements": 10,
            "authority_boundaries": 20, "working_interfaces": 10,
            "success_measures": 20,
        }
        if len(cleaned) < minimums[info.field_name]:
            raise ValueError("Provide meaningful non-whitespace content for every mandate field.")
        return cleaned


class SpecialistSeatMandateDecision(BaseModel):
    decision: str
    note: str = Field(min_length=10, max_length=3000)

    @field_validator("decision")
    @classmethod
    def valid_mandate_decision(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in {"approve", "reject"}:
            raise ValueError("Decision must be approve or reject.")
        return cleaned

    @field_validator("note")
    @classmethod
    def clean_mandate_decision_note(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 10:
            raise ValueError("Provide a meaningful decision note.")
        return cleaned


class SpecialistWorkAssignmentCreate(BaseModel):
    specialist_seat_id: int = Field(gt=0)
    mandate_id: int = Field(gt=0)
    cycle_reference: str | None = Field(default=None, min_length=3, max_length=64)
    assigned_to_user_id: int = Field(gt=0)
    title: str = Field(min_length=5, max_length=180)
    objective: str = Field(min_length=20, max_length=4000)
    deliverable: str = Field(min_length=10, max_length=4000)
    acceptance_criteria: str = Field(min_length=20, max_length=5000)
    due_at: datetime | None = None

    @field_validator("title", "objective", "deliverable", "acceptance_criteria")
    @classmethod
    def clean_assignment_text(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("Assignment fields cannot be blank.")
        return cleaned


class SpecialistWorkUpdate(BaseModel):
    status: str
    note: str = Field(min_length=10, max_length=4000)
    evidence_references: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("status")
    @classmethod
    def valid_work_status(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in {"in_progress", "blocked", "submitted"}:
            raise ValueError("Status must be in_progress, blocked or submitted.")
        return cleaned

    @field_validator("note")
    @classmethod
    def clean_work_note(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 10:
            raise ValueError("Provide a meaningful work update.")
        return cleaned

    @field_validator("evidence_references")
    @classmethod
    def clean_evidence_references(cls, values: list[str]) -> list[str]:
        cleaned = list(dict.fromkeys(" ".join(value.split()) for value in values if value.strip()))
        if any(len(value) > 500 for value in cleaned):
            raise ValueError("Each evidence reference must be 500 characters or fewer.")
        return cleaned


class SpecialistWorkDecision(BaseModel):
    decision: str
    note: str = Field(min_length=10, max_length=4000)

    @field_validator("decision")
    @classmethod
    def valid_work_decision(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in {"accept", "request_changes", "cancel"}:
            raise ValueError("Decision must be accept, request_changes or cancel.")
        return cleaned

    @field_validator("note")
    @classmethod
    def clean_work_decision_note(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 10:
            raise ValueError("Provide a meaningful decision note.")
        return cleaned



class CouncilReportingCycleCreate(BaseModel):
    cycle_reference: str = Field(min_length=3, max_length=64)
    period_label: str = Field(min_length=2, max_length=100)
    starts_at: datetime
    ends_at: datetime

    @field_validator("cycle_reference", "period_label")
    @classmethod
    def clean_cycle_text(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("Cycle reference and period label cannot be blank.")
        return cleaned

    @field_validator("starts_at", "ends_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Cycle dates must include a timezone offset.")
        return value


class CouncilReportingCycleClose(BaseModel):
    note: str = Field(min_length=10, max_length=2000)

    @field_validator("note")
    @classmethod
    def clean_close_note(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 10:
            raise ValueError("Provide a meaningful cycle closure note.")
        return cleaned


class ResponsibilityProposalCreate(BaseModel):
    reference: str = Field(min_length=4, max_length=80)
    title: str = Field(min_length=5, max_length=180)
    purpose: str = Field(min_length=20, max_length=3000)
    organisational_level: int = Field(ge=1, le=5)
    responsibility_class: str = Field(min_length=3, max_length=32)
    scope_description: str = Field(min_length=20, max_length=4000)
    scope_reference: str | None = Field(default=None, max_length=160)
    authority_basis_reference: str = Field(min_length=3, max_length=160)
    parent_seat_slug: str | None = Field(default=None, max_length=64)
    specialist_seat_id: int | None = Field(default=None, gt=0)
    mandate_id: int | None = Field(default=None, gt=0)
    accountable_owner_user_id: int = Field(gt=0)
    assignee_user_id: int = Field(gt=0)
    reviewer_user_id: int = Field(gt=0)
    deliverable: str = Field(min_length=10, max_length=4000)
    acceptance_criteria: str = Field(min_length=20, max_length=5000)
    authority_boundaries: str = Field(min_length=20, max_length=4000)
    due_at: datetime | None = None

    @field_validator("reference")
    @classmethod
    def clean_reference(cls, value: str) -> str:
        import re
        cleaned = value.strip().upper()
        if not re.fullmatch(r"[A-Z0-9]+(?:-[A-Z0-9]+)*", cleaned):
            raise ValueError("Use a stable reference containing letters, numbers and hyphens.")
        return cleaned

    @field_validator("responsibility_class")
    @classmethod
    def valid_responsibility_class(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in {"central", "permanent_seat", "specialist", "branch", "unit", "project", "contributor"}:
            raise ValueError("Unsupported responsibility class.")
        return cleaned

    @field_validator(
        "title", "purpose", "scope_description", "authority_basis_reference",
        "deliverable", "acceptance_criteria", "authority_boundaries",
    )
    @classmethod
    def clean_responsibility_text(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("Responsibility fields cannot be blank.")
        return cleaned

    @field_validator("due_at")
    @classmethod
    def require_due_timezone(cls, value: datetime | None) -> datetime | None:
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("Due date must include a timezone offset.")
        return value


class ResponsibilityWorkUpdate(BaseModel):
    status: str
    note: str = Field(min_length=10, max_length=4000)
    evidence_references: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("status")
    @classmethod
    def valid_responsibility_update_status(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in {"in_progress", "blocked", "submitted"}:
            raise ValueError("Status must be in_progress, blocked or submitted.")
        return cleaned

    @field_validator("note")
    @classmethod
    def clean_responsibility_update_note(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 10:
            raise ValueError("Provide a meaningful work update.")
        return cleaned

    @field_validator("evidence_references")
    @classmethod
    def clean_responsibility_evidence(cls, values: list[str]) -> list[str]:
        cleaned = list(dict.fromkeys(" ".join(value.split()) for value in values if value.strip()))
        if any(len(value) > 500 for value in cleaned):
            raise ValueError("Each evidence reference must be 500 characters or fewer.")
        return cleaned


class ResponsibilityReviewDecision(BaseModel):
    decision: str
    note: str = Field(min_length=10, max_length=4000)

    @field_validator("decision")
    @classmethod
    def valid_responsibility_decision(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in {"accept", "request_changes", "cancel"}:
            raise ValueError("Decision must be accept, request_changes or cancel.")
        return cleaned

    @field_validator("note")
    @classmethod
    def clean_responsibility_decision_note(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 10:
            raise ValueError("Provide a meaningful decision note.")
        return cleaned


class ResponsibilityReassignment(BaseModel):
    accountable_owner_user_id: int = Field(gt=0)
    assignee_user_id: int = Field(gt=0)
    reviewer_user_id: int = Field(gt=0)
    scope_reference: str | None = Field(default=None, max_length=160)
    reason: str = Field(min_length=10, max_length=3000)

    @field_validator("reason")
    @classmethod
    def clean_reassignment_reason(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 10:
            raise ValueError("Provide a meaningful reason for reassignment.")
        return cleaned


class OrganisationalUnitCreate(BaseModel):
    reference: str = Field(min_length=4, max_length=80)
    unit_type: str
    name: str = Field(min_length=3, max_length=160)
    purpose: str = Field(min_length=20, max_length=3000)
    scope_description: str = Field(min_length=20, max_length=4000)
    parent_reference: str | None = Field(default=None, max_length=80)
    parent_seat_slug: str | None = Field(default=None, max_length=64)
    accountable_lead_user_id: int = Field(gt=0)
    starts_at: datetime
    review_at: datetime | None = None
    ends_at: datetime | None = None

    @field_validator("reference")
    @classmethod
    def clean_unit_reference(cls, value: str) -> str:
        import re
        cleaned = value.strip().upper()
        if not re.fullmatch(r"[A-Z0-9]+(?:-[A-Z0-9]+)*", cleaned):
            raise ValueError("Use a stable uppercase reference containing letters, numbers and hyphens.")
        return cleaned

    @field_validator("unit_type")
    @classmethod
    def valid_unit_type(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in {"branch", "unit", "project"}:
            raise ValueError("Unit type must be branch, unit or project.")
        return cleaned

    @field_validator("name", "purpose", "scope_description")
    @classmethod
    def clean_unit_text(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("Organisational unit fields cannot be blank.")
        return cleaned

    @field_validator("starts_at", "review_at", "ends_at")
    @classmethod
    def unit_dates_require_timezone(cls, value: datetime | None) -> datetime | None:
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("Organisational unit dates must include a timezone offset.")
        return value


class ParticipationRecordCreate(BaseModel):
    reference: str = Field(min_length=4, max_length=80)
    user_id: int = Field(gt=0)
    relationship_type: str
    sponsor_user_id: int = Field(gt=0)
    scope_reference: str | None = Field(default=None, max_length=80)
    purpose: str = Field(min_length=20, max_length=3000)
    access_scope: str = Field(min_length=10, max_length=2000)
    starts_at: datetime
    ends_at: datetime | None = None

    @field_validator("reference")
    @classmethod
    def clean_participation_reference(cls, value: str) -> str:
        import re
        cleaned = value.strip().upper()
        if not re.fullmatch(r"[A-Z0-9]+(?:-[A-Z0-9]+)*", cleaned):
            raise ValueError("Use a stable uppercase reference containing letters, numbers and hyphens.")
        return cleaned

    @field_validator("relationship_type")
    @classmethod
    def valid_relationship_type(cls, value: str) -> str:
        cleaned = value.strip().lower()
        allowed = {
            "member", "professional_contributor", "volunteer", "researcher",
            "student_trainee", "external_specialist_partner", "observer",
        }
        if cleaned not in allowed:
            raise ValueError("Unsupported participation relationship type.")
        return cleaned

    @field_validator("purpose", "access_scope")
    @classmethod
    def clean_participation_text(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("Participation purpose and access scope cannot be blank.")
        return cleaned

    @field_validator("starts_at", "ends_at")
    @classmethod
    def participation_dates_require_timezone(cls, value: datetime | None) -> datetime | None:
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("Participation dates must include a timezone offset.")
        return value


class OrganisationalRegisterDecision(BaseModel):
    note: str = Field(min_length=10, max_length=3000)

    @field_validator("note")
    @classmethod
    def clean_register_decision_note(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 10:
            raise ValueError("Provide a meaningful decision or lifecycle note.")
        return cleaned
