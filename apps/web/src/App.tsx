import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  Activity, ArrowUpRight, CheckCircle2, Crown, FileCheck2, Laptop,
  LogIn, LogOut, RefreshCw, ShieldCheck, UserPlus, Users, XCircle,
} from "lucide-react";

type User = { id: number; full_name: string; email: string; has_desktop: boolean; status: string; standing: string };
type Seat = { number: number; slug: string; name: string; occupancy: null | { appointment_id: number; user_id: number; appointed_at: string } };
type Applicant = { id: number; full_name: string; email: string; has_desktop: boolean; status: string; created_at: string };
type Workspace = { user: User; isChair: boolean; chairEstablished: boolean; seats: Seat[]; applicants: Applicant[] };
type Brief = { brief_reference: string; report_count: number; body: string; whatsapp_url: string; status: string; message: string };

async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(path, {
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
    <h2>{mode === "login" ? "Sign in to Nexora" : "Create an applicant account"}</h2>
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
      {mode === "login" ? "New to Nexora? Create an applicant account" : "Already registered? Sign in"}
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
  return <section className="chair-workspace">
    <div className="chair-banner"><div><div className="eyebrow">AUTHORISED GOVERNANCE</div><h2><Crown size={20} /> Chairperson Command Centre</h2><p>Signed in as {workspace.user.full_name}. All appointment decisions are validated and recorded by the API.</p></div><span className="authority-pill"><ShieldCheck size={14} /> Chair authority active</span></div>
    <div className="metric-grid compact-metrics">
      <article className="metric-card"><span>Protected seats</span><strong>06</strong><small>Permanent structure</small></article>
      <article className="metric-card"><span>Occupied</span><strong>{occupied}</strong><small>Active appointments</small></article>
      <article className="metric-card"><span>Vacancies</span><strong>{6 - occupied}</strong><small>Seats available</small></article>
      <article className="metric-card"><span>Applicants</span><strong>{workspace.applicants.length}</strong><small>Directory result (max 200)</small></article>
    </div>
    <div className="section-heading"><div><div className="eyebrow">PERMANENT SEAT REGISTER</div><h2>Six protected Council seats</h2><p>One active occupant per seat; historical appointments remain in the register.</p></div><button className="quiet-button" onClick={reload}><RefreshCw size={14} /> Refresh register</button></div>
    <div className="seat-grid live-seat-grid">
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
  </section>;
}

function ReportingPanel() {
  const [taskTitle, setTaskTitle] = useState("");
  const [outcome, setOutcome] = useState("completed");
  const [summary, setSummary] = useState("");
  const [details, setDetails] = useState("");
  const [evidence, setEvidence] = useState("");
  const [period, setPeriod] = useState("");
  const [notice, setNotice] = useState("");
  const [brief, setBrief] = useState<Brief | null>(null);
  const [busy, setBusy] = useState(false);
  async function submitReport(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setNotice("");
    try {
      const result = await api<{ id: number; seat_attribution: string }>("/api/v1/reports", { method: "POST", body: JSON.stringify({ task_title: taskTitle, outcome, summary, details, evidence_reference: evidence }) });
      setNotice(`Report #${result.id} submitted under ${result.seat_attribution}.`);
      setTaskTitle(""); setSummary(""); setDetails(""); setEvidence("");
    } catch (error) { setNotice(error instanceof Error ? error.message : "Report submission failed."); }
    finally { setBusy(false); }
  }
  async function prepareBrief() {
    setBusy(true); setNotice("");
    try {
      const result = await api<Brief>("/api/v1/council/briefs/prepare", { method: "POST", body: JSON.stringify({ period_label: period }) });
      setBrief(result); setNotice(result.message);
    } catch (error) { setNotice(error instanceof Error ? error.message : "Brief preparation failed."); }
    finally { setBusy(false); }
  }
  return <div className="reporting-workspace">
    <div className="reporting-note"><strong>Authenticated reporting</strong><span>Reports are attributed to the active permanent seat at submission time. Claims remain pending review.</span></div>
    <form className="report-form" onSubmit={submitReport}>
      <label>Task or work item<input required minLength={3} maxLength={180} value={taskTitle} onChange={e => setTaskTitle(e.target.value)} placeholder="What work are you reporting?" /></label>
      <label>Outcome<select value={outcome} onChange={e => setOutcome(e.target.value)}><option value="completed">Completed</option><option value="blocked">Blocked</option><option value="needs_attention">Needs attention</option><option value="failed">Failed</option></select></label>
      <label>Short summary<input required minLength={3} maxLength={500} value={summary} onChange={e => setSummary(e.target.value)} /></label>
      <label>Details<textarea required minLength={3} maxLength={10000} rows={3} value={details} onChange={e => setDetails(e.target.value)} /></label>
      <label>Evidence reference<input required minLength={3} maxLength={500} value={evidence} onChange={e => setEvidence(e.target.value)} placeholder="URL, document reference, or evidence ID" /></label>
      <button className="primary-action" disabled={busy}>Submit report</button>
    </form>
    <div className="brief-generator"><div><strong>Prepare a Council Brief</strong><span>Prepares a traceable summary; it does not verify reports.</span></div><div className="brief-controls"><input value={period} onChange={e => setPeriod(e.target.value)} placeholder="Reporting period" /><button className="quiet-button" disabled={busy || period.trim().length < 2} onClick={prepareBrief}>Prepare brief</button></div></div>
    {notice && <p className="report-notice" role="status">{notice}</p>}
    {brief && <div className="brief-preview"><div className="brief-preview-head"><div><strong>{brief.brief_reference}</strong><span>{brief.report_count} source report(s) · {brief.status}</span></div><span className="manual-status">NOT SENT</span></div><pre>{brief.body}</pre><a className="whatsapp-action" href={brief.whatsapp_url} target="_blank" rel="noreferrer">Open WhatsApp <ArrowUpRight size={15} /></a><small>Review the message and tap Send in WhatsApp. The platform does not send or confirm delivery.</small></div>}
  </div>;
}

function App() {
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [loading, setLoading] = useState(true);
  const [authError, setAuthError] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);
  const reload = useCallback(() => setRefreshKey(value => value + 1), []);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true); setAuthError("");
      try {
        const user = await api<User>("/api/v1/auth/me");
        const [appointment, bootstrapStatus] = await Promise.all([\n          api<{ is_chairperson: boolean; appointment: unknown }>("/api/v1/governance/me/appointment"),\n          api<{ established: boolean }>("/api/v1/governance/bootstrap-status"),\n        ]);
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
        if (active) setWorkspace({ user, isChair: appointment.is_chairperson, chairEstablished: bootstrapStatus.established, seats, applicants });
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

  return <main className="app-shell">
    <aside className="sidebar"><div className="brand"><div className="brand-mark"><Crown size={20} /></div><div><strong>NEXORA</strong><span>HIGH COUNCIL</span></div></div><div className="workspace-label">ORGANISATION</div><nav><a className="nav-link active" href="#overview"><Activity size={17} /> Overview</a><a className="nav-link" href="#seats"><Users size={17} /> Council seats</a><a className="nav-link" href="#reports"><FileCheck2 size={17} /> Reports & evidence</a></nav><div className="sidebar-bottom"><ShieldCheck size={17} /><span>Private organisational workspace</span></div></aside>
    <section className="main-panel" id="overview"><header className="topbar"><div className="breadcrumb">NEXORA Interactive Studios <span>/</span> High Council</div><div className="topbar-right">{workspace ? <><span className="status-dot" /> {workspace.user.full_name}<button className="icon-action" onClick={logout} title="Sign out"><LogOut size={15} /></button></> : <span>Secure access</span>}</div></header>
      <div className="content"><section className="welcome"><div><div className="eyebrow">ORGANISATIONAL GOVERNANCE</div><h1>High Council <span>Command Centre</span></h1><p>One organisation. Six protected seats. Evidence-led execution.</p></div><div className="welcome-seal"><Crown size={27} /><span>NEXORA<br />STUDIOS</span></div></section>
        {loading ? <div className="loading-state"><RefreshCw size={18} /> Loading secure workspace…</div> : workspace ? <>
          <div className="identity-strip"><CheckCircle2 size={16} /><span>Authenticated as <strong>{workspace.user.status.replaceAll("_", " ")}</strong> · {workspace.user.email}</span>{workspace.isChair && <span className="authority-pill">Chairperson</span>}</div>
          {workspace.isChair ? <ChairCommand workspace={workspace} reload={reload} /> : <><section className="section-heading" id="seats"><div><div className="eyebrow">COUNCIL STRUCTURE</div><h2>The six permanent seats</h2><p>Permanent appointments are managed through the Chair-authorised register.</p></div></section><section className="seat-grid">{workspace.seats.map(seat => <article className="seat-card" key={seat.slug}><div className="seat-card-top"><span className="seat-number">SEAT {String(seat.number).padStart(2,"0")}</span><span className="vacancy"><i /> Register controlled</span></div><h3>{seat.name}</h3><p>Protected permanent Council seat.</p><div className="seat-card-footer"><span>Appointment authority restricted</span></div></article>)}</section><section className="panel-card bootstrap-card"><h2>Member workspace</h2><p>Your current standing is <strong>{workspace.user.standing}</strong>. Reports submitted here are attributed to your active appointment, if one exists.</p></section>{!workspace.chairEstablished && <ChairBootstrap onComplete={reload} />}</>}
          <section className="panel-card reporting-panel" id="reports"><div className="panel-title"><div><div className="eyebrow">ACCOUNTABILITY</div><h2>Reports & evidence</h2></div><FileCheck2 size={20} /></div><ReportingPanel /></section>
        </> : <><AuthPanel onAuthenticated={reload} />{authError && <p className="auth-notice" role="status">{authError}</p>}<section className="public-structure"><div className="eyebrow">PROTECTED STRUCTURE</div><h2>Six permanent Council seats</h2><p>Sign in to access your workspace. New accounts begin as applicants and cannot grant themselves governance authority.</p><div className="seat-grid">{["Engine","Gameplay","Art / World","AI / NPC","Platform","Research"].map((name,index)=><article className="seat-card" key={name}><span className="seat-number">SEAT {String(index+1).padStart(2,"0")}</span><h3>{name}</h3><p>Protected permanent seat.</p></article>)}</div></section></>}
        <footer>NEXORA INTERACTIVE STUDIOS <span>•</span> HIGH COUNCIL <span>•</span> INTERNAL ORGANISATIONAL PLATFORM</footer>
      </div>
    </section>
  </main>;
}

export default App;
