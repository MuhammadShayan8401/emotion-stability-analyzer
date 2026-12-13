import { Link } from "react-router-dom";
import { BRAND } from "../brand.js";
import { Rich } from "./rich.jsx";

const MODELS = [
  ["Face detection", "YuNet", "MIT"],
  ["Facial expression", "OpenCV Zoo MobileFaceNet (Progressive Teacher)", "Apache-2.0"],
  ["Written answer tone", "RoBERTa fine-tuned on GoEmotions", "MIT"],
];

export default function About() {
  return (
    <article className="page">
      <h1>About {BRAND.name}</h1>
      <p className="lead">{BRAND.name} helps people practise the moments that matter: the interview answer, the pitch, the first minute of a talk. We give you private, honest feedback on how your expression comes across, so you can walk in having already done it once.</p>

      <h2>Why we built it</h2>
      <p>Most people rehearse in their head, or in front of a friend who is too polite to say anything useful. Watching yourself back is powerful but uncomfortable and slow. {BRAND.name} does the noticing for you and points to the moments worth a second look.</p>
      <p><Rich>[[Add your story here: who you are, why you built this, and what you want it to become.]]</Rich></p>

      <h2>Our principles</h2>
      <div className="principles">
        <div className="card"><h3>Consent first</h3><p className="muted">Nothing is analysed until you say yes. You can withdraw that consent at any moment.</p></div>
        <div className="card"><h3>Private by default</h3><p className="muted">Video is analysed in memory and discarded. We store a few numbers per session, never footage.</p></div>
        <div className="card"><h3>Honest claims</h3><p className="muted">We estimate expression. We do not claim to read minds, measure confidence or predict who gets hired.</p></div>
        <div className="card"><h3>For you, not about you</h3><p className="muted">Our Terms prohibit using {BRAND.name} to evaluate or screen other people.</p></div>
      </div>

      <h2>How it works under the hood</h2>
      <p>Each frame from your camera is sent over an encrypted connection to our server, where a face detector finds your face and a small neural network estimates your expression. The result is grouped into three simple categories: warm (smile-like), composed (relaxed or neutral) and tense (strained or tight). A short smoothing step stops the display from flickering, and a few averaged readings per session are saved to build your report.</p>
      <p>We use free, openly licensed models:</p>
      <div className="card tableWrap">
        <table className="table">
          <thead><tr><th>Job</th><th>Model</th><th>Licence</th></tr></thead>
          <tbody>{MODELS.map(([a, b, c]) => (<tr key={a}><td>{a}</td><td>{b}</td><td>{c}</td></tr>))}</tbody>
        </table>
      </div>

      <h2>Limits you should know about</h2>
      <ul className="bullets">
        <li>Expression is not emotion, and it is certainly not competence. Treat reports as prompts for reflection.</li>
        <li>Accuracy varies with lighting, camera quality, glasses, head angle and individual differences. Patterns across many sessions are more reliable than any single reading.</li>
        <li>Models like these can perform differently for different groups of people. We are working on evaluating and improving this, and we will say so plainly when we know more.</li>
        <li>{BRAND.name} is not medical advice or a mental health tool.</li>
      </ul>

      <h2>Contact</h2>
      <p>Questions, feedback or a data request? Email <a href={`mailto:${BRAND.email}`}><Rich>{BRAND.email}</Rich></a>.</p>
      <p><Link className="btn dark" to="/signup">Start practising free</Link></p>
    </article>
  );
}
