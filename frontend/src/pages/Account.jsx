import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";
import { BRAND } from "../brand.js";
import { fmtDate } from "../lib.js";
import Header from "./Header.jsx";

export default function Account({ data }) {
  const { me, refresh, logout } = useAuth();
  const nav = useNavigate();
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState("");
  const [confirmDel, setConfirmDel] = useState(false);
  const [typed, setTyped] = useState("");

  const exportData = async () => {
    setBusy("export"); setMsg("");
    try {
      const d = await api("/api/account/export");
      const url = URL.createObjectURL(new Blob([JSON.stringify(d, null, 2)], { type: "application/json" }));
      const a = Object.assign(document.createElement("a"), { href: url, download: `${BRAND.name.toLowerCase()}-data.json` });
      a.click(); URL.revokeObjectURL(url);
    } catch (e) { setMsg(e.message); } finally { setBusy(""); }
  };
  const withdraw = async () => {
    setBusy("consent");
    try { await api("/api/me/consent", { method: "DELETE" }); await refresh(); } catch (e) { setMsg(e.message); setBusy(""); }
  };
  const del = async () => {
    setBusy("delete");
    try { await api("/api/account", { method: "DELETE" }); logout(); nav("/"); } catch (e) { setMsg(e.message); setBusy(""); }
  };

  const u = data.usage;
  const used = u ? Math.round(u.used_seconds / 60) : 0, limit = u ? Math.round(u.limit_seconds / 60) : 15;

  return (
    <div className="content single">
      <div className="mainCol">
        <Header title="Account and privacy" sub="Your data, your control" />
        <section className="card block">
          <h2 className="smallH">Your account</h2>
          <dl className="kv">
            <dt>Email</dt><dd>{me.email}</dd>
            <dt>Plan</dt><dd>{me.plan === "free" ? "Free" : me.plan}</dd>
            <dt>Joined</dt><dd>{fmtDate(new Date(me.created_at))}</dd>
            <dt>Camera time today</dt><dd>{used} of {limit} min used</dd>
          </dl>
          <p className="muted small">Paid plans are not open yet. <Link to="/#pricing">Join the waitlist</Link>.</p>
        </section>
        <section className="card block">
          <h2 className="smallH">What we keep</h2>
          <p className="muted">Video is never stored. We keep a few expression scores every couple of seconds for each practice session, plus the result (not the text) of each answer check. Read the <Link to="/privacy">Privacy Policy</Link>.</p>
          <div className="row"><button className="pill" onClick={exportData} disabled={busy === "export"}>{busy === "export" ? "Preparing…" : "Download my data"}</button></div>
        </section>
        <section className="card block">
          <h2 className="smallH">Camera and text analysis consent</h2>
          <p className="muted">You agreed to analysis of your own camera feed and text. Withdrawing stops all analysis until you agree again. Your saved reports are kept.</p>
          <div className="row"><button className="pill" onClick={withdraw} disabled={busy === "consent"}>Withdraw consent</button></div>
        </section>
        <section className="card block danger">
          <h2 className="smallH">Delete account</h2>
          <p className="muted">Permanently deletes your account, sessions and check-ins. This cannot be undone.</p>
          {!confirmDel ? <div className="row"><button className="pill danger" onClick={() => setConfirmDel(true)}>Delete my account</button></div> : (
            <div className="row wrap">
              <input className="input" placeholder="Type DELETE to confirm" value={typed} onChange={(e) => setTyped(e.target.value)} aria-label="Type DELETE to confirm" />
              <button className="pill danger" disabled={typed !== "DELETE" || busy === "delete"} onClick={del}>Delete everything</button>
              <button className="pill" onClick={() => { setConfirmDel(false); setTyped(""); }}>Cancel</button>
            </div>
          )}
        </section>
        {msg && <div className="error" role="alert">{msg}</div>}
      </div>
    </div>
  );
}
