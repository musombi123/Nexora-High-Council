import { Activity, BookOpen, BrainCircuit, Boxes, Brush, CheckCircle2, ChevronDown, Cog, Crown, Database, FileText, Gamepad2, GitBranch, Laptop, Microscope, Palette, ShieldCheck, Users, Workflow } from "lucide-react";

const seats = [
  { n: "01", name: "Engine", remit: "Runtime, performance, stability and build integrity.", Icon: Cog },
  { n: "02", name: "Gameplay", remit: "Controls, mechanics, progression, balance and playability.", Icon: Gamepad2 },
  { n: "03", name: "Art / World", remit: "World design, maps, visual systems and assets.", Icon: Palette },
  { n: "04", name: "AI / NPC", remit: "NPC behaviour, dialogue and decision systems.", Icon: BrainCircuit },
  { n: "05", name: "Platform", remit: "Platform reliability, integrations and Movie-to-Game experience.", Icon: Database },
  { n: "06", name: "Research", remit: "Technical research, feasibility and evidence standards.", Icon: Microscope },
];
const levels = [
  { n: "LEVEL 1", name: "The Chairperson", note: "Central authority and final internal governance decisions.", Icon: Crown },
  { n: "LEVEL 2", name: "The High Council", note: "Six protected permanent functional seats.", Icon: ShieldCheck },
  { n: "LEVEL 3", name: "Specialist Seats", note: "Dynamic specialist mandates under central approval.", Icon: BrainCircuit },
  { n: "LEVEL 4", name: "Branches & Units", note: "Operational teams delivering approved work.", Icon: GitBranch },
  { n: "LEVEL 5", name: "Members & Contributors", note: "Participants, researchers, trainees and observers.", Icon: Users },
];

export default function HighCouncilNotice() {
  return <>
    <section className="public-section high-council-identity" id="identity">
      <div className="public-section-index">OFFICIAL IDENTITY · NEXORA SYSTEMS</div>
      <div className="identity-lockup"><img src="/nexora-system-logo.svg" alt="Nexora Systems official logo"/><div><span>CANONICAL BRAND MARK</span><b>BUILD · INNOVATE · TRANSFORM</b></div></div>
      <div className="identity-seal"><img src="/nexora-high-council-seal.svg" alt="Nexora High Council official seal"/><div><b>OFFICE OF THE CHAIR</b><span>HIGH COUNCIL · OFFICIAL SEAL</span><small>Use on approved notices, decisions and governance records.</small></div></div>
      <h2>Five levels.<br/><em>Six permanent seats.</em></h2>
      <p className="identity-explainer">The five organisational levels define authority. The six permanent High Council seats define functional responsibility. They are distinct structures and must not be conflated.</p>
      <div className="level-icon-grid">{levels.map(({n,name,note,Icon})=><article key={n}><span>{n}</span><Icon/><h3>{name}</h3><p>{note}</p></article>)}</div>
      <div className="public-section-index seat-icon-label">SIX PROTECTED HIGH COUNCIL PORTFOLIOS</div>
      <div className="seat-insignia-grid">{seats.map(({n,name,remit,Icon})=><article key={n}><span>SEAT {n}</span><Icon/><h3>{name}</h3><p>{remit}</p></article>)}</div>
    </section>
    <section className="public-section official-notice-section" id="official-notice">
      <div className="notice-topline"><div><div className="public-section-index">GOVERNANCE REGISTER · NS/HC/001/2026</div><h2>Official Notice</h2><p>Formation of Nexora Systems — High Council and Pre-Launch Testing of Nexora</p></div><img src="/nexora-high-council-seal.svg" alt="Nexora High Council seal"/></div>
      <div className="notice-meta"><span><b>Reference</b> NS/HC/001/2026</span><span><b>Date</b> 8 December 2026</span><span><b>From</b> Office of the Chair — Organising Secretary & Chair of All Affairs</span><span><b>To</b> All Members of the High Council</span></div>
      <div className="notice-content">
        <article><h3>1. Formation</h3><p>By the authority of the Chair, the High Council of Nexora Systems is hereby formed. The Council shall consist of Six (6) Seats only. Always Six. Never Seven.</p><ol>{seats.map(s=><li key={s.n}>Seat {Number(s.n)} — {s.name}</li>)}</ol></article>
        <article><h3>2. Appointment</h3><p>Members are appointed by the Chair alone, on the basis of competence, not friendship. Membership in this Council is not a favour. It is a duty.</p></article>
        <article><h3>3. Duties of the Council</h3><p>Every member shall:</p><ul><li><b>Research</b> — Bring facts, not opinions.</li><li><b>Test</b> — Break the product before users do.</li><li><b>Criticize</b> — Tell the Chair the truth, even if it hurts.</li></ul></article>
        <article><h3>4. Conduct</h3><ul><li>This group is Empire only. Personal life shall not be discussed in this Council.</li><li>What is said in Council, stays in Council.</li><li>Inside Council: Brutal honesty. Outside Council: One voice.</li><li>No praise without proof. No criticism without solution.</li></ul></article>
        <article><h3>5. Incapacity and Vacancy of Seat</h3><p>Any member who feels incapable is free to leave the seat honourably. If incompetence is proven, the seat shall be taken away within Six (6) days. A vacant seat shall be filled by the Chair from the Branches or the Commons.</p></article>
        <article><h3>6. First Duty — Pre-Launch Testing</h3><p>The first duty of the Council is to test Nexora Procedural Game Foundry before launch. No launch shall take place without testing of:</p><ul><li>Core Building</li><li>Export</li><li>Movie-to-Game System</li><li>Disclaimer and Legal Compliance</li></ul><p>The Testing Checklist shall follow this Notice.</p></article>
        <article><h3>7. Voluntary Service and Assurance</h3><p>All work done at this stage is considered voluntary. In case of powerful progress, this Council will never be demolished, so that we win together. Loyalty and competence shall be rewarded. Betrayal and incompetence shall not be tolerated.</p></article>
        <article><h3>8. Acceptance</h3><p>Every member shall reply to this Notice with:</p><blockquote>“I accept Seat [Number] — [Seat Name] in the High Council. I will Research, Test, and Criticize.”</blockquote></article>
      </div>
      <div className="notice-signature"><div><span>Signed</span><h3>Musombi William</h3><p>Organising Secretary & Chair of All Affairs<br/>Nexora Systems</p></div><a href="/Nexora-High-Council-Official-Notice.md" download>Download official notice ↗</a></div>
    </section>
  </>;
}
