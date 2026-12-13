import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import { IconCheck } from "../icons.jsx";
import { track } from "../analytics.js";

const PLANS = [
  { id: "free", name: "Free", price: "$0", per: "forever", blurb: "Everything you need to start practising.", cta: "Start free",
    features: ["15 camera minutes per day", "Session reports with timeline", "Coach notes and moments to review", "Written answer tone check", "Export or delete your data any time"] },
  { id: "pro", name: "Pro", price: "$9", per: "per month", blurb: "For people with interviews coming up.", badge: "Most popular", soon: true,
    features: ["Up to 2 hours of practice per day", "Progress trends across sessions", "Your own custom practice prompts", "Report export (PDF / CSV)", "Everything in Free"] },
  { id: "coach", name: "Coach", price: "$29", per: "per month", blurb: "For coaches and career centres.", soon: true,
    features: ["Up to 10 learners", "Shared prompt sets", "Learners choose what they share with you", "Priority support", "Everything in Pro"] },
];

function Waitlist({ plan }) {
  const [email, setEmail] = useState("");
  const [state, setState] = useState("idle"); // idle | busy | done
  const [err, setErr] = useState("");
  const submit = async (e) => {
    e.preventDefault();
    setState("busy"); setErr("");
    try { await api("/api/waitlist", { method: "POST", body: { email, plan } }); setState("done"); track("Waitlist joined", { plan }); }
    catch (ex) { setErr(ex.message); setState("idle"); }
  };
  if (state === "done") return <p className="okNote">You are on the list. We will email you once, when {plan === "pro" ? "Pro" : "Coach"} opens.</p>;
  return (
    <form className="waitForm" onSubmit={submit}>
      <input type="email" required placeholder="you@example.com" value={email} onChange={(e) => setEmail(e.target.value)} aria-label="Email for the waitlist" />
      <button className="btn dark" disabled={state === "busy"}>{state === "busy" ? "Joining…" : "Join waitlist"}</button>
      {err && <span className="formErr" role="alert">{err}</span>}
    </form>
  );
}

export default function Pricing() {
  return (
    <div className="plans">
      {PLANS.map((p) => (
        <article key={p.id} className={p.badge ? "plan featured" : "plan"}>
          {p.badge && <span className="planBadge">{p.badge}</span>}
          <h3>{p.name}</h3>
          <p className="muted small">{p.blurb}</p>
          <div className="price">{p.price}<small> / {p.per}</small></div>
          <ul>{p.features.map((f) => (<li key={f}><IconCheck />{f}</li>))}</ul>
          {p.soon ? (<><p className="soon">Coming soon</p><Waitlist plan={p.id} /></>) : (<Link className="btn dark wide" to="/signup">{p.cta}</Link>)}
        </article>
      ))}
    </div>
  );
}
