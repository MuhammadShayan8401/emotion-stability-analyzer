import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";
import { BRAND } from "../brand.js";
import { IconCheck, IconEye, Logo } from "../icons.jsx";
import { track } from "../analytics.js";

const POINTS = ["Your video is analysed in memory and never stored", "We keep a few numbers per session, nothing else", "Export or delete everything whenever you like"];

export default function AuthPage({ mode }) {
  const signup = mode === "signup";
  const { me, signIn } = useAuth();
  const nav = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [show, setShow] = useState(false);
  const [agree, setAgree] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  if (me) return <Navigate to="/app" replace />;

  const strength = password.length >= 12 ? 3 : password.length >= 10 ? 2 : password.length >= 8 ? 1 : 0;
  const submit = async (e) => {
    e.preventDefault();
    setError(""); setBusy(true);
    try {
      const body = signup ? { email, password, accepted_terms: true } : { email, password };
      const r = await api(`/api/auth/${signup ? "register" : "login"}`, { method: "POST", body });
      await signIn(r.access_token);
      track(signup ? "Signup" : "Login");
      nav("/app", { replace: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="authWrap">
      <section className="authMain">
        <Link to="/" className="brand"><Logo /><span>{BRAND.name}</span></Link>
        <form className="authForm" onSubmit={submit}>
          <h1>{signup ? "Create your account" : "Welcome back"}</h1>
          <p className="muted">{signup ? "Start practising in under a minute. Free, no card needed." : "Log in to continue practising."}</p>
          <label>Email<input type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" /></label>
          <label>Password
            <span className="pwRow">
              <input type={show ? "text" : "password"} required minLength={8} autoComplete={signup ? "new-password" : "current-password"} value={password} onChange={(e) => setPassword(e.target.value)} placeholder={signup ? "At least 8 characters" : "Your password"} />
              <button type="button" className="pwToggle" onClick={() => setShow(!show)} aria-label={show ? "Hide password" : "Show password"}><IconEye /></button>
            </span>
          </label>
          {signup && password && (<div className="strength" aria-hidden="true">{[1, 2, 3].map((i) => (<i key={i} className={strength >= i ? "on" : ""} />))}<span className="muted small">{["Too short", "Okay", "Good", "Strong"][strength]}</span></div>)}
          {signup && (
            <label className="agree">
              <input type="checkbox" checked={agree} onChange={(e) => setAgree(e.target.checked)} />
              <span>I am 18 or older and agree to the <Link to="/terms" target="_blank">Terms</Link> and <Link to="/privacy" target="_blank">Privacy Policy</Link>.</span>
            </label>
          )}
          {error && <div className="error" role="alert">{error}</div>}
          <button className="btn dark wide" disabled={busy || (signup && !agree)}>{busy ? "Please wait…" : signup ? "Create account" : "Log in"}</button>
          <p className="muted small center-text">{signup ? <>Already have an account? <Link to="/login">Log in</Link></> : <>New to {BRAND.name}? <Link to="/signup">Create an account</Link></>}</p>
        </form>
      </section>
      <aside className="authSide">
        <h2>{BRAND.tagline}</h2>
        <p>Private, on-camera practice for interviews and talks.</p>
        <ul>{POINTS.map((p) => (<li key={p}><IconCheck />{p}</li>))}</ul>
        <p className="authNote">Poise estimates facial expression only. It is not a measure of confidence or ability, and it must not be used to assess other people.</p>
      </aside>
    </div>
  );
}
