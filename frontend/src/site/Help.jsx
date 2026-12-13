import { Link } from "react-router-dom";

const GROUPS = [
  ["Getting started", [
    ["How do I do my first practice?", "Sign up, accept the consent screen, open Practice, choose a question and a timer, press Start practice and allow camera access. Answer out loud. When the timer ends (or you press Finish) your report opens."],
    ["What setup gives the best results?", "Face a window or lamp so light falls on your face, put the camera at eye level, sit about an arm's length away and keep your face centred. Glasses glare and backlighting reduce accuracy."],
    ["Which browsers work?", "Current Chrome, Edge, Firefox and Safari on a laptop or phone. Pace and filler-word tracking needs a browser with speech recognition (Chrome, Edge or Safari)."],
  ]],
  ["Understanding your report", [
    ["What do Warm, Composed and Tense mean?", "They are three groups of facial expression: Warm is smile-like, Composed is relaxed or neutral, Tense is strained or tight. They describe how your face looked, not how you felt or how good your answer was."],
    ["What is 'finish vs start'?", "How your expression in the last third of the session compared with the first third. It needs at least a few readings, so very short sessions show n/a."],
    ["How are pace and filler words measured?", "If you switch it on, your browser transcribes your speech and counts words and filler words such as 'basically' and 'you know'. Browser recognisers often leave out 'um' and 'uh', so those counts are lower than reality. Treat them as a trend, not an exact score."],
    ["Why is my face 'out of frame' sometimes?", "No face was found in some frames, usually from low light, looking away or being too far from the camera. Presence is the share of frames with a face."],
  ]],
  ["Plans, coaches and data", [
    ["What does the Free plan include?", "15 camera minutes a day, full reports, answer tone checks, trends, and up to 5 custom questions. Paid plans are not open yet; join the waitlist on the pricing section."],
    ["How does a coach see my sessions?", "Only if you join their invite code and then switch sharing on in Coach. They see summaries (expression mix, length, presence), never video or audio. You can switch it off or leave at any time."],
    ["How do I export or delete my data?", "Open Account and privacy. You can download everything as JSON, withdraw consent or delete your account permanently."],
    ["Can my employer or school use this to assess me?", "No. Our Terms prohibit using the service to evaluate or make decisions about other people."],
  ]],
];

export default function Help() {
  return (
    <article className="page">
      <h1>Help centre</h1>
      <p className="lead">Quick answers. Still stuck? <Link to="/contact">Contact us</Link> or check the <Link to="/status">service status</Link>.</p>
      {GROUPS.map(([g, items]) => (
        <section key={g}>
          <h2>{g}</h2>
          <div className="faq">{items.map(([q, a]) => (<details key={q}><summary>{q}</summary><p className="muted">{a}</p></details>))}</div>
        </section>
      ))}
    </article>
  );
}
