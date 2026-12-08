import {
  Activity,
  ArrowUpRight,
  ClipboardCheck,
  Crown,
  FileCheck2,
  Laptop,
  Search,
  ShieldCheck,
  Users,
} from "lucide-react";

const seats = [
  { number: "01", name: "Engine", duty: "Runtime stability, loading and exports", device: "Desktop required", state: "Vacant" },
  { number: "02", name: "Gameplay", duty: "Controls, levels, scoring and playability", device: "Desktop required", state: "Vacant" },
  { number: "03", name: "Art / World", duty: "World design, characters and interface", device: "Desktop required", state: "Vacant" },
  { number: "04", name: "AI / NPC", duty: "NPC behaviour, dialogue and world generation", device: "Desktop required", state: "Vacant" },
  { number: "05", name: "Platform", duty: "Website, login, uploads and product flow", device: "Desktop required", state: "Vacant" },
  { number: "06", name: "Research", duty: "Fact-checking, competitor research and reports", device: "Phone-capable", state: "Vacant" },
];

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
        <div className="sidebar-bottom">
          <ShieldCheck size={17} />
          <span>Private organisational workspace</span>
        </div>
      </aside>

      <section className="main-panel" id="overview">
        <header className="topbar">
          <div className="breadcrumb">Nexora Systems <span>/</span> High Council</div>
          <div className="topbar-right"><span className="status-dot" /> Foundation workspace</div>
        </header>

        <div className="content">
          <section className="welcome">
            <div>
              <div className="eyebrow">ORGANISATIONAL GOVERNANCE</div>
              <h1>High Council <span>Command Centre</span></h1>
              <p>One organisation. Six seats. Evidence-led execution.</p>
            </div>
            <div className="welcome-seal"><Crown size={27} /><span>NEXORA<br />SYSTEMS</span></div>
          </section>

          <section className="metric-grid" aria-label="Council summary">
            <article className="metric-card"><div className="metric-icon"><Users size={18} /></div><span>Permanent seats</span><strong>06</strong><small>Fixed council structure</small></article>
            <article className="metric-card"><div className="metric-icon"><Activity size={18} /></div><span>Occupied seats</span><strong>00</strong><small>Awaiting appointments</small></article>
            <article className="metric-card"><div className="metric-icon"><FileCheck2 size={18} /></div><span>Reports submitted</span><strong>00</strong><small>No reports recorded</small></article>
            <article className="metric-card"><div className="metric-icon"><Laptop size={18} /></div><span>Open vacancies</span><strong>06</strong><small>Six positions available</small></article>
          </section>

          <section className="section-heading" id="seats">
            <div><div className="eyebrow">COUNCIL STRUCTURE</div><h2>The six permanent seats</h2><p>Seat definitions are fixed. Membership appointments determine occupancy.</p></div>
            <button className="quiet-button" type="button"><Search size={16} /> Seat directory <ArrowUpRight size={15} /></button>
          </section>

          <section className="seat-grid">
            {seats.map((seat) => (
              <article className="seat-card" key={seat.number}>
                <div className="seat-card-top"><span className="seat-number">SEAT {seat.number}</span><span className="vacancy"><i /> {seat.state}</span></div>
                <h3>{seat.name}</h3>
                <p>{seat.duty}</p>
                <div className="seat-card-footer"><span><Laptop size={14} /> {seat.device}</span><span className="arrow"><ArrowUpRight size={16} /></span></div>
              </article>
            ))}
          </section>

          <section className="lower-grid">
            <article className="panel-card" id="reports">
              <div className="panel-title"><div><div className="eyebrow">ACCOUNTABILITY</div><h2>Reports & evidence</h2></div><FileCheck2 size={20} /></div>
              <div className="empty-state"><div className="empty-icon"><FileCheck2 size={21} /></div><strong>No reports yet</strong><span>Verified submissions will appear here after the reporting workflow is implemented.</span></div>
            </article>
            <article className="panel-card" id="tasks">
              <div className="panel-title"><div><div className="eyebrow">OPERATIONS</div><h2>Six-day task cycles</h2></div><Activity size={20} /></div>
              <div className="cycle-placeholder"><strong>Cycle engine not activated</strong><span>Cycle scheduling will be enabled after member records, task assignments and timezone rules are implemented.</span><div className="cycle-track"><i /></div><small>Configuration: Africa / Nairobi</small></div>
            </article>
          </section>
          <footer> NEXORA SYSTEMS <span>•</span> HIGH COUNCIL <span>•</span> INTERNAL ORGANISATIONAL PLATFORM</footer>
        </div>
      </section>
    </main>
  );
}

export default App;
