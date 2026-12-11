import { FormEvent, useCallback, useEffect, useState } from "react";
import PublicWebsite from "./PublicWebsite";
import "./PublicWebsite.css";
import {
  Activity, ArrowUpRight, CheckCircle2, ClipboardCheck, ClipboardList, Crown, FileCheck2, FileText, Laptop,
  LogIn, LogOut, MessageCircle, RefreshCw, ShieldCheck, UserPlus, Users, XCircle,
} from "lucide-react";

type User = { id: number; full_name: string; email: string; has_desktop: boolean; status: string; standing: string };
type Seat = { number: number; slug: string; name: string; occupancy: null | { appointment_id: number; user_id: number; appointed_at: string } };
type Applicant = { id: number; full_name: string; email: string; has_desktop: boolean; status: string; created_at: string };
type Workspace = { user: User; isChair: boolean; chairEstablished: boolean; appointment: { id: number; seat_slug: string; seat_name: string; appointed_at: string } | null; seats: Seat[]; applicants: Applicant[] };
type ReviewReport = { id: number; task_title: string; outcome: string; summary: string; details: string; evidence_reference: string; review_status: string; submitted_at: string; seat_attribution: string; cycle_reference: string | null; submitter: { id: number; full_name: string; email: string } };
type CouncilBriefPreview = { id: number; brief_reference: string; report_count: number; source_report_ids: number[]; body: string; status: string; message: string };
type BriefApproval = { brief_reference: string; status: string; delivery_status: string; whatsapp_url: string; message: string };
type SpecialistSeatRecord = { id: number; code: string; name: string; parent_seat_slug: string; status: string; proposal_reason?: string; decision_note?: string | null; proposed_by_user_id?: number; approved_by_user_id?: number | null; successor_seat_id?: number | null };
type SpecialistSeatChange = { id: number; specialist_seat_id: number; action: string; requested_name: string | null; successor_seat_id: number | null; rationale: string; proposed_by_user_id: number };
type SpecialistAppointment = { id: number; specialist_seat_id: number; specialist_seat_name: string; specialist_seat_code: string; parent_seat_slug: string; user_id: number; member_name: string; member_email: string; status: string; appointment_reason: string; appointed_at: string; ended_at: string | null; end_reason: string | null };
type EligibleSpecialistMember = { id: number; full_name: string; email: string };
type SpecialistMandate = { id: number; specialist_seat_id: number; version: number; title: string; purpose: string; responsibilities: string; expected_outputs: string; reporting_requirements: string; authority_boundaries: string; working_interfaces: string; success_measures: string; status: string; decision_note: string | null; created_at: string };
type WorkAssignment = { id: number; specialist_seat_id: number; mandate_id: number; cycle_reference: string | null; assigned_to_user_id: number; title: string; objective: string; deliverable: string; acceptance_criteria: string; due_at: string | null; status: string; progress_note: string; submission_note: string; evidence_references: string[]; decision_note: string | null };
type WorkSeat = { id: number; code: string; name: string; parent_seat_slug: string };
type WorkAppointee = { specialist_seat_id: number; user_id: number; member_name: string; member_email: string; status: string };
type ReportingCycle = { id: number; cycle_reference: string; period_label: string; starts_at: string; ends_at: string; status: string; live_metrics?: Record<string, number>; closure_snapshot?: { metrics: Record<string, number>; closure_note: string; interpretation: string } | null };

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/+$/, "");

async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    credentials: "include",
    headers: { ...(options.body ? { "Content-Type": "application/json" } : {}), ...options.headers },
  });
  if (response.status === 204) return undefined as T;
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || "The request could not be completed.");
  return data as T;
}

function AuthPanel({ onAuthenticated }: { onAuthenticated: () => void }) {
  const [mode, setMode] = useState<"login" | "signup">("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [hasDesktop, setHasDesktop] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setNotice("");
    try {
      await api<User>(`/api/v1/auth/${mode}`, {
        method: "POST",
        body: JSON.stringify(mode === "signup"
          ? { full_name: name, email, password, has_desktop: hasDesktop }
          : { email, password }),
      });
      onAuthenticated();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Authentication failed."); }
    finally { setBusy(false); }
  }

  return <section className="auth-card">
    <div className="eyebrow">SECURE MEMBER ACCESS</div>
    <h2>{mode === "login" ? "Sign in to IDEVANCE" : "Create an applicant account"}</h2>
    <p>All new accounts enter as applicants. Governance privileges are assigned only by the server-authorised process.</p>
    <form className="report-form" onSubmit={submit}>
      {mode === "signup" && <label>Full name<input required minLength={2} maxLength={120} value={name} onChange={e => setName(e.target.value)} /></label>}
      <label>Email address<input type="email" required value={email} onChange={e => setEmail(e.target.value)} autoComplete="email" /></label>
      <label>Password<input type="password" required minLength={mode === "signup" ? 12 : 1} value={password} onChange={e => setPassword(e.target.value)} autoComplete={mode === "signup" ? "new-password" : "current-password"} /></label>
      {mode === "signup" && <label className="check-label"><input type="checkbox" checked={hasDesktop} onChange={e => setHasDesktop(e.target.checked)} /> I have access to a laptop or desktop computer</label>}
      <button className="primary-action" disabled={busy}>{busy ? "Please wait…" : mode === "login" ? "Sign in" : "Create applicant account"} <LogIn size={15} /></button>
    </form>
    {notice && <p className="report-notice" role="alert">{notice}</p>}
    <button className="text-action" onClick={() => { setMode(mode === "login" ? "signup" : "login"); setNotice(""); }}>
      {mode === "login" ? "New to IDEVANCE? Create an applicant account" : "Already registered? Sign in"}
    </button>
  </section>;
}

function ChairBootstrap({ onComplete }: { onComplete: () => void }) {
  const [token, setToken] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  async function bootstrap(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setNotice("");
    try {
      await api("/api/v1/governance/bootstrap-chair", { method: "POST", headers: { "X-Chair-Bootstrap-Token": token } });
      setToken(""); onComplete();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Chairperson setup failed."); }
    finally { setBusy(false); }
  }
  return <section className="panel-card bootstrap-card">
    <div className="eyebrow">INITIAL CONSTITUTIONAL SETUP</div><h2>Establish the first Chairperson</h2>
    <p>This one-time action requires the environment secret configured by the system operator. The server enforces one Chairperson only. Remove the secret from the environment after successful setup.</p>
    <form className="inline-form" onSubmit={bootstrap}>
      <input type="password" required value={token} onChange={e => setToken(e.target.value)} placeholder="One-time Chair bootstrap secret" />
      <button className="primary-action" disabled={busy}>{busy ? "Establishing…" : "Establish Chairperson"}</button>
    </form>
    {notice && <p className="report-notice" role="alert">{notice}</p>}
  </section>;
}

function ChairCommand({ workspace, reload }: { workspace: Workspace; reload: () => void }) {
  const [selectedApplicant, setSelectedApplicant] = useState("");
  const [selectedSeat, setSelectedSeat] = useState("");
  const [reason, setReason] = useState("");
  const [vacateReason, setVacateReason] = useState<Record<number, string>>({});
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");

  async function appoint(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setNotice("");
    try {
      await api("/api/v1/governance/appointments", { method: "POST", body: JSON.stringify({
        user_id: Number(selectedApplicant), seat_slug: selectedSeat, reason,
      }) });
      setSelectedApplicant(""); setSelectedSeat(""); setReason("");
      setNotice("Appointment recorded in the organisational register."); reload();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Appointment failed."); }
    finally { setBusy(false); }
  }

  async function vacate(seat: Seat) {
    if (!seat.occupancy) return;
    const why = (vacateReason[seat.occupancy.appointment_id] || "").trim();
    if (why.length < 10) { setNotice("Enter a meaningful reason (at least 10 characters) before vacating a seat."); return; }
    setBusy(true); setNotice("");
    try {
      await api(`/api/v1/governance/appointments/${seat.occupancy.appointment_id}/vacate`, {
        method: "POST", body: JSON.stringify({ reason: why }),
      });
      setVacateReason(current => ({ ...current, [seat.occupancy!.appointment_id]: "" }));
      setNotice(`${seat.name} vacancy recorded. Historical appointment retained.`); reload();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Vacancy action failed."); }
    finally { setBusy(false); }
  }

  const occupied = workspace.seats.filter(seat => seat.occupancy).length;
  return <section className="chair-workspace" id="command-overview">
    <div className="chair-banner"><div><div className="eyebrow">AUTHORISED GOVERNANCE</div><h2><Crown size={20} /> Chairperson Command Centre</h2><p>Signed in as {workspace.user.full_name}. All appointment decisions are validated and recorded by the API.</p></div><span className="authority-pill"><ShieldCheck size={14} /> Chair authority active</span></div>
    <div className="metric-grid compact-metrics">
      <article className="metric-card"><span>Protected seats</span><strong>06</strong><small>Permanent structure</small></article>
      <article className="metric-card"><span>Occupied</span><strong>{occupied}</strong><small>Active appointments</small></article>
      <article className="metric-card"><span>Vacancies</span><strong>{6 - occupied}</strong><small>Seats available</small></article>
      <article className="metric-card"><span>Applicants</span><strong>{workspace.applicants.length}</strong><small>Directory result (max 200)</small></article>
    </div>
    <div className="section-heading"><div><div className="eyebrow">PERMANENT SEAT REGISTER</div><h2>Six protected Council seats</h2><p>One active occupant per seat; historical appointments remain in the register.</p></div><button className="quiet-button" onClick={reload}><RefreshCw size={14} /> Refresh register</button></div>
    <div className="seat-grid live-seat-grid" id="structure">
      {workspace.seats.map(seat => <article className="seat-card" key={seat.slug}>
        <div className="seat-card-top"><span className="seat-number">SEAT {String(seat.number).padStart(2, "0")}</span><span className={seat.occupancy ? "occupied" : "vacancy"}><i /> {seat.occupancy ? "Occupied" : "Vacant"}</span></div>
        <h3>{seat.name}</h3>
        {seat.occupancy ? <><p>Appointment #{seat.occupancy.appointment_id} · Member ID {seat.occupancy.user_id}</p><label className="vacate-label">Reason for vacancy<input value={vacateReason[seat.occupancy.appointment_id] || ""} onChange={e => setVacateReason(v => ({ ...v, [seat.occupancy!.appointment_id]: e.target.value }))} placeholder="Record the decision basis" /></label><button className="danger-action" disabled={busy} onClick={() => vacate(seat)}><XCircle size={14} /> Record vacancy</button></> : <p>Available for an eligible applicant.</p>}
        <div className="seat-card-footer"><span>Protected permanent seat</span></div>
      </article>)}
    </div>
    <section className="panel-card appointment-panel">
      <div className="panel-title"><div><div className="eyebrow">APPOINTMENT AUTHORITY</div><h2>Appoint an applicant</h2></div><UserPlus size={20} /></div>
      <p>Only applicant accounts are listed. Technical seats require declared laptop or desktop access; the API enforces this independently.</p>
      <form className="report-form" onSubmit={appoint}>
        <label>Applicant<select required value={selectedApplicant} onChange={e => setSelectedApplicant(e.target.value)}><option value="">Select an applicant</option>{workspace.applicants.map(person => <option key={person.id} value={person.id}>{person.full_name} · {person.email} · {person.has_desktop ? "Desktop access" : "No desktop"}</option>)}</select></label>
        <label>Permanent seat<select required value={selectedSeat} onChange={e => setSelectedSeat(e.target.value)}><option value="">Select a vacant seat</option>{workspace.seats.filter(seat => !seat.occupancy).map(seat => <option key={seat.slug} value={seat.slug}>{seat.name}</option>)}</select></label>
        <label>Appointment reason<textarea required minLength={10} maxLength={2000} rows={3} value={reason} onChange={e => setReason(e.target.value)} placeholder="Document the basis for this appointment…" /></label>
        <button className="primary-action" disabled={busy || !workspace.applicants.length || !workspace.seats.some(s => !s.occupancy)}>Record appointment <CheckCircle2 size={15} /></button>
      </form>
      {!workspace.applicants.length && <p className="empty-inline">No applicant accounts are currently available for appointment.</p>}
      {notice && <p className="report-notice" role="status">{notice}</p>}
    </section>
    <section className="panel-card applicant-panel">
      <div className="panel-title"><div><div className="eyebrow">MEMBERSHIP INTAKE</div><h2>Applicant directory</h2></div><Users size={20} /></div>
      {workspace.applicants.length ? <div className="applicant-list">{workspace.applicants.map(person => <div className="applicant-row" key={person.id}><div><strong>{person.full_name}</strong><span>{person.email}</span></div><span className={person.has_desktop ? "device-ok" : "device-missing"}><Laptop size={13} /> {person.has_desktop ? "Desktop access" : "No desktop"}</span><small>Applicant #{person.id}</small></div>)}</div> : <p className="empty-inline">No pending applicants in the directory.</p>}
    </section>
    <SpecialistSeatGovernance isChair seats={workspace.seats} />
    <ChairReviewPanel />
  </section>;
}

function SpecialistSeatGovernance({ isChair, seats }: { isChair: boolean; seats: Seat[] }) {
  const [activeSeats, setActiveSeats] = useState<SpecialistSeatRecord[]>([]);
  const [register, setRegister] = useState<SpecialistSeatRecord[]>([]);
  const [creationQueue, setCreationQueue] = useState<SpecialistSeatRecord[]>([]);
  const [changeQueue, setChangeQueue] = useState<SpecialistSeatChange[]>([]);
  const [specialistAppointments, setSpecialistAppointments] = useState<SpecialistAppointment[]>([]);
  const [eligibleMembers, setEligibleMembers] = useState<EligibleSpecialistMember[]>([]);
  const [mySpecialistAppointments, setMySpecialistAppointments] = useState<Array<{ appointment_id: number; name: string; code: string; parent_seat_slug: string; appointed_at: string }>>([]);
  const [appointmentSeatId, setAppointmentSeatId] = useState("");
  const [appointmentUserId, setAppointmentUserId] = useState("");
  const [appointmentReason, setAppointmentReason] = useState("");
  const [vacancyReasons, setVacancyReasons] = useState<Record<number, string>>({});
  const [activeMandates, setActiveMandates] = useState<SpecialistMandate[]>([]);
  const [pendingMandates, setPendingMandates] = useState<SpecialistMandate[]>([]);
  const [mandateSeatId, setMandateSeatId] = useState("");
  const [mandateDraft, setMandateDraft] = useState({
    title: "", purpose: "", responsibilities: "", expected_outputs: "",
    reporting_requirements: "", authority_boundaries: "", working_interfaces: "", success_measures: "",
  });

  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [parent, setParent] = useState(seats[0]?.slug || "");
  const [proposalReason, setProposalReason] = useState("");
  const [targetId, setTargetId] = useState("");
  const [action, setAction] = useState<"rename" | "merge" | "retire">("rename");
  const [requestedName, setRequestedName] = useState("");
  const [successorId, setSuccessorId] = useState("");
  const [changeReason, setChangeReason] = useState("");
  const [decisionNotes, setDecisionNotes] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    try {
      const active = await api<{ specialist_seats: SpecialistSeatRecord[] }>("/api/v1/governance/specialist-seats");
      setActiveSeats(active.specialist_seats);
      const activeMandateResult = await api<{ mandates: SpecialistMandate[] }>("/api/v1/governance/specialist-seat-mandates");
      setActiveMandates(activeMandateResult.mandates);
      if (isChair) {
        const [all, proposals, changes, appointments, members, mandateQueue] = await Promise.all([
          api<{ specialist_seats: SpecialistSeatRecord[] }>("/api/v1/governance/specialist-seats/register"),
          api<{ proposals: SpecialistSeatRecord[] }>("/api/v1/governance/specialist-seats/proposals"),
          api<{ proposals: SpecialistSeatChange[] }>("/api/v1/governance/specialist-seat-changes/pending"),
          api<{ appointments: SpecialistAppointment[] }>("/api/v1/governance/specialist-seat-appointments/register"),
          api<{ members: EligibleSpecialistMember[] }>("/api/v1/governance/specialist-seat-appointments/eligible-members"),
          api<{ mandates: SpecialistMandate[] }>("/api/v1/governance/specialist-seat-mandates/pending"),
        ]);
        setRegister(all.specialist_seats); setCreationQueue(proposals.proposals); setChangeQueue(changes.proposals);
        setSpecialistAppointments(appointments.appointments); setEligibleMembers(members.members); setPendingMandates(mandateQueue.mandates);
      } else {
        const mine = await api<{ appointments: Array<{ appointment_id: number; name: string; code: string; parent_seat_slug: string; appointed_at: string }> }>("/api/v1/governance/specialist-seat-appointments/mine");
        setMySpecialistAppointments(mine.appointments);
      }
    } catch (error) { setNotice(error instanceof Error ? error.message : "Could not load the specialist-seat register."); }
  }, [isChair]);

  useEffect(() => { load(); }, [load]);

  async function proposeSeat(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setNotice("");
    try {
      const result = await api<{ specialist_seat_id: number }>("/api/v1/governance/specialist-seats/proposals", {
        method: "POST", body: JSON.stringify({ code, name, parent_seat_slug: parent, rationale: proposalReason }),
      });
      setCode(""); setName(""); setProposalReason("");
      setNotice(`Specialist-seat proposal #${result.specialist_seat_id} recorded. It is not active until approved.`);
      await load();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Proposal could not be submitted."); }
    finally { setBusy(false); }
  }

  async function proposeChange(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setNotice("");
    try {
      const result = await api<{ proposal_id: number }>(`/api/v1/governance/specialist-seats/${targetId}/changes`, {
        method: "POST", body: JSON.stringify({
          action, requested_name: action === "rename" ? requestedName : null,
          successor_seat_id: action === "merge" ? Number(successorId) : null,
          rationale: changeReason,
        }),
      });
      setRequestedName(""); setSuccessorId(""); setChangeReason("");
      setNotice(`Change proposal #${result.proposal_id} recorded. The active register remains unchanged pending approval.`);
      await load();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Change proposal could not be submitted."); }
    finally { setBusy(false); }
  }

  async function decideCreation(item: SpecialistSeatRecord, decision: "approve" | "reject") {
    const note = (decisionNotes[`new-${item.id}`] || "").trim();
    if (note.length < 10) { setNotice("Add a decision note of at least 10 characters."); return; }
    setBusy(true); setNotice("");
    try {
      await api(`/api/v1/governance/specialist-seats/${item.id}/decision`, {
        method: "POST", body: JSON.stringify({ decision, note }),
      });
      setNotice(`Specialist seat ${item.code}: ${decision} recorded.`);
      await load();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Decision failed."); }
    finally { setBusy(false); }
  }

  async function decideChange(item: SpecialistSeatChange, decision: "approve" | "reject") {
    const note = (decisionNotes[`change-${item.id}`] || "").trim();
    if (note.length < 10) { setNotice("Add a decision note of at least 10 characters."); return; }
    setBusy(true); setNotice("");
    try {
      await api(`/api/v1/governance/specialist-seat-changes/${item.id}/decision`, {
        method: "POST", body: JSON.stringify({ decision, note }),
      });
      setNotice(`Specialist-seat ${item.action}: ${decision} recorded.`);
      await load();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Decision failed."); }
    finally { setBusy(false); }
  }


  async function proposeMandate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!mandateSeatId) { setNotice("Select an active specialist seat."); return; }
    setBusy(true); setNotice("");
    try {
      const result = await api<{ mandate: SpecialistMandate }>(
        "/api/v1/governance/specialist-seats/" + mandateSeatId + "/mandates",
        { method: "POST", body: JSON.stringify(mandateDraft) },
      );
      setNotice("Mandate proposal v" + result.mandate.version + " submitted for central review. No software permissions were granted.");
      setMandateDraft({ title: "", purpose: "", responsibilities: "", expected_outputs: "", reporting_requirements: "", authority_boundaries: "", working_interfaces: "", success_measures: "" });
      await load();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Mandate proposal failed."); }
    finally { setBusy(false); }
  }

  async function decideMandate(item: SpecialistMandate, decision: "approve" | "reject") {
    const note = (decisionNotes["mandate-" + item.id] || "").trim();
    if (note.length < 10) { setNotice("Add a decision note of at least 10 characters."); return; }
    setBusy(true); setNotice("");
    try {
      await api("/api/v1/governance/specialist-seat-mandates/" + item.id + "/decision", {
        method: "POST", body: JSON.stringify({ decision, note }),
      });
      setNotice("Specialist mandate v" + item.version + ": " + decision + " recorded.");
      await load();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Mandate decision failed."); }
    finally { setBusy(false); }
  }

  async function appointSpecialistMember(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setNotice("");
    try {
      const result = await api<{ appointment_id: number }>("/api/v1/governance/specialist-seat-appointments", {
        method: "POST", body: JSON.stringify({ specialist_seat_id: Number(appointmentSeatId), user_id: Number(appointmentUserId), reason: appointmentReason }),
      });
      setAppointmentReason(""); setAppointmentUserId("");
      setNotice("Specialist appointment #" + result.appointment_id + " recorded. No Council-wide authority was granted.");
      await load();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Specialist appointment failed."); }
    finally { setBusy(false); }
  }

  async function vacateSpecialistMember(item: SpecialistAppointment) {
    const reason = (vacancyReasons[item.id] || "").trim();
    if (reason.length < 10) { setNotice("Enter a vacancy reason of at least 10 characters."); return; }
    setBusy(true); setNotice("");
    try {
      await api("/api/v1/governance/specialist-seat-appointments/" + item.id + "/vacate", {
        method: "POST", body: JSON.stringify({ reason }),
      });
      setNotice("Specialist appointment for " + item.member_name + " has been vacated. Membership remains unchanged.");
      await load();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Vacancy could not be recorded."); }
    finally { setBusy(false); }
  }

  const selected = activeSeats.find(item => String(item.id) === targetId);
  const mergeTargets = activeSeats.filter(item => selected && item.id !== selected.id && item.parent_seat_slug === selected.parent_seat_slug);
  const parentName = (slug: string) => seats.find(item => item.slug === slug)?.name || slug;
  return <section className="panel-card specialist-governance" id="specialist-register">
    <div className="panel-title"><div><div className="eyebrow">LEVEL 3 · DYNAMIC ORGANISATIONAL REGISTER</div><h2>Specialist seats</h2></div><Users size={20} /></div>
    <p className="review-intro">Specialist seats sit beneath one of the six protected permanent seats. Proposals do not change the active structure until the Chair records a central decision.</p>
    <div className="specialist-active-list">
      {activeSeats.length ? activeSeats.map(item => <div className="specialist-row" key={item.id}><div><strong>{item.name}</strong><span>{item.code} · Under {parentName(item.parent_seat_slug)}</span></div><span className="review-state">ACTIVE</span></div>) : <p className="empty-inline">No active specialist seats have been approved yet.</p>}
    </div>

    <div className="specialist-form-block">
      <h3>Approved specialist-seat mandates ({activeMandates.length})</h3>
      <p>These are centrally approved role remits. Approval documents responsibilities and limits; it does not automatically activate application permissions.</p>
      {activeMandates.length ? activeMandates.map(item => {
        const seat = activeSeats.find(value => value.id === item.specialist_seat_id);
        return <article className="specialist-proposal-card" key={item.id}>
          <div className="review-card-head"><div><strong>{item.title}</strong><span>{seat?.name || "Specialist seat"} · Version {item.version}</span></div><span className="review-state">APPROVED</span></div>
          <p><strong>Purpose:</strong> {item.purpose}</p>
          <p><strong>Responsibilities:</strong> {item.responsibilities}</p>
          <p><strong>Expected outputs:</strong> {item.expected_outputs}</p>
          <p><strong>Reporting:</strong> {item.reporting_requirements}</p>
          <p><strong>Authority boundaries:</strong> {item.authority_boundaries}</p>
          <p><strong>Working interfaces:</strong> {item.working_interfaces}</p>
          <p><strong>Success measures:</strong> {item.success_measures}</p>
          {item.decision_note && <p><strong>Approval note:</strong> {item.decision_note}</p>}
        </article>;
      }) : <p className="empty-inline">No specialist-seat mandates have been approved yet.</p>}
    </div>
    <div className="specialist-form-block">
      <h3>Propose or revise a specialist-seat mandate</h3>
      <p>Define the remit in plain language. Every proposal is versioned and requires central approval. Do not use this form to grant software access or Council powers.</p>
      <form className="report-form specialist-form" onSubmit={proposeMandate}>
        <label>Active specialist seat<select required value={mandateSeatId} onChange={e => setMandateSeatId(e.target.value)}><option value="">Select a specialist seat</option>{activeSeats.map(item => <option key={item.id} value={item.id}>{item.name} · {parentName(item.parent_seat_slug)}</option>)}</select></label>
        <label>Mandate title<input required minLength={5} maxLength={160} value={mandateDraft.title} onChange={e => setMandateDraft(v => ({ ...v, title: e.target.value }))} /></label>
        <label>Purpose<textarea required minLength={20} maxLength={3000} rows={2} value={mandateDraft.purpose} onChange={e => setMandateDraft(v => ({ ...v, purpose: e.target.value }))} /></label>
        <label>Responsibilities<textarea required minLength={20} maxLength={6000} rows={4} value={mandateDraft.responsibilities} onChange={e => setMandateDraft(v => ({ ...v, responsibilities: e.target.value }))} /></label>
        <label>Expected outputs and deliverables<textarea required minLength={20} maxLength={6000} rows={3} value={mandateDraft.expected_outputs} onChange={e => setMandateDraft(v => ({ ...v, expected_outputs: e.target.value }))} /></label>
        <label>Reporting requirements<textarea required minLength={10} maxLength={3000} rows={2} value={mandateDraft.reporting_requirements} onChange={e => setMandateDraft(v => ({ ...v, reporting_requirements: e.target.value }))} /></label>
        <label>Authority boundaries<textarea required minLength={20} maxLength={4000} rows={3} value={mandateDraft.authority_boundaries} onChange={e => setMandateDraft(v => ({ ...v, authority_boundaries: e.target.value }))} /></label>
        <label>Working interfaces<textarea required minLength={10} maxLength={3000} rows={2} value={mandateDraft.working_interfaces} onChange={e => setMandateDraft(v => ({ ...v, working_interfaces: e.target.value }))} /></label>
        <label>Success measures<textarea required minLength={20} maxLength={4000} rows={3} value={mandateDraft.success_measures} onChange={e => setMandateDraft(v => ({ ...v, success_measures: e.target.value }))} /></label>
        <button className="primary-action" disabled={busy || !activeSeats.length}>Submit mandate for central approval</button>
      </form>
    </div>
    {!isChair && <div className="specialist-form-block">
      <h3>My active specialist appointments</h3>
      {mySpecialistAppointments.length ? mySpecialistAppointments.map(item => <div className="specialist-row" key={item.appointment_id}><div><strong>{item.name}</strong><span>{item.code} · Under {parentName(item.parent_seat_slug)} · Appointed {new Date(item.appointed_at).toLocaleDateString()}</span></div><span className="review-state">ACTIVE</span></div>) : <p className="empty-inline">No active specialist-seat appointment is recorded for your account.</p>}
      <p>Specialist appointment status does not grant permanent Council standing, voting rights or Chair authority.</p>
    </div>}
    <div className="specialist-form-block">
      <h3>Propose a specialist seat</h3>
      <p>Use a stable code; codes are never reused, including after retirement.</p>
      <form className="report-form specialist-form" onSubmit={proposeSeat}>
        <label>Unique seat code<input required minLength={3} maxLength={64} pattern="[a-z0-9]+(-[a-z0-9]+)*" value={code} onChange={e => setCode(e.target.value)} placeholder="e.g. shader-pipeline" /></label>
        <label>Proposed name<input required minLength={3} maxLength={120} value={name} onChange={e => setName(e.target.value)} /></label>
        <label>Parent permanent seat<select required value={parent} onChange={e => setParent(e.target.value)}>{seats.map(item => <option key={item.slug} value={item.slug}>{item.name}</option>)}</select></label>
        <label>Rationale and scope<textarea required minLength={20} maxLength={3000} rows={3} value={proposalReason} onChange={e => setProposalReason(e.target.value)} placeholder="Explain the capability gap, why a specialist seat is needed, and its intended scope." /></label>
        <button className="primary-action" disabled={busy}>Submit specialist-seat proposal</button>
      </form>
    </div>
    <div className="specialist-form-block">
      <h3>Propose a change to an active seat</h3>
      <form className="report-form specialist-form" onSubmit={proposeChange}>
        <label>Specialist seat<select required value={targetId} onChange={e => { setTargetId(e.target.value); setSuccessorId(""); }}><option value="">Select active specialist seat</option>{activeSeats.map(item => <option key={item.id} value={item.id}>{item.name} · {parentName(item.parent_seat_slug)}</option>)}</select></label>
        <label>Requested action<select value={action} onChange={e => setAction(e.target.value as "rename" | "merge" | "retire")}><option value="rename">Rename</option><option value="merge">Merge into another specialist seat</option><option value="retire">Retire</option></select></label>
        {action === "rename" && <label>New name<input required minLength={3} maxLength={120} value={requestedName} onChange={e => setRequestedName(e.target.value)} /></label>}
        {action === "merge" && <label>Successor seat<select required value={successorId} onChange={e => setSuccessorId(e.target.value)}><option value="">Select same-parent successor</option>{mergeTargets.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>}
        <label>Reason<textarea required minLength={20} maxLength={3000} rows={3} value={changeReason} onChange={e => setChangeReason(e.target.value)} placeholder="Explain why this organisational change is necessary." /></label>
        <button className="primary-action" disabled={busy || !targetId || (action === "merge" && !mergeTargets.length)}>Submit change proposal</button>
      </form>
    </div>
    {isChair && <>
      <div className="specialist-form-block chair-review-specialists">
        <div className="section-heading"><div><div className="eyebrow">CHAIR APPROVAL QUEUE</div><h3>New seat proposals ({creationQueue.length})</h3></div><button className="quiet-button" onClick={load}><RefreshCw size={13} /> Refresh</button></div>
        {creationQueue.length ? creationQueue.map(item => <article className="specialist-proposal-card" key={item.id}>
          <div className="review-card-head"><div><strong>{item.name}</strong><span>{item.code} · Under {parentName(item.parent_seat_slug)}</span></div><span className="review-state">PROPOSED</span></div>
          <p>{item.proposal_reason}</p>
          <label className="review-note">Decision note<textarea rows={2} value={decisionNotes[`new-${item.id}`] || ""} onChange={e => setDecisionNotes(v => ({ ...v, [`new-${item.id}`]: e.target.value }))} /></label>
          <div className="review-actions"><button className="review-accept" disabled={busy} onClick={() => decideCreation(item, "approve")}>Approve and activate</button><button className="review-reject" disabled={busy} onClick={() => decideCreation(item, "reject")}>Reject</button></div>
        </article>) : <p className="empty-inline">No new seat proposals are awaiting a decision.</p>}
      </div>
      <div className="specialist-form-block chair-review-specialists">
        <div className="section-heading"><div><div className="eyebrow">CENTRAL CHANGE CONTROL</div><h3>Rename, merge and retirement proposals ({changeQueue.length})</h3></div></div>
        {changeQueue.length ? changeQueue.map(item => {
          const seat = register.find(value => value.id === item.specialist_seat_id);
          const successor = register.find(value => value.id === item.successor_seat_id);
          return <article className="specialist-proposal-card" key={item.id}>
            <div className="review-card-head"><div><strong>{seat?.name || `Specialist #${item.specialist_seat_id}`} · {item.action.toUpperCase()}</strong><span>{item.action === "rename" ? `New name: ${item.requested_name}` : item.action === "merge" ? `Merge into: ${successor?.name || `#${item.successor_seat_id}`}` : "Retire this specialist seat"}</span></div><span className="review-state">PENDING</span></div>
            <p>{item.rationale}</p>
            <label className="review-note">Decision note<textarea rows={2} value={decisionNotes[`change-${item.id}`] || ""} onChange={e => setDecisionNotes(v => ({ ...v, [`change-${item.id}`]: e.target.value }))} /></label>
            <div className="review-actions"><button className="review-accept" disabled={busy} onClick={() => decideChange(item, "approve")}>Approve change</button><button className="review-reject" disabled={busy} onClick={() => decideChange(item, "reject")}>Reject</button></div>
          </article>;
        }) : <p className="empty-inline">No specialist-seat changes are awaiting a decision.</p>}
      </div>

      <div className="specialist-form-block chair-review-specialists">
        <div className="section-heading"><div><div className="eyebrow">CENTRAL MANDATE REVIEW</div><h3>Specialist mandate proposals ({pendingMandates.length})</h3></div><button className="quiet-button" onClick={load}><RefreshCw size={13} /> Refresh</button></div>
        {pendingMandates.length ? pendingMandates.map(item => {
          const seat = activeSeats.find(value => value.id === item.specialist_seat_id);
          return <article className="specialist-proposal-card" key={item.id}>
            <div className="review-card-head"><div><strong>{item.title}</strong><span>{seat?.name || "Specialist seat"} · Version {item.version}</span></div><span className="review-state">PROPOSED</span></div>
            <p><strong>Purpose:</strong> {item.purpose}</p><p><strong>Responsibilities:</strong> {item.responsibilities}</p>
            <p><strong>Expected outputs:</strong> {item.expected_outputs}</p><p><strong>Reporting:</strong> {item.reporting_requirements}</p>
            <p><strong>Authority boundaries:</strong> {item.authority_boundaries}</p><p><strong>Working interfaces:</strong> {item.working_interfaces}</p>
            <p><strong>Success measures:</strong> {item.success_measures}</p>
            <label className="review-note">Central decision note<textarea rows={2} value={decisionNotes["mandate-" + item.id] || ""} onChange={e => setDecisionNotes(v => ({ ...v, ["mandate-" + item.id]: e.target.value }))} /></label>
            <div className="review-actions"><button className="review-accept" disabled={busy} onClick={() => decideMandate(item, "approve")}>Approve mandate</button><button className="review-reject" disabled={busy} onClick={() => decideMandate(item, "reject")}>Reject</button></div>
          </article>;
        }) : <p className="empty-inline">No specialist mandate proposals are awaiting central review.</p>}
      </div>
      <div className="specialist-form-block chair-review-specialists">
        <div className="eyebrow">CENTRAL APPOINTMENT AUTHORITY</div><h3>Appoint an existing member to a specialist seat</h3>
        <p>Only approved members are eligible in this phase. Appointment creates no permanent-seat, voting, Chair or policy authority. Detailed office duties remain pending organisational approval.</p>
        <form className="report-form specialist-form" onSubmit={appointSpecialistMember}>
          <label>Active specialist seat<select required value={appointmentSeatId} onChange={e => setAppointmentSeatId(e.target.value)}><option value="">Select a specialist seat</option>{activeSeats.map(item => <option key={item.id} value={item.id}>{item.name} · {parentName(item.parent_seat_slug)}</option>)}</select></label>
          <label>Approved member<select required value={appointmentUserId} onChange={e => setAppointmentUserId(e.target.value)}><option value="">Select an eligible member</option>{eligibleMembers.map(item => <option key={item.id} value={item.id}>{item.full_name} · {item.email}</option>)}</select></label>
          <label>Appointment reason<textarea required minLength={20} maxLength={3000} rows={3} value={appointmentReason} onChange={e => setAppointmentReason(e.target.value)} placeholder="Record the reason for this specialist appointment." /></label>
          <button className="primary-action" disabled={busy || !activeSeats.length || !eligibleMembers.length}>Record specialist appointment</button>
        </form>
        <h3>Specialist appointment register ({specialistAppointments.length})</h3>
        {specialistAppointments.length ? specialistAppointments.map(item => <article className="specialist-proposal-card" key={item.id}>
          <div className="review-card-head"><div><strong>{item.member_name} · {item.specialist_seat_name}</strong><span>{item.member_email} · {item.specialist_seat_code} · {item.status.toUpperCase()}</span></div><span className="review-state">{item.status.toUpperCase()}</span></div>
          <p>{item.appointment_reason}</p>
          {item.status === "active" && <><label className="review-note">Vacancy reason<textarea rows={2} minLength={10} value={vacancyReasons[item.id] || ""} onChange={e => setVacancyReasons(v => ({ ...v, [item.id]: e.target.value }))} placeholder="Why is this appointment ending?" /></label><div className="review-actions"><button className="review-reject" disabled={busy} onClick={() => vacateSpecialistMember(item)}>Record vacancy</button></div></>}
          {item.status !== "active" && <p>Ended {item.ended_at ? new Date(item.ended_at).toLocaleString() : "—"} · {item.end_reason || "No reason recorded"}</p>}
        </article>) : <p className="empty-inline">No specialist-seat appointments have been recorded.</p>}
      </div>
      <div className="specialist-form-block">
        <h3>Full organisational register</h3>
        <div className="specialist-active-list">{register.map(item => <div className="specialist-row" key={item.id}><div><strong>{item.name}</strong><span>{item.code} · {parentName(item.parent_seat_slug)} · {item.status}{item.successor_seat_id ? ` · successor #${item.successor_seat_id}` : ""}</span></div><span className="review-state">{item.status.toUpperCase()}</span></div>)}</div>
      </div>
    </>}
    {notice && <p className="report-notice" role="status">{notice}</p>}
  </section>;
}



function WorkAllocationPanel({ isChair }: { isChair: boolean }) {
  const [assignments, setAssignments] = useState<WorkAssignment[]>([]);
  const [seats, setSeats] = useState<WorkSeat[]>([]);
  const [mandates, setMandates] = useState<SpecialistMandate[]>([]);
  const [appointees, setAppointees] = useState<WorkAppointee[]>([]);
  const [cycles, setCycles] = useState<ReportingCycle[]>([]);
  const [cycleReference, setCycleReference] = useState("");
  const [seatId, setSeatId] = useState("");
  const [mandateId, setMandateId] = useState("");
  const [memberId, setMemberId] = useState("");
  const [draft, setDraft] = useState({ title: "", objective: "", deliverable: "", acceptance_criteria: "", due_at: "" });
  const [updates, setUpdates] = useState<Record<number, { status: string; note: string; evidence: string }>>({});
  const [decisions, setDecisions] = useState<Record<number, string>>({});
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    try {
      if (isChair) {
        const [work, seatResult, mandateResult, memberResult2] = await Promise.all([
          api<{ assignments: WorkAssignment[] }>("/api/v1/work/register"),
          api<{ specialist_seats: WorkSeat[] }>("/api/v1/governance/specialist-seats"),
          api<{ mandates: SpecialistMandate[] }>("/api/v1/governance/specialist-seat-mandates"),
          api<{ appointments: WorkAppointee[] }>("/api/v1/governance/specialist-seat-appointments/register"),
        ]);
        setAssignments(work.assignments); setSeats(seatResult.specialist_seats);
        setMandates(mandateResult.mandates); setAppointees(memberResult2.appointments);
      } else {
        const work = await api<{ assignments: WorkAssignment[] }>("/api/v1/work/mine");
        setAssignments(work.assignments);
      }
      const cycleResult = await api<{ cycles: ReportingCycle[] }>("/api/v1/council/cycles");
      setCycles(cycleResult.cycles);
    } catch (error) { setNotice(error instanceof Error ? error.message : "Could not load work assignments."); }
  }, [isChair]);

  useEffect(() => { load(); }, [load]);

  async function assign(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setNotice("");
    try {
      const result = await api<{ assignment: WorkAssignment }>("/api/v1/work/assignments", {
        method: "POST",
        body: JSON.stringify({
          specialist_seat_id: Number(seatId), mandate_id: Number(mandateId),
          assigned_to_user_id: Number(memberId), cycle_reference: cycleReference || null, ...draft,
          due_at: draft.due_at ? new Date(draft.due_at).toISOString() : null,
        }),
      });
      setNotice("Assignment #" + result.assignment.id + " recorded against its approved mandate.");
      setDraft({ title: "", objective: "", deliverable: "", acceptance_criteria: "", due_at: "" }); setCycleReference("");
      await load();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Assignment failed."); }
    finally { setBusy(false); }
  }

  async function updateWork(item: WorkAssignment) {
    const value = updates[item.id] || { status: "in_progress", note: "", evidence: "" };
    if (value.note.trim().length < 10) { setNotice("Add a meaningful progress or submission note."); return; }
    setBusy(true); setNotice("");
    try {
      await api("/api/v1/work/assignments/" + item.id + "/update", {
        method: "POST",
        body: JSON.stringify({
          status: value.status, note: value.note,
          evidence_references: value.evidence.split("\n").map(line => line.trim()).filter(Boolean),
        }),
      });
      setNotice("Work update recorded. Submission remains subject to separate Chair acceptance.");
      setUpdates(current => ({ ...current, [item.id]: { ...value, note: "", evidence: "" } }));
      await load();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Work update failed."); }
    finally { setBusy(false); }
  }

  async function decide(item: WorkAssignment, decision: "accept" | "request_changes" | "cancel") {
    const note = (decisions[item.id] || "").trim();
    if (note.length < 10) { setNotice("A decision note of at least 10 characters is required."); return; }
    setBusy(true); setNotice("");
    try {
      await api("/api/v1/work/assignments/" + item.id + "/decision", {
        method: "POST", body: JSON.stringify({ decision, note }),
      });
      setNotice("Central work decision recorded: " + decision.replaceAll("_", " ") + ".");
      await load();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Work decision failed."); }
    finally { setBusy(false); }
  }

  const availableMandates = mandates.filter(item => item.status === "active" && (!seatId || item.specialist_seat_id === Number(seatId)));
  const availableAppointees = appointees.filter(item => item.status === "active" && (!seatId || item.specialist_seat_id === Number(seatId)));
  return <section className="panel-card specialist-governance" id="work-allocation">
    <div className="panel-title"><div><div className="eyebrow">OPERATIONAL DELIVERY</div><h2>Specialist work allocation</h2></div><ClipboardList size={20} /></div>
    <p className="review-intro">Every assignment is tied to an approved mandate version and an active specialist appointment. Work updates are auditable; submission is not acceptance.</p>
    {isChair && <div className="specialist-form-block">
      <h3>Issue a scoped work assignment</h3>
      <form className="report-form specialist-form" onSubmit={assign}>
        <label>Specialist seat<select required value={seatId} onChange={e => { setSeatId(e.target.value); setMandateId(""); }}><option value="">Select active seat</option>{seats.map(item => <option key={item.id} value={item.id}>{item.name} · {item.code}</option>)}</select></label>
        <label>Approved mandate version<select required value={mandateId} onChange={e => setMandateId(e.target.value)}><option value="">Select active mandate</option>{availableMandates.map(item => <option key={item.id} value={item.id}>{item.title} · v{item.version}</option>)}</select></label>
        <label>Active specialist appointee<select required value={memberId} onChange={e => setMemberId(e.target.value)}><option value="">Select eligible member</option>{availableAppointees.map(item => <option key={item.user_id} value={item.user_id}>{item.member_name} · {item.member_email}</option>)}</select></label>
        <label>Reporting cycle (optional)<select value={cycleReference} onChange={e => setCycleReference(e.target.value)}><option value="">No cycle association</option>{cycles.filter(cycle => cycle.status === "open").map(cycle => <option key={cycle.id} value={cycle.cycle_reference}>{cycle.period_label} · {cycle.cycle_reference}</option>)}</select></label>
        <label>Assignment title<input required minLength={5} maxLength={180} value={draft.title} onChange={e => setDraft(v => ({ ...v, title: e.target.value }))} /></label>
        <label>Objective<textarea required minLength={20} value={draft.objective} onChange={e => setDraft(v => ({ ...v, objective: e.target.value }))} /></label>
        <label>Required deliverable<textarea required minLength={10} value={draft.deliverable} onChange={e => setDraft(v => ({ ...v, deliverable: e.target.value }))} /></label>
        <label>Acceptance criteria<textarea required minLength={20} value={draft.acceptance_criteria} onChange={e => setDraft(v => ({ ...v, acceptance_criteria: e.target.value }))} /></label>
        <label>Due date (optional)<input type="datetime-local" value={draft.due_at} onChange={e => setDraft(v => ({ ...v, due_at: e.target.value }))} /></label>
        <button className="primary-action" disabled={busy || !availableMandates.length || !availableAppointees.length}>Create assignment</button>
      </form>
    </div>}
    <div className="specialist-form-block">
      <div className="review-toolbar"><h3>{isChair ? "Work assignment register" : "My assigned work"} ({assignments.length})</h3><button className="quiet-button" onClick={load}><RefreshCw size={13} /> Refresh</button></div>
      {assignments.length ? assignments.map(item => <article className="specialist-proposal-card" key={item.id}>
        <div className="review-card-head"><div><strong>#{item.id} · {item.title}</strong><span>Seat #{item.specialist_seat_id} · Mandate #{item.mandate_id}{item.cycle_reference ? " · Cycle " + item.cycle_reference : ""}{item.due_at ? " · Due " + new Date(item.due_at).toLocaleString() : ""}</span></div><span className="review-state">{item.status.toUpperCase().replaceAll("_", " ")}</span></div>
        <p><strong>Objective:</strong> {item.objective}</p><p><strong>Deliverable:</strong> {item.deliverable}</p><p><strong>Acceptance criteria:</strong> {item.acceptance_criteria}</p>
        {item.progress_note && <p><strong>Latest update:</strong> {item.progress_note}</p>}
        {item.evidence_references.length > 0 && <p><strong>Evidence references:</strong> {item.evidence_references.join(" · ")}</p>}
        {item.decision_note && <p><strong>Central decision:</strong> {item.decision_note}</p>}
        {!isChair && !["accepted", "cancelled", "submitted"].includes(item.status) && <div className="report-form specialist-form">
          <label>Update status<select value={(updates[item.id]?.status || "in_progress")} onChange={e => setUpdates(v => ({ ...v, [item.id]: { status: e.target.value, note: v[item.id]?.note || "", evidence: v[item.id]?.evidence || "" } }))}><option value="in_progress">In progress</option><option value="blocked">Blocked</option><option value="submitted">Submit for acceptance</option></select></label>
          <label>Progress / submission note<textarea rows={2} value={updates[item.id]?.note || ""} onChange={e => setUpdates(v => ({ ...v, [item.id]: { status: v[item.id]?.status || "in_progress", note: e.target.value, evidence: v[item.id]?.evidence || "" } }))} /></label>
          <label>Evidence references (one per line)<textarea rows={2} value={updates[item.id]?.evidence || ""} onChange={e => setUpdates(v => ({ ...v, [item.id]: { status: v[item.id]?.status || "in_progress", note: v[item.id]?.note || "", evidence: e.target.value } }))} /></label>
          <button className="primary-action" disabled={busy} onClick={() => updateWork(item)}>Save work update</button>
        </div>}
        {isChair && !["accepted", "cancelled"].includes(item.status) && <div className="report-form specialist-form">
          <label>Central decision note<textarea rows={2} value={decisions[item.id] || ""} onChange={e => setDecisions(v => ({ ...v, [item.id]: e.target.value }))} /></label>
          <div className="review-actions">
            {item.status === "submitted" && <><button className="review-accept" disabled={busy} onClick={() => decide(item, "accept")}>Accept deliverable</button><button className="review-correction" disabled={busy} onClick={() => decide(item, "request_changes")}>Request changes</button></>}
            <button className="review-reject" disabled={busy} onClick={() => decide(item, "cancel")}>Cancel assignment</button>
          </div>
        </div>}
      </article>) : <p className="empty-inline">{isChair ? "No work assignments have been issued." : "No specialist work has been assigned to your account."}</p>}
    </div>
    {notice && <p className="report-notice" role="status">{notice}</p>}
  </section>;
}


function ReportingCyclePanel() {
  const [cycles, setCycles] = useState<ReportingCycle[]>([]);
  const [draft, setDraft] = useState({ cycle_reference: "", period_label: "", starts_at: "", ends_at: "" });
  const [notes, setNotes] = useState<Record<number, string>>({});
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    try {
      const result = await api<{ cycles: ReportingCycle[] }>("/api/v1/council/cycles/dashboard");
      setCycles(result.cycles);
    } catch (error) { setNotice(error instanceof Error ? error.message : "Could not load reporting cycles."); }
  }, []);
  useEffect(() => { load(); }, [load]);

  async function createCycle(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setNotice("");
    try {
      await api("/api/v1/council/cycles", {
        method: "POST",
        body: JSON.stringify({
          cycle_reference: draft.cycle_reference,
          period_label: draft.period_label,
          starts_at: new Date(draft.starts_at).toISOString(),
          ends_at: new Date(draft.ends_at).toISOString(),
        }),
      });
      setNotice("Reporting cycle opened and made available for linked assignments and reports.");
      setDraft({ cycle_reference: "", period_label: "", starts_at: "", ends_at: "" });
      await load();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Could not open reporting cycle."); }
    finally { setBusy(false); }
  }

  async function closeCycle(cycle: ReportingCycle) {
    const note = (notes[cycle.id] || "").trim();
    if (note.length < 10) { setNotice("Add a meaningful closure note of at least 10 characters."); return; }
    setBusy(true); setNotice("");
    try {
      await api("/api/v1/council/cycles/" + cycle.id + "/close", {
        method: "POST", body: JSON.stringify({ note }),
      });
      setNotice(cycle.cycle_reference + " closed. Its metrics snapshot is preserved.");
      await load();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Could not close reporting cycle."); }
    finally { setBusy(false); }
  }

  return <section className="panel-card brief-build">
    <div className="panel-title"><div><div className="eyebrow">REPORTING GOVERNANCE</div><h2>Reporting cycles & accountability monitor</h2></div><Activity size={19} /></div>
    <p>Open formal reporting windows, monitor recorded work and submissions, and close each cycle with a preserved count snapshot. Metrics are operational counts, not automated performance ratings.</p>
    <form className="brief-form" onSubmit={createCycle}>
      <label>Cycle reference<input required minLength={3} maxLength={64} value={draft.cycle_reference} onChange={e => setDraft(v => ({ ...v, cycle_reference: e.target.value }))} placeholder="IDEVANCE-CYCLE-001" /></label>
      <label>Reporting period label<input required minLength={2} maxLength={100} value={draft.period_label} onChange={e => setDraft(v => ({ ...v, period_label: e.target.value }))} placeholder="Cycle 01 · December 2026" /></label>
      <label>Starts at<input required type="datetime-local" value={draft.starts_at} onChange={e => setDraft(v => ({ ...v, starts_at: e.target.value }))} /></label>
      <label>Ends at<input required type="datetime-local" value={draft.ends_at} onChange={e => setDraft(v => ({ ...v, ends_at: e.target.value }))} /></label>
      <button className="primary-action" disabled={busy || !draft.starts_at || !draft.ends_at}>Open reporting cycle</button>
    </form>
    <div className="specialist-form-block">
      <div className="review-toolbar"><h3>Cycle register ({cycles.length})</h3><button className="quiet-button" onClick={load}><RefreshCw size={13} /> Refresh monitor</button></div>
      {cycles.length ? cycles.map(cycle => {
        const metrics = cycle.live_metrics || cycle.closure_snapshot?.metrics || {};
        return <article className="specialist-proposal-card" key={cycle.id}>
          <div className="review-card-head"><div><strong>{cycle.period_label}</strong><span>{cycle.cycle_reference} · {new Date(cycle.starts_at).toLocaleString()} – {new Date(cycle.ends_at).toLocaleString()}</span></div><span className="review-state">{cycle.status.toUpperCase()}</span></div>
          <div className="metric-grid compact-metrics">
            <article className="metric-card"><span>Assignments</span><strong>{metrics.assignments_total ?? 0}</strong><small>{metrics.assignments_accepted ?? 0} accepted</small></article>
            <article className="metric-card"><span>Overdue</span><strong>{metrics.assignments_overdue ?? 0}</strong><small>Open past due date</small></article>
            <article className="metric-card"><span>Blocked</span><strong>{metrics.assignments_blocked ?? 0}</strong><small>Reported blockers</small></article>
            <article className="metric-card"><span>Reports</span><strong>{metrics.reports_total ?? 0}</strong><small>{metrics.reports_pending_review ?? 0} awaiting review</small></article>
          </div>
          <p>Submitted assignments awaiting acceptance: <strong>{metrics.assignments_submitted_awaiting_review ?? 0}</strong> · Verified reports: <strong>{metrics.reports_verified ?? 0}</strong> · Reports needing correction: <strong>{metrics.reports_correction_requested ?? 0}</strong></p>
          {cycle.status === "open" && <div className="report-form specialist-form">
            <label>Cycle closure note<textarea rows={2} value={notes[cycle.id] || ""} onChange={e => setNotes(v => ({ ...v, [cycle.id]: e.target.value }))} placeholder="Explain the administrative basis for closing this reporting window." /></label>
            <button className="review-correction" disabled={busy} onClick={() => closeCycle(cycle)}>Close cycle and preserve snapshot</button>
          </div>}
          {cycle.closure_snapshot && <p><strong>Closure note:</strong> {cycle.closure_snapshot.closure_note}</p>}
        </article>;
      }) : <p className="empty-inline">No reporting cycles have been opened.</p>}
    </div>
    {notice && <p className="report-notice" role="status">{notice}</p>}
  </section>;
}

function ChairReviewPanel() {
  const [reports, setReports] = useState<ReviewReport[]>([]);
  const [notes, setNotes] = useState<Record<number, string>>({});
  const [period, setPeriod] = useState("");
  const [cycleReference, setCycleReference] = useState("");
  const [brief, setBrief] = useState<CouncilBriefPreview | null>(null);
  const [approval, setApproval] = useState<BriefApproval | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");

  const loadQueue = useCallback(async () => {
    try {
      const result = await api<{ reports: ReviewReport[] }>("/api/v1/reports/review-queue");
      setReports(result.reports);
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Could not load the central review queue.");
    }
  }, []);

  useEffect(() => { loadQueue(); }, [loadQueue]);

  async function decide(report: ReviewReport, decision: "accepted" | "rejected" | "correction_requested" | "verified") {
    const note = (notes[report.id] || "").trim();
    if (note.length < 10) { setNotice("Add a meaningful review note of at least 10 characters before recording a decision."); return; }
    setBusy(true); setNotice("");
    try {
      await api(`/api/v1/reports/${report.id}/review`, {
        method: "POST", body: JSON.stringify({ decision, note }),
      });
      setNotes(current => ({ ...current, [report.id]: "" }));
      setNotice(`Report #${report.id}: ${decision.replaceAll("_", " ")} recorded.`);
      await loadQueue();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Review decision failed."); }
    finally { setBusy(false); }
  }

  async function prepareBrief(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setNotice(""); setApproval(null);
    try {
      const result = await api<CouncilBriefPreview>("/api/v1/council/briefs/prepare", {
        method: "POST",
        body: JSON.stringify({ period_label: period, cycle_reference: cycleReference.trim() || null }),
      });
      setBrief(result); setNotice(result.message);
    } catch (error) { setNotice(error instanceof Error ? error.message : "Council Brief preparation failed."); }
    finally { setBusy(false); }
  }

  async function approveBrief() {
    if (!brief) return;
    setBusy(true); setNotice("");
    try {
      const result = await api<BriefApproval>(`/api/v1/council/briefs/${brief.id}/approve`, { method: "POST" });
      setApproval(result); setNotice(result.message);
    } catch (error) { setNotice(error instanceof Error ? error.message : "Brief approval failed."); }
    finally { setBusy(false); }
  }

  return <section className="panel-card review-panel" id="decisions">
    <div className="panel-title"><div><div className="eyebrow">CENTRAL REVIEW AUTHORITY</div><h2>Report review queue</h2></div><ClipboardCheck size={20} /></div>
    <p className="review-intro">Review contributor submissions individually. Acceptance permits Council inclusion; verification means supporting evidence has actually been checked. Record a reason for every decision.</p>
    <div className="review-toolbar"><strong>{reports.length} report(s) awaiting review</strong><button className="quiet-button" onClick={loadQueue}><RefreshCw size={13} /> Refresh queue</button></div>
    {reports.length ? <div className="review-list">{reports.map(report => <article className="review-card" key={report.id}>
      <div className="review-card-head"><div><span className="seat-number">REPORT #{report.id} · {report.seat_attribution.replaceAll("_", " ").toUpperCase()}</span><h3>{report.task_title}</h3></div><span className="review-state">{report.review_status.replaceAll("_", " ")}</span></div>
      <div className="review-meta"><span>{report.submitter.full_name} · {report.submitter.email}</span><span>{new Date(report.submitted_at).toLocaleString()}</span></div>
      <p><strong>Outcome:</strong> {report.outcome.replaceAll("_", " ")} · {report.summary}</p>
      <details><summary>Read details and evidence reference</summary><p>{report.details}</p><code>{report.evidence_reference}</code></details>
      <label className="review-note">Review note<textarea rows={2} minLength={10} maxLength={3000} value={notes[report.id] || ""} onChange={e => setNotes(current => ({ ...current, [report.id]: e.target.value }))} placeholder="State what you reviewed, what is missing, or why the decision was made." /></label>
      <div className="review-actions">
        <button className="review-accept" disabled={busy} onClick={() => decide(report, "accepted")}>Accept for Council</button>
        <button className="review-verify" disabled={busy} onClick={() => decide(report, "verified")}>Mark verified</button>
        <button className="review-correction" disabled={busy} onClick={() => decide(report, "correction_requested")}>Request correction</button>
        <button className="review-reject" disabled={busy} onClick={() => decide(report, "rejected")}>Reject</button>
      </div>
    </article>)}</div> : <div className="empty-inline">The central review queue is clear. New submissions will appear here.</div>}
    <ReportingCyclePanel />
    <div className="brief-build">
      <div className="panel-title"><div><div className="eyebrow">COUNCIL-WIDE REPORTING</div><h2>Prepare Council Brief</h2></div><FileText size={19} /></div>
      <p>Only accepted and verified reports enter the snapshot. Leave the cycle reference blank to include all currently eligible reports.</p>
      <form className="brief-form" onSubmit={prepareBrief}>
        <label>Reporting period<input required minLength={2} maxLength={80} value={period} onChange={e => setPeriod(e.target.value)} placeholder="e.g. Cycle 01 · December 2026" /></label>
        <label>Cycle reference (optional)<input maxLength={64} value={cycleReference} onChange={e => setCycleReference(e.target.value)} placeholder="e.g. IDEVANCE-CYCLE-001" /></label>
        <button className="primary-action" disabled={busy}>Generate review-ready brief</button>
      </form>
    </div>
    {brief && <div className="brief-preview">
      <div className="brief-preview-head"><div><strong>{brief.brief_reference}</strong><span>{brief.report_count} reviewed source report(s) · {brief.status}</span></div><span className="manual-status">AWAITING APPROVAL</span></div>
      <pre>{brief.body}</pre>
      {brief.status === "awaiting_approval" && <button className="primary-action" disabled={busy} onClick={approveBrief}>Approve for manual WhatsApp hand-off</button>}
      {approval && <div className="approved-handoff"><strong>Approved · Not sent</strong><span>{approval.message}</span><a className="whatsapp-action" href={approval.whatsapp_url} target="_blank" rel="noreferrer">Open WhatsApp composer <ArrowUpRight size={15} /></a></div>}
    </div>}
    {notice && <p className="report-notice" role="status">{notice}</p>}
  </section>;
}

type GovernanceNotification = { id: number; category: string; title: string; body: string; assignment_id: number | null; created_at: string; read_at: string | null };
type NotificationPreference = { category: string; in_app_enabled: boolean };
type AutomationPolicy = { enabled: boolean; reminder_window_hours: number; notify_chair_on_overdue: boolean; notify_chair_on_blocked: boolean; decision_note: string; updated_at: string };
type AutomationRun = { id: number; run_reference: string; trigger: string; status: string; started_at: string; completed_at: string | null; summary: Record<string, number>; error_message: string | null };

function NotificationsPanel({ isChair }: { isChair: boolean }) {
  const [items, setItems] = useState<GovernanceNotification[]>([]);
  const [preferences, setPreferences] = useState<NotificationPreference[]>([]);
  const [policy, setPolicy] = useState<AutomationPolicy | null>(null);
  const [runs, setRuns] = useState<AutomationRun[]>([]);
  const [notice, setNotice] = useState("");
  const [digest, setDigest] = useState<{ digest_reference: string; whatsapp_url: string; message: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const [notifications, preferenceData] = await Promise.all([
        api<{ notifications: GovernanceNotification[] }>("/api/v1/automation/notifications"),
        api<{ preferences: NotificationPreference[] }>("/api/v1/automation/preferences"),
      ]);
      setItems(notifications.notifications);
      setPreferences(preferenceData.preferences);
      if (isChair) {
        const [policyData, runData] = await Promise.all([
          api<AutomationPolicy>("/api/v1/automation/policy"),
          api<{ runs: AutomationRun[] }>("/api/v1/automation/runs"),
        ]);
        setPolicy(policyData);
        setRuns(runData.runs);
      }
    } catch (error) { setNotice(error instanceof Error ? error.message : "Automation data could not be loaded."); }
  }, [isChair]);

  useEffect(() => { load(); }, [load]);

  async function updatePreference(category: string, enabled: boolean) {
    setPreferences(current => current.map(item => item.category === category ? { ...item, in_app_enabled: enabled } : item));
    try {
      await api("/api/v1/automation/preferences", {
        method: "PUT", body: JSON.stringify({ category, in_app_enabled: enabled }),
      });
      setNotice("Notification preference saved.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Preference could not be saved.");
      await load();
    }
  }

  async function savePolicy(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!policy) return;
    setBusy(true); setNotice("");
    try {
      const saved = await api<AutomationPolicy>("/api/v1/automation/policy", {
        method: "PUT", body: JSON.stringify(policy),
      });
      setPolicy(saved);
      setNotice("Central automation policy saved.");
    } catch (error) { setNotice(error instanceof Error ? error.message : "Policy could not be saved."); }
    finally { setBusy(false); }
  }

  async function runNow() {
    setBusy(true); setNotice("");
    try {
      const result = await api<{ run_reference: string; created_notifications: Record<string, number> }>("/api/v1/automation/run-now", { method: "POST" });
      setNotice("Run " + result.run_reference + " completed. " + Object.entries(result.created_notifications).map(([key, value]) => key + ": " + value).join(" · "));
      await load();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Automation run failed."); }
    finally { setBusy(false); }
  }

  async function prepareDigest() {
    setNotice("");
    try {
      const result = await api<{ digest_reference: string; whatsapp_url: string; message: string }>("/api/v1/automation/whatsapp-digest", { method: "POST" });
      setDigest(result);
      setNotice(result.message);
    } catch (error) { setNotice(error instanceof Error ? error.message : "WhatsApp digest could not be prepared."); }
  }

  async function markRead(id: number) {
    try {
      await api("/api/v1/automation/notifications/" + id + "/read", { method: "POST" });
      setItems(current => current.map(item => item.id === id ? { ...item, read_at: new Date().toISOString() } : item));
    } catch (error) { setNotice(error instanceof Error ? error.message : "Notification could not be updated."); }
  }

  const unread = items.filter(item => !item.read_at).length;
  return <section className="panel-card">
    <div className="panel-title"><div><div className="eyebrow">AUTOMATED ACCOUNTABILITY</div><h2>Notifications {unread ? "(" + unread + " unread)" : ""}</h2></div><div className="review-actions">{isChair && <button className="quiet-button" onClick={prepareDigest}>Prepare WhatsApp digest</button>}<button className="quiet-button" onClick={load}><RefreshCw size={13} /> Refresh</button></div></div>
    <p className="review-intro">Alerts are generated from recorded assignment status and dates. They are not performance scores or findings of misconduct.</p>
    <div className="my-reports"><div className="eyebrow">YOUR NOTIFICATION PREFERENCES</div><h3>In-app alerts</h3>
      {preferences.map(item => <label className="check-label" key={item.category}><input type="checkbox" checked={item.in_app_enabled} onChange={e => updatePreference(item.category, e.target.checked)} /> Receive {item.category.replaceAll("_", " ")} notifications</label>)}
      <p className="review-intro">Only in-app notification preferences are available. Email, SMS and automated WhatsApp delivery are not configured.</p>
    </div>
    {items.length ? items.map(item => <article className="specialist-proposal-card" key={item.id}>
      <div className="review-card-head"><div><strong>{item.title}</strong><span>{item.category.replaceAll("_", " ")} · {new Date(item.created_at).toLocaleString()}</span></div><span className="review-state">{item.read_at ? "READ" : "NEW"}</span></div>
      <p>{item.body}</p>
      {item.assignment_id && <span className="eyebrow">ASSIGNMENT #{item.assignment_id}</span>}
      {!item.read_at && <div className="review-actions"><button className="quiet-button" onClick={() => markRead(item.id)}>Mark as read</button></div>}
    </article>) : <p className="empty-inline">No notifications yet. Scheduled evaluation or a Chair-initiated run will create alerts when conditions are met.</p>}
    {isChair && policy && <div className="my-reports">
      <div className="eyebrow">CENTRAL AUTOMATION POLICY</div><h3>Escalation controls</h3>
      <form className="report-form" onSubmit={savePolicy}>
        <label className="check-label"><input type="checkbox" checked={policy.enabled} onChange={e => setPolicy(current => current ? { ...current, enabled: e.target.checked } : current)} /> Enable deadline and blocker evaluation</label>
        <label>Upcoming deadline window (hours)<input type="number" min={1} max={720} required value={policy.reminder_window_hours} onChange={e => setPolicy(current => current ? { ...current, reminder_window_hours: Number(e.target.value) } : current)} /></label>
        <label className="check-label"><input type="checkbox" checked={policy.notify_chair_on_overdue} onChange={e => setPolicy(current => current ? { ...current, notify_chair_on_overdue: e.target.checked } : current)} /> Notify Chair about overdue assignments</label>
        <label className="check-label"><input type="checkbox" checked={policy.notify_chair_on_blocked} onChange={e => setPolicy(current => current ? { ...current, notify_chair_on_blocked: e.target.checked } : current)} /> Notify Chair about blocked assignments</label>
        <label>Reason for this policy change<textarea required minLength={10} maxLength={1000} rows={2} value={policy.decision_note} onChange={e => setPolicy(current => current ? { ...current, decision_note: e.target.value } : current)} placeholder="Record why this central escalation policy is changing." /></label>
        <div className="review-actions"><button className="primary-action" disabled={busy}>Save central policy</button><button type="button" className="quiet-button" disabled={busy} onClick={runNow}><RefreshCw size={14} /> Run evaluation now</button></div>
      </form>
      <p className="review-intro">The external scheduler uses the same policy. Manual runs are recorded separately and do not replace the scheduled service.</p>
      <div className="eyebrow">AUTOMATION EXECUTION HISTORY</div>
      {runs.length ? runs.map(run => <div className="my-report-row" key={run.id}><div><strong>{run.run_reference} · {run.trigger.replaceAll("_", " ")}</strong><span>{new Date(run.started_at).toLocaleString()} · {Object.entries(run.summary).map(([key, value]) => key + " " + value).join(" / ")}</span></div><span className={run.status === "succeeded" ? "report-status status-verified" : "report-status status-pending"}>{run.status}</span></div>) : <p className="empty-inline">No automation runs recorded yet.</p>}
    </div>}
    {digest && <div className="approved-handoff"><strong>{digest.digest_reference} · Prepared, not sent</strong><span>{digest.message}</span><a className="whatsapp-action" href={digest.whatsapp_url} target="_blank" rel="noreferrer">Open WhatsApp composer <ArrowUpRight size={15} /></a></div>}
    {notice && <p className="report-notice" role="status">{notice}</p>}
  </section>;
}

function ReportingPanel() {
  const [taskTitle, setTaskTitle] = useState("");
  const [outcome, setOutcome] = useState("completed");
  const [summary, setSummary] = useState("");
  const [details, setDetails] = useState("");
  const [evidence, setEvidence] = useState("");
  const [cycleReference, setCycleReference] = useState("");
  const [cycles, setCycles] = useState<ReportingCycle[]>([]);
  const [notice, setNotice] = useState("");
  const [reports, setReports] = useState<Array<{ id: number; task_title: string; outcome: string; summary: string; review_status: string; submitted_at: string; seat_attribution: string }>>([]);
  const [busy, setBusy] = useState(false);

  const loadMine = useCallback(async () => {
    try {
      const result = await api<{ reports: typeof reports }>("/api/v1/reports/mine");
      setReports(result.reports);
    } catch (error) { setNotice(error instanceof Error ? error.message : "Could not load your reports."); }
  }, []);

  useEffect(() => {
    loadMine();
    api<{ cycles: ReportingCycle[] }>("/api/v1/council/cycles")
      .then(result => setCycles(result.cycles.filter(cycle => cycle.status === "open")))
      .catch(() => setCycles([]));
  }, [loadMine]);

  async function submitReport(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setNotice("");
    try {
      const result = await api<{ id: number; seat_attribution: string }>("/api/v1/reports", {
        method: "POST",
        body: JSON.stringify({ task_title: taskTitle, outcome, summary, details, evidence_reference: evidence, cycle_reference: cycleReference || null }),
      });
      setNotice(`Report #${result.id} submitted under ${result.seat_attribution}. It is awaiting central review.`);
      setTaskTitle(""); setSummary(""); setDetails(""); setEvidence(""); setCycleReference("");
      await loadMine();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Report submission failed."); }
    finally { setBusy(false); }
  }

  return <div className="reporting-workspace">
    <div className="reporting-note"><strong>Authenticated reporting</strong><span>Your submissions are private to your account until central review. Submission does not mean acceptance or verification.</span></div>
    <form className="report-form" onSubmit={submitReport}>
      <label>Task or work item<input required minLength={3} maxLength={180} value={taskTitle} onChange={e => setTaskTitle(e.target.value)} placeholder="What work are you reporting?" /></label>
      <label>Reporting cycle<select value={cycleReference} onChange={e => setCycleReference(e.target.value)}><option value="">Unassigned / general report</option>{cycles.map(cycle => <option key={cycle.id} value={cycle.cycle_reference}>{cycle.period_label} · {cycle.cycle_reference}</option>)}</select></label>
      <label>Outcome<select value={outcome} onChange={e => setOutcome(e.target.value)}><option value="completed">Completed</option><option value="blocked">Blocked</option><option value="needs_attention">Needs attention</option><option value="failed">Failed</option></select></label>
      <label>Short summary<input required minLength={3} maxLength={500} value={summary} onChange={e => setSummary(e.target.value)} /></label>
      <label>Details<textarea required minLength={3} maxLength={10000} rows={3} value={details} onChange={e => setDetails(e.target.value)} /></label>
      <label>Evidence reference<input required minLength={3} maxLength={500} value={evidence} onChange={e => setEvidence(e.target.value)} placeholder="URL, document reference, or evidence ID" /></label>
      <button className="primary-action" disabled={busy}>Submit report</button>
    </form>
    {notice && <p className="report-notice" role="status">{notice}</p>}
    <div className="my-reports"><div className="eyebrow">YOUR SUBMISSION HISTORY</div><h3>My reports</h3>
      {reports.length ? reports.map(report => <div className="my-report-row" key={report.id}><div><strong>#{report.id} · {report.task_title}</strong><span>{report.summary}</span></div><span className={`report-status status-${report.review_status}`}>{report.review_status.replaceAll("_", " ")}</span></div>) : <p className="empty-inline">You have not submitted any reports yet.</p>}
    </div>
  </div>;
}

type OrganisationUnitItem = {
  id: number; reference: string; unit_type: string; name: string; purpose: string;
  scope_description: string; parent_reference: string | null; parent_seat_slug: string | null;
  accountable_lead_user_id: number; starts_at: string; ends_at: string | null; status: string;
};
type ParticipationItem = {
  id: number; reference: string; user_id: number; relationship_type: string;
  sponsor_user_id: number; scope_reference: string | null; purpose: string;
  access_scope: string; starts_at: string; ends_at: string | null; status: string;
};

function OrganisationRegistryPanel({ isChair }: { isChair: boolean }) {
  const [units, setUnits] = useState<OrganisationUnitItem[]>([]);
  const [participations, setParticipations] = useState<ParticipationItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [notice, setNotice] = useState("");
  const [unitDraft, setUnitDraft] = useState({
    reference: "", unit_type: "branch", name: "", purpose: "", scope_description: "",
    parent_reference: "", parent_seat_slug: "", accountable_lead_user_id: "", starts_at: "", review_at: "", ends_at: "",
  });
  const [participationDraft, setParticipationDraft] = useState({
    reference: "", user_id: "", relationship_type: "researcher", sponsor_user_id: "",
    scope_reference: "", purpose: "", access_scope: "", starts_at: "", ends_at: "",
  });

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [unitData, participationData] = await Promise.all([
        api<{ units: OrganisationUnitItem[] }>(isChair ? "/api/v1/organisation/units/register" : "/api/v1/organisation/units/mine"),
        api<{ participations: ParticipationItem[] }>(isChair ? "/api/v1/organisation/participations/register" : "/api/v1/organisation/participations/mine"),
      ]);
      setUnits(unitData.units); setParticipations(participationData.participations);
    } catch (error) { setNotice(error instanceof Error ? error.message : "Could not load organisation registers."); }
    finally { setLoading(false); }
  }, [isChair]);

  useEffect(() => { load(); }, [load]);

  async function createUnit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy("unit"); setNotice("");
    try {
      await api("/api/v1/organisation/units", { method: "POST", body: JSON.stringify({
        ...unitDraft,
        accountable_lead_user_id: Number(unitDraft.accountable_lead_user_id),
        parent_reference: unitDraft.parent_reference || null,
        parent_seat_slug: unitDraft.parent_seat_slug || null,
        starts_at: new Date(unitDraft.starts_at).toISOString(),
        review_at: unitDraft.review_at ? new Date(unitDraft.review_at).toISOString() : null,
        ends_at: unitDraft.ends_at ? new Date(unitDraft.ends_at).toISOString() : null,
      }) });
      setUnitDraft({ reference: "", unit_type: "branch", name: "", purpose: "", scope_description: "", parent_reference: "", parent_seat_slug: "", accountable_lead_user_id: "", starts_at: "", review_at: "", ends_at: "" });
      setNotice("Level 4 unit proposal recorded. It remains inactive until approved.");
      await load();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Unit proposal failed."); }
    finally { setBusy(null); }
  }

  async function createParticipation(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy("participation"); setNotice("");
    try {
      await api("/api/v1/organisation/participations", { method: "POST", body: JSON.stringify({
        ...participationDraft,
        user_id: Number(participationDraft.user_id),
        sponsor_user_id: Number(participationDraft.sponsor_user_id),
        scope_reference: participationDraft.scope_reference || null,
        starts_at: new Date(participationDraft.starts_at).toISOString(),
        ends_at: participationDraft.ends_at ? new Date(participationDraft.ends_at).toISOString() : null,
      }) });
      setParticipationDraft({ reference: "", user_id: "", relationship_type: "researcher", sponsor_user_id: "", scope_reference: "", purpose: "", access_scope: "", starts_at: "", ends_at: "" });
      setNotice("Level 5 participation proposal recorded. No application permissions were granted.");
      await load();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Participation proposal failed."); }
    finally { setBusy(null); }
  }

  async function decide(kind: "units" | "participations", itemId: number, action: string) {
    const key = `${kind}-${itemId}-${action}`; setBusy(key); setNotice("");
    try {
      const path = kind === "units" ? "units" : "participations";
      const url = action === "approve"
        ? `/api/v1/organisation/${path}/${itemId}/approve`
        : `/api/v1/organisation/${path}/${itemId}/lifecycle?action=${action}`;
      await api(url, { method: "POST", body: JSON.stringify({ note: `Central register decision: ${action.replaceAll("_", " ")}.` }) });
      setNotice(`${path === "units" ? "Organisational unit" : "Participation"} decision recorded.`);
      await load();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Register decision failed."); }
    finally { setBusy(null); }
  }

  return <section className="panel-card organisation-register-panel" id="organisation-register">
    <div className="panel-title"><div><div className="eyebrow">{isChair ? "LEVEL 4 & LEVEL 5 REGISTERS" : "MY ORGANISATIONAL PARTICIPATION"}</div><h2>{isChair ? "Units, projects & participation" : "My units & participation"}</h2></div><Users size={20} /></div>
    <p className="review-intro">Level 4 records define approved branches, units and temporary project teams. Level 5 records identify a person's participation relationship, sponsor and scope. Neither record automatically grants application permissions.</p>
    {isChair && <div className="organisation-forms">
      <form className="report-form organisation-form" onSubmit={createUnit}>
        <h3>Propose a Level 4 unit or project</h3>
        <div className="form-grid">
          <label>Stable reference<input required value={unitDraft.reference} onChange={e => setUnitDraft(v => ({ ...v, reference: e.target.value }))} placeholder="NEX-BRANCH-001" /></label>
          <label>Type<select value={unitDraft.unit_type} onChange={e => setUnitDraft(v => ({ ...v, unit_type: e.target.value }))}><option value="branch">Branch</option><option value="unit">Unit</option><option value="project">Temporary project</option></select></label>
          <label>Name<input required value={unitDraft.name} onChange={e => setUnitDraft(v => ({ ...v, name: e.target.value }))} /></label>
          <label>Accountable lead user ID<input required type="number" min="1" value={unitDraft.accountable_lead_user_id} onChange={e => setUnitDraft(v => ({ ...v, accountable_lead_user_id: e.target.value }))} /></label>
          <label>Parent unit reference (optional)<input value={unitDraft.parent_reference} onChange={e => setUnitDraft(v => ({ ...v, parent_reference: e.target.value }))} /></label>
          <label>Parent permanent seat (optional)<select value={unitDraft.parent_seat_slug} onChange={e => setUnitDraft(v => ({ ...v, parent_seat_slug: e.target.value }))}><option value="">No parent seat specified</option>{["engine","gameplay","art-world","ai-npc","platform","research"].map(slug => <option key={slug} value={slug}>{slug.replaceAll("-", " ")}</option>)}</select></label>
          <label>Start date/time<input required type="datetime-local" value={unitDraft.starts_at} onChange={e => setUnitDraft(v => ({ ...v, starts_at: e.target.value }))} /></label>
          <label>Review date/time (optional)<input type="datetime-local" value={unitDraft.review_at} onChange={e => setUnitDraft(v => ({ ...v, review_at: e.target.value }))} /></label>
          <label>End date/time (optional)<input type="datetime-local" value={unitDraft.ends_at} onChange={e => setUnitDraft(v => ({ ...v, ends_at: e.target.value }))} /></label>
          <label className="full-field">Purpose<textarea required minLength={20} value={unitDraft.purpose} onChange={e => setUnitDraft(v => ({ ...v, purpose: e.target.value }))} /></label>
          <label className="full-field">Scope<textarea required minLength={20} value={unitDraft.scope_description} onChange={e => setUnitDraft(v => ({ ...v, scope_description: e.target.value }))} /></label>
        </div>
        <button className="primary-action" disabled={busy !== null}>Record unit proposal</button>
      </form>
      <form className="report-form organisation-form" onSubmit={createParticipation}>
        <h3>Propose a Level 5 participation record</h3>
        <div className="form-grid">
          <label>Stable reference<input required value={participationDraft.reference} onChange={e => setParticipationDraft(v => ({ ...v, reference: e.target.value }))} placeholder="NEX-PARTICIPANT-001" /></label>
          <label>Participant user ID<input required type="number" min="1" value={participationDraft.user_id} onChange={e => setParticipationDraft(v => ({ ...v, user_id: e.target.value }))} /></label>
          <label>Relationship<select value={participationDraft.relationship_type} onChange={e => setParticipationDraft(v => ({ ...v, relationship_type: e.target.value }))}><option value="member">Member</option><option value="professional_contributor">Professional contributor</option><option value="volunteer">Volunteer</option><option value="researcher">Researcher</option><option value="student_trainee">Student / trainee</option><option value="external_specialist_partner">External specialist / partner</option><option value="observer">Observer</option></select></label>
          <label>Sponsor user ID<input required type="number" min="1" value={participationDraft.sponsor_user_id} onChange={e => setParticipationDraft(v => ({ ...v, sponsor_user_id: e.target.value }))} /></label>
          <label>Unit / project reference (optional)<input value={participationDraft.scope_reference} onChange={e => setParticipationDraft(v => ({ ...v, scope_reference: e.target.value }))} /></label>
          <label>Start date/time<input required type="datetime-local" value={participationDraft.starts_at} onChange={e => setParticipationDraft(v => ({ ...v, starts_at: e.target.value }))} /></label>
          <label>End date/time (optional)<input type="datetime-local" value={participationDraft.ends_at} onChange={e => setParticipationDraft(v => ({ ...v, ends_at: e.target.value }))} /></label>
          <label className="full-field">Purpose<textarea required minLength={20} value={participationDraft.purpose} onChange={e => setParticipationDraft(v => ({ ...v, purpose: e.target.value }))} /></label>
          <label className="full-field">Documented access scope<textarea required minLength={10} value={participationDraft.access_scope} onChange={e => setParticipationDraft(v => ({ ...v, access_scope: e.target.value }))} placeholder="This is descriptive only; application permissions remain separately controlled." /></label>
        </div>
        <button className="primary-action" disabled={busy !== null}>Record participation proposal</button>
      </form>
    </div>}
    {loading ? <div className="loading-state"><RefreshCw size={16} /> Loading organisation registers…</div> : <>
      <div className="organisation-register-list"><h3>Level 4 · Organisational units</h3>
        {units.length ? units.map(item => <article className="organisation-record" key={item.id}>
          <div><span className="responsibility-ref">{item.reference} · {item.unit_type}</span><strong>{item.name}</strong><small>Accountable lead #{item.accountable_lead_user_id} · {item.status}</small><p>{item.scope_description}</p></div>
          {isChair && <div className="review-actions">{item.status === "proposed" && <button className="review-accept" disabled={busy !== null} onClick={() => decide("units", item.id, "approve")}>Approve</button>}{item.status === "active" && <button className="review-correction" disabled={busy !== null} onClick={() => decide("units", item.id, "suspend")}>Suspend</button>}{item.status === "suspended" && <button className="review-accept" disabled={busy !== null} onClick={() => decide("units", item.id, "reactivate")}>Reactivate</button>}{["active","suspended"].includes(item.status) && <button className="review-reject" disabled={busy !== null} onClick={() => decide("units", item.id, "close")}>Close</button>}</div>}
        </article>) : <p className="empty-inline">No Level 4 units or projects are recorded.</p>}
      </div>
      <div className="organisation-register-list"><h3>Level 5 · Participation records</h3>
        {participations.length ? participations.map(item => <article className="organisation-record" key={item.id}>
          <div><span className="responsibility-ref">{item.reference} · {item.relationship_type.replaceAll("_", " ")}</span><strong>Participant #{item.user_id}</strong><small>Sponsor #{item.sponsor_user_id} · {item.status}{item.scope_reference ? ` · Scope ${item.scope_reference}` : ""}</small><p>{item.purpose}</p><small>Documented scope: {item.access_scope}</small></div>
          {isChair && <div className="review-actions">{item.status === "proposed" && <button className="review-accept" disabled={busy !== null} onClick={() => decide("participations", item.id, "approve")}>Approve</button>}{item.status === "active" && <button className="review-correction" disabled={busy !== null} onClick={() => decide("participations", item.id, "suspend")}>Suspend</button>}{item.status === "suspended" && <button className="review-accept" disabled={busy !== null} onClick={() => decide("participations", item.id, "reactivate")}>Reactivate</button>}{["active","suspended"].includes(item.status) && <button className="review-reject" disabled={busy !== null} onClick={() => decide("participations", item.id, "end")}>End</button>}</div>}
        </article>) : <p className="empty-inline">No participation records are recorded for this account.</p>}
      </div>
    </>}
    {notice && <p className="report-notice" role="status">{notice}</p>}
  </section>;
}

type ResponsibilityItem = {
  id: number; reference: string; version: number; title: string; purpose: string;
  organisational_level: number; responsibility_class: string; scope_description: string;
  scope_reference: string | null; authority_basis_reference: string;
  accountable_owner_user_id: number; assignee_user_id: number; reviewer_user_id: number;
  deliverable: string; acceptance_criteria: string; authority_boundaries: string;
  due_at: string | null; status: string; progress_note: string; submission_note: string;
  evidence_references: string[]; decision_note: string | null;
};

function ResponsibilityPanel({ isChair, userId }: { isChair: boolean; userId: number }) {
  const [items, setItems] = useState<ResponsibilityItem[]>([]);
  const [participationOptions, setParticipationOptions] = useState<Array<{ reference: string; user_id: number; relationship_type: string; status: string }>>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<number | null>(null);
  const [notice, setNotice] = useState("");
  const [draft, setDraft] = useState({
    reference: "", title: "", purpose: "", scope_description: "", scope_reference: "",
    authority_basis_reference: "", reviewer_user_id: "", deliverable: "",
    acceptance_criteria: "", authority_boundaries: "", organisational_level: "5",
    responsibility_class: "contributor", accountable_owner_user_id: String(userId),
    assignee_user_id: String(userId), parent_seat_slug: "", specialist_seat_id: "", mandate_id: "",
  });
  const [notes, setNotes] = useState<Record<number, string>>({});
  const [evidence, setEvidence] = useState<Record<number, string>>({});

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api<{ responsibilities: ResponsibilityItem[] }>(
        isChair ? "/api/v1/responsibilities/register" : "/api/v1/responsibilities/mine",
      );
      setItems(data.responsibilities);
      if (!isChair) {
        const participationData = await api<{ participations: Array<{ reference: string; user_id: number; relationship_type: string; status: string }> }>("/api/v1/organisation/participations/mine");
        setParticipationOptions(participationData.participations.filter(item => item.user_id === userId && item.status === "active" && item.relationship_type !== "observer"));
      }
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Could not load responsibilities.");
    } finally { setLoading(false); }
  }, [isChair, userId]);

  useEffect(() => { load(); }, [load]);

  async function propose(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(0); setNotice("");
    try {
      const payload = {
        reference: draft.reference,
        title: draft.title,
        purpose: draft.purpose,
        organisational_level: isChair ? Number(draft.organisational_level) : 5,
        responsibility_class: isChair ? draft.responsibility_class : "contributor",
        scope_description: draft.scope_description,
        scope_reference: draft.scope_reference || null,
        authority_basis_reference: draft.authority_basis_reference,
        parent_seat_slug: isChair ? (draft.parent_seat_slug || null) : null,
        specialist_seat_id: isChair && draft.specialist_seat_id ? Number(draft.specialist_seat_id) : null,
        mandate_id: isChair && draft.mandate_id ? Number(draft.mandate_id) : null,
        accountable_owner_user_id: isChair ? Number(draft.accountable_owner_user_id) : userId,
        assignee_user_id: isChair ? Number(draft.assignee_user_id) : userId,
        reviewer_user_id: Number(draft.reviewer_user_id),
        deliverable: draft.deliverable,
        acceptance_criteria: draft.acceptance_criteria,
        authority_boundaries: draft.authority_boundaries,
      };
      await api("/api/v1/responsibilities", { method: "POST", body: JSON.stringify(payload) });
      setDraft({ reference: "", title: "", purpose: "", scope_description: "", scope_reference: "", authority_basis_reference: "", reviewer_user_id: "", deliverable: "", acceptance_criteria: "", authority_boundaries: "", organisational_level: "5", responsibility_class: "contributor", accountable_owner_user_id: String(userId), assignee_user_id: String(userId), parent_seat_slug: "", specialist_seat_id: "", mandate_id: "" });
      setNotice("Proposal submitted for central review. It is not active until approved and accepted.");
      await load();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Proposal could not be submitted."); }
    finally { setBusy(null); }
  }

  async function act(item: ResponsibilityItem, action: string, body?: object) {
    setBusy(item.id); setNotice("");
    try {
      await api(`/api/v1/responsibilities/${item.id}/${action}`, {
        method: "POST", ...(body ? { body: JSON.stringify(body) } : {}),
      });
      setNotice(`${item.reference}: action recorded.`);
      await load();
    } catch (error) { setNotice(error instanceof Error ? error.message : "Action could not be completed."); }
    finally { setBusy(null); }
  }

  return <section className="panel-card responsibility-panel" id="responsibilities">
    <div className="panel-title"><div><div className="eyebrow">{isChair ? "CENTRAL ACCOUNTABILITY REGISTER" : "MY RESPONSIBILITIES"}</div><h2>{isChair ? "Responsibility & accountability" : "My assigned responsibilities"}</h2></div><ClipboardList size={20} /></div>
    <p className="review-intro">Every active obligation has one accountable owner, a responsible assignee, an independent reviewer, explicit acceptance criteria and an authority reference. A responsibility does not grant office or system permissions.</p>
        <form className="report-form responsibility-proposal" onSubmit={propose}>
      <h3>{isChair ? "Propose a formal responsibility" : "Propose a contributor responsibility"}</h3>
      <p className="form-hint">{isChair
        ? "Define the exact remit, owner, assignee, reviewer and approved authority reference. This creates a proposal only; the Chair approval step remains separate."
        : "This proposes a Level 5 scoped contribution with you as owner and assignee. Select your approved participation record and an independent reviewer."}</p>
      <div className="form-grid">
        <label>Stable reference<input required minLength={4} maxLength={80} value={draft.reference} onChange={e => setDraft(v => ({ ...v, reference: e.target.value }))} placeholder="NEX-RESPONSIBILITY-001" /></label>
        <label>Title<input required minLength={5} maxLength={180} value={draft.title} onChange={e => setDraft(v => ({ ...v, title: e.target.value }))} /></label>
        {isChair && <>
          <label>Organisational level<select value={draft.organisational_level} onChange={e => setDraft(v => ({ ...v, organisational_level: e.target.value, responsibility_class: ({ "1": "central", "2": "permanent_seat", "3": "specialist", "4": "branch", "5": "contributor" } as Record<string, string>)[e.target.value] || v.responsibility_class }))}><option value="1">Level 1 · Chairperson</option><option value="2">Level 2 · Permanent Council seat</option><option value="3">Level 3 · Specialist seat</option><option value="4">Level 4 · Branch / unit / project</option><option value="5">Level 5 · Contributor</option></select></label>
          <label>Responsibility class<select value={draft.responsibility_class} onChange={e => setDraft(v => ({ ...v, responsibility_class: e.target.value }))}><option value="central">Central</option><option value="permanent_seat">Permanent seat</option><option value="specialist">Specialist</option><option value="branch">Branch</option><option value="unit">Unit</option><option value="project">Project</option><option value="contributor">Contributor</option></select></label>
          <label>Accountable owner user ID<input required type="number" min="1" value={draft.accountable_owner_user_id} onChange={e => setDraft(v => ({ ...v, accountable_owner_user_id: e.target.value }))} /></label>
          <label>Responsible assignee user ID<input required type="number" min="1" value={draft.assignee_user_id} onChange={e => setDraft(v => ({ ...v, assignee_user_id: e.target.value }))} /></label>
          <label>Reviewer user ID<input required type="number" min="1" value={draft.reviewer_user_id} onChange={e => setDraft(v => ({ ...v, reviewer_user_id: e.target.value }))} /></label>
          <label>Permanent seat (Level 2)<select value={draft.parent_seat_slug} onChange={e => setDraft(v => ({ ...v, parent_seat_slug: e.target.value }))}><option value="">Not applicable</option>{["engine","gameplay","art-world","ai-npc","platform","research"].map(slug => <option key={slug} value={slug}>{slug.replaceAll("-", " ")}</option>)}</select></label>
          <label>Specialist seat ID (Level 3)<input type="number" min="1" value={draft.specialist_seat_id} onChange={e => setDraft(v => ({ ...v, specialist_seat_id: e.target.value }))} /></label>
          <label>Approved mandate ID (Level 3)<input type="number" min="1" value={draft.mandate_id} onChange={e => setDraft(v => ({ ...v, mandate_id: e.target.value }))} /></label>
          <label className="full-field">Level 4 unit / Level 5 participation reference<input value={draft.scope_reference} onChange={e => setDraft(v => ({ ...v, scope_reference: e.target.value }))} placeholder="Use the approved register reference" /></label>
        </>}
        {!isChair && <>
          <label>Independent reviewer user ID<input required type="number" min="1" value={draft.reviewer_user_id} onChange={e => setDraft(v => ({ ...v, reviewer_user_id: e.target.value }))} /></label>
          <label>Approved participation record<select required value={draft.scope_reference} onChange={e => setDraft(v => ({ ...v, scope_reference: e.target.value }))}><option value="">Select your active participation</option>{participationOptions.map(item => <option key={item.reference} value={item.reference}>{item.reference} · {item.relationship_type.replaceAll("_", " ")}</option>)}</select></label>
        </>}
        <label className="full-field">Purpose<textarea required minLength={20} value={draft.purpose} onChange={e => setDraft(v => ({ ...v, purpose: e.target.value }))} /></label>
        <label className="full-field">Scope<textarea required minLength={20} value={draft.scope_description} onChange={e => setDraft(v => ({ ...v, scope_description: e.target.value }))} /></label>
        <label>Authority basis reference<input required value={draft.authority_basis_reference} onChange={e => setDraft(v => ({ ...v, authority_basis_reference: e.target.value }))} placeholder="Approved policy / resolution reference" /></label>
        <label>Deliverable<input required minLength={10} value={draft.deliverable} onChange={e => setDraft(v => ({ ...v, deliverable: e.target.value }))} /></label>
        <label className="full-field">Acceptance criteria<textarea required minLength={20} value={draft.acceptance_criteria} onChange={e => setDraft(v => ({ ...v, acceptance_criteria: e.target.value }))} /></label>
        <label className="full-field">Authority boundaries<textarea required minLength={20} value={draft.authority_boundaries} onChange={e => setDraft(v => ({ ...v, authority_boundaries: e.target.value }))} placeholder="State what this responsibility does not authorise." /></label>
      </div>
      {!isChair && participationOptions.length === 0 && <p className="form-hint">You need an active, non-observer participation record before proposing a contributor responsibility.</p>}
      <button className="primary-action" disabled={busy !== null || (!isChair && participationOptions.length === 0)}>Submit responsibility proposal</button>
    </form>
    {loading ? <div className="loading-state"><RefreshCw size={16} /> Loading responsibility register…</div> : items.length ? <div className="responsibility-list">
      {items.map(item => <article className="responsibility-item" key={item.id}>
        <div className="responsibility-item-head"><div><span className="responsibility-ref">{item.reference} · v{item.version}</span><h3>{item.title}</h3></div><span className={`responsibility-status status-${item.status}`}>{item.status.replaceAll("_", " ")}</span></div>
        <p>{item.purpose}</p>
        <div className="responsibility-meta">
          <span>Level {item.organisational_level} · {item.responsibility_class}</span>
          <span>Owner #{item.accountable_owner_user_id}</span><span>Assignee #{item.assignee_user_id}</span><span>Reviewer #{item.reviewer_user_id}</span>
        </div>
        <div className="responsibility-detail"><strong>Deliverable</strong><span>{item.deliverable}</span><strong>Acceptance criteria</strong><span>{item.acceptance_criteria}</span><strong>Authority boundary</strong><span>{item.authority_boundaries}</span></div>
        {item.evidence_references.length > 0 && <div className="responsibility-evidence"><strong>Submitted evidence references</strong>{item.evidence_references.map(ref => <span key={ref}>{ref}</span>)}</div>}
        {item.decision_note && <p className="responsibility-decision">Review note: {item.decision_note}</p>}
        <div className="responsibility-actions">
          {isChair && item.status === "proposed" && <button className="primary-action" disabled={busy !== null} onClick={() => act(item, "approve")}>Approve responsibility</button>}
          {!isChair && item.assignee_user_id === userId && item.status === "assigned" && <button className="primary-action" disabled={busy !== null} onClick={() => act(item, "accept")}>Accept assignment</button>}
          {!isChair && item.assignee_user_id === userId && ["accepted","in_progress","blocked","changes_requested"].includes(item.status) && <div className="responsibility-update">
            <textarea rows={2} value={notes[item.id] || ""} onChange={e => setNotes(v => ({ ...v, [item.id]: e.target.value }))} placeholder="Describe progress or the blocker (at least 10 characters)." />
            <input value={evidence[item.id] || ""} onChange={e => setEvidence(v => ({ ...v, [item.id]: e.target.value }))} placeholder="Evidence reference (required for submission)" />
            <div className="review-actions"><button disabled={busy !== null} onClick={() => act(item, "update", { status: "in_progress", note: notes[item.id] || "", evidence_references: [] })}>Save progress</button><button className="review-accept" disabled={busy !== null} onClick={() => act(item, "update", { status: "submitted", note: notes[item.id] || "", evidence_references: evidence[item.id] ? [evidence[item.id]] : [] })}>Submit for review</button><button className="review-correction" disabled={busy !== null} onClick={() => act(item, "update", { status: "blocked", note: notes[item.id] || "", evidence_references: [] })}>Report blocker</button></div>
          </div>}
          {item.status === "submitted" && item.reviewer_user_id === userId && item.assignee_user_id !== userId && item.accountable_owner_user_id !== userId && <div className="responsibility-update">
            <textarea rows={2} value={notes[item.id] || ""} onChange={e => setNotes(v => ({ ...v, [item.id]: e.target.value }))} placeholder="Record the evidence-based review decision." />
            <div className="review-actions"><button className="review-accept" disabled={busy !== null} onClick={() => act(item, "review", { decision: "accept", note: notes[item.id] || "" })}>Accept deliverable</button><button className="review-correction" disabled={busy !== null} onClick={() => act(item, "review", { decision: "request_changes", note: notes[item.id] || "" })}>Request changes</button><button className="review-reject" disabled={busy !== null} onClick={() => act(item, "review", { decision: "cancel", note: notes[item.id] || "" })}>Cancel</button></div>
          </div>}
          {isChair && item.status === "submitted" && item.reviewer_user_id !== userId && item.assignee_user_id !== userId && item.accountable_owner_user_id !== userId && <div className="responsibility-update"><textarea rows={2} value={notes[item.id] || ""} onChange={e => setNotes(v => ({ ...v, [item.id]: e.target.value }))} placeholder="Central review note." /><div className="review-actions"><button className="review-accept" disabled={busy !== null} onClick={() => act(item, "review", { decision: "accept", note: notes[item.id] || "" })}>Chair: accept</button><button className="review-correction" disabled={busy !== null} onClick={() => act(item, "review", { decision: "request_changes", note: notes[item.id] || "" })}>Request changes</button></div></div>}
        </div>
      </article>)}
    </div> : <p className="empty-inline">{isChair ? "No responsibility proposals or active obligations are recorded yet." : "No responsibilities are assigned to your account yet."}</p>}
    {notice && <p className="report-notice" role="status">{notice}</p>}
  </section>;
}

function ApplicantWorkspace({ workspace }: { workspace: Workspace }) {
  const isApplicant = workspace.user.standing === "applicant";
  return <section className="member-command">
    <div className="member-hero">
      <div>
        <div className="eyebrow">{isApplicant ? "APPLICATION WORKSPACE" : "PERSONAL COMMAND CENTRE"}</div>
        <h2>{isApplicant ? "Your IDEVANCE application" : "Your organisational workspace"}</h2>
        <p>{isApplicant
          ? "Your account is registered. Organisational appointments and responsibilities are issued through the central governance process."
          : "Your workspace shows your own assignments, notifications and submissions. Access to other records remains scope-controlled."}</p>
      </div>
      <span className="member-standing">{workspace.user.standing.replaceAll("_", " ")}</span>
    </div>
    <div className="member-summary-grid">
      <article className="member-summary-card"><span>ACCOUNT STATUS</span><strong>{workspace.user.status.replaceAll("_", " ")}</strong><small>Authentication and account standing</small></article>
      <article className="member-summary-card"><span>ORGANISATIONAL STANDING</span><strong>{workspace.user.standing.replaceAll("_", " ")}</strong><small>Does not independently grant authority</small></article>
      <article className="member-summary-card"><span>APPOINTMENT</span><strong>{workspace.appointment?.seat_name || "No permanent seat"}</strong><small>{workspace.appointment ? "Active permanent-seat appointment" : "No permanent Council appointment recorded"}</small></article>
    </div>
    {workspace.appointment && <div className="member-appointment">
      <ShieldCheck size={17} />
      <div><strong>{workspace.appointment.seat_name}</strong><span>Appointment recorded {new Date(workspace.appointment.appointed_at).toLocaleDateString()} · Historical appointment #{workspace.appointment.id}</span></div>
    </div>}
    {isApplicant && <div className="applicant-next-steps">
      <div className="eyebrow">CURRENT ACCESS</div>
      <h3>Applicant access is intentionally limited</h3>
      <p>You can maintain your account, review your own notifications and submit reports where permitted. You cannot create specialist seats, authorise mandates, appoint people or change the organisational register.</p>
      <div className="applicant-steps">
        <div><span>01</span><strong>Account created</strong><small>Your identity is registered in the High Council system.</small></div>
        <div><span>02</span><strong>Central review</strong><small>Any appointment or participation decision must be recorded by the authorised process.</small></div>
        <div><span>03</span><strong>Scoped access</strong><small>Additional workspace capabilities appear only when the corresponding authority is recorded.</small></div>
      </div>
    </div>}
  </section>;
}


function CouncilChannelCard() {
  const [inviteUrl, setInviteUrl] = useState("");
  const [notice, setNotice] = useState("Loading authorised channel access…");
  useEffect(() => {
    let active = true;
    api<{ invite_url: string }>("/api/v1/governance/me/whatsapp-channel")
      .then(data => { if (active) { setInviteUrl(data.invite_url); setNotice(""); } })
      .catch(error => { if (active) setNotice(error instanceof Error ? error.message : "Channel access is unavailable."); });
    return () => { active = false; };
  }, []);
  return <section className="panel-card council-channel-card" aria-labelledby="council-channel-title">
    <div className="council-channel-icon"><MessageCircle size={22}/></div>
    <div className="council-channel-copy"><div className="eyebrow">OFFICIAL COUNCIL COMMUNICATION</div><h2 id="council-channel-title">High Council WhatsApp channel</h2><p>Use the official channel for Council coordination and notices. Keep confidential organisational discussions within authorised spaces.</p>{notice && <small role="status">{notice}</small>}</div>
    {inviteUrl && <a className="primary-action council-channel-link" href={inviteUrl} target="_blank" rel="noopener noreferrer">Open WhatsApp <ArrowUpRight size={15}/></a>}
  </section>;
}

function CouncilPortal() {
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [loading, setLoading] = useState(true);
  const [authError, setAuthError] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const reload = useCallback(() => setRefreshKey(value => value + 1), []);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true); setAuthError("");
      try {
        const user = await api<User>("/api/v1/auth/me");
        const [appointment, bootstrapStatus] = await Promise.all([
          api<{ is_chairperson: boolean; appointment: Workspace["appointment"] }>("/api/v1/governance/me/appointment"),
          api<{ established: boolean }>("/api/v1/governance/bootstrap-status"),
        ]);
        let seats: Seat[] = []; let applicants: Applicant[] = [];
        if (appointment.is_chairperson) {
          const [seatData, applicantData] = await Promise.all([
            api<{ permanent_seats: Seat[] }>("/api/v1/governance/appointments"),
            api<{ applicants: Applicant[] }>("/api/v1/governance/applicants"),
          ]);
          seats = seatData.permanent_seats; applicants = applicantData.applicants;
        } else {
          const publicSeats = await api<{ seats: Array<{ number: number; slug: string; name: string }> }>("/api/v1/seats");
          seats = publicSeats.seats.map(seat => ({ ...seat, occupancy: null }));
        }
        if (active) setWorkspace({ user, isChair: appointment.is_chairperson, chairEstablished: bootstrapStatus.established, appointment: appointment.appointment, seats, applicants });
      } catch (error) {
        if (active) { setWorkspace(null); setAuthError(error instanceof Error ? error.message : "Please sign in."); }
      } finally { if (active) setLoading(false); }
    }
    load();
    return () => { active = false; };
  }, [refreshKey]);

  async function logout() {
    await api("/api/v1/auth/logout", { method: "POST" });
    setWorkspace(null); setAuthError("You have signed out.");
  }

  const chairLinks = [
    { href: "#command-overview", label: "Overview", icon: <Activity size={17} /> },
    { href: "#structure", label: "Council", icon: <Users size={17} /> },
    { href: "#organisation-register", label: "Organisation", icon: <Users size={17} /> },
    { href: "#responsibilities", label: "Responsibilities", icon: <ClipboardList size={17} /> },
    { href: "#specialist-register", label: "Specialists", icon: <ClipboardCheck size={17} /> },
    { href: "#decisions", label: "Decisions", icon: <FileCheck2 size={17} /> },
    { href: "#work-allocation", label: "Projects & work", icon: <ClipboardList size={17} /> },
    { href: "#alerts", label: "Notifications", icon: <Activity size={17} /> },
    { href: "#reports", label: "Reports", icon: <FileText size={17} /> },
  ];
  const memberLinks = [
    { href: "#overview", label: "Overview", icon: <Activity size={17} /> },
    { href: "#organisation-register", label: "My organisation", icon: <Users size={17} /> },
    { href: "#responsibilities", label: "Responsibilities", icon: <ClipboardList size={17} /> },
    { href: "#work-allocation", label: "My work", icon: <ClipboardList size={17} /> },
    { href: "#alerts", label: "Notifications", icon: <Activity size={17} /> },
    { href: "#reports", label: "Reports", icon: <FileCheck2 size={17} /> },
  ];
  const links = workspace ? (workspace.isChair ? chairLinks : memberLinks) : [];

  return <main className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><Crown size={20} /></div><div><strong>IDEVANCE</strong><span>HIGH COUNCIL</span></div></div>
      <div className="workspace-label">{workspace?.isChair ? "CENTRAL GOVERNANCE" : workspace ? "PERSONAL WORKSPACE" : "ORGANISATION"}</div>
      <nav id="council-navigation" className={mobileNavOpen ? "is-open" : ""}>{links.length ? links.map(link => <a className="nav-link" key={link.href} href={link.href} onClick={() => setMobileNavOpen(false)}>{link.icon} {link.label}</a>) : <a className="nav-link active" href="#overview" onClick={() => setMobileNavOpen(false)}><Activity size={17} /> Overview</a>}</nav>
      <div className="sidebar-bottom"><ShieldCheck size={17} /><span>Private organisational workspace</span></div>
    </aside>
    <section className="main-panel" id="overview">
      <header className="topbar"><div className="breadcrumb">IDEVANCE Institute <span>/</span> High Council</div><div className="topbar-right">{workspace ? <><span className="status-dot" /> {workspace.user.full_name}<button className="icon-action" onClick={logout} title="Sign out"><LogOut size={15} /></button></> : <span>Secure access</span>}</div></header>
      <div className="content">
        <section className="welcome"><div><div className="eyebrow">ORGANISATIONAL GOVERNANCE</div><h1>High Council <span>Command Centre</span></h1><p>One organisation. Six protected seats. Evidence-led execution.</p></div><div className="welcome-seal"><Crown size={27} /><span>IDEVANCE<br />INSTITUTE</span></div></section>
        {loading ? <div className="loading-state"><RefreshCw size={18} /> Loading secure workspace…</div> : workspace ? <>
          <div className="identity-strip"><CheckCircle2 size={16} /><span>Authenticated as <strong>{workspace.user.status.replaceAll("_", " ")}</strong> · {workspace.user.email}</span>{workspace.isChair && <span className="authority-pill">Chairperson</span>}</div>
          {(workspace.isChair || workspace.appointment) && <CouncilChannelCard />}
          {workspace.isChair ? <>
            <div id="governance"><ChairCommand workspace={workspace} reload={reload} /></div>
            <OrganisationRegistryPanel isChair />
            <ResponsibilityPanel isChair userId={workspace.user.id} />
            <div id="alerts"><NotificationsPanel isChair /></div>
            <div id="operations"><WorkAllocationPanel isChair /></div>
            <section className="panel-card reporting-panel" id="reports"><div className="panel-title"><div><div className="eyebrow">ACCOUNTABILITY</div><h2>Reports & evidence</h2></div><FileCheck2 size={20} /></div><ReportingPanel /></section>
          </> : <>
            <ApplicantWorkspace workspace={workspace} />
            {!workspace.chairEstablished && <ChairBootstrap onComplete={reload} />}
            <OrganisationRegistryPanel isChair={false} />
            <ResponsibilityPanel isChair={false} userId={workspace.user.id} />
            <div id="alerts"><NotificationsPanel isChair={false} /></div>
            <div id="operations"><WorkAllocationPanel isChair={false} /></div>
            <section className="panel-card reporting-panel" id="reports"><div className="panel-title"><div><div className="eyebrow">MY ACCOUNTABILITY</div><h2>My reports & evidence</h2></div><FileCheck2 size={20} /></div><ReportingPanel /></section>
          </>}
        </> : <>
          <AuthPanel onAuthenticated={reload} />
          {authError && <p className="auth-notice" role="status">{authError}</p>}
          <section className="public-structure"><div className="eyebrow">PROTECTED STRUCTURE</div><h2>Six permanent Council seats</h2><p>Sign in to access your workspace. New accounts begin as applicants and cannot grant themselves governance authority.</p><div className="seat-grid">{["Engine","Gameplay","Art / World","AI / NPC","Platform","Research"].map((name,index)=><article className="seat-card" key={name}><span className="seat-number">SEAT {String(index+1).padStart(2,"0")}</span><h3>{name}</h3><p>Protected permanent seat.</p></article>)}</div></section>
        </>}
        <footer>IDEVANCE INSTITUTE <span>•</span> HIGH COUNCIL <span>•</span> INTERNAL ORGANISATIONAL PLATFORM</footer>
      </div>
    </section>
  </main>;
}
export default function App() {
 const [portalOpen,setPortalOpen]=useState(false);
 return portalOpen ? <><button className="return-public-site" onClick={()=>setPortalOpen(false)}>← Public website</button><CouncilPortal/></> : <PublicWebsite onEnterPortal={()=>setPortalOpen(true)}/>;
}
