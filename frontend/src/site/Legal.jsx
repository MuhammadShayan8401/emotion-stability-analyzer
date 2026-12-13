import { Link } from "react-router-dom";
import { BRAND } from "../brand.js";
import { Rich } from "./rich.jsx";

const N = BRAND.name;

const PRIVACY = [
  ["Who we are", [
    `This Privacy Policy explains how ${BRAND.company} ("we", "us") handles personal data when you use ${N}, an online tool for practising interviews and talks on camera. Our address is ${BRAND.address}. Contact: ${BRAND.email}.`,
  ]],
  ["What we collect", [
    { ul: [
      "Account data: your email address, a hashed (never plain-text) password, the time you accepted our Terms, and the time you gave or withdrew camera-analysis consent.",
      "Camera sessions: while you practise, video frames are sent to our server, analysed in memory and discarded immediately. We do not store video, images or audio. We store averaged expression scores (about one reading every two seconds), the session length, how many frames contained a face, and the practice prompt you chose.",
      "Written answers: text you submit for tone analysis is processed and not stored. We store only the result (the tone category and scores) and the time.",
      "Speech statistics (optional, off by default): if you turn on pace and filler-word tracking, your browser's built-in speech recognition transcribes your voice. In Chrome and Edge that audio is processed by the browser vendor's speech service (for example Google), under their privacy policy, not by us. We never receive audio or the transcript. Your browser sends us only totals: word count, speaking time and filler-word counts.",
      "Practice questions you create: custom questions you save, and for Coach plan users, shared question sets.",
      "Coach links: if you join a coach with an invite code, we store the link. Your coach can see a summary of your sessions (expression mix, length, presence) only while you have switched sharing on, and you can switch it off or leave at any time.",
      "Contact messages: your email, name (optional) and message if you write to us.",
      "Usage data: how many camera seconds you have used today, so we can apply plan limits.",
      "Waitlist data: your email and the plan you are interested in, if you join a waitlist.",
      "Technical data: IP address, browser type and error logs, kept for security, rate limiting and fixing problems.",
    ] },
    "We do not collect face templates or identifiers, we do not try to recognise who you are, and we do not use advertising or cross-site tracking.",
  ]],
  ["Facial expression analysis and sensitive data", [
    `${N} estimates facial expression (warm, composed or tense). It does not identify you. Some laws nevertheless treat analysis of the face as biometric or sensitive data. We therefore process camera data only with your explicit consent, which we ask for in the app before first use, and which you can withdraw at any time in Account & privacy.`,
    "Expression estimates are approximate and are not a measure of your emotions, health, character or ability.",
  ]],
  ["How we use your data", [
    { ul: [
      "To provide the service: run live analysis, build your session reports and show your history.",
      "To keep the service safe: prevent abuse, enforce plan limits and fix bugs.",
      "To communicate with you about your account, and to tell waitlist members once when a plan opens.",
      "To improve the service using aggregated, non-identifying statistics.",
    ] },
    "We do not sell your personal data. We do not use your sessions or text to train models. If we ever want to, we will ask for a separate, optional opt-in first.",
  ]],
  ["Legal bases (where GDPR or similar laws apply)", [
    { ul: [
      "Consent: for analysing your camera feed and your text, and for waitlist emails.",
      "Contract: to provide your account and the features you asked for.",
      "Legitimate interests: to secure the service and prevent abuse, balanced against your rights.",
    ] },
  ]],
  ["Who we share data with", [
    "We use service providers (processors) who handle data on our instructions, only to run the service:",
    { ul: [
      "Application hosting: [[hosting provider, e.g. Hugging Face Spaces / other]]",
      "Database: [[database provider, e.g. Neon / Supabase]]",
      "Website hosting: [[e.g. Vercel / Netlify / Cloudflare]]",
      "Payments (when paid plans launch): [[e.g. Stripe]]",
      "Email delivery (if used): [[provider or none]]",
    ] },
    "We may disclose data if the law requires it, or to protect our rights and the safety of users. If we are involved in a merger or sale, we will tell you before your data is transferred and becomes subject to a different policy.",
  ]],
  ["How long we keep it", [
    { ul: [
      "Account and session data: until you delete a session or your account. Deleting your account removes it all.",
      "Server logs: about [[30]] days.",
      "Waitlist emails: until you ask us to remove them, or [[12]] months after the plan launches.",
    ] },
  ]],
  ["Your rights and controls", [
    "Depending on where you live you may have the right to access, correct, delete, restrict or port your data, to object to processing, to withdraw consent, and to complain to a data protection authority. In the app you can:",
    { ul: [
      "Download everything we hold about you (Account & privacy, Download all my data).",
      "Delete individual sessions, or permanently delete your account and all data.",
      "Withdraw camera and text analysis consent.",
    ] },
    `For anything else, email ${BRAND.email}. We will respond within [[30]] days.`,
  ]],
  ["Security", [
    "Data is sent over encrypted connections (TLS). Passwords are hashed with a modern algorithm. Access to systems is limited. No system is perfectly secure; if a breach affects your data we will notify you and the relevant authorities as the law requires.",
  ]],
  ["Children", [`${N} is for people aged 18 and over. We do not knowingly collect data from anyone younger. If you believe a child has used the service, contact us and we will delete the data.`]],
  ["International transfers", ["Our providers may process data in countries other than yours, including [[list regions]]. Where required, we rely on safeguards such as standard contractual clauses."]],
  ["Local storage", ["We store a sign-in token in your browser's local storage so you stay signed in. We do not use advertising or analytics cookies. [[Update this section if you add analytics.]]"]],
  ["Changes to this policy", ["We may update this policy. If the changes are significant we will notify you in the app or by email before they take effect."]],
  ["Contact", [`${BRAND.company}, ${BRAND.address}. Email: ${BRAND.email}.`]],
];

const TERMS = [
  ["Acceptance", [`By creating an account or using ${N} you agree to these Terms and our `, "LINK:privacy", ". If you do not agree, do not use the service."]],
  ["Who can use it", ["You must be at least 18 years old and able to enter a binding contract. You are responsible for keeping your login details safe and for activity on your account."]],
  ["What the service is, and is not", [
    `${N} gives you estimates of your facial expression and the tone of your writing, to help you practise. It is not medical, psychological, legal, career or hiring advice, and it is not a diagnostic or assessment tool. Estimates can be wrong. You use the reports at your own judgement.`,
  ]],
  ["Acceptable use", [
    "You may use the service only on yourself, or on someone who has given you clear, informed consent. You must not:",
    { ul: [
      "Use it to evaluate, score, rank, screen or make decisions about job applicants, employees, students or any other person.",
      "Record or analyse someone covertly, or use it for surveillance.",
      "Try to identify people, or build face databases or templates.",
      "Reverse engineer, scrape, overload or interfere with the service, or bypass usage limits.",
      "Use it for anything unlawful, or in a way that harms others.",
    ] },
    "We may suspend or end access if you breach these rules.",
  ]],
  ["Your content", [
    `You keep ownership of what you submit. You give us a limited licence to process it solely to provide the service to you. As described in our `, "LINK:privacy", `, we do not store your video or your submitted text.`,
  ]],
  ["Plans, fees and billing", [
    "The Free plan has usage limits shown in the app (currently 15 camera minutes per day). Paid plans are not yet available. When they launch, these terms will be updated with: prices, billing periods and automatic renewal, how to cancel, taxes, and refund rules: [[describe pricing, renewal, cancellation and refund policy]].",
  ]],
  ["Availability and changes", ["We aim to keep the service available but do not guarantee it will be uninterrupted or error-free. We may change or discontinue features. We will try to give notice of changes that significantly affect you."]],
  ["Intellectual property and open-source models", [
    `The ${N} service, brand and software are owned by us or our licensors. The service uses third-party open-source models released under their own licences (listed on the About page). Those licences apply to those components.`,
  ]],
  ["Disclaimers", [`The service is provided "as is" and "as available", without warranties of any kind to the extent permitted by law, including accuracy, fitness for a particular purpose and non-infringement.`]],
  ["Limitation of liability", ["To the extent permitted by law, we are not liable for indirect, incidental or consequential losses, or for lost opportunities (including job offers), arising from your use of the service. Our total liability for any claim is limited to [[the amount you paid in the last 12 months, or a fixed amount]]. Nothing here limits liability that cannot be limited by law."]],
  ["Termination", ["You can stop using the service and delete your account at any time in the app. We may suspend or terminate accounts that breach these Terms. On termination your data is deleted as described in the Privacy Policy."]],
  ["Governing law and disputes", [`These Terms are governed by the laws of ${BRAND.governingLaw}. Disputes will be handled by the courts of [[jurisdiction]], unless local consumer law gives you the right to use your own courts.`]],
  ["Changes to these Terms", ["We may update these Terms. If a change is material we will notify you before it takes effect. Continuing to use the service afterwards means you accept the updated Terms."]],
  ["Contact", [`${BRAND.company}, ${BRAND.address}. Email: ${BRAND.email}.`]],
];

function Block({ b }) {
  if (typeof b === "string") return b.startsWith("LINK:") ? <Link to={`/${b.slice(5)}`}>{b.slice(5) === "privacy" ? "Privacy Policy" : "Terms"}</Link> : <Rich>{b}</Rich>;
  return <ul className="bullets">{b.ul.map((x, i) => (<li key={i}><Rich>{x}</Rich></li>))}</ul>;
}

function Section({ title, i, blocks }) {
  // consecutive strings (and LINK: pieces) in one paragraph; lists break paragraphs
  const out = [];
  let para = [];
  const flush = () => { if (para.length) { out.push(<p key={out.length}>{para.map((b, k) => <Block key={k} b={b} />)}</p>); para = []; } };
  blocks.forEach((b) => {
    if (typeof b === "string") {
      const prev = para[para.length - 1];
      const joins = para.length && (b.startsWith("LINK:") || prev.startsWith("LINK:") || prev.endsWith(" ") || /^[.,;:]/.test(b));
      if (!joins) flush();
      para.push(b);
    } else {
      flush();
      out.push(<Block key={out.length} b={b} />);
    }
  });
  flush();
  return (<section><h2>{i + 1}. {title}</h2>{out}</section>);
}

function LegalPage({ title, sections }) {
  return (
    <article className="page legal">
      <h1>{title}</h1>
      <p className="muted">Last updated: {BRAND.updated}</p>
      {BRAND.showDraftBanner && (
        <div className="draftBanner" role="note">
          <b>Draft template, not legal advice.</b> Have a qualified lawyer review this page and complete the <mark className="ph">highlighted fields</mark> before you launch. Set <code>showDraftBanner</code> to false in <code>src/brand.js</code> to remove this notice.
        </div>
      )}
      {sections.map(([t, blocks], i) => (<Section key={t} title={t} i={i} blocks={blocks} />))}
    </article>
  );
}

export const Privacy = () => <LegalPage title="Privacy Policy" sections={PRIVACY} />;
export const Terms = () => <LegalPage title="Terms & Conditions" sections={TERMS} />;
