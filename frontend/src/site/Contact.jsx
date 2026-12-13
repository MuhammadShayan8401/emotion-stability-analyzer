import { useState } from "react";
import { api } from "../api.js";
import { BRAND } from "../brand.js";
import { track } from "../analytics.js";

export default function Contact() {
  const [f, setF] = useState({ name: "", email: "", message: "" });
  const [state, setState] = useState("idle");
  const [err, setErr] = useState("");
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const submit = async (e) => {
    e.preventDefault(); setState("busy"); setErr("");
    try { await api("/api/contact", { method: "POST", body: { ...f, name: f.name || undefined } }); track("Contact sent"); setState("done"); }
    catch (ex) { setErr(ex.message); setState("idle"); }
  };
  return (
    <article className="page">
      <h1>Contact us</h1>
      <p className="lead">Questions, feedback, a bug, or interested in the Coach plan for your learners? Write to us and we will reply by email.</p>
      {state === "done" ? <p className="okNote">Thanks, your message is in. We will reply to {f.email} soon.</p> : (
        <form className="contactForm" onSubmit={submit}>
          <label>Name (optional)<input className="input" value={f.name} onChange={set("name")} maxLength={120} autoComplete="name" /></label>
          <label>Email<input className="input" type="email" required value={f.email} onChange={set("email")} autoComplete="email" /></label>
          <label>Message<textarea className="input area" required minLength={5} maxLength={3000} rows={6} value={f.message} onChange={set("message")} /></label>
          {err && <div className="error" role="alert">{err}</div>}
          <button className="btn dark" disabled={state === "busy"}>{state === "busy" ? "Sending…" : "Send message"}</button>
          <p className="muted small">Prefer email? <a href={`mailto:${BRAND.email}`}>{BRAND.email}</a></p>
        </form>
      )}
    </article>
  );
}
