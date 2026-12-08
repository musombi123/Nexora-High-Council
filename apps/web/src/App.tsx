import { FormEvent, useState } from "react";
import {
  Activity, ArrowUpRight, ClipboardCheck, Crown, FileCheck2, Laptop,
  Search, ShieldCheck, Users,
} from "lucide-react";

const seats = [
  { number: "01", name: "Engine" },
  { number: "02", name: "Gameplay" },
  { number: "03", name: "Art / World" },
  { number: "04", name: "AI / NPC" },
  { number: "05", name: "Platform" },
  { number: "06", name: "Research" },
];

type Brief = {
  brief_reference: string;
  status: string;
  report_count: number;
  body: string;
  whatsapp_url: string;
  delivery_status: string;
  message: string;
};

function ReportingPanel() {
  const [taskTitle, setTaskTitle] = useState("");
  const [outcome, setOutcome] = useState("completed");
  const [summary, setSummary] = useState("");
  const [details, setDetails] = useState("");
  const [evidence, setEvidence] = useState("");
  const [period, setPeriod] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [brief, setBrief] = useState<Brief | null>(null);

  async function submitReport(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setNotice("");
    try {
      const response = await fetch("/api/v1/reports", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          task_title: taskTitle, outcome, summary, details,
          evidence_reference: evidence,
        }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Report submission failed.");
      setNotice(`Report #${data.id} received as pending review. It has not been assigned to a Council seat.`);
      setTaskTitle(""); setSummary(""); setDetails(""); setEvidence("");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Unable to submit report.");
    } finally {
      setBusy(false);
    }
  }

  async function prepareBrief() {
    setBusy(true);
    setNotice("");
    try {
      const response = await fetch("/api/v1/council/briefs/prepare", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ period_label: period }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Brief preparation failed.");
      setBrief(data);
      setNotice(data.message);
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Unable to prepare Council Brief.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="reporting-workspace">
      <div className="reporting-note">
        <strong>Authenticated reporting is active.</strong>
        <span>Submissions are pending review and remain unassigned until the Council appointment and seat-authorisation workflow is in place.</span>
      </div>
      <form className="report-form" onSubmit={submitReport}>
        <label>Task or work item<input required minLength={3} maxLength={180} value={taskTitle} onChange={(e) => setTaskTitle(e.target.value)} placeholder="What work are you reporting?" /></label>
        <label>Outcome<select value={outcome} onChange={(e) => setOutcome(e.target.value)}><option value="completed">Completed</option><option value="blocked">Blocked</option><option value="needs_attention">Needs attention</option><option value="failed">Failed</option></select></label>
        <label>Short summary<input required minLength={3} maxLength={500} value={summary} onChange={(e) => setSummary(e.target.value)} placeholder="Summarise the result" /></label>
        <label>Details<textarea required minLength={3} maxLength={10000} rows={3} value={details} onChange={(e) => setDetails(e.target.value)} placeholder="What happened, what changed, and what remains?" /></label>
        <label>Evidence reference<input required minLength={3} maxLength={500} value={evidence} onChange={(e) => setEvidence(e.target.value)} placeholder="URL, repository link, document reference, or evidence ID" /></label>
        <button className="primary-action" type="submit" disabled={busy}>{busy ? "Processing…" : "Submit report"}</button>
      </form>
      <div className="brief-generator">
        <div><strong>Prepare a Council Brief</strong><span>Collects pending reports into a dated, traceable summary. It does not verify claims.</span></div>
        <div className="brief-controls"><input value={period} onChange={(e) => setPeriod(e.target.value)} placeholder="Reporting period (e.g. Week 1, Dec 2026)" /><button className="quiet-button" type="button" disabled={busy || period.trim().length < 2} onClick={prepareBrief}>Prepare brief</button></div>
      </div>
      {notice && <p className="report-notice" role="status">{notice}</p>}
      {brief && <div className="brief-preview">
        <div className="brief-preview-head"><div><strong>{brief.brief_reference}</strong><span>{brief.report_count} source report(s) · {brief.status.replaceAll("_", " ")}</span></div><span className="manual-status">NOT SENT</span></div>
        <pre>{brief.body}</pre>
        <a className="whatsapp-action" href={brief.whatsapp_url} target="_blank" rel="noreferrer">Open WhatsApp &amp; Send <ArrowUpRight size={16} /></a>
        <small>WhatsApp opens with this text prefilled. Review it and tap Send in WhatsApp. This platform does not send the message or confirm delivery.</small>
      </div>}
    </div>
  );
}

function App() {
  return (
    <main className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark"><Crown size={20} /></div>
          <div><strong>NEXORA</strong><span>HIGH COUNCIL</span></div>
        </div>
        <div className="workspace-label">ORGANISATION</div>
        <nav>
          <a className="nav-link active" href="#overview"><Activity size={17} /> Overview</a>
          <a className="nav-link" href="#seats"><Users size={17} /> Council seats</a>
          <a className="nav-link" href="#reports"><FileCheck2 size={17} /> Reports & evidence</a>
          <a className="nav-link" href="#tasks"><ClipboardCheck size={17} /> Task cycles</a>
        </nav>
        <div className="sidebar-bottom"><ShieldCheck size={17} /><span>Private organisational workspace</span></div>
      </aside>
      <section className="main-panel" id="overview">
        <header className="topbar">
          <div className="breadcrumb">NEXORA Interactive Studios <span>/</span> High Council</div>
          <div className="topbar-right"><span className="status-dot" /> Foundation workspace</div>
        </header>
        <div className="content">
          <section className="welcome">
            <div><div className="eyebrow">ORGANISATIONAL GOVERNANCE</div><h1>High Council <span>Command Centre</span></h1><p>One organisation. Six protected seats. Evidence-led execution.</p></div>
            <div className="welcome-seal"><Crown size={27} /><span>NEXORA<br />STUDIOS</span></div>
          </section>
          <section className="metric-grid" aria-label="Council summary">
            <article className="metric-card"><div className="metric-icon"><Users size={18} /></div><span>Permanent seats</span><strong>06</strong><small>Protected Council structure</small></article>
            <article className="metric-card"><div className="metric-icon"><Activity size={18} /></div><span>Occupied seats</span><strong>—</strong><small>Appointment workflow pending</small></article>
            <article className="metric-card"><div className="metric-icon"><FileCheck2 size={18} /></div><span>Reports submitted</span><strong>—</strong><small>Live reporting records</small></article>
            <article className="metric-card"><div className="metric-icon"><Laptop size={18} /></div><span>Open vacancies</span><strong>06</strong><small>Appointment process pending</small></article>
          </section>
          <section className="section-heading" id="seats">
            <div><div className="eyebrow">COUNCIL STRUCTURE</div><h2>The six permanent seats</h2><p>Seat remits and appointments remain subject to formal organisational approval.</p></div>
            <button className="quiet-button" type="button"><Search size={16} /> Seat directory <ArrowUpRight size={15} /></button>
          </section>
          <section className="seat-grid">
            {seats.map((seat) => <article className="seat-card" key={seat.number}>
              <div className="seat-card-top"><span className="seat-number">SEAT {seat.number}</span><span className="vacancy"><i /> Unappointed</span></div>
              <h3>{seat.name}</h3><p>Formal remit pending Council ratification.</p>
              <div className="seat-card-footer"><span>Protected permanent seat</span><span className="arrow"><ArrowUpRight size={16} /></span></div>
            </article>)}
          </section>
          <section className="lower-grid">
            <article className="panel-card" id="reports">
              <div className="panel-title"><div><div className="eyebrow">ACCOUNTABILITY</div><h2>Reports & evidence</h2></div><FileCheck2 size={20} /></div>
              <ReportingPanel />
            </article>
            <article className="panel-card" id="tasks">
              <div className="panel-title"><div><div className="eyebrow">OPERATIONS</div><h2>Six-day task cycles</h2></div><Activity size={20} /></div>
              <div className="cycle-placeholder"><strong>Cycle engine not activated</strong><span>Cycle scheduling will be enabled after member records, task assignments and timezone rules are implemented.</span><div className="cycle-track"><i /></div><small>Configuration: Africa / Nairobi</small></div>
            </article>
          </section>
          <footer>NEXORA INTERACTIVE STUDIOS <span>•</span> HIGH COUNCIL <span>•</span> INTERNAL ORGANISATIONAL PLATFORM</footer>
        </div>
      </section>
    </main>
  );
}

export default App;
