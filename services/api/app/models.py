from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("email_normalized", name="uq_users_email_normalized"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    email_normalized: Mapped[str] = mapped_column(String(320), nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    has_desktop: Mapped[bool] = mapped_column(Boolean, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="applicant")
    standing: Mapped[str] = mapped_column(String(24), nullable=False, default="applicant")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    sessions: Mapped[list["UserSession"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class UserSession(Base):
    __tablename__ = "user_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    user: Mapped[User] = relationship(back_populates="sessions")


class SpecialistSeat(Base):
    """Dynamic Level 3 seat; only a central approval workflow may activate it."""

    __tablename__ = "specialist_seats"
    __table_args__ = (UniqueConstraint("code", name="uq_specialist_seats_code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    parent_seat_slug: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="proposed")
    proposal_reason: Mapped[str] = mapped_column(Text, nullable=False)
    proposed_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    approved_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    decision_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    successor_seat_id: Mapped[int | None] = mapped_column(ForeignKey("specialist_seats.id"), nullable=True)


class SpecialistSeatChangeProposal(Base):
    """Chair-reviewed rename, merge or retirement request for an active specialist seat."""

    __tablename__ = "specialist_seat_change_proposals"
    __table_args__ = (
        Index(
            "uq_pending_specialist_seat_change",
            "specialist_seat_id",
            unique=True,
            sqlite_where=text("status = 'pending'"),
            postgresql_where=text("status = 'pending'"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    specialist_seat_id: Mapped[int] = mapped_column(ForeignKey("specialist_seats.id"), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(16), nullable=False)
    requested_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    successor_seat_id: Mapped[int | None] = mapped_column(ForeignKey("specialist_seats.id"), nullable=True)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    proposed_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    reviewed_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    decision_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class OrganisationRegisterEvent(Base):
    """Append-only application event describing a constitutional/organisational change."""

    __tablename__ = "organisation_register_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    event_payload: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class CouncilReportingCycle(Base):
    """Chair-controlled reporting window with an immutable closure snapshot."""

    __tablename__ = "council_reporting_cycles"
    __table_args__ = (UniqueConstraint("cycle_reference", name="uq_council_reporting_cycle_reference"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    cycle_reference: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    period_label: Mapped[str] = mapped_column(String(100), nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="open", index=True)
    created_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    closed_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closure_snapshot: Mapped[str | None] = mapped_column(Text, nullable=True)


class CouncilReportingCycleEvent(Base):
    """Append-only history for cycle creation and closure."""

    __tablename__ = "council_reporting_cycle_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    cycle_id: Mapped[int] = mapped_column(ForeignKey("council_reporting_cycles.id"), nullable=False, index=True)
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    event_payload: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class CouncilReport(Base):
    """Accepted structured member report; evidence references remain private."""

    __tablename__ = "council_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    submitter_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    permanent_seat_slug: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    specialist_seat_id: Mapped[int | None] = mapped_column(
        ForeignKey("specialist_seats.id"), nullable=True, index=True
    )
    cycle_reference: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    task_title: Mapped[str] = mapped_column(String(180), nullable=False)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    summary: Mapped[str] = mapped_column(String(500), nullable=False)
    details: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_reference: Mapped[str] = mapped_column(String(500), nullable=False)
    review_status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class CouncilBrief(Base):
    """Immutable, versioned Council briefing snapshot generated from accepted reports."""

    __tablename__ = "council_briefs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    brief_reference: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    reporting_period: Mapped[str] = mapped_column(String(80), nullable=False)
    source_report_ids: Mapped[str] = mapped_column(Text, nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="awaiting_approval")
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class MessageOutbox(Base):
    """Durable delivery intent; provider delivery is reconciled separately."""

    __tablename__ = "message_outbox"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    brief_id: Mapped[int] = mapped_column(ForeignKey("council_briefs.id"), nullable=False, index=True)
    channel: Mapped[str] = mapped_column(String(32), nullable=False, default="whatsapp")
    destination_key: Mapped[str] = mapped_column(String(160), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="awaiting_approval")
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    provider_message_id: Mapped[str | None] = mapped_column(String(160), nullable=True, index=True)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ChairpersonAuthority(Base):
    """Singleton authority record; row id 1 enforces exactly one active Chairperson."""

    __tablename__ = "chairperson_authority"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, nullable=False)
    appointed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class SeatAppointment(Base):
    """Historical appointment record for one of the six immutable permanent seats."""

    __tablename__ = "seat_appointments"
    __table_args__ = (
        Index(
            "uq_active_seat_appointment_seat",
            "seat_slug",
            unique=True,
            sqlite_where=text("status = 'active'"),
            postgresql_where=text("status = 'active'"),
        ),
        Index(
            "uq_active_seat_appointment_user",
            "user_id",
            unique=True,
            sqlite_where=text("status = 'active'"),
            postgresql_where=text("status = 'active'"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    seat_slug: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    appointed_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    appointment_reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    appointed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    end_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class CouncilReportReviewEvent(Base):
    """Append-only record of every central review decision for a submitted report."""

    __tablename__ = "council_report_review_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("council_reports.id"), nullable=False, index=True)
    reviewer_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class SpecialistSeatAppointment(Base):
    """Historical, narrowly scoped appointment to an approved Level 3 specialist seat."""

    __tablename__ = "specialist_seat_appointments"
    __table_args__ = (
        Index(
            "uq_active_specialist_appointment_seat",
            "specialist_seat_id",
            unique=True,
            sqlite_where=text("status = 'active'"),
            postgresql_where=text("status = 'active'"),
        ),
        Index(
            "uq_active_specialist_appointment_user",
            "user_id",
            unique=True,
            sqlite_where=text("status = 'active'"),
            postgresql_where=text("status = 'active'"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    specialist_seat_id: Mapped[int] = mapped_column(
        ForeignKey("specialist_seats.id"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    appointed_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    appointment_reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    appointed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    end_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class SpecialistSeatMandate(Base):
    """Versioned, centrally approved statement of a Level 3 specialist seat's remit."""

    __tablename__ = "specialist_seat_mandates"
    __table_args__ = (
        Index(
            "uq_active_specialist_seat_mandate",
            "specialist_seat_id",
            unique=True,
            sqlite_where=text("status = 'active'"),
            postgresql_where=text("status = 'active'"),
        ),
        Index(
            "uq_pending_specialist_seat_mandate",
            "specialist_seat_id",
            unique=True,
            sqlite_where=text("status = 'proposed'"),
            postgresql_where=text("status = 'proposed'"),
        ),
        UniqueConstraint("specialist_seat_id", "version", name="uq_specialist_mandate_version"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    specialist_seat_id: Mapped[int] = mapped_column(
        ForeignKey("specialist_seats.id"), nullable=False, index=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    purpose: Mapped[str] = mapped_column(Text, nullable=False)
    responsibilities: Mapped[str] = mapped_column(Text, nullable=False)
    expected_outputs: Mapped[str] = mapped_column(Text, nullable=False)
    reporting_requirements: Mapped[str] = mapped_column(Text, nullable=False)
    authority_boundaries: Mapped[str] = mapped_column(Text, nullable=False)
    working_interfaces: Mapped[str] = mapped_column(Text, nullable=False)
    success_measures: Mapped[str] = mapped_column(Text, nullable=False)
    proposed_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="proposed", index=True)
    reviewed_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    decision_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)



class SpecialistWorkAssignment(Base):
    """A Chair-issued deliverable tied to one active specialist appointment and mandate version."""

    __tablename__ = "specialist_work_assignments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    specialist_seat_id: Mapped[int] = mapped_column(ForeignKey("specialist_seats.id"), nullable=False, index=True)
    mandate_id: Mapped[int] = mapped_column(ForeignKey("specialist_seat_mandates.id"), nullable=False, index=True)
    cycle_reference: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    appointment_id: Mapped[int] = mapped_column(ForeignKey("specialist_seat_appointments.id"), nullable=False, index=True)
    assigned_to_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    assigned_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    objective: Mapped[str] = mapped_column(Text, nullable=False)
    deliverable: Mapped[str] = mapped_column(Text, nullable=False)
    acceptance_criteria: Mapped[str] = mapped_column(Text, nullable=False)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="assigned", index=True)
    progress_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    submission_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    evidence_references: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    decision_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class SpecialistWorkAssignmentEvent(Base):
    """Append-only audit history for assignment, progress, evidence and acceptance events."""

    __tablename__ = "specialist_work_assignment_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    assignment_id: Mapped[int] = mapped_column(ForeignKey("specialist_work_assignments.id"), nullable=False, index=True)
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    event_payload: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class GovernanceNotification(Base):
    """Idempotent in-app notification generated from recorded governance events."""

    __tablename__ = "governance_notifications"
    __table_args__ = (UniqueConstraint("idempotency_key", name="uq_governance_notification_idempotency"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    recipient_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    assignment_id: Mapped[int | None] = mapped_column(ForeignKey("specialist_work_assignments.id"), nullable=True, index=True)
    category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(180), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CouncilAutomationDigest(Base):
    """Immutable Chair-prepared snapshot for manual WhatsApp hand-off."""

    __tablename__ = "council_automation_digests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    digest_reference: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="prepared_not_sent")
    created_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class NotificationPreference(Base):
    """Per-user opt-in controls for supported in-app notification categories."""

    __tablename__ = "notification_preferences"
    __table_args__ = (
        UniqueConstraint("user_id", "category", name="uq_notification_preference_user_category"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    in_app_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class AutomationPolicy(Base):
    """Chair-controlled limits for the governance reminder and escalation evaluator."""

    __tablename__ = "automation_policies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    reminder_window_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=24)
    notify_chair_on_overdue: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notify_chair_on_blocked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class AutomationJobRun(Base):
    """Auditable execution record for every accepted scheduler/manual automation run."""

    __tablename__ = "automation_job_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_reference: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    trigger: Mapped[str] = mapped_column(String(24), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    summary_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)


class AutomationPolicyEvent(Base):
    """Append-only history of central automation-policy changes."""

    __tablename__ = "automation_policy_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    before_json: Mapped[str] = mapped_column(Text, nullable=False)
    after_json: Mapped[str] = mapped_column(Text, nullable=False)
    decision_note: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ResponsibilityRecord(Base):
    """Versioned obligation record; descriptive fields never confer application permissions."""

    __tablename__ = "responsibility_records"
    __table_args__ = (
        UniqueConstraint("reference", "version", name="uq_responsibility_reference_version"),
        Index("ix_responsibility_owner_status", "accountable_owner_user_id", "status"),
        Index("ix_responsibility_assignee_status", "assignee_user_id", "status"),
        Index("ix_responsibility_reviewer_status", "reviewer_user_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    reference: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    purpose: Mapped[str] = mapped_column(Text, nullable=False)
    organisational_level: Mapped[int] = mapped_column(Integer, nullable=False)
    responsibility_class: Mapped[str] = mapped_column(String(32), nullable=False)
    scope_description: Mapped[str] = mapped_column(Text, nullable=False)
    scope_reference: Mapped[str | None] = mapped_column(String(160), nullable=True)
    authority_basis_reference: Mapped[str] = mapped_column(String(160), nullable=False)
    parent_seat_slug: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    specialist_seat_id: Mapped[int | None] = mapped_column(ForeignKey("specialist_seats.id"), nullable=True, index=True)
    mandate_id: Mapped[int | None] = mapped_column(ForeignKey("specialist_seat_mandates.id"), nullable=True, index=True)
    accountable_owner_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    assignee_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    reviewer_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    proposed_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    approved_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    deliverable: Mapped[str] = mapped_column(Text, nullable=False)
    acceptance_criteria: Mapped[str] = mapped_column(Text, nullable=False)
    authority_boundaries: Mapped[str] = mapped_column(Text, nullable=False)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="proposed", index=True)
    progress_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    submission_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    evidence_references: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    decision_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class ResponsibilityEvent(Base):
    """Append-only lifecycle, ownership, submission and review history."""

    __tablename__ = "responsibility_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    responsibility_id: Mapped[int] = mapped_column(ForeignKey("responsibility_records.id"), nullable=False, index=True)
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    event_payload: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class OrganisationalUnit(Base):
    """Chair-approved Level 4 branch, unit or temporary project register entry."""

    __tablename__ = "organisational_units"
    __table_args__ = (UniqueConstraint("reference", name="uq_organisational_unit_reference"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    reference: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    unit_type: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    purpose: Mapped[str] = mapped_column(Text, nullable=False)
    scope_description: Mapped[str] = mapped_column(Text, nullable=False)
    parent_reference: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    parent_seat_slug: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    accountable_lead_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    review_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="proposed", index=True)
    proposed_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    approved_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    decision_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class OrganisationalUnitEvent(Base):
    """Append-only history of Level 4 structure decisions and lifecycle changes."""

    __tablename__ = "organisational_unit_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    unit_id: Mapped[int] = mapped_column(ForeignKey("organisational_units.id"), nullable=False, index=True)
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    event_payload: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ParticipationRecord(Base):
    """Level 5 participation relationship with explicit sponsor and narrow documentary scope."""

    __tablename__ = "participation_records"
    __table_args__ = (UniqueConstraint("reference", name="uq_participation_reference"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    reference: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    relationship_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    sponsor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    scope_reference: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    purpose: Mapped[str] = mapped_column(Text, nullable=False)
    access_scope: Mapped[str] = mapped_column(Text, nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="proposed", index=True)
    proposed_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    approved_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    decision_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class ParticipationEvent(Base):
    """Append-only history of Level 5 participation approvals and changes."""

    __tablename__ = "participation_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    participation_id: Mapped[int] = mapped_column(ForeignKey("participation_records.id"), nullable=False, index=True)
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    event_payload: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class FoundryAssignmentOutbox(Base):
    """Durable delivery queue for accepted Council responsibilities sent to Foundry."""

    __tablename__ = "foundry_assignment_outbox"
    __table_args__ = (
        UniqueConstraint("assignment_ref", name="uq_foundry_assignment_ref"),
        UniqueConstraint("responsibility_id", "responsibility_version", name="uq_foundry_responsibility_version"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    responsibility_id: Mapped[int] = mapped_column(ForeignKey("responsibility_records.id"), nullable=False, index=True)
    responsibility_version: Mapped[int] = mapped_column(Integer, nullable=False)
    assignment_ref: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending", index=True)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    external_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class FoundryIntegrationCursor(Base):
    """Single durable cursor for ordered Foundry event reconciliation."""

    __tablename__ = "foundry_integration_cursors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_event_sequence: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class FoundryIntegrationEvent(Base):
    """Idempotent audit record of execution events received from Foundry."""

    __tablename__ = "foundry_integration_events"
    __table_args__ = (UniqueConstraint("event_id", name="uq_foundry_integration_event_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    event_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    event_sequence: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    assignment_ref: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    responsibility_id: Mapped[int | None] = mapped_column(ForeignKey("responsibility_records.id"), nullable=True, index=True)
    responsibility_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
