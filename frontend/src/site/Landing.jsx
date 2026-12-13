import { Link } from "react-router-dom";
import { BRAND } from "../brand.js";
import { IconChart, IconCheck, IconEye, IconLock, IconTimer, IconUsers } from "../icons.jsx";
import { LABEL, TONE } from "../theme.js";
import { Bust, Face, MoodScale, Spark, Tile } from "../ui.jsx";
import Pricing from "./Pricing.jsx";

const SAMPLE = [0.28, 0.4, 0.34, 0.52, 0.6, 0.47, 0.68, 0.75];

function HeroMock() {
  return (
    <div className="mock" aria-label="Sample session report">
      <div className="mockCard">
        <div className="mockHead"><span className="tag" style={{ background: TONE.Happy.tint, color: TONE.Happy.c }}>Sample session</span><span className="muted small">Tell me about yourself · 1:30</span></div>
        <div className="mockStats">
          {["Happy", "Neutral", "Sad"].map((m, i) => (
            <div key={m} className="mockStat"><Tile mood={m} size={40} /><div><div className="muted small">{LABEL[m]}</div><b>{[58, 34, 8][i]}%</b></div></div>
          ))}
        </div>
        <Spark values={SAMPLE} color={TONE.Happy.c} id="hero" />
        <div className="mockFoot muted small">Warmth over the session. You finished stronger than you started.</div>
      </div>
      <div className="mockDark">
        <MoodScale valence={0.5} />
        <div className="mockBust"><Bust active /></div>
      </div>
    </div>
  );
}

const STEPS = [
  ["1", "Pick a question", "Choose an interview or speaking prompt and a timer, or just talk freely."],
  ["2", "Answer on camera", "Poise reads your facial expression live, right in the browser session. Your video is never saved."],
  ["3", "Review your report", "See a second-by-second timeline, moments to review and coach notes. Practise again and compare."],
];
const FEATURES = [
  [IconEye, "Live feedback", "See whether you look warm, composed or tense while you answer, updated several times a second."],
  [IconChart, "Session timeline", "A clear chart of your expression across the whole answer, so you can spot where it changed."],
  [IconTimer, "Moments to review", "Stretches where you looked tense are flagged with timestamps, so you know what to replay and rehearse."],
  [IconCheck, "Start vs finish", "Did you open strong and fade, or warm up as you went? Your report shows the arc."],
  [IconUsers, "Presence on camera", "Know how much of the time your face was in frame, a quick check on camera setup and posture."],
  [IconLock, "Private by design", "Video is analysed in memory and discarded. We keep only a few numbers per session, and you can delete them any time."],
];
const AUDIENCES = [
  ["Job seekers", "Practise the questions you dread, as often as you like, without asking a friend to watch."],
  ["Career centres and bootcamps", "Give learners a private way to rehearse. Learners use it on themselves; it is never used to assess them."],
  ["Coaches and trainers", "Use the reports as conversation starters in your sessions, with the client in control of what is shared."],
];
const FAQ = [
  ["Do you store my video?", "No. Frames are analysed in memory and discarded straight away. We keep only a few expression scores per session (about one reading every two seconds), the length of the session and the prompt you chose."],
  ["Can it tell if I'm confident?", "No, and we do not claim to. Poise estimates facial expression (warm, composed or tense). Expression is only one small part of how you come across, and it is not a measure of confidence, honesty or ability."],
  ["How accurate is it?", "It is an estimate. Lighting, camera angle, glasses and individual differences all affect it. Use it to notice patterns across several sessions rather than to judge a single moment."],
  ["Can an employer use it to screen candidates?", "No. Our Terms prohibit using Poise to evaluate, rank or make decisions about other people. It is a practice tool you use on yourself."],
  ["What do I need to use it?", "A laptop or phone with a camera and a modern browser (Chrome, Edge, Firefox or Safari), and good lighting on your face."],
  ["Is it really free?", "Yes. The Free plan includes 15 camera minutes a day and full session reports. Paid plans with longer sessions and trends are coming soon."],
];

export default function Landing() {
  return (
    <>
      <section className="hero">
        <div className="heroText">
          <span className="eyebrow">Practise on camera. Privately.</span>
          <h1>{BRAND.tagline}</h1>
          <p className="lead">{BRAND.name} watches your expression while you practise interview answers and talks, then shows you where you looked warm, composed or tense, second by second.</p>
          <div className="ctaRow">
            <Link className="btn dark big" to="/signup">Start practising free</Link>
            <a className="btn ghost big" href="#how">See how it works</a>
          </div>
          <p className="muted small">Free plan · 15 minutes a day · No credit card · Your video is never stored</p>
        </div>
        <HeroMock />
      </section>

      <section id="how" className="section">
        <h2>How it works</h2>
        <p className="sectionLead">From question to useful feedback in about two minutes.</p>
        <div className="steps">
          {STEPS.map(([n, t, d]) => (<article key={n} className="card step"><span className="stepNum">{n}</span><h3>{t}</h3><p className="muted">{d}</p></article>))}
        </div>
      </section>

      <section className="section alt">
        <h2>What you get in every report</h2>
        <div className="featGrid">
          {FEATURES.map(([Icon, t, d]) => (<article key={t} className="card feat"><span className="featIcon"><Icon /></span><h3>{t}</h3><p className="muted">{d}</p></article>))}
        </div>
      </section>

      <section className="section">
        <h2>Built for people who practise</h2>
        <div className="aud">
          {AUDIENCES.map(([t, d], i) => (<article key={t} className="audCard"><Face mood={["Happy", "Neutral", "Sad"][i]} size={30} color="#fff" /><h3>{t}</h3><p>{d}</p></article>))}
        </div>
      </section>

      <section className="section honest">
        <div className="honestBox">
          <h2>Honest about what it can and cannot do</h2>
          <ul>
            <li><IconCheck /><span><b>It reads expression, not feelings.</b> A tense face is not a nervous mind, and a calm face is not a calm one.</span></li>
            <li><IconCheck /><span><b>It is never used to judge you.</b> No scores are shared with anyone. Employers and schools may not use it on others.</span></li>
            <li><IconCheck /><span><b>You are in control.</b> Explicit consent before the camera starts, and export or delete everything whenever you like.</span></li>
          </ul>
          <Link to="/about" className="btn ghost">Read how it works</Link>
        </div>
      </section>

      <section id="pricing" className="section">
        <h2>Simple pricing</h2>
        <p className="sectionLead">Start free. Paid plans are planned; join the waitlist and tell us what you need.</p>
        <Pricing />
        <p className="muted small center-text">Planned prices shown in USD and may change before launch.</p>
      </section>

      <section className="section narrow">
        <h2>Questions</h2>
        <div className="faq">
          {FAQ.map(([q, a]) => (<details key={q}><summary>{q}</summary><p className="muted">{a}</p></details>))}
        </div>
      </section>

      <section className="section">
        <div className="finalCta">
          <h2>Your next interview starts with practice.</h2>
          <p>Try one question now. It takes about two minutes.</p>
          <Link className="btn light big" to="/signup">Start practising free</Link>
        </div>
      </section>
    </>
  );
}
